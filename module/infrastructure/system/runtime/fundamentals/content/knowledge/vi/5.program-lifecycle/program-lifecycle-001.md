# Các giai đoạn chuẩn bị, khởi động, hoạt động và kết thúc

Một chương trình không đơn giản là “được chạy” rồi “dừng lại”. Trước khi có thể xử lý công việc, nó phải được chuẩn bị và đưa vào môi trường thực thi; trong lúc hoạt động, nó có thể tính toán, đợi dữ liệu, tạo thêm công việc, gặp lỗi hoặc bị yêu cầu dừng; khi kết thúc, các trạng thái và tài nguyên liên quan cần được xử lý theo cơ chế thích hợp.

Nhìn toàn bộ quá trình đó như một **vòng đời chương trình** (*program lifecycle*) giúp giải thích tại sao một ứng dụng khởi động được nhưng chưa sẵn sàng phục vụ, tại sao tiến trình vẫn tồn tại dù không sử dụng CPU, tại sao đóng cửa sổ chưa chắc làm mọi công việc ngừng ngay, và tại sao một lần dừng đột ngột có thể khiến dữ liệu chưa kịp ghi xuống nơi lưu trữ.

Bài thuộc chương **Vòng đời chương trình** của module **RUNTIME_FUNDAMENTALS**. “Runtime” ở đây là runtime của **chương trình và phần mềm nói chung**, không gắn với ngôn ngữ lập trình riêng biệt. Bài sử dụng các mô hình phổ biến trên máy tính có hệ điều hành, đồng thời chỉ ra những trường hợp khác như firmware, mô-đun chạy trong môi trường chủ và hệ thống nhúng.

## 1. Vòng đời chương trình là gì?

**Vòng đời chương trình** là chuỗi trạng thái và chuyển đổi mà một đơn vị phần mềm trải qua từ lúc được chuẩn bị cho việc thực thi đến lúc ngừng hoạt động và tài nguyên liên quan được thu hồi. Tùy mục đích phân tích, điểm bắt đầu và kết thúc có thể khác nhau:

- Nếu nghiên cứu **vòng đời sản phẩm**, ta còn xét thiết kế, phát triển, kiểm thử, phát hành và bảo trì. Đây là phạm vi rộng hơn bài học này.
- Nếu nghiên cứu **một lần thực thi**, ta xét chuẩn bị artifact/môi trường, khởi chạy, khởi tạo, xử lý công việc và kết thúc.
- Nếu nghiên cứu **tiến trình hệ điều hành**, ta xét lúc tiến trình được tạo, được lập lịch, chờ, bị dừng và được hệ điều hành thu hồi; không phải mọi chương trình đều có tiến trình riêng.
- Nếu nghiên cứu **một tác vụ trong môi trường chủ**, vòng đời của tác vụ có thể bắt đầu và kết thúc nhiều lần trong khi tiến trình chủ vẫn tồn tại.

Sự khác biệt này rất quan trọng. Một ứng dụng web được tạo từ một tệp mã trung gian có thể có **vòng đời của host**, **vòng đời của mô-đun** và **vòng đời của từng yêu cầu**. Chúng liên quan nhưng không trùng nhau.

Trong bài, bốn giai đoạn chính được sử dụng như một mô hình giải thích:

| Giai đoạn | Câu hỏi trọng tâm | Kết quả mong đợi |
| --- | --- | --- |
| **Chuẩn bị (preparation)** | Có gì cần sẵn sàng để mã được thực thi? | Artifact, cấu hình, môi trường và phụ thuộc phù hợp. |
| **Khởi động (startup)** | Làm thế nào từ trạng thái chưa chạy đến có thể nhận công việc? | Mã được nạp, ngữ cảnh và tài nguyên ban đầu được thiết lập. |
| **Hoạt động (operation)** | Chương trình thực hiện, chờ và điều phối công việc ra sao? | Xử lý đầu vào, cập nhật trạng thái, tạo đầu ra và duy trì điều kiện hoạt động. |
| **Kết thúc (termination)** | Vì sao chương trình dừng và điều gì cần được thu hồi? | Công việc ngừng, trạng thái/kết quả được xử lý, tài nguyên được giải phóng theo khả năng của môi trường. |

Các giai đoạn **không phải ranh giới cứng**. Ví dụ một dịch vụ có thể chỉ khởi tạo kết nối khi có yêu cầu đầu tiên, nạp thư viện trong lúc đã chạy, hoặc xử lý công việc còn tồn đọng trong lúc nhận lệnh dừng.

## 2. Sơ đồ tổng quan các chuyển đổi trạng thái

```mermaid
flowchart TD
    A["Chuẩn bị: artifact, cấu hình, phụ thuộc"] --> B["Yêu cầu khởi chạy"]
    B --> C["Nạp và thiết lập ngữ cảnh thực thi"]
    C --> D["Khởi tạo chương trình"]
    D --> E{"Khởi tạo thành công?"}
    E -- "Có" --> F["Sẵn sàng / bắt đầu hoạt động"]
    E -- "Không" --> J["Xử lý lỗi khởi động"]
    F --> G["Thực thi hoặc đợi công việc"]
    G --> G
    G --> H{"Có yêu cầu dừng / hoàn tất / lỗi?"}
    H -- "Chưa" --> G
    H -- "Có" --> I["Ngừng nhận việc mới và dọn dẹp nếu có thể"]
    J --> K["Kết thúc"]
    I --> K
    G -. "Bị chấm dứt cưỡng bức" .-> K
    K --> L["Môi trường thu hồi tài nguyên thuộc quyền quản lý"]
```

Sơ đồ nêu các **bước logic có thể quan sát**, không khẳng định một tiến trình luôn đi tuần tự qua từng hộp. Một chương trình tính toán ngắn có thể không có trạng thái “ready” tách biệt. Một chương trình trên thiết bị nhúng có thể khởi chạy từ firmware và không có tiến trình hay kernel đa dụng; việc dừng có thể là chuyển sang chế độ nghỉ hoặc khởi động lại thiết bị.

Quan trọng hơn, hai nhánh **kết thúc có phối hợp** và **chấm dứt cưỡng bức** có hệ quả khác nhau: ở nhánh cưỡng bức, chương trình không được bảo đảm có cơ hội chạy mã dọn dẹp của chính nó.

## 3. Giai đoạn chuẩn bị: điều kiện trước khi bắt đầu thực thi

### 3.1. Chuẩn bị mã hoặc artifact

