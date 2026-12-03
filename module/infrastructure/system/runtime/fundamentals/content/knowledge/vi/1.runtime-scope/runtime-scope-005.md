# Trách nhiệm của runtime đối với mã, bộ nhớ, tài nguyên và lỗi

Một chương trình có thể được viết đúng về mặt cú pháp, biên dịch thành công, nhưng vẫn không chạy được, chạy sai, hết bộ nhớ, bỏ quên tệp đang mở hoặc dừng giữa chừng vì lỗi. Lý do là **mã chương trình chỉ mô tả một phần hành vi**; khi chương trình thực sự chạy, còn cần các cơ chế để bắt đầu thực thi, duy trì trạng thái, sử dụng tài nguyên hệ thống và xử lý sự cố. Những cơ chế hỗ trợ đó, ở các mức độ khác nhau, tạo nên **runtime** của chương trình.

Bài này thuộc chương **Phạm vi runtime**, trong module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Ở đây, *runtime* được hiểu là các thành phần và cơ chế phục vụ **quá trình thực thi phần mềm nói chung**, không gắn với một ngôn ngữ hay một bộ công nghệ cụ thể. Một hệ thống có thể có runtime rất mỏng, hoặc có môi trường thực thi đồ sộ với máy ảo, bộ quản lý bộ nhớ và bộ lập lịch riêng.

Sau bài học, bạn có thể:

- Giải thích runtime tham gia vào vòng đời thực thi mã như thế nào.
- Phân biệt trách nhiệm về **bộ nhớ** với trách nhiệm về **tài nguyên** như tệp, socket và luồng.
- Mô tả cách runtime tham gia phát hiện, truyền và dọn dẹp khi xảy ra lỗi.
- Xác định ranh giới trách nhiệm giữa **mã ứng dụng**, **runtime** và **hệ điều hành** khi phân tích một sự cố.

## 1. Hiểu đúng chữ “trách nhiệm”

**Runtime** là tập hợp những cơ chế hỗ trợ một chương trình trong lúc nó chạy. Tùy kiến trúc, tập hợp này có thể gồm thư viện hỗ trợ thực thi, bộ cấp phát bộ nhớ, bộ quản lý lời gọi hàm, bộ xử lý lỗi, trình thông dịch, máy ảo, bộ biên dịch tại thời điểm chạy, bộ lập lịch tác vụ, hoặc những thành phần khác. Không phải chương trình nào cũng có tất cả thành phần kể trên.

“Runtime chịu trách nhiệm” không đồng nghĩa “runtime tự làm mọi việc” hay “runtime bảo đảm chương trình không gặp lỗi”. Cần tách ba mức:

1. **Cung cấp cơ chế:** chẳng hạn cung cấp thao tác xin cấp phát bộ nhớ hoặc cách biểu diễn lỗi.
2. **Thực thi cơ chế theo hợp đồng:** chẳng hạn cấp phát một vùng nhớ nếu đủ điều kiện, quản lý thời gian sống của một đối tượng nếu mô hình thực thi có cơ chế đó.
3. **Đảm bảo kết quả nghiệp vụ:** chẳng hạn dữ liệu xử lý là đúng, tệp được lưu nguyên vẹn và người dùng nhận phản hồi hợp lý. Mức này phần lớn thuộc về logic ứng dụng, dù runtime có hỗ trợ.

| Khía cạnh | Runtime thường tham gia | Ứng dụng vẫn cần quyết định |
|---|---|---|
| **Mã** | Thiết lập môi trường chạy; hỗ trợ gọi hàm, nạp/thực thi hoặc điều phối mã theo mô hình thực thi | Thuật toán, luồng xử lý, tính đúng đắn của nghiệp vụ |
| **Bộ nhớ** | Cấp phát hoặc hỗ trợ cấp phát; quản lý cấu trúc phục vụ thực thi; có thể thu hồi tự động | Giữ bao nhiêu dữ liệu, giữ đến khi nào, tránh tham chiếu hoặc phân bổ không cần thiết |
| **Tài nguyên** | Cung cấp cách mở, sử dụng và giải phóng các tài nguyên; phối hợp với hệ điều hành | Khi nào mở, chia sẻ, đóng; hạn mức; chính sách khi thao tác thất bại |
| **Lỗi** | Biểu diễn, phát hiện một số lớp lỗi, truyền tín hiệu lỗi, hỗ trợ dọn dẹp và chẩn đoán | Lỗi nào có thể phục hồi, có thử lại không, có hoàn tác không, thông báo gì cho người dùng |

Ranh giới trên thay đổi theo kiểu runtime. Ví dụ, việc nạp chương trình có thể do bộ nạp của hệ điều hành đảm nhiệm; một runtime quản lý có thể kiểm tra và thực thi mã bên trong máy ảo; còn một chương trình native có thể trực tiếp thực hiện nhiều thao tác do mã máy và hệ điều hành phối hợp.

