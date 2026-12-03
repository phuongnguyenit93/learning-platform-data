# Ngăn xếp riêng, dữ liệu cục bộ theo luồng và giới hạn liên quan

> **Chương:** Luồng thực thi  
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, không phụ thuộc một ngôn ngữ lập trình. Bài học giải thích vì sao mỗi luồng thực thi thường cần ngữ cảnh và ngăn xếp riêng, dữ liệu cục bộ theo luồng được lưu như thế nào, và các giới hạn về bộ nhớ, vòng đời, chia sẻ dữ liệu và mô hình tác vụ cần được xem xét ra sao.

## 1. Vì sao luồng cần trạng thái riêng?

Một tiến trình có thể chứa nhiều luồng thực thi cùng tiến triển trong một không gian tài nguyên chung. Chúng thường chia sẻ mã chương trình, vùng dữ liệu dùng chung, heap và nhiều tài nguyên của tiến trình. Tuy nhiên, mỗi luồng cần biết **mình đang thực thi ở đâu**, **đang có những lời gọi nào**, **các biến tạm của lời gọi hiện tại là gì** và **phải tiếp tục từ vị trí nào sau khi bị tạm dừng**.

Vì vậy, một luồng thường có ngữ cảnh thực thi riêng, bao gồm:

- Vị trí thực thi hiện tại (program counter hoặc trạng thái tương đương).
- Các thanh ghi và thông tin cần để lưu/khôi phục ngữ cảnh.
- Ngăn xếp thực thi riêng hoặc cấu trúc lưu khung lời gọi riêng.
- Dữ liệu cục bộ gắn với luồng nếu runtime/hệ thống hỗ trợ.
- Trạng thái lập lịch, chờ, ưu tiên và vòng đời.

Hãy hình dung hai luồng cùng gọi một hàm xử lý. Chúng có thể chạy cùng đoạn mã, nhưng mỗi luồng phải giữ **đối số, biến cục bộ và điểm quay về của lần gọi riêng**. Nếu các dữ liệu này bị trộn vào nhau, một luồng có thể ghi đè trạng thái của luồng kia và làm hỏng quá trình thực thi.

Sau bài học, bạn cần có khả năng:

1. Phân biệt ngăn xếp riêng của luồng với heap và vùng dữ liệu dùng chung của tiến trình.
2. Giải thích khung lời gọi, stack pointer, call depth và cách lưu/khôi phục trạng thái.
3. Hiểu dữ liệu cục bộ theo luồng (thread-local storage, TLS) và các giới hạn vòng đời của nó.
4. Nhận diện stack overflow, giới hạn kích thước stack, guard region và các nguyên nhân sử dụng stack quá mức.
5. Phân biệt dữ liệu cục bộ theo OS thread với dữ liệu cục bộ theo task/coroutine trong runtime bất đồng bộ.

## 2. Bản đồ bộ nhớ và trạng thái trong một tiến trình nhiều luồng

Trong mô hình phổ biến của một tiến trình có nhiều OS thread, các luồng chia sẻ nhiều vùng tài nguyên nhưng mỗi luồng có stack và ngữ cảnh CPU riêng.

~~~mermaid
flowchart TB
    P["Tiến trình"]
    P --> SH["Không gian dùng chung"]
    SH --> CODE["Mã chương trình / thư viện"]
    SH --> HEAP["Heap và đối tượng dùng chung"]
    SH --> DATA["Dữ liệu toàn cục / vùng dữ liệu chung"]
    SH --> FILES["Handle, socket và tài nguyên tiến trình"]
    P --> T1["Luồng T1"]
    P --> T2["Luồng T2"]
    P --> T3["Luồng T3"]
    T1 --> S1["Stack T1"]
    T1 --> C1["Thanh ghi / PC / trạng thái T1"]
    T1 --> L1["TLS T1"]
    T2 --> S2["Stack T2"]
    T2 --> C2["Thanh ghi / PC / trạng thái T2"]
    T2 --> L2["TLS T2"]
    T3 --> S3["Stack T3"]
    T3 --> C3["Thanh ghi / PC / trạng thái T3"]
    T3 --> L3["TLS T3"]
~~~

Sơ đồ là mô hình khái niệm. Cách bố trí vật lý, vùng địa chỉ, nơi lưu TLS và cách quản lý stack tùy hệ điều hành, kiến trúc, runtime và loại luồng. Một số runtime dùng luồng người dùng hoặc coroutine với stack riêng có thể cấp phát động; một số task không có stack riêng theo nghĩa truyền thống.

### Bảng phân biệt các vùng dữ liệu

| Vùng/trạng thái | Phạm vi sở hữu thường gặp | Dữ liệu tiêu biểu | Có thể được luồng khác truy cập? |
|---|---|---|---|
| **Stack của luồng** | Một luồng hoặc một đơn vị thực thi có stack riêng | Khung lời gọi, biến cục bộ tự động, địa chỉ quay về, dữ liệu tạm | Thông thường không nên; có thể bị truy cập gián tiếp nếu địa chỉ được chia sẻ |
| **TLS** | Một bản dữ liệu cho mỗi luồng trong phạm vi được định nghĩa | Bộ đếm, trạng thái phụ trợ, cache nhỏ, ngữ cảnh thư viện | Thường không truy cập trực tiếp bản của luồng khác nếu không có cơ chế rõ ràng |
| **Heap** | Thường thuộc không gian địa chỉ của tiến trình/runtime | Đối tượng có vòng đời linh hoạt, buffer, cấu trúc dữ liệu | Có thể, nếu có tham chiếu và quyền truy cập |
| **Dữ liệu toàn cục/chung** | Tiến trình hoặc module | Cấu hình, bảng tra cứu, trạng thái dùng chung | Có thể được nhiều luồng đọc/ghi; cần quy tắc đồng bộ nếu có sửa đổi |
| **Thanh ghi và trạng thái CPU** | Luồng đang được lập lịch | PC, stack pointer, thanh ghi tổng quát, trạng thái xử lý | Scheduler phải lưu/khôi phục khi chuyển ngữ cảnh |