Trước khi chạy, chương trình phải có dạng mà môi trường hiểu được. Tùy mô hình thực thi, đó có thể là:

1. **Mã máy native** được tạo cho tập lệnh và ABI cụ thể.
2. **Mã nguồn** được một bộ thông dịch hoặc môi trường chủ thích hợp tiếp nhận.
3. **Mã trung gian/bytecode** được máy ảo hoặc host hỗ trợ thực thi, có thể qua thông dịch hoặc JIT.
4. **Firmware image** được bootloader hoặc một cơ chế khởi động trên thiết bị nhúng nạp/định vị.

Các bước biên dịch, liên kết, đóng gói hoặc ký artifact thường diễn ra **trước một lần chạy**, nhưng không nhất thiết trước mọi lần chạy theo cùng một cách. Chẳng hạn một môi trường JIT có thể sinh mã máy trong lúc hoạt động.

**Có artifact không đồng nghĩa đã có khả năng chạy**: phiên bản không phù hợp, mã máy khác ISA, thiếu thư viện, cấu hình sai hoặc quyền không đủ vẫn có thể chặn việc thực thi.

### 3.2. Chuẩn bị môi trường và phụ thuộc

Các điều kiện thường phải xét:

| Thành phần chuẩn bị | Nội dung cần xác minh | Lỗi có thể gặp |
| --- | --- | --- |
| CPU/ISA hoặc host thực thi | Mã hoặc mô-đun có được hỗ trợ không? | Không nhận dạng mã, lỗi chỉ thị không hợp lệ. |
| Hệ điều hành, loader, ABI | Có thể nạp artifact và giải quyết phụ thuộc không? | Không chạy được tệp, thư viện không tương thích. |
| Cấu hình, tham số, biến môi trường | Đường dẫn, cổng, địa chỉ và tùy chọn có đúng không? | Chạy được nhưng hành vi sai hoặc không kết nối được. |
| Quyền và tài nguyên | Có quyền đọc/ghi tệp, bind cổng, truy cập thiết bị không? | Truy cập bị từ chối. |
| Dữ liệu và dịch vụ ngoài | Các tài nguyên bắt buộc có sẵn ở thời điểm cần dùng không? | Thiếu dữ liệu, timeout, kết nối thất bại. |
| Bộ nhớ, CPU, quota | Có đủ tài nguyên trong giới hạn cho phép không? | Khởi tạo thất bại hoặc lỗi khi tải tăng. |

Không phải chương trình nào cũng cần toàn bộ các thành phần. Một công cụ cộng hai số có thể không cần mạng; một firmware điều khiển cảm biến có thể không có hệ thống tệp; một mô-đun sandbox có thể chỉ được phép truy cập các API do host cấp.

### 3.3. Những gì được chuẩn bị sẵn và những gì có thể hoãn lại

Không phải mọi phụ thuộc đều phải kiểm tra hoặc thiết lập trước khi chạy. Một dịch vụ có thể **eager initialize** tài nguyên trọng yếu lúc khởi động, nhưng **lazy initialize** những chức năng hiếm dùng khi yêu cầu đầu tiên xuất hiện.

Hai cách tạo ra đánh đổi:

- **Chuẩn bị sớm:** phát hiện lỗi phụ thuộc trước khi nhận công việc; có thể tăng thời gian khởi động và dùng bộ nhớ sớm.
- **Chuẩn bị khi cần:** giảm công việc khởi tạo không cần thiết; lỗi và chi phí khởi tạo có thể xuất hiện vào giữa lúc ứng dụng đã phục vụ.

Vì vậy, trong chẩn đoán sự cố, câu hỏi không chỉ là “chương trình đã chạy chưa?” mà còn là “những chức năng bắt buộc đã thực sự sẵn sàng chưa?”.

## 4. Giai đoạn khởi động: từ yêu cầu chạy đến hoạt động

### 4.1. Ai kích hoạt chương trình?

Một lần chạy có thể được kích hoạt bởi người dùng, shell, dịch vụ quản lý tiến trình, bộ lập lịch, hệ thống nhận sự kiện, một chương trình khác, bootloader hoặc môi trường chủ. Nguồn kích hoạt ảnh hưởng **tham số đầu vào**, **quyền**, **thư mục làm việc**, **cấu hình** và **cách chương trình nhận yêu cầu dừng**.

Ở hệ điều hành đa dụng, cơ chế khởi chạy thường có thể bao gồm:

1. **Tiếp nhận yêu cầu tạo tiến trình hoặc nạp mô-đun.**
2. **Kiểm tra quyền và định dạng**, xác định thành phần sẽ thực thi.
3. **Tạo ngữ cảnh thực thi** thích hợp: tiến trình, không gian địa chỉ, luồng ban đầu hoặc ngữ cảnh do host quản lý.
4. **Nạp/ánh xạ mã và dữ liệu**, chuẩn bị stack, tham số, tài nguyên cần thiết và thư viện nếu có.
5. **Chuyển điều khiển vào mã khởi đầu**, có thể qua startup code/runtime system rồi tới logic chính của chương trình.

Trình tự này chỉ mang tính khái quát. Không phải mọi hệ điều hành tạo tiến trình hoặc nạp mô-đun bằng cùng API; có trường hợp loader, linker động, runtime và host cùng tham gia. Ở bare-metal, CPU và firmware có thể khởi động trực tiếp từ một địa chỉ đã được xác định mà không tạo tiến trình theo nghĩa của hệ điều hành đa dụng.

### 4.2. Mã khởi tạo làm gì?

Khởi tạo có thể gồm các công việc:

- Thiết lập trạng thái ban đầu, cấu trúc dữ liệu và vùng nhớ.
- Đọc cấu hình, tham số, khóa/cấu hình truy cập được cấp hợp lệ.
- Chuẩn bị thư viện, module, bộ cấp phát hoặc các dịch vụ runtime nếu có.
- Thiết lập bộ xử lý tín hiệu/sự kiện hoặc cơ chế xử lý lỗi.
- Mở tệp, tạo socket, kết nối cơ sở dữ liệu và tạo các luồng/tác vụ nền khi cần.
- Kiểm tra phụ thuộc bắt buộc; xác nhận các điều kiện có thể tiếp nhận công việc.

Các hành động trên phụ thuộc kiến trúc. **Garbage collector, JIT, event loop và hệ điều hành đa dụng không phải thành phần bắt buộc** của mọi chương trình.

### 4.3. “Đã khởi chạy” không đồng nghĩa “đã sẵn sàng”

