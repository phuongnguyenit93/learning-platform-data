# Kết hợp thông dịch, biên dịch trước và biên dịch trong lúc chạy

Một chương trình có thể được **thông dịch**, **biên dịch trước khi chạy (AOT — Ahead-of-Time compilation)**, **biên dịch trong lúc chạy (JIT — Just-in-Time compilation)**, hoặc phối hợp nhiều cách trong cùng hệ thống. Các cơ chế này không phải lúc nào cũng là những lựa chọn loại trừ nhau: một phần được biên dịch sẵn để khởi động ổn định, một phần được thông dịch để linh hoạt, còn một số đoạn chạy nhiều được JIT biên dịch để tăng hiệu quả.

Trong mô-đun **RUNTIME_FUNDAMENTALS**, mục tiêu là *tìm hiểu runtime độc lập với ngôn ngữ lập trình*. Vì vậy, **runtime** trong bài là các cơ chế và điều kiện giúp **chương trình, phần mềm nói chung** thực thi, quản lý mã và tài nguyên; không mặc định là một sản phẩm runtime hay bộ máy của bất kỳ ngôn ngữ cụ thể nào. Những mô hình tương tự có thể xuất hiện ở công cụ chạy kịch bản, máy ảo ứng dụng, trình duyệt, bộ xử lý truy vấn, công cụ xử lý quy tắc hoặc chương trình mô phỏng.

## 1. Trước hết, phân biệt “biểu diễn chương trình” và “cách thực thi”

Một logic tính toán có thể tồn tại dưới nhiều dạng:

| Dạng biểu diễn | Ý nghĩa | Có bắt buộc chạy trực tiếp trên CPU không? |
| --- | --- | --- |
| **Mã nguồn / mô tả logic** | Văn bản hoặc cấu trúc thể hiện ý định của chương trình | Không. Thường cần được phân tích, chuyển đổi hoặc diễn giải |
| **Cây cú pháp và biểu diễn trung gian (IR)** | Dạng thuận tiện cho bộ thực thi phân tích, tối ưu hoặc chuyển đổi | Không nhất thiết; có thể được thông dịch hoặc biên dịch tiếp |
| **Bytecode / mã cho máy ảo** | Tập chỉ dẫn của một máy trừu tượng, thường độc lập với CPU cụ thể | Không trực tiếp với CPU thông dụng; cần máy thực thi tương ứng |
| **Mã máy cho kiến trúc đích** | Chỉ dẫn mà CPU đích có thể thực hiện trong ngữ cảnh được cho phép | Có, khi mã đã được nạp và môi trường hỗ trợ |

Đây là **những dạng có thể có**, không phải một pipeline bắt buộc. Có chương trình biên dịch trực tiếp từ mã nguồn sang mã máy; có hệ thống tạo nhiều lớp IR; có bộ thực thi đọc một cấu trúc dữ liệu quy tắc mà không có tệp mã nguồn theo nghĩa truyền thống.

Một CPU thực hiện **chỉ dẫn máy**. Khi ta nói một logic được “thông dịch”, nghĩa là CPU đang thực hiện mã máy của **bộ thông dịch**, còn bộ thông dịch lần lượt đọc và xử lý các thao tác trong biểu diễn của logic đó. Khi ta nói logic được “biên dịch”, nghĩa là có một công đoạn chuyển đổi biểu diễn sang dạng có thể thực thi hoặc xử lý hiệu quả hơn. Điều này giúp tránh hiểu nhầm rằng thông dịch là “không chạy mã máy”.

## 2. Ba cơ chế thực thi cốt lõi

### 2.1. Thông dịch (interpretation)

**Thông dịch** là việc bộ thực thi đọc các chỉ dẫn hoặc cấu trúc biểu diễn của chương trình và **thực hiện ngữ nghĩa của chúng khi chạy**. Đầu vào có thể là cây cú pháp, bytecode, IR, chuỗi lệnh điều khiển hoặc một loại biểu diễn chuyên biệt.

Ví dụ, một bộ xử lý quy tắc nhận các thao tác “đọc tổng tiền”, “so sánh với ngưỡng”, “áp dụng giảm giá”. Bộ thông dịch đọc từng thao tác, xác định việc cần làm và thực hiện trong môi trường hiện tại.

Ưu điểm thường gặp:

- Có thể bắt đầu thực thi một biểu diễn đã nạp mà chưa cần biên dịch toàn bộ logic sang mã máy riêng.
- Thuận tiện khi logic thường xuyên thay đổi, được nạp động hoặc cần quan sát từng bước.
- Có thể dùng cùng một biểu diễn trên nhiều nền tảng nếu đã có bộ thông dịch tương ứng.

Đánh đổi thường gặp là chi phí đọc/giải mã chỉ dẫn, chuyển nhánh và kiểm tra trạng thái trong vòng lặp thực thi. Tuy nhiên, **không thể kết luận mọi bộ thông dịch đều chậm hơn mọi mã biên dịch**: kết quả phụ thuộc công việc, cách triển khai, thư viện được gọi và chi phí ngoài CPU như I/O.

### 2.2. Biên dịch trước (AOT — Ahead-of-Time)

**AOT** là quá trình biên dịch một phần hoặc toàn bộ logic **trước thời điểm phiên thực thi dự kiến sử dụng kết quả đó**. Công đoạn này có thể diễn ra trong lúc build, đóng gói, cài đặt hoặc triển khai, tùy kiến trúc.

Đầu ra AOT thường là mã máy cho nền tảng đích hoặc một dạng mã/biểu diễn đã được xử lý trước để giảm việc cần làm khi chạy. Trong bài này, khi so sánh hiệu năng với JIT, **AOT sinh mã máy đích** là trường hợp tiêu biểu; không nên đồng nhất mọi đầu ra AOT với tệp thực thi máy độc lập.

Ưu điểm thường gặp:

- Phần biên dịch nặng có thể được thực hiện trước phiên chạy, giúp giảm biến động do biên dịch lúc đang phục vụ yêu cầu.
- Có thể kiểm tra, đóng gói, ký và phân phối các thành phần đã biên dịch theo quy trình phát hành.
- Phù hợp với môi trường hạn chế khả năng tạo mã thực thi khi đang chạy.

Giới hạn: bộ biên dịch trước thường không biết chính xác dữ liệu đầu vào, tải thực tế hoặc mẫu sử dụng xảy ra ở phiên chạy sau này. Chương trình AOT vẫn cần được nạp, khởi tạo, truy cập dịch vụ hệ điều hành và quản lý dữ liệu trong lúc chạy; AOT **không xóa bỏ runtime theo nghĩa môi trường thực thi**.

### 2.3. Biên dịch trong lúc chạy (JIT — Just-in-Time)

**JIT** là việc biên dịch một phần logic **trong quá trình thực thi**, thường vào thời điểm logic đó sắp được dùng hoặc đã được quan sát là sử dụng nhiều. Hệ thống có thể sinh mã máy chuyên biệt dựa trên kiến trúc CPU, đặc điểm thực tế của dữ liệu và thông tin thu thập khi chạy.

JIT có thể:

1. Bắt đầu với biểu diễn đã nạp hoặc phiên bản mã cơ bản.
2. Theo dõi số lần gọi, nhánh thường đi qua hoặc dạng dữ liệu phổ biến.
3. Chọn một đoạn đáng tối ưu: hàm, vòng lặp, truy vấn hoặc đường thực thi được dùng nhiều (*hot path*).
4. Biên dịch đoạn đó thành phiên bản thích hợp và chuyển lần thực thi tiếp theo sang phiên bản mới.
5. Giữ khả năng quay về phiên bản tổng quát hơn nếu giả định tối ưu không còn đúng.

Không phải hệ thống JIT nào cũng thu thập profile hoặc chỉ biên dịch *hot path*: một số biên dịch mỗi đơn vị mã ngay khi nó lần đầu được yêu cầu. Cốt lõi của JIT là **thời điểm tạo mã nằm trong lúc chương trình đang hoạt động**, không phải bắt buộc có profiling.

JIT phát sinh chi phí biên dịch, bộ nhớ để lưu mã sinh ra và độ phức tạp quản lý phiên bản mã. Nó cũng có thể chịu giới hạn bảo mật về cấp phát bộ nhớ có thể thực thi. Vì vậy, JIT không mặc định là lựa chọn nhanh hơn trong mọi tình huống.

## 3. Một hệ thống có thể kết hợp cả ba như thế nào?