Không nên kết luận rằng stack luôn nằm ở một vùng RAM vật lý đã được cấp đầy đủ. Hệ điều hành có thể dành trước một vùng địa chỉ ảo và chỉ đưa các trang cần dùng vào bộ nhớ vật lý khi truy cập. Kích thước stack được cấu hình và lượng RAM thực tế tiêu thụ là hai khái niệm khác nhau.

## 3. Ngăn xếp riêng của luồng là gì?

**Stack của luồng (thread stack)** là vùng lưu trữ được dùng cho quá trình gọi hàm và các trạng thái thực thi liên quan của luồng đó. Khi một hàm được gọi, runtime hoặc quy ước gọi hàm có thể tạo một **khung lời gọi (call frame/stack frame)** để giữ dữ liệu cần thiết cho lần gọi.

Một khung lời gọi có thể chứa:

- Địa chỉ hoặc vị trí tiếp tục sau khi hàm trả về.
- Tham số và biến cục bộ cần lưu trong bộ nhớ.
- Thông tin lưu thanh ghi hoặc dữ liệu phục vụ khôi phục.
- Tham chiếu đến khung gọi trước hoặc thông tin unwind.
- Vùng tạm cho biểu thức và kết quả trung gian.

Không phải mọi biến cục bộ đều được đặt trên stack. Trình biên dịch hoặc runtime có thể giữ một giá trị trong thanh ghi, loại bỏ giá trị không còn cần, hoặc đặt dữ liệu ở heap nếu vòng đời và cách sử dụng yêu cầu. Stack frame là mô hình tổ chức hữu ích, không phải một bản ghi có cấu trúc giống hệt trong mọi kiến trúc.

### 3.1. Ví dụ về chuỗi lời gọi

Giả sử luồng thực hiện:

~~~text
main
  -> xử_lý_yêu_cầu
       -> đọc_thông_tin
            -> phân_tích_bản_ghi
~~~

Khi các hàm gọi lồng nhau, stack có thể giữ các khung theo thứ tự:

~~~text
Đỉnh stack
  Frame: phân_tích_bản_ghi
  Frame: đọc_thông_tin
  Frame: xử_lý_yêu_cầu
  Frame: main
Đáy stack
~~~

Khi phân_tích_bản_ghi trả về, khung tương ứng được loại khỏi stack và luồng tiếp tục trong đọc_thông_tin. Sau đó, các khung còn lại tiếp tục được thu hồi theo thứ tự trả về.

### 3.2. Vì sao mỗi luồng cần stack riêng?

Giả sử T1 và T2 cùng chạy hàm xử_lý_yêu_cầu:

| Trạng thái | Luồng T1 | Luồng T2 |
|---|---|---|
| Tham số | request A | request B |
| Biến cục bộ tạm | kết quả A | kết quả B |
| Điểm quay về | vị trí gọi từ handler A | vị trí gọi từ handler B |
| Độ sâu gọi | 4 khung | 6 khung |

Hai luồng dùng cùng mã nhưng cần trạng thái lời gọi khác nhau. Nếu dùng chung một stack mà không có cơ chế phân vùng riêng, việc gọi hàm lồng nhau và tạm dừng/tiếp tục sẽ làm các khung của hai luồng ghi đè nhau.

### 3.3. Stack pointer và context switching

Một luồng đang chạy có stack pointer (SP) hoặc trạng thái tương đương để xác định vị trí stack hiện tại. Khi scheduler chuyển CPU từ T1 sang T2, hệ thống phải lưu đủ trạng thái T1 và khôi phục trạng thái T2, trong đó có thể gồm:

- Vị trí lệnh tiếp theo.
- Stack pointer.
- Các thanh ghi cần bảo toàn theo giao ước.
- Trạng thái điều khiển và thông tin quản lý cần thiết.

Khi T1 được chạy lại, nó tiếp tục với stack pointer và trạng thái phù hợp với lần thực thi trước. Context switching không có nghĩa sao chép toàn bộ stack của T1 sang stack T2; thông thường mỗi luồng đã có vùng stack riêng và hệ thống lưu/khôi phục con trỏ cùng trạng thái liên quan.

## 4. Khung lời gọi, biến cục bộ và vòng đời dữ liệu

### 4.1. Biến cục bộ không đồng nghĩa với dữ liệu chỉ thuộc một luồng

Một biến được khai báo trong thân hàm thường có phạm vi truy cập cục bộ theo quy tắc ngôn ngữ, nhưng điều đó không tự động đảm bảo dữ liệu luôn nằm trên stack hoặc không thể bị chia sẻ.

Ví dụ:

~~~text
hàm xử_lý():
    biến_tạm = tạo_dữ_liệu()
    trả_về tham_chiếu_đến(biến_tạm)
~~~

Nếu tham chiếu đến dữ liệu sống lâu hơn lời gọi hàm, hệ thống cần một cơ chế bảo đảm vòng đời hợp lệ. Dữ liệu có thể được đưa lên heap, được quản lý bằng ownership/reference hoặc bị từ chối nếu mô hình không cho phép tham chiếu vượt vòng đời.

Điều cần nhớ:

- **Phạm vi tên (scope):** nơi tên biến có thể được sử dụng.
- **Vòng đời (lifetime):** khoảng thời gian dữ liệu còn tồn tại hợp lệ.
- **Vị trí lưu (storage):** stack, thanh ghi, heap, TLS hoặc vùng khác.
- **Quyền truy cập (access):** đơn vị thực thi nào có thể đọc/ghi dữ liệu.

Bốn yếu tố này liên quan nhưng không đồng nhất.