Hãy xem bốn mốc khác nhau:

| Mốc | Điều có thể khẳng định | Điều chưa thể suy ra |
| --- | --- | --- |
| Có yêu cầu khởi chạy | Người dùng hoặc hệ thống đã yêu cầu thực thi. | Tiến trình đã tồn tại hay chưa. |
| Tiến trình/host đã được tạo | Có ngữ cảnh đang hoặc sẽ thực thi. | Ứng dụng đã nạp hết phụ thuộc. |
| Mã ứng dụng đã bắt đầu | Logic khởi tạo đã hoặc đang được thực hiện. | Dịch vụ đã có thể nhận yêu cầu thành công. |
| Ứng dụng báo **ready** | Theo tiêu chí đã định nghĩa, ứng dụng nhận công việc được. | Mọi chức năng phụ và mọi lần truy cập đầu đều đã được làm nóng. |

Đối với dịch vụ, **liveness** và **readiness** cũng khác nhau. Một tiến trình có thể còn sống nhưng chưa sẵn sàng xử lý yêu cầu. Một health check “còn chạy” không tự chứng minh những phụ thuộc quan trọng vẫn khỏe. Tiêu chí ready phải phù hợp với công việc mà hệ thống định giao.

### 4.4. Startup time nên đo như thế nào?

Để so sánh hai lần khởi động, cần ghi rõ:

```text
T0: Có yêu cầu khởi chạy
T1: Ngữ cảnh thực thi được tạo / mã bắt đầu chạy
T2: Khởi tạo đạt trạng thái ready theo định nghĩa
T3: Hoàn thành tác vụ đầu tiên

T_ready        = T2 - T0
T_first_result = T3 - T0
```

Với công cụ CLI chạy một lần rồi thoát, **thời gian đến kết quả đầu tiên** có thể quan trọng hơn mốc ready. Với dịch vụ cần scale-out nhanh, thời gian sẵn sàng phục vụ có thể rất quan trọng. Cần phân biệt lần chạy mới hoàn toàn, lần chạy khi cache còn nóng và trường hợp host đã tồn tại sẵn.

## 5. Giai đoạn hoạt động: thực thi, chờ và xử lý sự kiện

Khi chương trình đã hoạt động, nó có thể luân phiên giữa các dạng công việc:

| Dạng hoạt động | Ví dụ | Tài nguyên hoặc cơ chế liên quan |
| --- | --- | --- |
| **Tính toán** | Sắp xếp mảng, tính toán số học, xử lý dữ liệu. | CPU, thanh ghi, cache, bộ nhớ. |
| **Đọc/ghi dữ liệu** | Đọc tệp, ghi kết quả, gửi phản hồi mạng. | Thư viện, I/O, kernel/host API, thiết bị hoặc dịch vụ ngoài. |
| **Chờ** | Đợi socket, khóa, tín hiệu, dữ liệu hoặc bộ hẹn giờ. | Scheduler, event loop, cơ chế đồng bộ hoặc xử lý ngắt. |
| **Tạo công việc** | Sinh luồng/tác vụ, gửi yêu cầu sang dịch vụ khác. | Hệ điều hành hoặc runtime/task scheduler thích hợp. |
| **Cập nhật trạng thái** | Ghi cache, tăng bộ đếm, thay đổi dữ liệu phiên. | Bộ nhớ, kho lưu trữ, cơ chế đồng bộ nếu có. |
| **Xử lý lỗi** | Thử lại I/O, báo lỗi người dùng, bỏ qua dữ liệu hỏng. | Logic ứng dụng và cơ chế thông báo lỗi của môi trường. |

Một chương trình **vẫn đang hoạt động ngay cả khi không dùng CPU liên tục**. Khi nó đợi dữ liệu từ mạng, kernel hoặc runtime có thể cho công việc khác sử dụng bộ xử lý; chương trình vẫn giữ ngữ cảnh và tài nguyên liên quan.

### 5.1. Tiến trình, luồng và tác vụ là các vòng đời lồng nhau

Trong môi trường có tiến trình:

- **Tiến trình (process)** thường là ngữ cảnh cách ly tài nguyên ở cấp hệ điều hành, có không gian địa chỉ, quyền và các tài nguyên mở.
- **Luồng (thread)** là một dòng thực thi trong tiến trình, có trạng thái CPU/stack riêng và thường chia sẻ tài nguyên của tiến trình.
- **Tác vụ/coroutine** là đơn vị công việc do ứng dụng hoặc runtime điều phối; một tác vụ không bắt buộc tương ứng với một luồng hệ điều hành.

Tạo luồng không nhất thiết tạo tiến trình mới. Kết thúc một tác vụ không nhất thiết kết thúc ứng dụng. Ngược lại, khi toàn bộ tiến trình bị chấm dứt, các tác vụ bên trong nó thường không thể tiếp tục, trừ khi hệ thống đã chuyển chúng sang một ngữ cảnh độc lập.

Một mô-đun chạy trong trình duyệt hoặc host khác có thể có **vòng đời mô-đun** không trùng với **vòng đời tiến trình chủ**: việc unload mô-đun không nhất thiết làm host dừng.

### 5.2. Trạng thái chạy, chờ và bị tạm dừng

Trong mô hình hệ điều hành có scheduler, một luồng hoặc tác vụ có thể trải qua những trạng thái khái quát:

```mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> Running: Được lập lịch
    Running --> Ready: Hết lượt / nhường CPU
    Running --> Waiting: Đợi I/O / điều kiện
    Waiting --> Ready: Có kết quả / được đánh thức
    Running --> Terminated: Hoàn tất hoặc bị dừng
    Ready --> Terminated: Bị hủy
    Waiting --> Terminated: Bị hủy
    Terminated --> [*]
```

Đây là sơ đồ **trạng thái thực thi giản lược**, chủ yếu dùng để hình dung scheduling; tên trạng thái thực tế khác nhau giữa các hệ điều hành/runtime. “Ready” trong sơ đồ này nghĩa là **đủ điều kiện được CPU lập lịch**, khác với “ứng dụng đã sẵn sàng nhận yêu cầu” ở phần trước.

Nếu một luồng ở trạng thái *waiting*, không có nghĩa toàn bộ chương trình đã tạm dừng: các luồng/tác vụ khác có thể tiếp tục. Nếu ứng dụng cần phản hồi sau một sự kiện, cơ chế đánh thức và điều phối sẽ quyết định khi nào công việc được chạy tiếp.