Sơ đồ khái niệm sau minh họa ba đường thực thi xuất phát từ cùng logic. Các nhánh có thể cùng tồn tại trong một sản phẩm; một nhánh không bắt buộc phải chuyển sang nhánh khác.

```mermaid
flowchart TD
    A["Logic chương trình / cấu hình tác vụ"]
    B["Biểu diễn nội bộ: cây cú pháp, IR hoặc bytecode"]
    A --> B
    B -->|"Biên dịch trước phiên chạy"| C["AOT: mã hoặc thành phần đã biên dịch"]
    C --> D["Nạp và thực thi phiên bản chuẩn bị sẵn"]
    B -->|"Diễn giải khi chạy"| E["Bộ thông dịch"]
    E --> F["Kết quả của đoạn được thông dịch"]
    E -->|"Phát hiện đoạn cần tối ưu, nếu có"| G["JIT: biên dịch khi chương trình hoạt động"]
    G --> H["Thực thi phiên bản được JIT tạo"]
    H -->|"Giả định không còn đúng, nếu được hỗ trợ"| E
    D --> I["Kết quả chương trình"]
    F --> I
    H --> I
```

Để hiểu “kết hợp” đúng, tách **thời điểm tạo mã**, **đơn vị mã được chọn** và **cơ chế điều khiển lúc chạy**:

| Câu hỏi | Thông dịch | AOT | JIT |
| --- | --- | --- | --- |
| Logic được xử lý khi nào? | Mỗi khi thực thi các chỉ dẫn tương ứng | Trước phiên chạy sử dụng kết quả biên dịch | Trong phiên đang chạy |
| Đầu ra trọng tâm | Kết quả trực tiếp của thao tác được diễn giải | Mã hoặc thành phần đã biên dịch | Mã được sinh trong lúc chạy |
| Có thể dựa trên dữ liệu của phiên đang chạy? | Có, vì trực tiếp nhìn dữ liệu | Hạn chế với dữ liệu chưa biết trước; có thể dùng profile từ phiên trước nếu được cung cấp | Có thể, đặc biệt với JIT dựa trên profile |
| Chi phí đặc trưng | Giải mã/dispatch trong lúc xử lý | Công biên dịch và xây dựng trước khi dùng | Công biên dịch, cache mã và điều phối trong phiên chạy |
| Tính linh hoạt điển hình | Thuận tiện cho logic thay đổi và quan sát | Thuận tiện cho bản phát hành đã chuẩn bị trước | Có thể điều chỉnh mã theo đường chạy thường dùng |
| Rủi ro cần cân nhắc | Chi phí lặp lại của bộ thông dịch | Mã không khớp nền tảng hoặc giả định khi build | Ngắt quãng do compile, dùng thêm bộ nhớ, yêu cầu tạo mã thực thi |

Đây là **xu hướng để phân tích thiết kế**, không phải bảng xếp hạng tốc độ. Một chương trình có thể dùng mã AOT ở lõi, bộ thông dịch cho quy tắc thay đổi thường xuyên và JIT cho phép tối ưu một số đoạn quy tắc có tần suất cao.

## 4. Các mẫu kết hợp phổ biến

### Mẫu A — Lõi AOT, logic mở rộng được thông dịch

Phần xử lý ổn định như quản lý socket, tệp, bộ nhớ hoặc giao thức được biên dịch trước. Các luật nghiệp vụ, kịch bản mở rộng hoặc biểu thức cấu hình được đọc và thông dịch khi chạy.

**Phù hợp khi:** cần sản phẩm khởi động dự đoán được, trong khi người vận hành vẫn sửa được logic ở một lớp kiểm soát mà không phải biên dịch lại toàn bộ phần mềm. Chi phí thông dịch có thể chấp nhận nếu luật chỉ chạy ít hoặc phần lớn thời gian dành cho I/O.

### Mẫu B — Thông dịch lúc đầu, JIT những đoạn chạy nhiều

Hệ thống sử dụng bộ thông dịch để bắt đầu thực thi nhanh trên biểu diễn đã sẵn sàng. Khi thấy một đoạn xuất hiện lặp lại đủ nhiều, hệ thống biên dịch đoạn đó và chuyển các lần xử lý tiếp theo sang mã vừa sinh.

**Phù hợp khi:** chương trình có thời gian chạy đủ dài để lợi ích tối ưu có cơ hội bù chi phí biên dịch. Ví dụ có thể là bộ máy xử lý biểu thức trong các yêu cầu lặp lại.