### 4.2. Biến cục bộ theo lời gọi và biến cục bộ theo luồng

| Loại dữ liệu | Tạo mới khi nào? | Kết thúc khi nào? | Phạm vi |
|---|---|---|---|
| Biến cục bộ trong hàm | Mỗi lần thực hiện lời gọi, tùy cách triển khai | Khi vòng đời lời gọi kết thúc hoặc theo quy tắc lưu trữ | Một lần gọi |
| Biến static/module | Theo quy tắc nạp/khởi tạo module hoặc tiến trình | Khi module/tiến trình/runtime kết thúc hoặc theo chính sách | Có thể được nhiều luồng dùng chung |
| Thread-local | Khi luồng tạo hoặc truy cập bản TLS theo cơ chế runtime | Khi luồng kết thúc hoặc khi module/runtime thu hồi theo quy tắc | Một bản gắn với mỗi luồng |
| Đối tượng heap | Khi được cấp phát hoặc tạo | Khi được giải phóng/thu gom hoặc hết chủ sở hữu | Có thể được chia sẻ |

Một biến cục bộ trong hàm có thể được tạo nhiều lần trên cùng một luồng ở các lời gọi khác nhau. TLS thường tồn tại lâu hơn một lần gọi hàm và có thể được nhiều hàm trên cùng luồng sử dụng.

### 4.3. Đệ quy và call depth

Mỗi lần đệ quy có thể tạo thêm khung lời gọi. Nếu điều kiện dừng không đạt hoặc độ sâu quá lớn, stack có thể vượt giới hạn.

~~~text
gọi f(5)
  f(5) gọi f(4)
    f(4) gọi f(3)
      f(3) gọi f(2)
        f(2) gọi f(1)
          f(1) trả về
~~~

Độ sâu gọi không phải yếu tố duy nhất quyết định stack usage. Một hàm có frame lớn, nhiều dữ liệu tạm hoặc đường gọi lồng nhau có thể dùng stack nhiều hơn. Tối ưu tail call, inlining và cách compiler bố trí frame cũng có thể thay đổi mức tiêu thụ.

## 5. Dữ liệu cục bộ theo luồng (Thread-Local Storage)

**Thread-local storage (TLS)** là cơ chế cho phép một biến hoặc vùng dữ liệu có một bản riêng cho mỗi luồng, trong phạm vi tiến trình/module/runtime quy định. Nhiều luồng có thể dùng cùng một tên biến TLS nhưng mỗi luồng đọc/ghi bản dữ liệu của chính nó.

Ví dụ, một bộ xử lý yêu cầu cần giữ mã định danh yêu cầu hiện tại để các hàm sâu bên dưới có thể ghi log mà không phải truyền tham số qua mọi lời gọi:

~~~text
thread-local current_request_id

hàm xử_lý(request):
    current_request_id = request.id
    thực_hiện_các_bước_xử_lý()
    current_request_id = NONE

hàm ghi_log(message):
    ghi(current_request_id, message)
~~~

Nếu hai luồng xử lý hai yêu cầu khác nhau, mỗi luồng có thể nhìn thấy request ID riêng. Nhưng ví dụ này chỉ an toàn nếu công việc liên quan thực sự ở cùng một luồng trong suốt thời gian cần đọc TLS.

### 5.1. TLS khác biến toàn cục dùng chung

~~~mermaid
flowchart TB
    P["Một tiến trình"]
    P --> G["Biến toàn cục dùng chung"]
    P --> T1["Luồng T1"]
    P --> T2["Luồng T2"]
    T1 --> A["TLS bản của T1"]
    T2 --> B["TLS bản của T2"]
    T1 --> G
    T2 --> G
~~~

Với biến toàn cục dùng chung, nhiều luồng có thể truy cập cùng một vị trí dữ liệu. Nếu có ghi đồng thời, cần cơ chế đồng bộ hoặc thiết kế chỉ đọc an toàn.

Với TLS, mỗi luồng có bản riêng. Các thao tác trên bản riêng thường không cần khóa chỉ để bảo vệ khỏi luồng khác truy cập cùng biến TLS. Tuy nhiên, nếu một luồng lấy địa chỉ bản TLS rồi chia sẻ con trỏ đó cho luồng khác, dữ liệu lại trở thành đối tượng có thể được truy cập chéo và cần quy tắc vòng đời/đồng bộ phù hợp.

### 5.2. TLS được triển khai như thế nào?

Chi tiết phụ thuộc nền tảng. Về khái niệm, runtime hoặc hệ điều hành cần:

1. Xác định những biến/vùng dữ liệu có thuộc tính thread-local.
2. Tạo hoặc cấp phát một bản dữ liệu cho từng luồng.
3. Gắn bản đó với định danh/ngữ cảnh của luồng.
4. Khi mã truy cập biến TLS, tìm đúng bản của luồng hiện tại.
5. Khi luồng kết thúc hoặc module bị dỡ, xử lý dữ liệu và bộ hủy theo chính sách.

Một số nền tảng dành vùng TLS khi tạo luồng; một số dùng cơ chế truy cập gián tiếp hoặc cấp phát lười. Không nên giả định chi phí truy cập TLS luôn bằng truy cập biến cục bộ thông thường.

### 5.3. Khi nào nên dùng TLS?

TLS hữu ích khi dữ liệu:

- Thuộc về ngữ cảnh của một luồng và không cần chia sẻ thường xuyên.
- Được nhiều hàm trên cùng luồng sử dụng nhưng không muốn truyền qua nhiều tầng tham số.
- Có vòng đời gắn với luồng, ví dụ bộ đệm tạm, trạng thái thư viện hoặc bộ đếm theo luồng.
- Giảm tranh chấp trên một biến dùng chung, nếu dữ liệu thật sự có thể tách độc lập.