### 5.3. Công việc có thể lặp lại, song song hoặc được điều khiển bằng sự kiện

Ba dạng tổ chức thường gặp:

**Chạy tuần tự:** thực hiện từng bước, sau khi xong một bước mới đến bước kế tiếp. Phù hợp tác vụ nhỏ hoặc chuỗi công việc có phụ thuộc trực tiếp.

**Xử lý đồng thời:** nhiều công việc cùng tồn tại và tiến triển luân phiên, chẳng hạn hàng nghìn kết nối chờ dữ liệu. Cơ chế concurrency có thể gồm luồng, event loop hoặc tác vụ bất đồng bộ.

**Xử lý song song:** nhiều phần công việc thực sự được thực hiện cùng lúc trên các bộ xử lý hoặc tài nguyên tính toán khác nhau. Có concurrency không đồng nghĩa chắc chắn có parallelism.

Một dịch vụ thường chạy vòng lặp nhận yêu cầu rồi phân phối công việc, còn công cụ dòng lệnh có thể xử lý xong toàn bộ dữ liệu và tự thoát. Không nên dùng một mô hình cho mọi chương trình.

## 6. Những sự kiện có thể thay đổi vòng đời khi chương trình đang chạy

Vòng đời không chỉ phụ thuộc vào các lệnh tuần tự trong mã. Trạng thái có thể đổi bởi yếu tố bên ngoài:

| Sự kiện | Tác động có thể có | Phản ứng phù hợp tùy ứng dụng |
| --- | --- | --- |
| Nhận dữ liệu mới | Chuyển từ chờ sang xử lý. | Tiếp nhận, kiểm tra và cập nhật trạng thái. |
| Mất kết nối phụ thuộc | Một số chức năng tạm thời không hoạt động. | Timeout, thử lại có giới hạn, báo lỗi hoặc hạ mức sẵn sàng. |
| Hết tài nguyên / vượt quota | Cấp phát hoặc thao tác thất bại. | Giảm tải, xử lý lỗi hoặc dừng nếu không thể phục hồi. |
| Yêu cầu dừng từ người dùng/hệ thống | Bắt đầu quá trình shutdown. | Ngừng nhận việc mới và dọn dẹp có kiểm soát nếu có cơ hội. |
| Lỗi không được xử lý | Có thể chấm dứt một tác vụ hoặc cả tiến trình. | Ghi nhận lỗi trong khả năng cho phép; để cơ chế giám sát quyết định khởi động lại. |
| Thiết bị mất điện/khởi động lại | Mất khả năng tiếp tục thực thi trong bộ nhớ hiện tại. | Khôi phục từ dữ liệu bền vững ở lần chạy tiếp theo nếu được thiết kế. |
| Host thu hồi mô-đun/tác vụ | Đơn vị được quản lý dừng trong khi host có thể vẫn chạy. | Giải phóng tài nguyên ở phạm vi có thể kiểm soát. |

**Timeout** là một ví dụ quan trọng: hết hạn chờ không nhất thiết chứng minh thao tác ở bên kia đã thất bại. Với các hệ thống phân tán, một thao tác có thể đã hoàn thành nhưng phản hồi bị mất. Bởi vậy cơ chế thử lại nên cân nhắc tính lặp an toàn (*idempotency*) và khả năng tạo tác dụng phụ hai lần.

## 7. Giai đoạn kết thúc: dừng có phối hợp và dừng đột ngột

Chương trình có thể kết thúc vì công việc hoàn tất, người dùng yêu cầu thoát, quản trị viên triển khai phiên bản mới, hệ thống cần thu hồi tài nguyên, hoặc có lỗi nghiêm trọng. Có hai nhóm kết thúc cần phân biệt.

### 7.1. Kết thúc bình thường hoặc có phối hợp

Trong trường hợp có cơ hội kết thúc chủ động, ứng dụng thường có thể:

1. **Ngừng tiếp nhận công việc mới.**
2. **Báo hiệu trạng thái đang dừng**, chẳng hạn hạ readiness của dịch vụ.
3. **Hoàn thành hoặc hủy có kiểm soát các công việc còn lại**, có thể đặt deadline để tránh chờ mãi.
4. **Ghi hoặc xác nhận trạng thái cần lưu**, hoàn tất giao dịch hoặc flush dữ liệu theo yêu cầu.
5. **Đóng tài nguyên do mình sở hữu** như tệp, socket, kết nối hoặc handle; dừng luồng/tác vụ nền trong phạm vi có thể.
6. **Trả kết quả/trạng thái kết thúc** cho bên khởi chạy hoặc quản lý, rồi nhường quyền điều khiển cho môi trường.

Đây là **mẫu thực hành**, không phải trình tự bắt buộc. Một công cụ không mở tài nguyên có thể kết thúc gần như ngay. Một hệ thống có giao dịch có thể cần rollback thay vì commit. Một dịch vụ có thể cho phép công việc quan trọng hoàn tất trong giới hạn thời gian, trong khi yêu cầu không thiết yếu được hủy.

### 7.2. Dừng cưỡng bức hoặc sự cố

Nếu chương trình bị chấm dứt cưỡng bức, xảy ra crash nghiêm trọng, mất điện hoặc máy bị reset, mã dọn dẹp **có thể không chạy**. Hệ điều hành thường có cơ chế thu hồi tài nguyên do nó quản lý của tiến trình bị kết thúc, nhưng điều đó **không đồng nghĩa**:

- Mọi dữ liệu người dùng đã được ghi bền vững.
- Mọi thông điệp mạng đã đến nơi nhận.
- Giao dịch phân tán đã hoàn tất.
- Tài nguyên bên ngoài đã tự động được giải phóng theo logic nghiệp vụ.
- Trạng thái của dịch vụ bên thứ ba đã được hoàn tác.

Vì vậy, tính đúng đắn khi kết thúc phải được thiết kế **cả trong trường hợp không có cơ hội chạy cleanup**. Các kỹ thuật có thể gồm transaction, ghi bền vững, checkpoint, cơ chế phát hiện lease hết hạn, thao tác idempotent và phục hồi khi khởi động lần sau.

### 7.3. Exit code, exception và signal không phải một thứ