### Runtime nằm ở đâu trong hệ thống?

```mermaid
flowchart TD
    A["Mã và logic ứng dụng"] --> B["Cơ chế hỗ trợ thực thi (runtime)"]
    B --> C["Dịch vụ hệ điều hành"]
    C --> D["Phần cứng"]
    A -. "Có thể gọi trực tiếp tùy kiến trúc" .-> C
    B -. "Một số cơ chế nằm trong mã đã biên dịch hoặc thư viện" .-> A
```

Đây là **mô hình khái niệm**, không phải sơ đồ bắt buộc của mọi chương trình. Trong thực tế, runtime, thư viện chuẩn, mã được biên dịch và dịch vụ hệ điều hành có thể đan xen. Chẳng hạn thao tác đọc tệp thường đi qua một API hoặc thư viện ở phía chương trình, sau đó mới đến lời gọi hệ thống để hệ điều hành truy cập tệp.

## 2. Trách nhiệm đối với mã: đưa chương trình vào trạng thái có thể thực thi

### 2.1. Chuẩn bị và khởi động

Trước khi logic chính bắt đầu, hệ thống thực thi có thể phải:

1. **Nạp phần mã cần thiết:** tìm tệp thực thi hoặc mô-đun, đưa các phần cần thiết vào không gian thực thi, liên kết những thành phần phụ thuộc.
2. **Tạo ngữ cảnh chạy:** chuẩn bị tiến trình hoặc môi trường chứa chương trình; thiết lập một số vùng nhớ, ngăn xếp, trạng thái ban đầu và thông tin cấu hình.
3. **Khởi tạo các dịch vụ runtime:** ví dụ cấu trúc cấp phát bộ nhớ, bảng kiểu hoặc metadata, bộ lập lịch tác vụ, cơ chế xử lý lỗi hay đối tượng dùng chung, nếu kiến trúc yêu cầu.
4. **Chuyển quyền điều khiển tới điểm bắt đầu:** chạy logic khởi tạo và sau đó đến phần mã ứng dụng được chỉ định.

Không phải toàn bộ các bước đều do một thành phần runtime thực hiện. Hệ điều hành, bộ nạp liên kết, thư viện khởi động, trình thông dịch và máy ảo có thể chia nhau công việc này. Với một chương trình đã biên dịch thành mã máy, CPU có thể trực tiếp thực thi phần lớn chỉ lệnh; với mô hình khác, cần một bộ máy đọc, chuyển đổi hoặc điều phối mã trong lúc chạy.

### 2.2. Hỗ trợ thực thi trong suốt vòng đời chương trình

Khi chương trình đã bắt đầu, một runtime có thể tham gia:

- **Thực hiện quy ước lời gọi:** truyền tham số, quản lý khung lời gọi, lưu trạng thái tạm và trả kết quả. Một phần trách nhiệm có thể được trình biên dịch và mã máy đảm nhiệm.
- **Liên kết và truy xuất thành phần:** tìm thư viện, ký hiệu, mô-đun hoặc phương thức khi cần; có hệ thống làm trước lúc chạy, có hệ thống làm trong lúc chạy.
- **Cung cấp dịch vụ chung:** thao tác chuỗi, bộ sưu tập, thời gian, bộ đệm, nhập/xuất hoặc các dịch vụ tương tự nếu runtime có hỗ trợ.
- **Điều phối thực thi đồng thời:** tổ chức luồng, tác vụ, coroutine hoặc vòng lặp sự kiện nếu runtime triển khai cơ chế đó. Việc cấp thời gian CPU cho luồng hệ điều hành vẫn thuộc bộ lập lịch của hệ điều hành.
- **Theo dõi hoặc tối ưu thực thi:** thu thập thông tin, diễn giải, kiểm tra kiểu lúc chạy hoặc biên dịch tại thời điểm chạy trong những kiến trúc có tính năng tương ứng.

Hai chương trình có thể thực hiện cùng một chức năng nhưng đi qua những đường thực thi khác nhau:

| Mô hình | Đường đi tiêu biểu từ mã đến thực thi | Điểm cần nhớ |
|---|---|---|
| Mã máy native | Mã đã được biên dịch → bộ nạp/khởi động → CPU thực thi | Vẫn có thể cần thư viện runtime, bộ cấp phát và dịch vụ hệ điều hành |
| Máy ảo hoặc môi trường thực thi quản lý | Mã trung gian hoặc mô-đun → môi trường thực thi → diễn giải/biên dịch/thực thi | Runtime thường đảm nhận thêm kiểm tra, quản lý đối tượng hoặc điều phối |
| Trình thông dịch | Mã đầu vào → bộ thông dịch → thao tác thực thi tương ứng | Bộ thông dịch là một phần trọng yếu của đường thực thi |
| Môi trường nhúng hoặc chuyên dụng | Mã và các dịch vụ hỗ trợ được đóng gói theo khả năng của thiết bị | Có thể không có đầy đủ dịch vụ giống một hệ điều hành đa dụng |