Ví dụ: bộ đếm thống kê theo luồng có thể được cập nhật riêng rồi tổng hợp định kỳ. Điều này giảm tranh chấp khóa, nhưng cần cơ chế tổng hợp và xử lý khi luồng kết thúc.

### 5.4. Giới hạn của TLS

- **Không tự truyền theo tác vụ:** task chuyển sang luồng khác có thể nhìn thấy TLS khác.
- **Không tự đồng bộ dữ liệu:** TLS chỉ tách bản dữ liệu, không đồng bộ các tài nguyên khác mà nó tham chiếu.
- **Không phải dữ liệu tồn tại vĩnh viễn:** khi luồng kết thúc, bản TLS có thể được thu hồi.
- **Có chi phí bộ nhớ:** mỗi luồng có thể cần một bản riêng; số luồng lớn làm chi phí tăng.
- **Khởi tạo và hủy có quy tắc:** thứ tự khởi tạo/hủy giữa module và TLS có thể phức tạp.
- **Khó truyền ngữ cảnh qua ranh giới:** callback, worker pool, coroutine và các thao tác bất đồng bộ có thể đổi luồng.

## 6. Stack và TLS không phải cùng một thứ

Stack giữ trạng thái lời gọi và dữ liệu gắn với quá trình thực thi hiện tại. TLS giữ dữ liệu có vòng đời theo luồng, có thể được truy cập qua nhiều lời gọi khác nhau.

| Tiêu chí | Stack của luồng | TLS |
|---|---|---|
| Mục tiêu | Lưu khung gọi, biến tạm và trạng thái lời gọi | Lưu dữ liệu gắn với một luồng |
| Cấp phát | Thường gắn với stack của luồng hoặc stack của task | Theo cơ chế TLS của runtime/hệ điều hành |
| Vòng đời | Thường thay đổi theo lời gọi và độ sâu stack | Thường gắn với vòng đời luồng hoặc module |
| Truy cập | Qua khung lời gọi/con trỏ stack hoặc cơ chế tương đương | Qua định danh TLS của luồng hiện tại |
| Dung lượng | Có giới hạn stack; tăng theo lời gọi và dữ liệu frame | Có thể tăng theo số biến TLS và số luồng |
| Chia sẻ | Không nên chia sẻ frame/địa chỉ stack tùy tiện | Mỗi luồng có bản riêng, nhưng con trỏ có thể bị chia sẻ |

Không nên đặt dữ liệu lớn, sống lâu vào stack chỉ vì nó được dùng bởi một luồng. Cũng không nên đưa mọi trạng thái cục bộ vào TLS; TLS có thể che giấu phụ thuộc, khiến hàm khó kiểm thử và làm ngữ cảnh khó theo dõi.

## 7. Giới hạn kích thước stack

Stack thường có giới hạn để kiểm soát mức sử dụng bộ nhớ và phát hiện truy cập vượt vùng hợp lệ. Giới hạn có thể do hệ điều hành, runtime, cấu hình luồng hoặc nền tảng nhúng quy định.

Các yếu tố làm stack tăng:

- Độ sâu gọi hàm lớn.
- Đệ quy không có điều kiện dừng đúng.
- Khung lời gọi chứa nhiều biến cục bộ hoặc vùng tạm lớn.
- Chuỗi gọi lồng nhau qua nhiều tầng thư viện.
- Một số cách xử lý lỗi hoặc callback tạo thêm nhiều khung gọi.
- Runtime sử dụng stack riêng cho từng task/coroutine và số lượng task lớn.

### 7.1. Stack overflow

**Stack overflow** xảy ra khi việc sử dụng stack vượt vùng được cấp hoặc vượt giới hạn được bảo vệ. Hậu quả có thể là lỗi truy cập bộ nhớ, exception/fault, tiến trình bị dừng hoặc lỗi riêng của runtime.

~~~mermaid
flowchart TD
    A["Gọi hàm / tạo frame"] --> B["Stack usage tăng"]
    B --> C{"Còn vùng stack hợp lệ?"}
    C -->|Có| D["Tiếp tục thực thi"]
    D --> A
    C -->|Không| E["Chạm guard region / vượt giới hạn"]
    E --> F["Stack overflow hoặc fault"]
    F --> G["Runtime / hệ điều hành xử lý lỗi"]
~~~

### 7.2. Guard page/guard region

Một số hệ thống đặt một vùng bảo vệ gần ranh giới stack. Khi truy cập vượt vào vùng đó, hệ thống có thể phát hiện và phát sinh lỗi thay vì cho phép ghi đè tùy tiện sang vùng nhớ lân cận.

Guard page không làm stack vô hạn và không bảo đảm mọi lỗi stack đều được phát hiện theo cùng cách. Cơ chế chính xác phụ thuộc nền tảng, cách tăng stack và kiểu truy cập.

### 7.3. Stack size và bộ nhớ thực tế

Một cấu hình stack size có thể mô tả vùng địa chỉ tối đa hoặc giới hạn cấp phát. Điều đó không nhất thiết có nghĩa toàn bộ vùng đó chiếm RAM vật lý ngay từ đầu. Các trang có thể được cấp theo nhu cầu, tùy hệ điều hành và cách triển khai.

Nếu có hàng nghìn luồng với stack reservation lớn, không gian địa chỉ và metadata quản lý vẫn có thể trở thành giới hạn, kể cả khi mỗi luồng chỉ dùng một phần nhỏ stack.

### 7.4. Cách giảm nguy cơ stack overflow

- Giảm độ sâu đệ quy hoặc chuyển sang vòng lặp khi phù hợp.
- Tránh mảng/vùng dữ liệu rất lớn trên stack; cân nhắc heap hoặc vùng quản lý riêng.
- Giới hạn độ sâu xử lý đầu vào lồng nhau.
- Kiểm tra đường gọi qua callback và xử lý lỗi có thể lặp.
- Cấu hình stack theo nhu cầu đã đo, không tăng tùy tiện.
- Dùng guard và công cụ quan sát phù hợp.
- Với runtime có task/green thread, kiểm tra stack riêng hay stack dùng chung, stack có thể tăng động hay không.