| Cơ chế | Ý nghĩa khái quát | Giới hạn cần nhớ |
| --- | --- | --- |
| **Exit status / exit code** | Trạng thái kết thúc được chương trình hoặc môi trường báo cho bên gọi. | Ý nghĩa từng mã tùy quy ước hệ thống/ứng dụng. |
| **Exception / lỗi chưa xử lý** | Một lỗi không được xử lý trong phạm vi có thể làm dừng công việc hoặc chương trình. | Không phải mọi lỗi đều làm tiến trình kết thúc. |
| **Signal / thông báo điều khiển** | Một số hệ điều hành cung cấp cơ chế gửi sự kiện/yêu cầu tới tiến trình. | Không phải mọi signal đều có thể bắt hoặc xử lý; hành vi cụ thể tùy OS. |
| **Forced termination** | Bên ngoài chấm dứt thực thi mà chương trình không hoàn thành trình tự dừng. | Không bảo đảm chạy hook dọn dẹp. |
| **Host cancellation** | Môi trường chủ hủy một tác vụ hoặc mô-đun. | Quy tắc hủy và cleanup phụ thuộc hợp đồng của host. |

Trên hệ POSIX, ví dụ một yêu cầu kiểu `SIGTERM` thường được dùng để cho tiến trình cơ hội xử lý việc dừng, trong khi `SIGKILL` không thể bị tiến trình bắt để chạy cleanup. Đây là **ví dụ cụ thể của một họ hệ điều hành**, không phải tiêu chuẩn áp dụng cho mọi môi trường runtime.

### 7.4. Thu hồi tài nguyên không đồng nghĩa xóa mọi dấu vết

Sau khi tiến trình chấm dứt, kernel có thể thu hồi không gian địa chỉ, handle và các tài nguyên tiến trình khác. Nhưng tệp đã ghi, dữ liệu trong cơ sở dữ liệu, thông điệp đã gửi và log vẫn có thể tồn tại. Ở một số hệ điều hành, tiến trình đã kết thúc còn có thể giữ một bản ghi trạng thái nhỏ cho đến khi tiến trình cha hoặc bộ quản lý thu nhận kết quả kết thúc.

Nói “ứng dụng đã thoát” nên được hiểu là **ngữ cảnh thực thi được xem xét đã kết thúc**, không nên tự suy ra mọi tài nguyên ngoài tiến trình cũng biến mất.

## 8. Ví dụ xuyên suốt A: công cụ dòng lệnh xử lý một tệp

Giả sử một công cụ nhận đường dẫn, đọc dữ liệu, tính tổng và in báo cáo. Mã giả hoàn toàn trung lập ngôn ngữ:

```text
function main(arguments):
    input_path = parse_input_path(arguments)
    input_handle = open_for_read(input_path)

    try:
        total = 0
        while has_next_record(input_handle):
            record = read_next_record(input_handle)
            total = total + value_of(record)

        print("Tổng:", total)
        return SUCCESS
    on recoverable_input_error as error:
        report_error(error)
        return INPUT_ERROR
    finally:
        close_if_open(input_handle)
```

Các tên `try`, `finally` và tên hàm trong mã giả chỉ nhằm diễn đạt **ý tưởng xử lý tài nguyên có cấu trúc**, không yêu cầu một cú pháp ngôn ngữ cụ thể. Việc đóng handle chỉ được thực hiện nếu chương trình còn cơ hội chạy đoạn dọn dẹp.

Xét vòng đời:

| Giai đoạn | Hoạt động | Kết quả hoặc sự kiện |
| --- | --- | --- |
| Chuẩn bị | Có artifact phù hợp và dữ liệu đầu vào; quyền đọc tệp được cấp. | Đủ điều kiện thử chạy. |
| Khởi động | Hệ thống tạo ngữ cảnh, nạp mã, chương trình nhận tham số. | Bắt đầu `main`. |
| Hoạt động | Mở tệp, đọc từng bản ghi, cập nhật tổng, in kết quả. | Có thể xen kẽ CPU và đợi I/O. |
| Kết thúc bình thường | Đóng handle và trả trạng thái thành công. | Bên gọi biết công việc hoàn tất. |
| Kết thúc do lỗi | Không mở được tệp hoặc dữ liệu hỏng. | Báo lỗi, cố đóng tài nguyên đã mở, trả trạng thái lỗi nếu có thể. |

**Lỗi thời gian chạy** có thể xuất hiện cả khi khởi tạo lẫn xử lý: tệp không tồn tại, hết quyền đọc, bộ nhớ không đủ hoặc dữ liệu không đúng định dạng. Biên dịch thành công không chứng minh những điều kiện này đều được thỏa mãn ở thời điểm chạy.

Nếu công cụ bị chấm dứt ngay trước lúc ghi báo cáo, không nên mặc định báo cáo đã được lưu hoàn chỉnh. Các công cụ cần ghi kết quả bền vững có thể sử dụng tệp tạm, flush thích hợp và thao tác thay thế tệp theo bảo đảm của hệ thống tệp đang dùng.

## 9. Ví dụ xuyên suốt B: dịch vụ nhận yêu cầu liên tục

Một dịch vụ khác biệt vì không biết trước thời điểm kết thúc sau khi nhận một yêu cầu:

```text
function service_main(config):
    resources = initialize_required_resources(config)
    listener = open_listener(config.endpoint)
    mark_ready()

    while not shutdown_requested():
        request = wait_for_next_request(listener)
        if request exists:
            dispatch_or_handle(request)

    mark_not_ready()
    stop_accepting_new_requests(listener)
    finish_or_cancel_inflight_work_with_deadline()
    flush_and_close_owned_resources(resources)
    return STOPPED
```

Đây là mô hình logic. Trong triển khai thực tế, yêu cầu dừng có thể được thông báo qua signal, host callback, API điều khiển hoặc sự kiện của môi trường; một `wait_for_next_request` có thể cần cơ chế ngắt chờ để dịch vụ dừng kịp thời. Nếu khởi tạo `listener` thất bại sau khi đã mở một số tài nguyên khác, nhánh lỗi khởi động cũng phải xử lý tài nguyên đã tạo được.

### 9.1. Sơ đồ trình tự khi dừng có phối hợp

```mermaid
sequenceDiagram
    participant M as Bộ quản lý dịch vụ
    participant S as Dịch vụ
    participant C as Client
    participant R as Tài nguyên phụ thuộc
    M->>S: Yêu cầu khởi chạy
    S->>R: Khởi tạo tài nguyên cần thiết
    R-->>S: Sẵn sàng
    S-->>M: Báo ready
    C->>S: Gửi yêu cầu
    S-->>C: Trả kết quả
    M->>S: Yêu cầu dừng
    S-->>M: Báo không còn ready
    Note over S: Ngừng nhận việc mới, xử lý việc còn lại trong giới hạn
    S->>R: Hoàn tất / đóng tài nguyên
    S-->>M: Trạng thái kết thúc
```