Tên mô hình không quyết định sẵn mọi tính năng. **Có runtime không có nghĩa là có máy ảo, garbage collector, bộ biên dịch JIT hay cơ chế chạy bất đồng bộ.**

### 2.3. Kết thúc thực thi

Khi chương trình hoàn tất hoặc được yêu cầu dừng, môi trường chạy có thể hỗ trợ gọi mã kết thúc, chuyển mã trạng thái ra ngoài, giải phóng một số cấu trúc và bàn giao tiến trình cho hệ điều hành thu hồi phần tài nguyên do hệ điều hành quản lý.

Tuy nhiên, dừng đột ngột, mất điện, bị cưỡng chế kết thúc hoặc lỗi phần cứng có thể khiến mã dọn dẹp bình thường không chạy. Vì vậy, **khởi động đúng và kết thúc đúng** là trách nhiệm phối hợp giữa runtime, ứng dụng và hệ thống.

## 3. Trách nhiệm đối với bộ nhớ: nơi lưu trạng thái và thời gian sống của dữ liệu

Bộ nhớ là nơi đặt mã, dữ liệu, biến, đối tượng và trạng thái tạm trong quá trình chạy. Trách nhiệm của runtime đối với bộ nhớ được hiểu qua hai câu hỏi: **lấy vùng nhớ ở đâu** và **khi nào có thể dùng lại hoặc thu hồi vùng nhớ đó**.

### 3.1. Các vùng nhớ có vai trò khác nhau

| Loại vùng nhớ, theo mô hình thường gặp | Vai trò | Ai tham gia quản lý? |
|---|---|---|
| Mã và dữ liệu tĩnh | Chứa chỉ lệnh, hằng số, dữ liệu tồn tại lâu dài | Công cụ xây dựng, bộ nạp, hệ điều hành và runtime tùy mô hình |
| Ngăn xếp thực thi (*stack*) | Lưu thông tin lời gọi và dữ liệu cục bộ gắn với khung thực thi, trong những kiến trúc dùng stack | Mã được biên dịch, quy ước gọi, runtime và hệ điều hành |
| Vùng cấp phát động (*heap*) | Chứa dữ liệu được tạo trong lúc chạy, với thời gian sống linh hoạt | Bộ cấp phát; có thể có trình thu gom rác hoặc cơ chế thu hồi khác |
| Bộ nhớ ngoài heap hoặc vùng ánh xạ | Bộ đệm native, vùng nhớ chia sẻ, tệp ánh xạ vào bộ nhớ, v.v. | API của runtime, thư viện, ứng dụng và hệ điều hành |

Các khái niệm này hữu ích để phân tích, nhưng không phải sơ đồ vật lý cố định cho mọi máy, ngôn ngữ hoặc môi trường. Hệ điều hành thường quản lý **không gian địa chỉ ảo**, ánh xạ và bảo vệ trang nhớ; bộ cấp phát và runtime quản lý những yêu cầu sử dụng bộ nhớ ở tầng chương trình.

### 3.2. Cấp phát, sử dụng và thu hồi

Một vòng đời cấp phát điển hình gồm:

```mermaid
flowchart LR
    A["Yêu cầu bộ nhớ"] --> B{"Có thể cấp phát?"}
    B -- "Có" --> C["Nhận vùng nhớ"]
    C --> D["Sử dụng dữ liệu"]
    D --> E["Hết nhu cầu sử dụng"]
    E --> F["Thu hồi / cho phép tái sử dụng"]
    B -- "Không" --> G["Báo thất bại hoặc kích hoạt chính sách xử lý"]
```

Có hai họ cơ chế phổ biến, cùng nhiều biến thể trung gian:

- **Thu hồi tường minh hoặc theo phạm vi:** chương trình, thư viện hoặc quy tắc thời gian sống xác định khi nào vùng nhớ được giải phóng. Đúng thời điểm là điều rất quan trọng: giải phóng quá sớm có thể tạo tham chiếu không còn hợp lệ; giải phóng quá muộn có thể giữ bộ nhớ không cần thiết.
- **Thu hồi tự động:** hệ thống xác định dữ liệu nào không còn cần giữ và có thể lấy lại vùng nhớ của nó, thường thông qua một bộ thu gom rác. Cách này không bảo đảm bộ nhớ được thu hồi ngay khi ứng dụng ngừng quan tâm, và cũng không ngăn được việc ứng dụng vô tình **giữ tham chiếu** đến dữ liệu không còn cần thiết.

Một số môi trường kết hợp nhiều cơ chế: đối tượng thường được quản lý tự động, nhưng bộ đệm chuyên dụng hoặc phần bộ nhớ do thư viện hệ thống cấp phát phải giải phóng theo quy tắc khác.

### 3.3. Runtime làm được gì và không làm được gì?