Tăng stack size có thể giúp một workload hợp lệ cần độ sâu lớn, nhưng cũng làm tăng mức tài nguyên tiềm năng cho mỗi luồng. Nếu nguyên nhân là đệ quy vô hạn hoặc dữ liệu lớn bất thường, tăng giới hạn chỉ trì hoãn lỗi.

## 8. Stack riêng và mô hình luồng khác nhau

Không phải mọi luồng đều là OS thread có stack kích thước cố định.

| Mô hình | Đơn vị được lập lịch | Stack/trạng thái riêng | Điểm cần lưu ý |
|---|---|---|---|
| **OS thread** | Luồng do hệ điều hành quản lý | Thường có stack riêng | Stack size và trạng thái gắn với thread |
| **User-level thread/green thread** | Runtime quản lý nhiều luồng logic trên ít OS thread | Có thể có stack riêng hoặc cấu trúc trạng thái riêng | Có thể chuyển giữa các OS thread tùy runtime |
| **Coroutine** | Runtime hoặc chương trình điều phối điểm tạm dừng/tiếp tục | Có thể lưu trạng thái trong frame/cấu trúc heap, hoặc stackful stack riêng | Không nhất thiết có OS thread riêng |
| **Task trong worker pool** | Executor/worker pool | Thường lưu trạng thái task trong cấu trúc riêng; stack phụ thuộc mô hình | Task có thể được chạy trên worker khác giữa các lần tiếp tục |

### 8.1. Stackful và stackless coroutine

Một coroutine **stackful** thường giữ một stack hoặc cấu trúc tương đương cho trạng thái lời gọi, cho phép tạm dừng trong chuỗi lời gọi lồng nhau theo cơ chế runtime.

Một coroutine **stackless** thường biểu diễn trạng thái tiếp tục bằng frame/đối tượng chứa các biến cần giữ qua điểm suspend. Nó không cần một stack riêng đầy đủ như OS thread.

Đây là cách phân loại khái quát; các runtime có thể dùng triển khai lai hoặc thuật ngữ khác.

### 8.2. Vì sao TLS không luôn phù hợp với task?

Giả sử task A bắt đầu trên worker T1:

1. Task ghi request ID vào TLS của T1.
2. Task chờ mạng và suspend.
3. Worker T1 được dùng để chạy task khác.
4. Khi có dữ liệu, task A được tiếp tục trên worker T2.
5. Task đọc TLS và nhận request ID của T2, không phải dữ liệu đã ghi trên T1.

Do đó, TLS gắn với **luồng vật lý/OS thread**, còn ngữ cảnh request cần gắn với **task logic**. Với runtime có khả năng chuyển task giữa worker, nên dùng task-local/context propagation hoặc truyền ngữ cảnh tường minh theo mô hình runtime hỗ trợ.

~~~mermaid
sequenceDiagram
    participant T1 as Worker T1
    participant A as Task A
    participant T2 as Worker T2
    A->>T1: Bắt đầu và ghi TLS
    A->>A: Suspend chờ I/O
    T1->>T2: Worker T1 chạy task khác
    A->>T2: Resume trên worker T2
    A->>T2: Đọc TLS hiện tại
    Note over A,T2: TLS thuộc T2, không tự mang theo trạng thái của A
~~~

Đây là lý do cần phân biệt **thread-local**, **task-local**, **request context** và **dữ liệu được truyền tường minh**. Chọn sai phạm vi có thể gây lẫn dữ liệu giữa yêu cầu, mất thông tin theo dõi hoặc lỗi bảo mật.

## 9. Dữ liệu cục bộ không loại bỏ mọi vấn đề đồng thời

Stack và TLS giúp cô lập một số trạng thái, nhưng không làm toàn bộ chương trình trở thành thread-safe.

### 9.1. Con trỏ trỏ ra ngoài phạm vi cục bộ

Một luồng có thể lấy địa chỉ của biến trên stack hoặc TLS rồi đưa cho luồng khác. Nếu dữ liệu bị truy cập sau khi vòng đời kết thúc, có thể phát sinh use-after-return hoặc truy cập vùng nhớ đã thu hồi.

Ví dụ về lỗi thiết kế:

~~~text
hàm tạo_công_việc():
    biến_tạm = tạo_buffer()
    gửi_địa_chỉ_của(biến_tạm) cho luồng khác
    trả_về
~~~

Nếu biến_tạm nằm trên stack của hàm, khi hàm trả về, địa chỉ đó không còn hợp lệ để luồng khác sử dụng. Cần chuyển quyền sở hữu sang vùng nhớ có vòng đời phù hợp hoặc sao chép dữ liệu.

### 9.2. TLS có thể chứa tham chiếu đến dữ liệu dùng chung

TLS tách bản tham chiếu, không nhất thiết tách đối tượng được tham chiếu. Hai luồng có thể có hai biến TLS khác nhau nhưng cùng trỏ đến một đối tượng heap. Nếu cả hai sửa đối tượng đó, vẫn cần đồng bộ.

### 9.3. Dữ liệu toàn cục và static vẫn dùng chung

Một biến toàn cục hoặc trạng thái module thường được nhiều luồng nhìn thấy. Dùng stack/TLS cho dữ liệu tạm không tự giải quyết race condition ở các vùng dữ liệu dùng chung.

### 9.4. Quy tắc an toàn

- Không chia sẻ con trỏ đến stack frame sau khi frame hết vòng đời.
- Xác định ai sở hữu đối tượng và ai được phép sửa.
- Dùng synchronization, immutable data hoặc message passing cho dữ liệu chia sẻ.
- Không giả định TLS làm cho mọi thao tác bên trong đối tượng TLS trở nên an toàn.
- Kiểm tra vòng đời khi luồng kết thúc, module dỡ hoặc task chuyển worker.