### Mẫu C — Biên dịch nền sẵn rồi JIT tối ưu chuyên biệt

Hệ thống có thể dùng AOT để tạo phiên bản cơ bản tương thích trên máy đích, sau đó JIT một số phần đang chạy với giả định cụ thể hơn, chẳng hạn kích thước dữ liệu hay nhánh thường được chọn. Phiên bản AOT tiếp tục có thể đóng vai trò đường thực thi dự phòng.

**Phù hợp khi:** vừa cần khả năng phục vụ sớm và ổn định, vừa muốn thích ứng với dữ liệu vận hành. Giá phải trả là duy trì nhiều phiên bản mã và cơ chế chuyển đổi an toàn.

### Mẫu D — Tận dụng kết quả biên dịch giữa các phiên chạy

Một hệ thống có thể lưu phiên bản đã biên dịch vào cache để dùng lại ở lần khởi động sau, nếu phiên bản mã nguồn/IR, kiến trúc máy, các thư viện phụ thuộc và chính sách an toàn vẫn tương thích.

**Lưu ý thuật ngữ:** mã **được JIT tạo trong phiên trước** vẫn là kết quả của JIT tại thời điểm được tạo; việc nạp lại kết quả đã cache không có nghĩa lần sau phải biên dịch lại. Nếu quá trình biên dịch được chủ động thực hiện trước một phiên chạy để phát hành, đó là một dạng chuẩn bị trước/AOT trong ngữ cảnh phiên chạy mới. Cần xác định **mốc thời gian và đơn vị công việc** đang nói đến.

## 5. Ví dụ xuyên suốt: bộ máy xử lý quy tắc đơn hàng

Giả sử một phần mềm nhận nhiều yêu cầu tính giá đơn hàng. Các quy tắc, chẳng hạn “đơn trên một ngưỡng được giảm theo điều kiện khách hàng”, được lưu dưới dạng dữ liệu có cấu trúc và được chuyển thành một biểu diễn nội bộ để thực thi.

Một thiết kế kết hợp có thể hoạt động như sau:

1. **Build và triển khai:** phần lõi xử lý mạng, kiểm tra quyền, nạp luật, ghi log được **AOT biên dịch** cho nền tảng đích.
2. **Nạp bộ quy tắc:** chương trình phân tích các điều kiện và tạo cây biểu thức hoặc bytecode. Vì người vận hành thường xuyên thay luật, chương trình chọn **thông dịch** chúng lúc đầu.
3. **Yêu cầu đầu tiên:** bộ thông dịch lần lượt xử lý thao tác lấy tổng tiền, so sánh, chọn nhánh giảm giá, rồi trả kết quả. Chưa cần tạo mã máy riêng cho mỗi bộ quy tắc.
4. **Khi tải tăng:** runtime ghi nhận một nhóm quy tắc được gọi nhiều. Nếu cơ chế JIT được bật, nó có thể tạo mã chuyên biệt cho nhóm này.
5. **Yêu cầu tiếp theo:** hệ thống sử dụng phiên bản JIT khi phù hợp; phần logic hiếm sử dụng vẫn được thông dịch, còn phần lõi AOT tiếp tục vận hành.
6. **Khi luật được thay đổi:** runtime có thể vô hiệu hóa phiên bản JIT liên quan, quay về cách thực thi tổng quát và chỉ biên dịch lại sau khi xác nhận phiên bản luật mới đáng tối ưu.

**Điểm quan trọng:** toàn bộ các bước có thể xảy ra trong **một tiến trình** hoặc trong nhiều tiến trình tùy thiết kế; thông dịch, AOT và JIT là **cách thực thi logic**, không phải tên ba loại tiến trình hệ điều hành. Mã JIT sinh ra vẫn sử dụng bộ nhớ, lịch CPU và dịch vụ hệ điều hành thông qua cơ chế của môi trường.

### Dòng thời gian minh họa