Runtime có thể cung cấp cách xin bộ nhớ, quản lý bố cục đối tượng, kiểm tra một số thao tác truy cập, phát hiện tình trạng thiếu bộ nhớ hoặc tổ chức thu hồi tùy kiến trúc. Nhưng runtime **không tự quyết định dữ liệu nghiệp vụ nào có giá trị để giữ lại**. Nếu ứng dụng đưa hàng triệu bản ghi vào một bộ nhớ đệm mà không đặt giới hạn, dữ liệu đó vẫn có thể được xem là đang sử dụng.

Các tình huống thường gặp:

- **Rò rỉ bộ nhớ:** vùng nhớ không còn hữu ích nhưng không được thu hồi, hoặc dữ liệu vẫn bị giữ tham chiếu ngoài ý muốn.
- **Tăng đỉnh bộ nhớ:** chương trình tạo quá nhiều đối tượng hoặc bộ đệm cùng lúc, dù cuối cùng vẫn thu hồi được.
- **Truy cập không hợp lệ:** trong những mô hình cho phép thao tác bộ nhớ trực tiếp, có thể đọc/ghi ngoài phạm vi hợp lệ hoặc sử dụng vùng đã thu hồi.
- **Chi phí quản lý:** việc cấp phát liên tục, phân mảnh hoặc thu gom rác có thể ảnh hưởng độ trễ và thông lượng.

**Điểm phân biệt quan trọng:** “Không còn dùng dữ liệu trong bộ nhớ” và “đã giải phóng tài nguyên ngoài bộ nhớ” là hai chuyện khác nhau. Một đối tượng đại diện cho tệp có thể trở nên không còn tham chiếu, trong khi tệp bên dưới vẫn cần được đóng đúng quy trình.

## 4. Trách nhiệm đối với tài nguyên: có được, sử dụng và trả lại

**Tài nguyên** là thứ chương trình cần để hoạt động nhưng có giới hạn hoặc có vòng đời riêng: tệp, socket mạng, kết nối cơ sở dữ liệu, khóa đồng bộ, luồng, bộ định thời, thiết bị, bộ mô tả hệ điều hành và cả những vùng nhớ chuyên dụng. Một số tài nguyên nằm ngoài bộ nhớ của chương trình.

### 4.1. Runtime thường đóng vai trò gì?

Runtime hoặc thư viện hỗ trợ có thể cung cấp API tạo, mở, đọc, ghi, chờ, đóng hoặc hủy tài nguyên; chuyển yêu cầu đến hệ điều hành; quản lý bảng tay nắm (*handle*) hay bộ đệm; đồng thời hỗ trợ dọn dẹp khi một khối thực thi kết thúc.

Trong khi đó, **hệ điều hành** thường là bên sở hữu những cơ chế nền tảng như quản lý tệp, tiến trình, socket và thiết bị. Ứng dụng là bên quyết định cần giữ tài nguyên nào, giữ trong bao lâu và cách xử lý khi không lấy được tài nguyên.

Một vòng đời lành mạnh có dạng:

```text
Chưa sở hữu
    │ xin mở / tạo / cấp
    ▼
Đã sở hữu ────► Đang sử dụng ────► Hoàn tất hoặc gặp lỗi
    ▲                                   │
    └──────────── còn cần ───────────────┤
                                        ▼
                                 Đóng / trả lại
                                        │
                                        ▼
                                  Đã giải phóng
```

| Tài nguyên | Khi được lấy | Khi cần trả lại | Triệu chứng nếu bị giữ quá lâu |
|---|---|---|---|
| Tệp | Mở để đọc/ghi | Khi xong thao tác hoặc không thể tiếp tục | Hết số lượng tệp được mở; dữ liệu chưa được ghi hết từ bộ đệm |
| Kết nối mạng | Tạo hoặc chấp nhận kết nối | Khi phiên làm việc kết thúc, lỗi hoặc bị hủy | Hết kết nối; tồn đọng socket; dịch vụ chậm |
| Kết nối cơ sở dữ liệu | Lấy từ bộ kết nối hoặc mở mới | Trả về bộ kết nối/đóng khi hết giao dịch | Các yêu cầu khác chờ kết nối |
| Khóa đồng bộ | Giành quyền truy cập vùng dữ liệu chung | Khi kết thúc đoạn cần bảo vệ | Luồng khác bị chặn hoặc treo |
| Luồng/tác vụ | Khởi chạy công việc | Khi hoàn thành, được hủy hoặc thu hồi theo cơ chế hỗ trợ | Tích lũy công việc, bộ nhớ và chi phí lập lịch |

Từ “trả lại” có ý nghĩa khác nhau: **đóng** một kết nối thật, **trả về pool** một kết nối có thể tái sử dụng và **nhả** một khóa là những thao tác khác nhau. Mục tiêu là kết thúc quyền sở hữu đúng với hợp đồng của tài nguyên.