Sơ đồ chỉ mô tả **con đường mong muốn**. Bộ quản lý có thể đặt giới hạn thời gian dừng và chấm dứt cưỡng bức nếu dịch vụ không thoát. Client có thể ngắt kết nối; dịch vụ phụ thuộc có thể không phản hồi; một số việc có thể phải được hủy hoặc chuyển lại hàng đợi.

### 9.2. Readiness, liveness và restart

Đối với dịch vụ chạy lâu, hãy phân biệt:

**Liveness:** thành phần có còn hoạt động theo tiêu chí giám sát hay không; thất bại có thể khiến bộ quản lý cân nhắc khởi động lại.

**Readiness:** thành phần hiện có thể tiếp nhận công việc mới đúng như mong đợi hay không; thất bại có thể khiến hệ thống tạm không gửi yêu cầu mới.

**Startup / initialization health:** quá trình khởi tạo có tiến triển trong khoảng kỳ vọng không; nó có thể được đánh giá riêng để tránh coi một ứng dụng đang khởi động là đã hỏng.

**Restart policy:** khi lần thực thi này chấm dứt, bộ quản lý có thể tạo một lần thực thi mới. Khởi động lại **không có nghĩa cùng tiến trình cũ tiếp tục từ nơi nó dừng**: trạng thái chỉ nằm trong RAM thường mất, trừ khi đã được lưu hoặc khôi phục qua cơ chế khác.

Đặc biệt, nếu một dịch vụ liên tục crash khi khởi tạo, restart tự động không tự sửa lỗi cấu hình hay phụ thuộc. Chính sách thử lại thường cần backoff và giới hạn thích hợp để tránh một vòng khởi động thất bại liên tục tiêu tốn tài nguyên.

## 10. Vòng đời ở những môi trường không có tiến trình riêng

### 10.1. Mô-đun chạy trong host

Một mô-đun trong trình duyệt, máy ảo ngôn ngữ hoặc host plugin có thể trải qua:

1. Host tồn tại và tiếp nhận mô-đun.
2. Mô-đun được nạp, kiểm tra, khởi tạo và cấp quyền/API.
3. Mô-đun xử lý sự kiện/tác vụ theo cơ chế host.
4. Host yêu cầu unload hoặc hủy mô-đun; tài nguyên ở phạm vi mô-đun được xử lý.

**Host vẫn có thể tồn tại** sau khi một mô-đun kết thúc. Mỗi yêu cầu thực thi bên trong host có thể có vòng đời ngắn hơn nữa. Không nên đồng nhất việc dừng module với dừng toàn bộ process.

### 10.2. Firmware và bare-metal

Trong hệ nhúng không có hệ điều hành đa dụng, bootloader hoặc phần cứng có thể chuyển điều khiển tới firmware. Chương trình tự thiết lập trạng thái cần thiết, làm việc với ngắt, cảm biến, thiết bị ngoại vi và thường chạy một vòng lặp điều khiển kéo dài.

Vòng đời có thể là:

```text
Reset / cấp nguồn
    -> Khởi tạo phần cứng và vùng nhớ
    -> Khởi tạo logic ứng dụng
    -> Vòng lặp xử lý / chế độ ngủ / xử lý ngắt
    -> Reset, chuyển chế độ nguồn hoặc tắt thiết bị
```

Không thể mặc định có loader giống máy tính để bàn, process ID, exit code hoặc cleanup của kernel. Thay vào đó, cần xem tài liệu thiết bị, firmware và các yêu cầu an toàn/khả năng phục hồi cụ thể.

### 10.3. Tác vụ theo sự kiện hoặc lô

Một nền tảng xử lý theo sự kiện có thể tạo nhiều lần thực thi của cùng logic, mỗi lần xử lý một sự kiện rồi hoàn tất. Môi trường chủ có thể giữ phần khởi tạo được tái sử dụng giữa các lần, hoặc tạo mới từ đầu. Vì vậy cần phân biệt:

- **Vòng đời môi trường/host:** có thể dài hơn nhiều lần xử lý.
- **Vòng đời một invocation:** từ lúc nhận sự kiện đến lúc phản hồi, lỗi hoặc hết thời hạn.
- **Vòng đời dữ liệu:** đầu vào, kết quả và tác dụng phụ có thể tồn tại lâu hơn cả hai.

Khi một invocation timeout hoặc bị retry, cần xét liệu công việc trước đã tạo tác dụng phụ hay chưa. Không thể giả định việc chấm dứt một lần gọi sẽ tự hoàn tác mọi thay đổi ngoài tiến trình.

## 11. Quan hệ giữa vòng đời và tài nguyên

Một tài nguyên có thể gắn với cả tiến trình, một luồng, một yêu cầu hoặc một dịch vụ khác. **Ai tạo tài nguyên, ai sở hữu nó và ai chịu trách nhiệm đóng** là ba câu hỏi quan trọng.

| Tài nguyên | Có thể được tạo ở | Khi nào cần đóng hoặc thu hồi | Điều có thể tồn tại sau khi chương trình dừng |
| --- | --- | --- | --- |
| Bộ nhớ trong tiến trình | Khởi động hoặc khi xử lý | Khi không dùng hoặc khi tiến trình kết thúc. | Dữ liệu đã ghi ra nơi khác, không phải vùng RAM tiến trình. |
| File handle | Khởi tạo hoặc tác vụ cụ thể | Khi không còn đọc/ghi; khi tiến trình chết OS thường thu hồi handle. | Nội dung tệp đã ghi và được lưu trữ. |
| Kết nối mạng | Khởi động hoặc theo yêu cầu | Khi xong công việc hoặc shutdown. | Trạng thái phía bên kia, thông điệp đã được nhận. |
| Luồng/tác vụ nền | Khởi động hoặc khi có việc | Khi kết thúc công việc, nhận hủy hoặc shutdown. | Công việc đã giao cho một hệ thống độc lập có thể vẫn tiếp tục. |
| Transaction | Khi bắt đầu thay đổi dữ liệu | Commit hoặc rollback theo cơ chế giao dịch. | Kết quả đã commit hoặc dữ liệu cần khôi phục theo hệ thống lưu trữ. |
| Tệp tạm, khóa ngoài, lease | Trong bất kỳ giai đoạn nào | Theo chính sách tài nguyên, có thể cần cơ chế dọn rác/hết hạn. | Tệp, lease hoặc trạng thái ngoài tiến trình tùy thiết kế. |