```mermaid
sequenceDiagram
    participant B as Công đoạn build / triển khai
    participant R as Runtime đang chạy
    participant I as Bộ thông dịch
    participant J as Bộ JIT
    participant M as Mã máy đã tạo
    B->>R: Cung cấp lõi AOT và biểu diễn quy tắc
    R->>I: Yêu cầu đầu tiên: chạy quy tắc
    I-->>R: Kết quả
    R->>I: Các yêu cầu tiếp tục
    I-->>R: Kết quả và thông tin quan sát
    R->>J: Chọn đoạn dùng nhiều để tối ưu
    J-->>R: Mã máy cho đoạn được chọn
    R->>M: Các yêu cầu phù hợp tiếp theo
    M-->>R: Kết quả
    Note over R,M: Nếu giả định tối ưu không còn đúng
    M-->>R: Báo cần chuyển đường thực thi
    R->>I: Quay về cách thực thi tổng quát nếu được hỗ trợ
    I-->>R: Tiếp tục xử lý đúng ngữ nghĩa
```

## 6. Tối ưu khi chạy phải giữ đúng ngữ nghĩa

JIT thường đạt lợi ích khi tạo mã cho những tình huống cụ thể thay vì luôn xử lý mọi trường hợp tổng quát. Ví dụ, bộ máy quy tắc thấy một phép cộng phần lớn nhận dữ liệu ở dạng số nguyên nhỏ và tạo đường thực thi nhanh cho dạng đó.

Nếu dữ liệu sau này chuyển sang trường hợp khác (như số lớn hoặc dữ liệu cần xử lý kiểu khác), mã tối ưu phải **kiểm tra điều kiện áp dụng** hoặc được tổ chức để vẫn trả kết quả đúng. Các thành phần thường gặp:

- **Profile:** thông tin quan sát về tần suất gọi, nhánh, kiểu hoặc kích thước dữ liệu; profile có thể không đại diện cho tương lai.
- **Guard (điều kiện bảo vệ):** kiểm tra một giả định trước hoặc trong lúc dùng mã chuyên biệt.
- **Deoptimization (hủy tối ưu):** chuyển từ đường mã chuyên biệt về phiên bản tổng quát khi giả định không còn phù hợp.
- **Invalidation (vô hiệu hóa):** ngừng dùng mã đã biên dịch khi quy tắc, mô-đun hoặc dữ liệu phụ thuộc thay đổi.
- **Code cache:** lưu mã và metadata liên quan; cần giới hạn bộ nhớ, cập nhật trạng thái và dọn dẹp khi không còn dùng.

Không phải JIT nào cũng có cơ chế *deoptimization*. Một bộ JIT không suy đoán có thể tạo mã vẫn kiểm tra đầy đủ mọi trường hợp; một hệ thống khác có thể biên dịch lại hoặc báo lỗi theo hợp đồng rõ ràng. **Tối ưu đúng** nghĩa là giữ được kết quả và các hành vi được cam kết của chương trình trong những điều kiện được hỗ trợ.

Thậm chí trong một hệ thống có JIT, đường thông dịch hoặc phiên bản AOT cơ bản đôi khi vẫn cần thiết cho các trường hợp hiếm, khi hết chỗ lưu mã, khi tính năng tạo mã lúc chạy bị tắt, hoặc khi chưa tích lũy đủ dữ liệu để tối ưu.

## 7. Hiệu năng: phân biệt thời gian khởi động và thời gian xử lý lâu dài

Sự khác nhau giữa ba cơ chế thể hiện rõ khi xét **vòng đời một phiên chạy**:

| Đại lượng | Tại sao cần đo? |
| --- | --- |
| **Thời gian chuẩn bị/build** | AOT có thể chuyển một phần chi phí biên dịch ra khỏi phiên chạy, nhưng tăng công việc trước triển khai |
| **Cold start** | Thời gian từ khi khởi động tới khi có thể xử lý yêu cầu; chịu ảnh hưởng nạp mã, khởi tạo, cache, công việc biên dịch ban đầu |
| **Warm-up** | Giai đoạn thu thập profile và/hoặc tạo mã JIT, trong đó hiệu năng có thể thay đổi |
| **Độ trễ từng yêu cầu** | Người dùng quan tâm yêu cầu đầu và cả yêu cầu tiếp theo, nhất là các percentile cao |
| **Thông lượng khi ổn định** | Với tải kéo dài, phần biên dịch một lần có thể được bù bằng thực thi nhiều lần nhanh hơn |
| **Bộ nhớ và sử dụng CPU** | Interpreter, compiler JIT, dữ liệu profile và code cache đều tiêu thụ tài nguyên |
| **Khả năng dự đoán** | Một số hệ thống ưu tiên thời gian phản hồi ổn định hơn mức thông lượng tối đa |