## 10. Vòng đời của TLS và dữ liệu khi luồng kết thúc

Khi một luồng kết thúc, stack của nó không còn được dùng cho thực thi tiếp. Runtime/hệ điều hành có thể thu hồi vùng stack và cấu trúc trạng thái. Bản TLS và các tài nguyên gắn với luồng cũng có thể cần được hủy hoặc giải phóng.

### 10.1. Destructor và cleanup

Một số nền tảng cho phép gắn hàm hủy hoặc cleanup với dữ liệu TLS. Khi luồng kết thúc bình thường, runtime có thể gọi các hàm này theo quy tắc cụ thể.

Nhưng không nên giả định:

- Cleanup luôn chạy khi luồng bị kết thúc cưỡng bức.
- Thứ tự hủy giữa các biến TLS hoặc module luôn giống nhau ở mọi nền tảng.
- Destructor có thể gọi an toàn mọi dịch vụ khác, vì những dịch vụ đó có thể đã hoặc sắp kết thúc.
- Một TLS destructor có thể lặp vô hạn hoặc tái tạo dữ liệu mà không có giới hạn.

### 10.2. Thread pool và dữ liệu còn sót

Trong worker pool, OS thread có thể sống lâu hơn một task. TLS của worker có thể tồn tại qua nhiều task. Nếu task A ghi request ID vào TLS nhưng không xóa, task B chạy sau trên cùng worker có thể đọc nhầm ID của A.

Vì vậy:

- Phân biệt dữ liệu **theo luồng** với dữ liệu **theo yêu cầu**.
- Xóa/reset TLS sau khi hoàn tất đơn vị công việc nếu dữ liệu không được phép tồn tại qua task.
- Ưu tiên context/task-local cho trạng thái thuộc request.
- Có kiểm thử worker reuse và đường lỗi/hủy để phát hiện rò rỉ ngữ cảnh.

### 10.3. Module unload và TLS

Nếu một module định nghĩa TLS hoặc destructor, việc dỡ module khi các luồng vẫn còn bản TLS liên quan có thể tạo vấn đề vòng đời. Môi trường phải bảo đảm dữ liệu và mã destructor còn hợp lệ cho đến khi mọi bản liên quan đã được thu hồi, hoặc từ chối dỡ module trong điều kiện chưa an toàn.

Đây là chi tiết triển khai phụ thuộc runtime và loader, nhưng nguyên tắc chung là **mã dùng để hủy dữ liệu phải còn tồn tại khi quá trình hủy được gọi**.

## 11. Chi phí và giới hạn khi có nhiều luồng

Mỗi luồng có thể cần stack, TLS, cấu trúc điều khiển, kernel/runtime metadata và tài nguyên khác. Vì vậy, số lượng luồng tăng làm tăng chi phí ngay cả khi các luồng không chạy đồng thời.

| Tài nguyên | Tăng theo | Hệ quả |
|---|---|---|
| Stack reservation/commit | Số luồng và cấu hình stack | Không gian địa chỉ và bộ nhớ có thể tăng |
| TLS | Số luồng × kích thước TLS | Dữ liệu nhân bản nhiều lần |
| Thread metadata | Số luồng | Tốn bộ nhớ và chi phí quản lý |
| Scheduler/context switch | Mức cạnh tranh và số luồng runnable | Có overhead chuyển ngữ cảnh |
| Lock contention | Số luồng cùng truy cập trạng thái chung | Tăng thời gian chờ và giảm thông lượng |
| Worker/resource handles | Số luồng và dịch vụ gắn kèm | Tăng số handle, kết nối hoặc tài nguyên nền |

### 11.1. Tính ngân sách stack

Một ước lượng đơn giản:

~~~text
Ngân sách stack danh nghĩa
  ≈ số luồng × stack size cấu hình mỗi luồng
~~~

Đây là ước lượng vùng stack được cấu hình/reserve, không đồng nghĩa toàn bộ bộ nhớ vật lý đã được sử dụng. Cần đo thêm mức commit/resident, guard region và cách nền tảng quản lý trang.

Ví dụ giả định: 500 luồng, mỗi luồng có stack reservation 1 MiB thì tổng vùng địa chỉ danh nghĩa cho stack là khoảng 500 MiB. RAM thực tế sử dụng có thể thấp hơn nhiều nếu phần lớn stack chưa được chạm tới; nhưng vẫn cần tính không gian địa chỉ, metadata và giới hạn hệ thống.

### 11.2. TLS có thể nhân bản bộ nhớ

Nếu mỗi luồng có 64 KiB dữ liệu TLS và có 500 luồng, phần dữ liệu TLS danh nghĩa có thể lên tới khoảng 31,25 MiB, chưa kể metadata và căn chỉnh. Nếu TLS chứa cache lớn hoặc buffer, chi phí nhân bản có thể đáng kể.

Không nên đưa buffer lớn vào TLS chỉ để tránh khóa. Hãy cân nhắc pool dùng chung có đồng bộ, cấp phát theo nhu cầu, giới hạn số worker hoặc task-local theo vòng đời thực sự cần thiết.

### 11.3. Nhiều luồng không đồng nghĩa nhiều CPU hơn

Tăng số luồng có thể giúp che thời gian chờ I/O hoặc khai thác nhiều lõi khi có công việc song song. Nhưng nó cũng có thể làm tăng:

- Cạnh tranh CPU và thời gian Ready.
- Context switching.
- Tranh chấp khóa và cache.
- Stack/TLS memory.
- Chi phí tạo/hủy và quản lý luồng.

Số luồng phù hợp phụ thuộc đặc tính công việc, số lõi, thời gian chờ, giới hạn tài nguyên và cách runtime điều phối.