### 4.2. Dọn dẹp khi có lỗi phải được thiết kế trước

Xét mã giả độc lập với cú pháp ngôn ngữ:

```text
nguon = mo_tai_nguyen("tep_nguon")      // Thao tác này có thể thất bại
dich = CHUA_MO
bo_dem = CHUA_CAP_PHAT

try:
    dich = mo_tai_nguyen("tep_dich")
    bo_dem = cap_phat_bo_dem(64_KiB)

    while con_du_lieu(nguon):
        doc_vao(nguon, bo_dem)
        ghi_vao(dich, xu_ly(bo_dem))

    hoan_tat_ghi(dich)
finally:
    don_dep_tung_tai_nguyen_doc_lap(
        bo_dem_neu_can_thu_hoi,
        dich_neu_da_mo,
        nguon
    )
```

Đây là **mã giả**: `try`/`finally` tượng trưng cho việc có một nhánh dọn dẹp được thực hiện khi công việc rời phạm vi bình thường hoặc thất bại. Tùy môi trường, cơ chế thật có thể là quản lý theo phạm vi, đóng tường minh, callback dọn dẹp hoặc cấu trúc khác. Một cài đặt đúng còn phải xử lý trường hợp **chính thao tác dọn dẹp cũng lỗi**, để việc đóng một tài nguyên thất bại không vô tình chặn việc đóng các tài nguyên còn lại.

Ba nguyên tắc có thể áp dụng cho nhiều loại runtime:

1. **Xác định quyền sở hữu:** ai mở thì ai có trách nhiệm đóng, hoặc có quy định bàn giao rõ ràng.
2. **Gắn giải phóng vào mọi lối thoát:** hoàn thành, báo lỗi, hủy tác vụ, hết thời gian chờ và dừng bình thường.
3. **Giới hạn tài nguyên:** số kết nối, số tác vụ đang chạy, kích thước bộ đệm và thời gian chờ phải có giới hạn phù hợp.

Không nên trông chờ bộ thu gom rác hoặc hàm kết thúc đối tượng sẽ tự đóng kịp thời mọi loại tài nguyên. Các cơ chế đó, nếu có, có thể chạy trễ hoặc không chạy khi tiến trình bị chấm dứt đột ngột.

## 5. Trách nhiệm đối với lỗi: phát hiện, truyền tín hiệu và duy trì trạng thái nhất quán

**Lỗi lúc chạy** là tình huống khiến một thao tác không thực hiện được theo điều kiện mong đợi, hoặc khiến chương trình vi phạm một quy tắc an toàn hay tính đúng đắn khi đang thực thi.

Một runtime có thể hỗ trợ phát hiện lỗi, gói thông tin lỗi, truyền lỗi tới nơi gọi, dừng một nhánh thực thi, chạy logic dọn dẹp hoặc kết thúc chương trình. Tuy nhiên, runtime không thể tự đưa ra chính sách nghiệp vụ thích hợp cho mọi lỗi.

### 5.1. Phân loại để xác định ai xử lý

| Tình huống | Runtime/hệ điều hành có thể báo gì? | Ứng dụng cần quyết định gì? |
|---|---|---|
| Không tìm thấy tệp | Kết quả thất bại hoặc tín hiệu lỗi từ thao tác mở | Báo thiếu đầu vào, chọn dữ liệu mặc định hay dừng |
| Hết bộ nhớ được phép sử dụng | Cấp phát thất bại, lỗi runtime hoặc chấm dứt tiến trình tùy môi trường | Giảm lượng dữ liệu, giới hạn công việc, từ chối yêu cầu hoặc dừng an toàn |
| Mất kết nối mạng | Thao tác đọc/ghi thất bại, kết nối bị đóng, hết thời gian chờ | Thử lại có kiểm soát, hủy công việc hay trả lỗi cho bên gọi |
| Truy cập vùng nhớ không hợp lệ | Kiểm tra an toàn, lỗi truy cập do phần cứng/hệ điều hành hoặc hỏng trạng thái | Không giả định có thể phục hồi an toàn; cần sửa nguyên nhân |
| Đầu vào không hợp lệ | Có thể chỉ là một kết quả kiểm tra do mã ứng dụng tạo | Giải thích lỗi cho người dùng, yêu cầu sửa dữ liệu |
| Thao tác ghi chỉ hoàn tất một phần | Báo kết quả từng phần hoặc lỗi I/O | Tiếp tục, hoàn tác, tạo lại hay đánh dấu dữ liệu chưa hoàn chỉnh |

**Lỗi ứng dụng** như “đơn hàng không hợp lệ” có thể không phải là lỗi của runtime. Ngược lại, **lỗi hệ thống** như hết bộ mô tả tệp là vấn đề tài nguyên mà runtime có thể chuyển tiếp tới ứng dụng. Cần phân biệt **nguồn gây lỗi**, **nơi phát hiện lỗi** và **nơi quyết định cách xử lý**.