### Ví dụ tính ngưỡng hòa vốn cho JIT

Giả sử **các con số chỉ để minh họa**, trong cùng một phép tính:

- Chạy một quy tắc bằng bộ thông dịch: **10 ms/lần**.
- Chạy phiên bản được JIT tạo: **3 ms/lần**.
- Biên dịch JIT một lần: **140 ms**.

Mỗi lần sử dụng phiên bản JIT tiết kiệm khoảng **7 ms**. Nếu bỏ qua các chi phí phụ và giả sử các lần chạy đủ tương đương, cần khoảng:

\[
N_{\text{hòa vốn}} = \frac{140\ \text{ms}}{10\ \text{ms/lần}-3\ \text{ms/lần}} = 20\ \text{lần}.
\]

Tức là **khoảng 20 lần chạy *sau khi* biên dịch** mới bù được 140 ms chi phí tạo mã so với tiếp tục thông dịch. Nếu JIT chỉ được kích hoạt sau 100 lần gọi, 100 lần đầu là chi phí chung của hai phương án so sánh; cần thêm khoảng 20 lần sau thời điểm biên dịch để hòa vốn trong mô hình giản lược này. Nếu quy tắc thay đổi sau 5 lần gọi nữa, có thể chưa đáng JIT.

Trong hệ thống thật, phải tính thêm chi phí thu thập profile, chuyển mã, kiểm tra guard, cache, tải CPU và tác động tới độ trễ. Nếu code đã cache được nạp lại giữa các phiên, cách tính cần cập nhật theo **chi phí thực sự của phiên đang xét**.

### Những kết luận về hiệu năng cần tránh

- “AOT luôn chạy nhanh nhất”: sai; JIT có thể tối ưu theo dữ liệu thực tế, còn kết quả AOT có thể tốt hơn hoặc kém hơn tùy workload và bộ biên dịch.
- “Thông dịch luôn có cold start thấp nhất”: không chắc; bộ thông dịch cũng cần khởi tạo, phân tích đầu vào và nạp phụ thuộc.
- “JIT chỉ tăng tốc, không ảnh hưởng ứng dụng”: sai; JIT có thể làm tăng CPU, RAM, chi phí đồng bộ và độ trễ khi compile.
- “Mã đã biên dịch không còn phụ thuộc runtime”: sai nếu hiểu runtime là môi trường và cơ chế thực thi của phần mềm.

## 8. Tính di động, triển khai và bảo mật khi kết hợp

**Di động giữa các nền tảng.** Một biểu diễn bytecode hoặc IR có thể được mang tới nhiều kiến trúc, miễn môi trường đích có bộ thông dịch hoặc compiler hiểu được nó. Ngược lại, mã máy AOT hay JIT thường gắn với kiến trúc đích và một số điều kiện tương thích. **Mã trung gian không tự chạy trên mọi máy** nếu thiếu cơ chế thực thi phù hợp.

**Quản lý phiên bản.** Khi mã được sinh từ một bộ quy tắc hoặc mô-đun, hệ thống cần xác định nó tương ứng với phiên bản logic, thư viện và giả định nào. Nếu dùng lại mã cũ sau khi logic thay đổi, có thể thực thi sai quy tắc. Cache mã nên có khóa nhận diện và cơ chế vô hiệu hóa phù hợp.

**Quyền tạo mã thực thi.** Sinh mã máy tại runtime có thể đòi hỏi cấp phát và chuyển trạng thái những vùng nhớ có thể thực thi. Hệ điều hành và sandbox có thể đặt chính sách như **W^X** (một vùng nhớ không được đồng thời ghi và thực thi), giới hạn nạp mã hoặc yêu cầu ký mã. JIT cần thiết kế theo chính sách đó; không được giả định mọi môi trường đều cho phép tạo mã máy khi chạy.

**Bề mặt tấn công.** Một bộ thông dịch, compiler AOT hoặc JIT đều là thành phần xử lý đầu vào có thể không đáng tin. Nếu biểu diễn mã, profile hoặc mã sinh ra không được kiểm tra thích hợp, có thể phát sinh lỗi về tính đúng đắn, truy cập bộ nhớ hoặc cô lập. Đối với quy tắc của người dùng, cần kiểm soát quyền truy cập tài nguyên mà logic được phép sử dụng; việc chọn thông dịch hay JIT **không tự tạo ra sandbox an toàn**.