## 12. Chẩn đoán sự cố liên quan đến stack và TLS

### 12.1. Stack overflow

Các dấu hiệu có thể gồm:

- Lỗi xảy ra khi đi sâu qua nhiều lời gọi.
- Crash/fault tại vùng gần giới hạn stack hoặc guard region.
- Stack trace có chuỗi lời gọi lặp lại.
- Một số đầu vào lồng nhau sâu làm lỗi xuất hiện thường xuyên hơn.

Điều tra bằng cách kiểm tra độ sâu gọi, kích thước frame, đệ quy, vùng dữ liệu cục bộ lớn và stack size thực tế của từng loại luồng. Không chỉ tăng stack size mà bỏ qua khả năng đệ quy không dừng.

### 12.2. Dữ liệu TLS bị lẫn giữa yêu cầu

Một worker pool xử lý request A rồi request B. Nếu B ghi log với request ID của A, hãy kiểm tra:

1. Dữ liệu đó được lưu trong TLS, task-local hay biến dùng chung?
2. Worker có được tái sử dụng không?
3. Đường thành công có reset ngữ cảnh không?
4. Đường lỗi, timeout, cancellation có bỏ qua cleanup không?
5. Task có thể resume trên worker khác không?

### 12.3. Truy cập dữ liệu sau khi luồng kết thúc

Nếu một callback giữ con trỏ đến TLS của luồng đã kết thúc, hoặc giữ địa chỉ biến trên stack của hàm đã trả về, dữ liệu có thể đã hết vòng đời. Hãy kiểm tra quyền sở hữu, thời điểm callback chạy và cách hủy/đồng bộ khi luồng dừng.

### 12.4. Đo lường nên thu thập

| Dữ liệu | Mục đích |
|---|---|
| Số lượng luồng và worker | Xác định mức song song và tài nguyên nền |
| Stack size cấu hình và mức sử dụng nếu đo được | Tìm luồng gần giới hạn |
| Độ sâu stack/trace | Phát hiện đệ quy hoặc chuỗi gọi sâu |
| Kích thước TLS theo module/luồng | Ước lượng chi phí nhân bản |
| Thời gian tạo và kết thúc luồng | Đánh giá overhead vòng đời |
| Ready/Waiting/Running time | Phân biệt tranh chấp CPU và chờ sự kiện |
| Context/task ID và worker ID | Theo dõi task có đổi worker hay không |
| Dấu vết cleanup/cancellation | Tìm dữ liệu ngữ cảnh chưa reset |

## 13. Tình huống thực tế: request context trong worker pool

Một máy chủ có bốn worker thread dùng chung để xử lý nhiều yêu cầu. Mỗi yêu cầu có ID và một số metadata phục vụ log. Nhóm phát triển lưu request ID trong TLS để các hàm sâu bên dưới có thể ghi log.

~~~mermaid
sequenceDiagram
    participant Q as Hàng đợi yêu cầu
    participant W1 as Worker T1
    participant W2 as Worker T2
    participant L as Bộ ghi log
    Q->>W1: Request A
    W1->>W1: TLS request_id = A
    W1->>L: Ghi log trong request A
    L-->>W1: Ghi xong
    W1->>W1: Kết thúc A nhưng quên reset TLS
    Q->>W1: Request B
    W1->>L: Ghi log đầu request B
    L-->>W1: Log mang request_id = A (sai)
    Q->>W2: Request C
    W2->>W2: TLS request_id = C
~~~

Lỗi không đến từ việc TLS bị chia sẻ giữa T1 và T2. Lỗi đến từ việc **T1 được tái sử dụng** và dữ liệu cũ không được xóa trước khi xử lý request B.

### Cách sửa

- Đặt request context ở phạm vi task/request nếu runtime có cơ chế phù hợp.
- Nếu dùng TLS, thiết lập giá trị ở đầu mỗi request và reset trong cleanup luôn chạy, kể cả khi lỗi/hủy.
- Không để callback chạy muộn đọc TLS của worker sau khi request đã kết thúc.
- Ghi cả request ID và task/worker ID trong trace để phát hiện việc truyền ngữ cảnh sai.

Nếu task có thể suspend và resume trên worker khác, TLS thuần không đủ để đại diện request context; cần context propagation hoặc truyền context tường minh.

## 14. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| “Mỗi luồng có một không gian địa chỉ riêng.” | Các luồng trong cùng tiến trình thường chia sẻ không gian địa chỉ; stack và trạng thái thực thi mới là phần riêng. |
| “Mọi biến cục bộ đều nằm trên stack.” | Biến có thể ở thanh ghi, heap, TLS hoặc bị tối ưu loại bỏ. |
| “Biến cục bộ thì không thể bị luồng khác truy cập.” | Địa chỉ của biến có thể bị chia sẻ; cần xét vòng đời và quyền truy cập. |
| “TLS giống stack riêng.” | Stack phục vụ khung lời gọi; TLS giữ dữ liệu theo vòng đời luồng. |
| “TLS làm mọi dữ liệu bên trong thread-safe.” | Đối tượng mà TLS trỏ đến vẫn có thể được chia sẻ và cần đồng bộ. |
| “Task luôn ở cùng một OS thread.” | Runtime có thể chuyển task giữa worker; TLS của thread không tự theo task. |
| “Tăng stack size luôn sửa được stack overflow.” | Đệ quy vô hạn hoặc frame quá lớn vẫn có thể vượt giới hạn mới. |
| “Stack size cấu hình là lượng RAM đã dùng.” | Có thể chỉ là vùng địa chỉ dành trước; mức resident/commit phụ thuộc cách cấp phát. |
| “Luồng kết thúc thì mọi dữ liệu liên quan được dọn ngay và theo thứ tự dễ đoán.” | TLS destructor, module unload và cleanup phụ thuộc nền tảng; dừng cưỡng bức có thể bỏ qua cleanup. |
| “Nhiều luồng luôn làm chương trình nhanh hơn.” | Overhead stack/TLS, context switching, contention và giới hạn CPU có thể làm hiệu năng giảm. |