### 5.2. Những cách truyền lỗi phổ biến

Không có một cách xử lý lỗi chung bắt buộc cho mọi runtime. Các môi trường có thể dùng một hoặc kết hợp nhiều cách:

- **Giá trị kết quả/trạng thái:** hàm trả về thành công/thất bại cùng dữ liệu hoặc mã lỗi.
- **Ngoại lệ hay cơ chế chuyển luồng đặc biệt:** thao tác thất bại có thể chuyển quyền điều khiển tới một nơi xử lý lỗi; một số môi trường tự dọn các phạm vi trung gian.
- **Tín hiệu, lỗi nghiêm trọng hoặc chấm dứt tiến trình:** các điều kiện không thể tiếp tục được chuyển cho hệ điều hành hoặc kết thúc thực thi.
- **Thông báo lỗi bất đồng bộ:** công việc thất bại được công bố qua tác vụ, sự kiện, kênh hay callback và chỉ được nhìn thấy nếu bên gọi theo dõi kết quả.

Điều cần bảo đảm ở phía ứng dụng là **đường đi của lỗi không bị bỏ quên**. Nếu một tác vụ chạy nền thất bại mà không ai quan sát kết quả, toàn bộ dịch vụ có thể tiếp tục hoạt động trong khi một phần công việc đã mất.

### 5.3. Dọn dẹp, phục hồi và chẩn đoán là ba việc khác nhau

Giả sử một chương trình đang ghi tệp thì đĩa hết chỗ:

1. **Phát hiện/truyền lỗi:** thao tác ghi thông báo rằng dữ liệu chưa được ghi thành công như yêu cầu.
2. **Dọn dẹp:** chương trình cố đóng tệp, trả bộ đệm và kết thúc những tài nguyên liên quan. Dọn dẹp không có nghĩa nội dung tệp đã đúng.
3. **Phục hồi trạng thái:** ứng dụng quyết định xóa tệp tạm, thử lại sau, khôi phục giao dịch hoặc đánh dấu kết quả không hoàn chỉnh.
4. **Chẩn đoán:** ghi nhận nguyên nhân, ngữ cảnh thao tác và vị trí lỗi để người vận hành điều tra.

Runtime có thể hỗ trợ các bước 1, 2 và 4 tùy khả năng. **Tính nhất quán của dữ liệu** trong bước 3 cần thiết kế ở tầng ứng dụng và hệ thống lưu trữ; một cơ chế bắt lỗi đơn thuần không thể tự hoàn tác tất cả thay đổi đã thực hiện.

Thông tin phục vụ chẩn đoán có thể gồm mã lỗi, loại lỗi, chuỗi lời gọi, thời điểm, định danh yêu cầu và các thao tác tài nguyên liên quan. Không phải môi trường nào cũng có stack trace hoặc cùng mức độ quan sát. Khi ghi nhật ký, cần cân nhắc tránh đưa dữ liệu nhạy cảm vào thông báo lỗi.

### 5.4. Khi nào không thể hứa sẽ phục hồi?

Runtime không thể bảo đảm chương trình tiếp tục chạy an toàn trong mọi hoàn cảnh. Một số trường hợp như hỏng vùng nhớ, hết tài nguyên ở mức nghiêm trọng, lỗi phần cứng hoặc tiến trình bị hệ điều hành cưỡng chế dừng có thể không cho phép chạy mã xử lý lỗi hoặc dọn dẹp như dự tính. Cơ chế khôi phục bền vững có thể phải đặt **ngoài tiến trình**: hệ thống giám sát, khởi động lại, lưu trạng thái bền vững, sao lưu, xử lý lại công việc hoặc các cơ chế phục hồi khác.

## 6. Ghép bốn trách nhiệm trong một luồng chạy thực tế

Xét một dịch vụ nhận yêu cầu xử lý tệp dữ liệu, biến đổi nội dung rồi lưu tệp kết quả. Không cần giả định dịch vụ được viết bằng ngôn ngữ nào.

```mermaid
flowchart TD
    A["Nhận yêu cầu xử lý tệp"] --> B["Runtime và mã ứng dụng bắt đầu xử lý"]
    B --> C["Mở nguồn và đích, tạo bộ đệm"]
    C --> D["Đọc → biến đổi → ghi"]
    D --> E{"Kết quả?"}
    E -- "Thành công" --> F["Hoàn tất ghi và đóng tài nguyên"]
    E -- "Thất bại" --> G["Truyền lỗi và quyết định phục hồi"]
    G --> H["Dọn dẹp tài nguyên đã lấy"]
    F --> I["Trả kết quả"]
    H --> I
```

Nhìn một yêu cầu dưới bốn góc độ:

| Thời điểm | Mã | Bộ nhớ | Tài nguyên | Lỗi |
|---|---|---|---|---|
| Bắt đầu | Runtime hỗ trợ thiết lập ngữ cảnh gọi xử lý | Tạo dữ liệu tạm và thông tin phiên | Có thể nhận kết nối hoặc tay nắm yêu cầu | Kiểm tra đầu vào và khả năng nhận việc |
| Đọc dữ liệu | Thực thi logic đọc và biến đổi | Cấp bộ đệm, chứa các khối dữ liệu | Mở tệp, đọc từ thiết bị lưu trữ | Mất quyền truy cập, thiếu tệp, lỗi đọc |
| Ghi kết quả | Thực thi logic biến đổi và ghi | Tái sử dụng hoặc tạo bộ đệm mới | Ghi, xả bộ đệm và đóng tệp | Hết dung lượng, ghi thiếu hoặc gián đoạn |
| Kết thúc | Trả kết quả và kết thúc ngữ cảnh | Thu hồi/cho phép thu hồi bộ nhớ | Đóng hoặc trả lại mọi tài nguyên đã lấy | Thông báo thành công/thất bại và trạng thái đầu ra |

Ví dụ: nếu đọc được 90% dữ liệu rồi ghi thất bại, chương trình cần phân biệt ba điều:

- Bộ đệm trong bộ nhớ có thể được giải phóng đúng cách.
- Tệp đích vẫn có thể tồn tại nhưng chỉ chứa **một phần** dữ liệu.
- Việc có công bố tệp đó là kết quả hợp lệ hay không là **quyết định của ứng dụng**. Một chiến lược phổ biến là ghi vào tệp tạm và chỉ công bố sau khi xác nhận ghi hoàn chỉnh, trong điều kiện hệ thống tệp và yêu cầu độ bền dữ liệu cho phép.

Nhờ tách bốn trách nhiệm, ta tránh kết luận sai rằng “đã đóng tệp” đồng nghĩa “đã xử lý thành công” hoặc “không bị rò bộ nhớ” đồng nghĩa “không bị rò tài nguyên”.

## 7. Trách nhiệm thay đổi theo kiến trúc runtime

Để tránh gán một khả năng cho tất cả runtime, hãy luôn hỏi **runtime cụ thể này gồm những thành phần nào và hứa hẹn điều gì**.

| Câu hỏi | Runtime mỏng / chương trình native thường gặp | Runtime quản lý hoặc môi trường thực thi phong phú thường gặp |
|---|---|---|
| Mã được thực thi thế nào? | Mã máy chạy trực tiếp, cộng thư viện hỗ trợ | Mã có thể được thông dịch, kiểm tra, biên dịch thêm hoặc quản lý bởi bộ máy thực thi |
| Bộ nhớ được thu hồi thế nào? | Có thể tường minh, theo phạm vi hoặc qua thư viện cấp phát | Có thể có bộ thu gom rác, bộ quản lý đối tượng; vẫn có tài nguyên cần đóng riêng |
| Ai điều phối công việc đồng thời? | Chủ yếu dùng luồng hoặc các cơ chế của hệ điều hành, có thể kèm thư viện | Có thể có bộ lập lịch tác vụ, vòng lặp sự kiện hoặc mô hình đồng thời riêng |
| Lỗi được biểu diễn thế nào? | Mã lỗi, kết quả, tín hiệu hoặc cơ chế khác tùy thư viện và hệ thống | Có thể có ngoại lệ, đối tượng lỗi, lỗi tác vụ hoặc chẩn đoán phong phú |

Đây là **xu hướng để so sánh**, không phải ranh giới tuyệt đối. Mã native có thể dùng thu gom rác hoặc bộ lập lịch cấp ứng dụng; runtime quản lý vẫn có thể gọi mã native và phải xử lý bộ nhớ ngoài phạm vi quản lý tự động.

Ngoài ra, **container**, **máy ảo hệ thống** và **runtime chương trình** là những khái niệm có thể xuất hiện đồng thời nhưng phục vụ những tầng khác nhau. Container có thể cung cấp môi trường đóng gói và cô lập tiến trình; bên trong container, chương trình vẫn cần những cơ chế thực thi, quản lý bộ nhớ, tài nguyên và lỗi phù hợp. Không nên đồng nhất tên của công cụ triển khai với toàn bộ cơ chế runtime của mã ứng dụng.

## 8. Vận dụng khi đọc lỗi hoặc theo dõi chương trình

Khi một chương trình có triệu chứng bất thường, phân loại theo **mã – bộ nhớ – tài nguyên – lỗi** giúp khoanh vùng, nhưng chưa đủ để kết luận nguyên nhân. Một phép đo riêng lẻ có thể bị ảnh hưởng bởi nhiều tầng.