**Khả năng quan sát.** Một lỗi xảy ra trong đoạn mã được JIT tối ưu có thể khó liên hệ ngay với logic ban đầu. Các hệ thống hỗ trợ quan sát cần ánh xạ mã sinh ra với đơn vị logic, cung cấp dấu vết lỗi và thể hiện phiên bản mã đang sử dụng. Ngược lại, bộ thông dịch thường thuận tiện hơn để hiển thị chính xác thao tác đang xử lý, nhưng điều đó còn tùy công cụ.

**Môi trường thiếu hệ điều hành phổ thông.** Trên thiết bị nhúng hoặc bare metal, AOT có thể được ưu tiên vì tài nguyên hạn chế và chính sách thực thi chặt chẽ; vẫn có thể có bộ thông dịch nhỏ cho quy tắc cấu hình. JIT chỉ khả thi khi phần cứng, bộ nhớ và chính sách cho phép. Đây là vấn đề điều kiện thực thi tổng quát, không liên quan độc quyền đến ngôn ngữ nào.

## 9. Chọn phối hợp phù hợp với loại công việc

Không có một tổ hợp tối ưu cho mọi ứng dụng. Có thể dùng những câu hỏi sau để ra quyết định:

| Đặc điểm công việc | Cách tiếp cận đáng cân nhắc | Lý do |
| --- | --- | --- |
| Khởi động ngắn, chạy ít, cấu hình cố định | AOT hoặc thông dịch với khởi tạo tối giản | Chi phí JIT khó thu hồi trong thời gian chạy ngắn |
| Logic thay đổi liên tục, ít được gọi | Thông dịch cho phần động, AOT cho lõi | Giảm công tạo mã và chi phí quản lý phiên bản |
| Đoạn tính toán lặp lại rất nhiều | JIT chọn lọc hoặc AOT tối ưu từ trước | Có cơ hội bù công biên dịch bằng nhiều lần tái sử dụng |
| Phục vụ yêu cầu cần độ trễ dự đoán được | AOT/đường chuẩn bị trước; JIT nền nếu được kiểm soát | Giảm biến động do compile khi đang xử lý yêu cầu |
| Chạy trên nhiều CPU hoặc hệ điều hành | Biểu diễn chung + bộ thực thi tương ứng; AOT theo từng đích khi cần | Tách logic di động khỏi phần phụ thuộc kiến trúc |
| Không được phép tạo mã thực thi lúc chạy | AOT hoặc thông dịch trong phạm vi cho phép | Tuân thủ giới hạn bảo mật và triển khai |
| Bộ nhớ nhỏ hoặc chi phí CPU nghiêm ngặt | Đo tổng chi phí interpreter, compiler, code cache và binary | Một lựa chọn có thể tiết kiệm CPU nhưng tốn RAM hoặc dung lượng |

**Cách kiểm chứng:** xác định tải đại diện; đo cold start, độ trễ yêu cầu đầu tiên và các percentile; đo throughput ổn định, CPU và bộ nhớ; ghi rõ phiên bản phần mềm, cấu hình và thời điểm JIT kích hoạt. Chạy phép đo đủ dài để quan sát giai đoạn warm-up, nhưng cũng phải kiểm tra kịch bản đời thực nơi phiên thực thi kết thúc trước khi warm-up hoàn tất.

Không nên quyết định chỉ từ benchmark một vòng lặp tính toán nhỏ nếu phần mềm chủ yếu đợi mạng hoặc lưu trữ: tối ưu CPU cho 1% tổng thời gian không thể tự giải quyết 99% thời gian còn lại.

## 10. Các nhầm lẫn thường gặp

**“Thông dịch và biên dịch là hai loại phần mềm không thể pha trộn.”** Không đúng. Một bộ thông dịch có thể là chương trình đã được AOT biên dịch, đồng thời gọi tới các đoạn logic do JIT sinh ra.

**“AOT nghĩa là không có bất kỳ thao tác nào cần xử lý khi chạy.”** Không đúng. Nạp mã, liên kết động khi áp dụng, khởi tạo cấu trúc dữ liệu, cấp phát bộ nhớ và truy cập OS vẫn xảy ra trong môi trường thực thi.