## 15. Bài tập vận dụng

### Bài 1 — Phân loại vùng lưu trữ

Một tiến trình có hai luồng T1 và T2. Cả hai cùng gọi hàm xử lý. Trong hàm có biến tạm, có một bộ đếm TLS và có một bảng tra cứu toàn cục chỉ đọc.

Hãy xác định:

1. Biến tạm của mỗi lời gọi có cần được giữ riêng không?
2. T1 và T2 có nhìn thấy cùng một bản TLS không?
3. Hai luồng có thể cùng đọc bảng tra cứu không?
4. Nếu bảng tra cứu bị cập nhật khi đang đọc, cần cân nhắc điều gì?

**Đáp án định hướng:** Mỗi lời gọi cần trạng thái tạm riêng theo vòng đời; T1/T2 có bản TLS riêng; có thể cùng đọc dữ liệu toàn cục nếu nó bất biến hoặc việc đọc được bảo vệ phù hợp; cập nhật đồng thời cần đồng bộ hoặc cơ chế snapshot/immutable replacement.

### Bài 2 — Tìm nguyên nhân stack overflow

Một xử lý đầu vào dạng cây bị stack overflow chỉ khi dữ liệu có độ sâu rất lớn. Hãy nêu:

- Hai nguyên nhân liên quan đến thuật toán.
- Hai nguyên nhân liên quan đến kích thước khung lời gọi hoặc giới hạn stack.
- Một cách thay đệ quy bằng cấu trúc lặp/stack tường minh.
- Vì sao tăng stack size chỉ nên là một phần của đánh giá.

### Bài 3 — TLS và task migration

Task A ghi request ID vào TLS trên worker T1, suspend chờ mạng và resume trên T2. Khi đọc TLS, task nhận dữ liệu khác.

Hãy giải thích nguyên nhân, vẽ chuỗi sự kiện và đề xuất hai cách bảo toàn context: task-local/context propagation và truyền context tường minh.

### Bài 4 — Ước lượng chi phí bộ nhớ

Một dịch vụ có 300 OS thread. Mỗi thread được cấu hình stack reservation 2 MiB và có 24 KiB TLS. Hãy tính:

- Tổng stack reservation danh nghĩa.
- Tổng dung lượng TLS danh nghĩa.
- Vì sao không thể kết luận RAM thực tế bằng tổng hai con số đó?

**Đáp án kiểm tra:** Stack reservation danh nghĩa là 600 MiB; TLS danh nghĩa là 7.200 KiB, tương đương khoảng 7,03 MiB theo đơn vị MiB. RAM thực tế còn phụ thuộc trang stack đã chạm, commit/resident, metadata, căn chỉnh, guard region và cách TLS được cấp phát.

### Bài 5 — Worker pool và cleanup

Một worker xử lý request A, sau đó request B. TLS chứa request ID, quyền truy cập tạm và bộ đếm. Request A kết thúc bằng exception; cleanup không chạy. Request B có thể gặp những rủi ro nào?

Đề xuất cách bảo đảm reset context trong cả đường thành công, lỗi, timeout và cancellation. Nêu dữ liệu nào nên là task-local thay vì thread-local.

## 16. Checklist thiết kế stack và dữ liệu cục bộ

Khi khảo sát một runtime hoặc thiết kế phần mềm nhiều luồng, hãy hỏi:

1. **Đơn vị thực thi nào có stack riêng?** OS thread, user-level thread, coroutine hay task?
2. **Stack giữ những gì?** Khung gọi, tham số, biến tạm, trạng thái quay về và dữ liệu unwind?
3. **Kích thước và giới hạn stack là gì?** Có guard region, stack growth hay giới hạn theo worker không?
4. **Dữ liệu nào thực sự cần theo luồng?** Có thể là TLS, biến cục bộ theo lời gọi, task-local hay dữ liệu chia sẻ?
5. **Vòng đời dữ liệu kéo dài bao lâu?** Qua lời gọi, qua task, qua worker hay đến khi thread kết thúc?
6. **Có địa chỉ/con trỏ nào thoát khỏi phạm vi cục bộ không?** Ai sở hữu và khi nào nó hết hợp lệ?
7. **Task có thể đổi worker không?** Nếu có, context được truyền bằng cơ chế nào?
8. **TLS có chứa tham chiếu đến đối tượng dùng chung không?** Nếu có, quy tắc đồng bộ là gì?
9. **Thread pool tái sử dụng worker ra sao?** Context cũ được reset trong mọi đường kết thúc chưa?
10. **Chi phí theo số luồng là bao nhiêu?** Stack reservation, TLS, metadata và context switching đã được đo chưa?
11. **Cleanup có đáng tin cậy không?** Điều gì xảy ra khi thread bị hủy cưỡng bức hoặc module được unload?
12. **Có bằng chứng chẩn đoán không?** Stack trace, độ sâu gọi, worker ID, task ID và dấu vết TLS/context có đủ để phân biệt lỗi?

Ngăn xếp riêng giúp mỗi luồng duy trì chuỗi lời gọi và trạng thái thực thi độc lập; TLS giúp giữ dữ liệu gắn với vòng đời luồng. Nhưng hai cơ chế này có giới hạn riêng về kích thước, vòng đời, chia sẻ và chi phí. Khi phân biệt đúng **stack, TLS, heap, dữ liệu dùng chung và task context**, ta có thể thiết kế runtime nhiều luồng an toàn hơn và chẩn đoán chính xác các lỗi liên quan — không phụ thuộc một ngôn ngữ lập trình cụ thể.