| Triệu chứng | Điều cần kiểm tra | Vì sao chưa nên vội kết luận |
|---|---|---|
| Chương trình không khởi động | Đường dẫn, quyền, thư viện phụ thuộc, môi trường runtime, cấu hình đầu vào | Lỗi có thể xảy ra trước khi logic chính chạy |
| Bộ nhớ tiến trình tăng liên tục | Số đối tượng đang được giữ, kích thước bộ đệm, bộ nhớ native, cache, cách runtime quản lý heap | Bộ nhớ do hệ điều hành ghi nhận chưa chắc bằng lượng đối tượng còn sống |
| Hết số tệp/kết nối cho phép | Số handle đang mở, đường đóng tài nguyên, giới hạn hệ thống, thời gian giữ kết nối | Thu gom bộ nhớ không đồng nghĩa đã trả handle |
| Phản hồi chậm, CPU cao | Thuật toán, lượng công việc, cấp phát, tranh chấp khóa, thời gian thu gom hoặc lịch tác vụ | Chậm có thể do logic ứng dụng, runtime hoặc hệ điều hành |
| Yêu cầu lỗi nhưng tiến trình còn chạy | Kết quả tác vụ, log, đường truyền lỗi, cơ chế thử lại | Một lỗi cục bộ có thể được cô lập mà không dừng cả chương trình |
| Tiến trình bất ngờ dừng | Mã kết thúc, tín hiệu hệ điều hành, lỗi nghiêm trọng, hết tài nguyên, cơ chế giám sát | Không phải lúc nào mã dọn dẹp cũng được chạy |

Khi điều tra, có thể đi theo thứ tự:

1. **Xác định điểm thất bại:** lúc khởi động, lúc xử lý, khi tương tác hệ thống hay khi kết thúc?
2. **Xác định đối tượng bị ảnh hưởng:** mã đang chạy, vùng nhớ, handle, tác vụ hay trạng thái dữ liệu?
3. **Xem hợp đồng của tầng tương ứng:** ứng dụng yêu cầu gì, runtime bảo đảm gì, hệ điều hành báo gì?
4. **Tìm đường phục hồi và dọn dẹp:** có trả tài nguyên, ghi nhận lỗi và bảo toàn dữ liệu được không?
5. **Đo và tái hiện trong phạm vi kiểm soát:** đối chiếu nhật ký, mức sử dụng bộ nhớ, số kết nối/tệp và các kết quả quan sát được.

## 9. Những hiểu lầm cần tránh

| Hiểu lầm | Cách hiểu chính xác hơn |
|---|---|
| “Biên dịch thành công thì chương trình chắc chắn chạy được.” | Biên dịch kiểm tra và biến đổi mã theo một số quy tắc; việc nạp, phụ thuộc, quyền, tài nguyên và dữ liệu lúc chạy vẫn có thể thất bại. |
| “Runtime nào cũng có garbage collector.” | Quản lý và thu hồi bộ nhớ có nhiều cách; cơ chế cụ thể phụ thuộc kiến trúc. |
| “Có garbage collector thì không cần đóng tệp/kết nối.” | Thu hồi vùng nhớ khác với giải phóng tài nguyên bên ngoài bộ nhớ; thời điểm đóng cần được quản lý. |
| “Runtime bắt được lỗi thì tự phục hồi được.” | Phát hiện hoặc truyền lỗi không đủ để quyết định cách khôi phục dữ liệu hay đảm bảo tiếp tục an toàn. |
| “Lỗi xảy ra trong runtime thì chắc chắn runtime viết sai.” | Runtime có thể chỉ là nơi phát hiện hoặc chuyển tiếp hậu quả của lỗi ứng dụng, dữ liệu đầu vào hoặc hệ điều hành. |
| “Runtime và hệ điều hành là cùng một thứ.” | Hai tầng có quan hệ chặt chẽ nhưng trách nhiệm khác nhau; một chương trình có thể nhờ nhiều thành phần phối hợp thực thi. |

## 10. Ghi nhớ và áp dụng

Bốn nhóm trách nhiệm có thể ghi nhớ bằng bốn câu hỏi:

- **Mã:** *Ai và bằng cách nào đưa chỉ dẫn của chương trình vào thực thi?*
- **Bộ nhớ:** *Dữ liệu đang ở đâu, ai cấp phát và khi nào nó được thu hồi?*
- **Tài nguyên:** *Chương trình đang sở hữu những gì và trả lại vào lúc nào?*
- **Lỗi:** *Thất bại được nhận biết, truyền đi, dọn dẹp và xử lý hậu quả ra sao?*

Runtime cung cấp những cơ chế thực thi quan trọng để chương trình vận hành, nhưng phạm vi chính xác của nó **phụ thuộc môi trường chạy**. Một thiết kế tốt cần hiểu cả phần runtime hỗ trợ lẫn những cam kết mà ứng dụng phải tự đảm nhận, đặc biệt khi phát sinh lỗi giữa chừng: bộ nhớ có thể được thu hồi, tài nguyên có thể được trả lại, nhưng **tính đúng đắn và nhất quán của kết quả** vẫn phải được kiểm chứng riêng.