**“JIT là lúc biên dịch toàn bộ chương trình ngay khi khởi động.”** Không nhất thiết. JIT có thể biên dịch khi một đoạn được sử dụng lần đầu, khi trở nên nóng hoặc theo yêu cầu của bộ thực thi; phạm vi có thể chỉ một hàm, vùng mã hoặc đơn vị tác vụ.

**“Bytecode luôn được thông dịch.”** Không đúng. Cùng một bytecode có thể được thông dịch, AOT biên dịch hoặc JIT biên dịch, tùy thiết kế hệ thống.

**“Chuyển sang JIT chắc chắn làm thay đổi kết quả.”** Một triển khai đúng phải giữ ngữ nghĩa được cam kết. Nếu có tối ưu dựa trên giả định, cần bảo vệ hoặc cơ chế quay về hành vi đúng. Sự thay đổi thời gian, mức sử dụng tài nguyên và thứ tự tương tác đồng thời có thể tồn tại, nhưng không được gây sai lệch ngoài hợp đồng của hệ thống.

**“JIT chỉ tồn tại trong một ngôn ngữ lập trình.”** Không đúng. JIT là chiến lược tạo mã lúc thực thi, có thể áp dụng cho bytecode của máy ảo, truy vấn dữ liệu, biểu thức lọc, quy tắc nghiệp vụ hoặc nhiều loại biểu diễn tính toán khác.

## 11. Tự kiểm tra và vận dụng

**Câu 1.** Một phần mềm được đóng gói thành mã máy, nhưng đọc một tệp quy tắc và thực thi từng điều kiện lúc nhận yêu cầu. Phần mềm này chỉ sử dụng AOT?

**Trả lời:** Không. Phần lõi có thể là mã AOT, trong khi các quy tắc được thông dịch lúc chạy. Hai cơ chế phối hợp trong cùng phần mềm.

**Câu 2.** Một bộ máy bắt đầu bằng thông dịch rồi tạo mã máy cho phép tính được gọi nhiều lần. Khi thay đổi quy tắc, bản mã tối ưu cũ còn dùng được không?

**Trả lời:** Chỉ khi các giả định và phiên bản logic mà mã phụ thuộc vẫn hợp lệ. Thông thường cần kiểm tra phiên bản, vô hiệu hóa hoặc biên dịch lại đoạn bị ảnh hưởng.

**Câu 3.** Một tác vụ chỉ chạy hai lần và mỗi lần tiết kiệm 5 ms nhờ JIT, trong khi biên dịch mất 80 ms. Có đủ lợi ích hiệu năng để chọn JIT cho riêng tác vụ ấy?

**Trả lời:** Với các giả định trên, không: tổng tiết kiệm 10 ms nhỏ hơn chi phí biên dịch 80 ms. Kết luận có thể khác nếu mã được dùng lại nhiều lần hoặc cache hiệu quả giữa các phiên.

**Câu 4.** Trên một nền tảng cấm tạo mã thực thi trong lúc chạy, có phải tất cả chương trình đều không hoạt động được?

**Trả lời:** Không. Hệ thống có thể sử dụng mã AOT và/hoặc thông dịch. Chỉ những cách triển khai đòi hỏi tạo và chạy mã mới tại runtime mới cần được điều chỉnh hoặc không thể sử dụng trong giới hạn đó.

**Câu 5.** Một bộ máy dùng JIT để chạy truy vấn trên dữ liệu. Có phải đây là “runtime của một ngôn ngữ lập trình” theo nghĩa hẹp?

**Trả lời:** Không bắt buộc. Đó có thể là runtime của bộ xử lý truy vấn, tức cơ chế thực thi biểu diễn truy vấn, tận dụng JIT như một chiến lược chung của phần mềm.

**Ghi nhớ:** **Thông dịch** diễn giải logic trong lúc chạy; **AOT** biên dịch trước khi phiên chạy sử dụng kết quả; **JIT** biên dịch trong lúc phiên chạy đang diễn ra. Chúng có thể phối hợp theo thành phần, theo giai đoạn và theo độ thường xuyên sử dụng của logic. Lựa chọn thực tế cần xét **độ đúng, khởi động, warm-up, tải kéo dài, tài nguyên, bảo mật và môi trường thực thi** của chương trình hoặc phần mềm.