Việc đóng tài nguyên sớm khi không còn sử dụng giúp giảm rủi ro cạn handle, kết nối và bộ nhớ. Nhưng trong trường hợp crash hoặc mất điện, những tài nguyên bên ngoài không được quản lý trực tiếp bởi kernel có thể đòi hỏi **cơ chế tự phục hồi**.

## 12. Lỗi có thể xảy ra ở mọi giai đoạn

| Giai đoạn lỗi | Dấu hiệu | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- | --- |
| Chuẩn bị | Artifact không phù hợp hoặc thiếu phụ thuộc. | Sai ISA/ABI, gói thiếu, cấu hình build sai. | Kiểm tra artifact, thư viện và môi trường đích. |
| Tạo ngữ cảnh/nạp | Chương trình không bắt đầu được. | Quyền, loader, định dạng thực thi, quota. | Xem lỗi từ môi trường khởi chạy và nhật ký hệ thống. |
| Khởi tạo | Tiến trình tồn tại nhưng chưa ready. | Kết nối phụ thuộc thất bại, cấu hình sai, init bị chặn. | Tách các bước khởi tạo và áp timeout hợp lý. |
| Hoạt động | Kết quả sai, treo, chậm, tài nguyên tăng. | Lỗi logic, deadlock, memory leak, I/O, tải ngoài. | Quan sát trạng thái luồng/tác vụ, log, metric và profile. |
| Dừng có phối hợp | Mất quá lâu để thoát. | Công việc chưa hoàn tất, đợi I/O, task không nghe tín hiệu hủy. | Kiểm tra deadline, cơ chế hủy và đóng tài nguyên. |
| Dừng bất thường | Crash hoặc mất dữ liệu chưa lưu. | Lỗi không xử lý, chấm dứt cưỡng bức, mất điện. | Đánh giá khả năng phục hồi, transaction, log và checkpoint. |
| Khởi động lại | Lặp lại lỗi hoặc mất trạng thái. | Phụ thuộc vẫn lỗi, dữ liệu chỉ ở RAM, vòng retry quá nhanh. | Kiểm tra dữ liệu bền vững và chính sách restart/backoff. |

**Giai đoạn lỗi quyết định cách chẩn đoán.** Ví dụ, nếu tiến trình chưa được tạo, tìm deadlock bên trong application thường chưa phải hướng đầu tiên. Nếu tiến trình đã ready nhưng yêu cầu đầu tiên bị chậm, cần xem lazy initialization và tài nguyên được nạp lần đầu. Nếu một dịch vụ bị dừng cưỡng bức trong khi xử lý giao dịch, phải xét trạng thái lưu trữ và khả năng phục hồi, không chỉ kiểm tra exit code.

### 12.1. Chương trình “treo” chưa chắc đã ngừng chạy

Một chương trình có thể không trả kết quả vì:

- Đang chờ I/O rất lâu hoặc không có giới hạn thời gian.
- Đang đợi khóa mà công việc khác không giải phóng (deadlock).
- Bận trong vòng lặp CPU nhưng không tạo tiến triển hữu ích.
- Đang xử lý công việc dài mà không cập nhật trạng thái.
- Tiến trình chính còn sống nhưng một tác vụ cần thiết đã thất bại.

Những tình huống này yêu cầu cách đo khác nhau: mức CPU, trạng thái I/O, stack của các luồng, hàng đợi công việc, heartbeat và timeout. Không nên kết luận “chết” chỉ từ việc giao diện không phản hồi.

### 12.2. Hoàn tất công việc và hoàn tất ghi bền vững

Một hàm ghi có thể trả về sau khi dữ liệu đi vào bộ đệm mà chưa chắc dữ liệu đã nằm trên thiết bị lưu trữ bền vững, tùy API và hệ thống. Đóng một handle không tự đảm bảo mọi giao dịch ngoài tiến trình đã commit. Ứng dụng cần mức bảo đảm cao phải chọn cơ chế phù hợp với **hệ thống tệp, database, giao thức và điều kiện mất điện** mà nó sử dụng.

## 13. Các chỉ số quan sát vòng đời trong vận hành

Muốn quan sát và tối ưu chương trình, có thể đo các mốc/thông tin sau:

| Chỉ số | Câu hỏi trả lời | Lưu ý |
| --- | --- | --- |
| **Time to start** | Mất bao lâu từ yêu cầu đến lúc mã bắt đầu? | Cần xác định mốc tạo tiến trình/host. |
| **Time to ready** | Mất bao lâu đến lúc có thể nhận công việc? | Tiêu chí ready phải phản ánh chức năng cần thiết. |
| **Time to first result** | Khi nào tác vụ đầu tiên hoàn thành? | Có thể gồm cả chi phí lazy init, I/O và kết nối. |
| **Uptime** | Lần thực thi hiện tại tồn tại bao lâu? | Không đồng nghĩa với việc đang xử lý tốt. |
| **Throughput và latency** | Tốc độ xử lý và độ trễ khi hoạt động ra sao? | Nên xem p50/p95/p99 và tải đồng thời. |
| **CPU/RAM/handle/connection** | Tài nguyên tăng hay giảm theo thời gian? | Tăng liên tục có thể là cache hợp lệ hoặc rò rỉ cần điều tra. |
| **Shutdown duration** | Mất bao lâu để dừng sau yêu cầu? | Cần biết có công việc còn đang xử lý hay không. |
| **Exit reason / restart count** | Vì sao chương trình dừng hoặc khởi chạy lại? | Cần phân biệt thoát chủ động, lỗi và bị hệ thống chấm dứt. |

Số liệu này có ý nghĩa hơn khi gắn với **mốc vòng đời** và **môi trường cụ thể**. Ví dụ đo startup một lần khi host đã ấm rồi so với lần chạy trên máy mới hoàn toàn có thể dẫn đến kết luận sai.

## 14. Thiết kế vòng đời có khả năng phục hồi

Một chương trình đáng tin cậy không thể chỉ xử lý đường thành công; nó cần hành vi rõ ràng khi khởi tạo thất bại hoặc bị dừng ngoài ý muốn. Các nguyên tắc:

1. **Xác định điều kiện sẵn sàng thật sự.** Chỉ báo ready sau khi những phụ thuộc thiết yếu đã sẵn sàng theo hợp đồng phục vụ.
2. **Thiết lập trách nhiệm sở hữu tài nguyên.** Mỗi kết nối, handle hoặc task quan trọng cần có điểm đóng/hủy hợp lý.
3. **Cho phép hủy công việc có kiểm soát.** Công việc dài nên có cơ chế nhận yêu cầu dừng hoặc deadline trong khả năng kỹ thuật của môi trường.
4. **Tránh phụ thuộc tuyệt đối vào hook kết thúc.** Crash, mất điện và kill cưỡng bức có thể bỏ qua hook dọn dẹp.
5. **Lưu trạng thái cần thiết ra hệ thống bền vững.** Dữ liệu chỉ sống trong RAM có thể mất khi vòng đời tiến trình chấm dứt.
6. **Thiết kế retry có giới hạn và tác dụng phụ rõ ràng.** Khi công việc có thể chạy lại, xử lý khả năng đã hoàn tất một phần ở lần trước.
7. **Quan sát quá trình chuyển trạng thái.** Ghi nhận mốc bắt đầu, ready, lỗi, yêu cầu dừng, kết thúc và nguyên nhân nếu có thể.

Các nguyên tắc này có thể áp dụng cho CLI, máy chủ, worker, ứng dụng giao diện, module host và firmware với mức độ triển khai phù hợp. Cơ chế cụ thể — signal, callback, interrupt, transaction, watchdog hoặc scheduler — tùy nền tảng.

## 15. Những ngộ nhận cần tránh

**“Có tiến trình nghĩa là ứng dụng đã sẵn sàng.”** Không. Tiến trình có thể đang nạp thư viện, khởi tạo kết nối hoặc kẹt ở một bước chuẩn bị.

**“Không dùng CPU nghĩa là chương trình không chạy.”** Không. Một tiến trình có thể vẫn tồn tại, chờ I/O hoặc sự kiện và được đánh thức khi có việc.

**“Một ứng dụng tương ứng đúng một tiến trình.”** Không. Ứng dụng có thể có nhiều tiến trình; mô-đun có thể chia sẻ tiến trình host; firmware có thể không có process theo mô hình hệ điều hành đa dụng.

**“Kết thúc chương trình đồng nghĩa kết thúc mọi công việc liên quan.”** Không. Các job đã giao sang hệ thống khác, tác vụ nền độc lập hoặc thay đổi đã lưu bên ngoài có thể tiếp tục/tồn tại.

**“Chạy cleanup khi thoát là đủ để không mất dữ liệu.”** Không. Crash, chấm dứt cưỡng bức và mất điện có thể không cho ứng dụng cơ hội cleanup; cần cơ chế bền vững và phục hồi.

**“Thoát với trạng thái thành công bảo đảm mọi dữ liệu ngoài hệ thống đã nhận.”** Không. Trạng thái kết thúc phản ánh quy ước và các kiểm tra của chương trình; mức bảo đảm I/O cần được xác định riêng.

**“Khởi động lại tiếp tục ngay công việc đang dở.”** Không mặc định. Một lần chạy mới thường cần khôi phục từ checkpoint, hàng đợi hoặc dữ liệu bền vững đã được chuẩn bị trước.

## 16. Câu hỏi tự kiểm tra

**Tình huống 1.** Một dịch vụ đã có process ID nhưng chưa thể nhận kết nối. Nó đang ở giai đoạn nào và phải kiểm tra gì?

Nó có thể đang **khởi tạo** hoặc đã lỗi trong một bước khởi tạo. Cần kiểm tra trạng thái loader/host, cấu hình, socket, phụ thuộc, log và tiêu chí ready. Process ID chỉ cho biết có tiến trình, chưa đủ chứng minh ứng dụng đã sẵn sàng.

**Tình huống 2.** Công cụ CLI đọc tệp 20 giây nhưng CPU chỉ sử dụng rất ít. Có thể kết luận CPU không đủ mạnh không?

Chưa. Chương trình có thể đang **chờ I/O** từ ổ lưu trữ, mạng hoặc hệ thống khác. Cần đo thời gian chờ, băng thông và trạng thái tài nguyên trước khi đánh giá CPU.

**Tình huống 3.** Một dịch vụ nhận yêu cầu dừng, lập tức đóng kết nối nhưng vẫn có yêu cầu đang xử lý. Rủi ro là gì?

Yêu cầu đang xử lý có thể bị gián đoạn, trả lỗi hoặc tạo tác dụng phụ chưa hoàn tất. Dừng có phối hợp thường cần ngừng nhận việc mới, xử lý hoặc hủy có deadline, rồi mới thu hồi tài nguyên liên quan.

**Tình huống 4.** Chương trình mở tệp kết quả rồi mất điện trước khi ghi hoàn tất. Tại sao không thể dựa vào đoạn cleanup?

Vì **không có bảo đảm mã cleanup chạy sau khi mất điện**. Cần xem xét cơ chế ghi bền vững, tệp tạm, giao dịch hoặc phục hồi phù hợp.

**Tình huống 5.** Một mô-đun được unload nhưng ứng dụng host vẫn mở. Chương trình đã dừng chưa?

Phải xác định **đơn vị đang xét**. Vòng đời mô-đun đã kết thúc; vòng đời host vẫn tiếp tục. Việc dùng từ “chương trình” cần nêu rõ ngữ cảnh này.

## Tổng kết

Vòng đời một lần thực thi có thể được hiểu qua bốn giai đoạn **chuẩn bị → khởi động → hoạt động → kết thúc**. Chuẩn bị xác lập điều kiện để chương trình có thể chạy; khởi động nạp mã và tạo trạng thái ban đầu; hoạt động bao gồm cả tính toán lẫn chờ dữ liệu/sự kiện; kết thúc xử lý việc dừng và thu hồi tài nguyên trong phạm vi có thể.

Ranh giới giữa các giai đoạn thay đổi theo mô hình thực thi. Một chương trình native, một mô-đun trong host, một dịch vụ liên tục và một firmware có thể có những đơn vị vòng đời rất khác nhau. Điều cần giữ nhất quán là **xác định ai quản lý ngữ cảnh thực thi, trạng thái sẵn sàng được đo thế nào, công việc tiến triển ở đâu, tài nguyên thuộc về ai và chuyện gì xảy ra nếu chương trình không thể kết thúc một cách có phối hợp**.

Hiểu những điểm này giúp phân tích chính xác lỗi khởi động, sự cố khi đang chạy, vấn đề hiệu năng và khả năng khôi phục sau khi chương trình dừng.
