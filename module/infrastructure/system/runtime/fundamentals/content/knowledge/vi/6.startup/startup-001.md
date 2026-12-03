# Điều kiện đầu vào của quá trình khởi động

## 1. Vì sao một chương trình cần kiểm tra điều kiện trước khi chạy?

Một chương trình có thể đã được build thành công và được chép đến máy đích, nhưng vẫn không khởi động được. Máy đích có thể thiếu thư viện, dùng kiến trúc CPU không phù hợp, không có quyền đọc cấu hình, hết bộ nhớ, không truy cập được dịch vụ cần thiết hoặc đang giữ một trạng thái dữ liệu không tương thích. Những vấn đề này thường chỉ bộc lộ khi chương trình được khởi chạy.

Quá trình **khởi động (startup)** là chuỗi hoạt động đưa chương trình từ trạng thái chưa hoạt động đến trạng thái có thể thực hiện công việc. Để chuỗi này diễn ra, hệ thống cần một tập hợp **điều kiện đầu vào**: tạo tác đúng, môi trường tương thích, tài nguyên đủ, cấu hình hợp lệ, danh tính và quyền phù hợp, cùng những dịch vụ hoặc trạng thái bên ngoài mà chương trình thực sự cần.

Bài học thuộc chương **Khởi động** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Ở đây, runtime là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Các khái niệm có thể áp dụng cho ứng dụng desktop, dịch vụ máy chủ, tác vụ nền, công cụ dòng lệnh, tiến trình trong container hay phần mềm nhúng.

**Ý chính:** chương trình chỉ có thể khởi động thành công khi các điều kiện bắt buộc tại ranh giới triển khai được đáp ứng. Không phải mọi phụ thuộc đều bắt buộc phải sẵn sàng ngay lúc khởi động; cần phân biệt điều kiện thiết yếu để khởi động với điều kiện chỉ cần khi một chức năng cụ thể được sử dụng.

## 2. Khởi động bắt đầu và kết thúc ở đâu?

Trong thực tế, từ «khởi động» có thể chỉ một khoảng thời gian khác nhau tùy góc nhìn. Để phân tích chính xác, bài này sử dụng các mốc khái quát:

1. **Yêu cầu khởi chạy**: người dùng, bộ lập lịch, dịch vụ quản lý hoặc hệ thống khác yêu cầu bắt đầu chương trình.
2. **Tạo và nạp tiến trình/ngữ cảnh thực thi**: hệ điều hành hoặc host chuẩn bị tiến trình, bộ nhớ, mã và các thành phần cần thiết.
3. **Khởi tạo nội bộ**: chương trình đọc cấu hình, thiết lập cấu trúc dữ liệu, mở tài nguyên, khởi tạo runtime hoặc thành phần nghiệp vụ.
4. **Kiểm tra sẵn sàng (readiness)**: chương trình xác nhận những khả năng cần cho công việc đã có thể sử dụng.
5. **Bắt đầu nhận công việc**: chương trình nhận yêu cầu, thực hiện tác vụ hoặc được bộ điều phối xem là sẵn sàng.

Các mốc này không nhất thiết tách thành năm pha tuần tự trong mọi hệ thống. Một số chương trình không có bước readiness riêng; một số dịch vụ vừa khởi tạo vừa phục vụ từng phần; một số thành phần được nạp lười khi có yêu cầu đầu tiên.

```mermaid
flowchart TD
    A["Nhận yêu cầu khởi chạy"] --> B["Kiểm tra môi trường và điều kiện bắt buộc"]
    B --> C{"Điều kiện nền tảng đạt?"}
    C -->|"Không"| F["Dừng khởi động và báo lỗi"]
    C -->|"Có"| D["Tạo tiến trình / nạp mã / thiết lập runtime"]
    D --> E["Khởi tạo cấu hình, tài nguyên và thành phần"]
    E --> G{"Các khả năng thiết yếu sẵn sàng?"}
    G -->|"Không thể tiếp tục"| F
    G -->|"Có"| H["Đánh dấu sẵn sàng"]
    H --> I["Nhận và xử lý công việc"]
```

Sơ đồ thể hiện một dịch vụ có kiểm tra readiness. Với chương trình dòng lệnh, mốc cuối có thể đơn giản là bắt đầu xử lý tham số và thực hiện tác vụ; với ứng dụng giao diện, có thể là hiển thị cửa sổ và sẵn sàng nhận thao tác.

**Khởi động thành công không đồng nghĩa mọi chức năng đều hoạt động hoàn hảo.** Một dịch vụ có thể sẵn sàng nhận yêu cầu đọc dữ liệu cục bộ nhưng chưa thể gửi thông báo vì dịch vụ thông báo đang tạm thời không khả dụng. Phải xác định «sẵn sàng» theo công việc mà chương trình cam kết thực hiện.

## 3. Bản đồ các nhóm điều kiện đầu vào

Không có một danh sách điều kiện duy nhất áp dụng cho mọi chương trình. Có thể phân loại thành các nhóm sau để kiểm tra có hệ thống:

| Nhóm điều kiện | Cần xác nhận điều gì? | Ví dụ |
| --- | --- | --- |
| **Tạo tác và mã** | Tệp, gói, định dạng và phiên bản có đầy đủ, nguyên vẹn không? | Binary, bytecode, module, tài nguyên đi kèm |
| **Nền tảng thực thi** | CPU, hệ điều hành, ABI, host và runtime có tương thích không? | Kiến trúc 64-bit, phiên bản hệ điều hành, engine phù hợp |
| **Phụ thuộc** | Thư viện, plugin, API hoặc dịch vụ thiết yếu có sẵn không? | Shared library, bộ nạp module, cơ sở dữ liệu |
| **Cấu hình** | Tham số, đường dẫn, endpoint và chế độ hoạt động có hợp lệ không? | Tệp cấu hình, biến môi trường, cổng lắng nghe |
| **Danh tính và quyền** | Chương trình chạy dưới danh tính nào và có quyền cần thiết không? | Tài khoản dịch vụ, quyền đọc/ghi, capability |
| **Tài nguyên** | Có đủ tài nguyên để tạo và duy trì hoạt động không? | RAM, giới hạn tiến trình, file descriptor, dung lượng đĩa |
| **Dữ liệu và trạng thái** | Dữ liệu ban đầu, schema, thư mục làm việc và trạng thái lưu trữ có phù hợp không? | Schema cơ sở dữ liệu, cache, thư mục tạm |
| **Dịch vụ và kết nối ngoài** | Những dịch vụ bắt buộc có thể được truy cập không? | DNS, cơ sở dữ liệu, hàng đợi, dịch vụ xác thực |
| **Thời gian và môi trường vận hành** | Đồng hồ, chứng chỉ, locale hoặc chính sách host có đáp ứng không? | Đồng bộ thời gian, chứng chỉ chưa hết hạn, múi giờ |

Một điều kiện chỉ nên được đánh dấu **bắt buộc khi khởi động** nếu thiếu nó khiến chương trình không thể thực hiện cam kết ban đầu. Những phụ thuộc tùy chọn hoặc chỉ dùng cho một chức năng có thể được kiểm tra muộn hơn.

## 4. Điều kiện về tạo tác và nền tảng thực thi

### 4.1. Tạo tác phải tồn tại và có thể được nạp

Trước khi chương trình thực sự thực thi mã, hệ thống cần tìm thấy tạo tác và các thành phần khởi đầu cần thiết. Tùy mô hình, đó có thể là:

- Tệp thực thi native và các thư viện động được tham chiếu.
- Bytecode cùng máy ảo hoặc engine tương thích.
- Mã nguồn/script cùng trình thông dịch hoặc host cung cấp engine.
- Module/plugin được chương trình nạp ngay trong giai đoạn khởi tạo.
- Tài nguyên bắt buộc như schema, tệp dữ liệu ban đầu hoặc chứng chỉ.

Tạo tác cũng cần **đúng định dạng và nguyên vẹn**. Một tệp bị cắt cụt, sai phiên bản hoặc bị thay đổi có thể khiến bộ nạp từ chối hoặc gây lỗi khi xử lý.

### 4.2. Nền tảng phải tương thích

| Yếu tố | Câu hỏi kiểm tra | Hệ quả nếu không phù hợp |
| --- | --- | --- |
| **Kiến trúc CPU** | Tạo tác có dùng tập lệnh mà CPU hỗ trợ không? | Không thể nạp hoặc thực thi chỉ thị không hỗ trợ |
| **Hệ điều hành** | Có đúng nền tảng và giao diện hệ thống cần dùng không? | Thiếu API, sai định dạng tệp hoặc hành vi khác |
| **ABI** | Giao ước gọi hàm, layout dữ liệu và symbol có tương thích không? | Lỗi liên kết, nạp hoặc hành vi không xác định |
| **Runtime/engine** | Có engine phù hợp với định dạng mã và phiên bản yêu cầu không? | Không thể phân tích, xác minh hoặc thực thi mã |
| **Host API** | Những API mà chương trình gọi có được cung cấp không? | Lỗi khi khởi tạo hoặc lúc dùng chức năng |
| **Chính sách bảo vệ** | Host có cho phép nạp hoặc thực thi thành phần đó không? | Bị từ chối vì chữ ký, sandbox hoặc chính sách bảo mật |

Đây là điều kiện về **khả năng thực thi**, không phải điều kiện về logic nghiệp vụ. Một chương trình có thể đúng về mặt thuật toán nhưng không thể bắt đầu trên nền tảng không hỗ trợ.

### 4.3. Khởi động có thể kích hoạt nhiều tầng nạp

Một binary có thể được hệ điều hành nạp trước, sau đó chương trình mới nạp thư viện/plugin, engine hoặc module theo cấu hình. Vì thế cần kiểm tra phụ thuộc theo **chuỗi khởi động thực tế**, không chỉ kiểm tra tệp chính.

```text
Tạo tác chính
    |
    v
Bộ nạp / host tìm và nạp mã
    |
    v
Thư viện và thành phần khởi tạo
    |
    v
Runtime / framework khởi tạo
    |
    v
Logic khởi động của ứng dụng
```

Sơ đồ là một chuỗi khái quát; thứ tự cụ thể phụ thuộc hệ điều hành, bộ nạp, runtime và kiến trúc ứng dụng. Một thành phần có thể đã được nạp ở giai đoạn trước hoặc chỉ được nạp theo nhu cầu.

## 5. Điều kiện về cấu hình và tham số khởi động

Cấu hình quyết định chương trình sẽ hoạt động trong môi trường nào và theo chính sách nào. Nguồn cấu hình có thể là:

- Tham số dòng lệnh.
- Biến môi trường.
- Tệp cấu hình hoặc metadata triển khai.
- Cơ sở dữ liệu cấu hình hay dịch vụ quản lý cấu hình.
- Giá trị mặc định được đóng gói trong tạo tác.

Một chương trình cần xác định **thứ tự ưu tiên** giữa các nguồn cấu hình. Nếu cùng một giá trị xuất hiện trong nhiều nguồn, phải có quy tắc rõ ràng để tránh máy này khởi động theo cấu hình này, máy khác lại theo cấu hình khác.

### Các kiểm tra cấu hình thường gặp

| Loại giá trị | Kiểm tra nên có | Ví dụ lỗi |
| --- | --- | --- |
| **Bắt buộc/thiếu giá trị** | Có giá trị và không rỗng khi cần | Thiếu địa chỉ dịch vụ bắt buộc |
| **Kiểu dữ liệu** | Có thể chuyển đổi và dùng đúng kiểu | Cổng mạng chứa chuỗi không phải số |
| **Miền giá trị** | Nằm trong giới hạn được hỗ trợ | Số luồng bằng 0 trong khi hệ thống yêu cầu số dương |
| **Đường dẫn** | Tồn tại, đúng loại tệp/thư mục và truy cập được | Tệp cấu hình chứng chỉ không tìm thấy |
| **Tính nhất quán** | Các giá trị không mâu thuẫn | Chế độ TLS bật nhưng thiếu cấu hình chứng chỉ bắt buộc |
| **Tương thích phiên bản** | Cấu hình phù hợp phiên bản ứng dụng/runtime | Khóa cấu hình đã bị loại bỏ ở bản mới |
| **Bí mật** | Có thể lấy an toàn và không bị ghi lộ | Token xác thực thiếu hoặc không hợp lệ |

### Ví dụ cấu hình khái niệm

```yaml
service:
  listen_address: "127.0.0.1"
  listen_port: 8080
  worker_count: 4

storage:
  endpoint: "storage.internal"
  connect_timeout_seconds: 5

features:
  report_export: true
```

Đây chỉ là ví dụ cấu hình, không phải định dạng chuẩn của một sản phẩm. Trước khi khởi động, chương trình có thể kiểm tra cổng hợp lệ, số worker dương, endpoint bắt buộc và timeout trong giới hạn cho phép. Nếu `report_export` bật nhưng phụ thuộc của tính năng chỉ cần khi người dùng xuất báo cáo, nhóm phát triển phải quyết định đó là **điều kiện bắt buộc lúc khởi động** hay **điều kiện của chức năng**.

### Bí mật không phải cấu hình thông thường

Mật khẩu, token, khóa riêng và thông tin xác thực nên được lấy từ nguồn quản lý bí mật phù hợp. Không nên ghi chúng trực tiếp vào mã nguồn, thông điệp lỗi, log startup hoặc dòng lệnh có thể bị quan sát. Khi kiểm tra, log nên nêu **tên bí mật/nhóm cấu hình và trạng thái thiếu hoặc không hợp lệ**, không in giá trị nhạy cảm.

## 6. Điều kiện về danh tính, quyền và bảo mật

Chương trình thường chạy dưới một **danh tính thực thi**: tài khoản người dùng, tài khoản dịch vụ, danh tính container, principal trong nền tảng hoặc một ngữ cảnh bảo mật tương đương. Danh tính này quyết định chương trình có thể truy cập tài nguyên nào.

Các quyền thường cần kiểm tra:

- Đọc tệp cấu hình và tài nguyên khởi tạo.
- Ghi vào thư mục dữ liệu, log, cache hoặc thư mục tạm.
- Mở cổng mạng hoặc sử dụng socket phù hợp.
- Truy cập chứng chỉ, khóa hoặc kho bí mật.
- Nạp module, plugin hoặc thành phần có chữ ký.
- Gọi API hay dịch vụ yêu cầu xác thực.

**Quyền tối thiểu (least privilege)** có nghĩa là cấp đúng quyền cần thiết cho nhiệm vụ, không mặc định chạy mọi chương trình bằng tài khoản quản trị. Một ứng dụng chỉ cần đọc cấu hình và ghi vào thư mục dữ liệu riêng không nên được cấp quyền tùy ý đọc/ghi toàn bộ hệ thống.

### Phân biệt lỗi thiếu quyền với lỗi thiếu tài nguyên

Một thư mục có thể tồn tại nhưng tiến trình không có quyền đọc; một cổng có thể hợp lệ nhưng đang được tiến trình khác sử dụng; một chứng chỉ có thể hiện diện nhưng danh tính hiện tại không được phép đọc khóa riêng. Những trường hợp này khác nhau về nguyên nhân và cách khắc phục.

| Triệu chứng | Kiểm tra ưu tiên |
| --- | --- |
| «Access denied» khi đọc cấu hình | Danh tính tiến trình, quyền tệp, ACL, sandbox |
| Không thể bind cổng | Quyền sử dụng cổng, địa chỉ bind, xung đột cổng |
| Không đọc được khóa/chứng chỉ | Đường dẫn, quyền, định dạng và chuỗi tin cậy |
| Không nạp được plugin | Quyền nạp mã, chữ ký, chính sách host, tương thích |

## 7. Điều kiện về tài nguyên

Ngay cả khi mã, runtime và cấu hình đều hợp lệ, chương trình vẫn có thể không khởi động nếu thiếu tài nguyên.

| Tài nguyên | Tại sao startup cần? | Dấu hiệu thiếu |
| --- | --- | --- |
| **Bộ nhớ** | Nạp mã, tạo heap/stack, cache và cấu trúc dữ liệu ban đầu | Không cấp phát được, tiến trình bị hệ thống kết thúc |
| **CPU** | Khởi tạo, biên dịch/JIT, đọc dữ liệu và thực hiện kiểm tra | Startup kéo dài hoặc bị timeout |
| **Dung lượng đĩa** | Ghi log, tạo tệp tạm, cache, journal hoặc dữ liệu ban đầu | Không tạo được tệp, lỗi I/O |
| **File descriptor/handle** | Mở tệp, socket, thiết bị hoặc tài nguyên hệ thống | Hết giới hạn handle, không mở thêm được tài nguyên |
| **Cổng mạng** | Lắng nghe yêu cầu hoặc thiết lập kết nối | Cổng đã dùng, bind thất bại |
| **Luồng/tiến trình** | Tạo worker và các thành phần chạy song song | Không tạo được thread/process |
| **Giới hạn nền tảng** | Tài nguyên có thể bị giới hạn bởi container, quota hoặc bộ điều phối | Vượt memory limit, CPU quota, process limit |

Một ứng dụng có thể cần **đủ tài nguyên ban đầu** để khởi động và một lượng khác để phục vụ tải thực tế. Đạt điều kiện startup không đảm bảo hệ thống có đủ khả năng xử lý tải cực đại. Vì thế cần phân biệt *minimum startup resources* và *capacity under expected workload*.

### Kiểm tra tài nguyên có thể gây race condition

Việc kiểm tra «cổng hiện đang trống» rồi mới mở cổng có thể không đảm bảo cổng vẫn trống khi chương trình thực sự bind; tiến trình khác có thể chiếm cổng ở giữa hai bước. Tương tự, kiểm tra dung lượng đĩa rồi ghi sau đó không đảm bảo dung lượng không thay đổi.

Khi có thể, nên thực hiện **thao tác cấp phát/chiếm giữ thật** và xử lý kết quả một cách nguyên tử thay vì chỉ kiểm tra trước. «Preflight check» giúp báo lỗi sớm nhưng không thay thế việc xử lý lỗi tại thời điểm sử dụng tài nguyên.

## 8. Điều kiện về dữ liệu và trạng thái ban đầu

Nhiều chương trình cần trạng thái bên ngoài trước khi hoạt động:

- Thư mục dữ liệu, tệp chỉ mục, cache hoặc hàng đợi.
- Schema và phiên bản dữ liệu trong cơ sở dữ liệu.
- Tệp khóa, journal hoặc metadata phục hồi sau lần chạy trước.
- Bảng cấu hình, danh sách tenant, chứng chỉ hoặc thông tin định tuyến.
- Trạng thái đồng bộ giữa các thành phần trong cụm.

Startup cần xác định trạng thái nào là **bắt buộc**, trạng thái nào có thể **tạo mới**, và trạng thái nào cần **di trú** từ phiên bản cũ.

### Kiểm tra schema và di trú dữ liệu

Một ứng dụng có thể yêu cầu schema cơ sở dữ liệu ở phiên bản 5 trong khi môi trường đích đang có phiên bản 3. Chương trình cần một chính sách rõ ràng:

1. Từ chối khởi động với thông báo tương thích rõ ràng.
2. Tự động chạy migration nếu có quyền và quy trình an toàn.
3. Yêu cầu một bước triển khai riêng thực hiện migration trước khi ứng dụng mới khởi động.

Không nên tự ý thay đổi dữ liệu quan trọng chỉ vì startup phát hiện schema cũ. Di trú có thể kéo dài, cần khóa, có rủi ro rollback và có thể ảnh hưởng phiên bản ứng dụng đang chạy song song.

### Idempotency của khởi tạo

Một số thao tác startup có thể được chạy lại sau khi tiến trình crash hoặc được bộ điều phối khởi động lại. **Idempotent** là tính chất mà thực hiện lặp lại cùng thao tác trong điều kiện tương ứng không gây ra hiệu ứng cộng dồn ngoài dự kiến.

Ví dụ, tạo thư mục dữ liệu nếu chưa có thường có thể thiết kế theo cách lặp lại an toàn. Ngược lại, thêm một bản ghi khởi tạo mà không có khóa chống trùng có thể tạo nhiều bản sao sau mỗi lần restart.

Nếu startup cần ghi dữ liệu, tạo tài nguyên từ xa hoặc chạy migration, cần nghĩ đến trường hợp **đã thực hiện một phần rồi thất bại**.

## 9. Điều kiện về dịch vụ bên ngoài và thứ tự phụ thuộc

Một ứng dụng có thể cần dịch vụ xác thực, cơ sở dữ liệu, DNS, hàng đợi, kho bí mật hoặc dịch vụ cấu hình. Nhưng không phải mọi dịch vụ ngoài đều cần sẵn sàng trước khi ứng dụng bắt đầu.

### Phân loại phụ thuộc

| Loại phụ thuộc | Định nghĩa | Cách xử lý startup |
| --- | --- | --- |
| **Bắt buộc ngay khi khởi động** | Thiếu sẽ khiến ứng dụng không thể thực hiện cam kết sẵn sàng ban đầu | Kiểm tra kết nối/khả năng sử dụng và dừng nếu không đáp ứng |
| **Bắt buộc trước một chức năng** | Chỉ một luồng nghiệp vụ cụ thể cần phụ thuộc | Kiểm tra khi chức năng được gọi hoặc đánh dấu chức năng chưa sẵn sàng |
| **Tùy chọn** | Thiếu không làm mất khả năng cốt lõi | Tiếp tục khởi động, ghi trạng thái suy giảm và cung cấp fallback nếu có |
| **Có thể tạo hoặc khởi tạo cùng hệ thống** | Phụ thuộc được tạo trong quy trình triển khai | Điều phối thứ tự tạo, chờ điều kiện thực sự sẵn sàng |

### «Có thể kết nối» khác với «đã sẵn sàng»

Một dịch vụ cơ sở dữ liệu có thể chấp nhận kết nối TCP nhưng chưa hoàn tất khởi tạo schema. Một endpoint HTTP có thể trả mã thành công cho health check nhưng chưa có dữ liệu hoặc phụ thuộc cần thiết. Một hàng đợi có thể tồn tại nhưng tài khoản ứng dụng chưa có quyền publish.

Vì thế, kiểm tra phụ thuộc cần tương ứng với **khả năng thực tế mà ứng dụng cần**, chẳng hạn:

- Kết nối được và xác thực thành công.
- Có thể đọc/ghi vào vùng dữ liệu cần thiết.
- Schema ở phiên bản được hỗ trợ.
- Có thể truy cập endpoint và xác minh chứng chỉ.
- Có quyền gửi/nhận thông điệp trong hàng đợi.

### Thứ tự khởi động là một đồ thị phụ thuộc

```mermaid
flowchart TD
    OS["Hệ điều hành và tài nguyên host"] --> SEC["Nguồn cấu hình và bí mật"]
    OS --> DB["Dịch vụ dữ liệu"]
    SEC --> APP["Ứng dụng"]
    DB --> APP
    APP --> READY["Kiểm tra sẵn sàng"]
    MQ["Hàng đợi / dịch vụ thông báo tùy chọn"] -.-> APP
    READY --> TRAFFIC["Nhận công việc"]
```

Mũi tên liền mô tả các phụ thuộc bắt buộc trong ví dụ; mũi tên nét đứt mô tả một dịch vụ tùy chọn hoặc chỉ được dùng bởi một số chức năng. Một hệ thống lớn có thể có nhiều tầng, vòng phụ thuộc hoặc nhiều replica; cần tránh thiết kế vòng khởi động mà không có cơ chế phá vòng.

## 10. Kiểm tra sẵn sàng, kiểm tra sống và kiểm tra khởi động

Trong hệ thống được điều phối, ba khái niệm health check thường được tách:

| Loại kiểm tra | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Startup check** | Chương trình đã hoàn tất giai đoạn khởi tạo ban đầu chưa? | Đã đọc cấu hình, nạp dữ liệu nền và hoàn thành migration cần thiết chưa? |
| **Readiness check** | Hiện tại chương trình có thể nhận công việc mới không? | Đã có kết nối/khả năng thiết yếu để xử lý yêu cầu chưa? |
| **Liveness check** | Tiến trình còn sống và có khả năng tiếp tục hoạt động không? | Event loop có phản hồi, tiến trình có bị treo không? |

Các nền tảng có thể đặt tên hoặc triển khai khác nhau. Cần tránh một readiness check quá nghiêm ngặt khiến ứng dụng bị loại khỏi phục vụ vì một dịch vụ tùy chọn không ảnh hưởng tới công việc cốt lõi. Ngược lại, readiness quá lỏng có thể khiến bộ điều phối gửi tải đến tiến trình chưa đủ khả năng xử lý.

**Readiness không đồng nghĩa với liveness.** Một tiến trình có thể vẫn sống nhưng chưa sẵn sàng; một tiến trình có thể trả health check nhanh nhưng một chức năng cụ thể vẫn bị lỗi do phụ thuộc chỉ được dùng theo yêu cầu.

## 11. Xử lý khi điều kiện đầu vào chưa đáp ứng

Không phải mọi điều kiện thiếu đều nên xử lý giống nhau. Quyết định cần dựa vào mức độ thiết yếu, khả năng thử lại và nguy cơ gây tác dụng phụ.

| Tình trạng | Phản ứng thường phù hợp | Lý do |
| --- | --- | --- |
| Tạo tác sai định dạng hoặc sai kiến trúc | Dừng ngay, báo lỗi rõ ràng | Thử lại không làm binary trở nên tương thích |
| Thiếu cấu hình bắt buộc | Dừng và nêu khóa cấu hình thiếu | Chạy với giá trị đoán có thể gây tác động sai |
| Thiếu dịch vụ tạm thời | Thử lại có giới hạn, có backoff hoặc chờ theo điều phối | Dịch vụ có thể chưa sẵn sàng ngay |
| Dịch vụ tùy chọn không có | Khởi động ở chế độ suy giảm nếu hợp đồng cho phép | Chức năng cốt lõi vẫn có thể hoạt động |
| Thiếu quyền vĩnh viễn | Dừng và yêu cầu sửa chính sách/danh tính | Retry liên tục không giải quyết được quyền |
| Thiếu tài nguyên tạm thời | Báo rõ tài nguyên, có thể retry theo chính sách | Tình trạng có thể thay đổi sau khi tải giảm |
| Schema không tương thích | Dừng an toàn hoặc chạy quy trình migration được phê duyệt | Tránh làm hỏng dữ liệu |

### Fail fast và retry

**Fail fast** phù hợp khi điều kiện không thể tự cải thiện trong khoảng chờ hợp lý: sai định dạng, sai phiên bản bắt buộc, thiếu cấu hình không có giá trị mặc định an toàn hoặc thiếu quyền.

**Retry** phù hợp với lỗi có khả năng tạm thời: dịch vụ phụ thuộc vừa khởi động, kết nối mạng chập chờn, giới hạn tài nguyên đang được giải phóng. Retry cần có:

- Thời hạn hoặc số lần thử tối đa.
- Khoảng chờ tăng dần (*backoff*), có thể thêm jitter để nhiều tiến trình không đồng loạt thử lại.
- Phân biệt lỗi tạm thời với lỗi cấu hình/quyền không thể tự hết.
- Log và metric đủ để quan sát tiến trình chờ.
- Cơ chế hủy khi yêu cầu khởi động bị dừng.

Không nên retry vô hạn với khoảng cách rất ngắn. Nhiều instance cùng retry có thể tạo **thundering herd**, làm dịch vụ đang phục hồi càng quá tải.

### Chế độ suy giảm

Nếu một thành phần không thiết yếu bị thiếu, chương trình có thể hoạt động với một tập chức năng nhỏ hơn. Ví dụ, ứng dụng vẫn phục vụ dữ liệu đã lưu trong cache khi dịch vụ phân tích tạm ngừng, nhưng đánh dấu chức năng phân tích không khả dụng.

Chỉ nên làm vậy khi:

1. Hành vi suy giảm được định nghĩa rõ và an toàn.
2. Người dùng hoặc hệ thống điều phối biết chức năng nào đang bị hạn chế.
3. Không âm thầm trả dữ liệu sai hoặc xác nhận công việc chưa thực hiện.
4. Có cách phục hồi khi phụ thuộc trở lại.

## 12. Phân biệt lỗi trước startup, lỗi trong startup và lỗi sau readiness

Thời điểm nhìn thấy lỗi giúp khoanh vùng, nhưng không đủ để kết luận nguyên nhân. Có thể dùng bảng sau:

| Thời điểm | Ví dụ | Nhóm điều kiện cần kiểm tra |
| --- | --- | --- |
| **Trước khi tiến trình được tạo** | Không tìm thấy executable hoặc lệnh khởi chạy | Đường dẫn, quyền thực thi, cấu hình bộ điều phối |
| **Trong lúc nạp** | Loader không tìm được thư viện, engine từ chối bytecode | Tạo tác, định dạng, ABI, runtime và phụ thuộc |
| **Trong khởi tạo nội bộ** | Không đọc được cấu hình, không tạo được thư mục dữ liệu | Cấu hình, quyền, tài nguyên, trạng thái dữ liệu |
| **Trong kiểm tra readiness** | Cơ sở dữ liệu chưa sẵn sàng hoặc xác thực thất bại | Phụ thuộc bắt buộc và chính sách retry |
| **Sau readiness** | Chức năng xuất báo cáo không nạp được plugin | Phụ thuộc nạp muộn, quyền, cấu hình chức năng |
| **Sau khi chạy lâu** | Hết handle, hết dung lượng, chứng chỉ hết hạn | Tài nguyên động, vòng đời credential, trạng thái môi trường |

Một ứng dụng có thể hoàn thành startup nhưng sau đó thất bại vì tài nguyên cạn dần. Ngược lại, một lỗi kết nối dịch vụ xuất hiện trong startup có thể chỉ là tình trạng tạm thời, không phải lỗi tạo tác.

## 13. Ví dụ xuyên suốt: khởi động một dịch vụ xử lý đơn hàng

Giả sử một dịch vụ cần đọc cấu hình, xác thực với cơ sở dữ liệu, nạp quy tắc nghiệp vụ và nhận yêu cầu HTTP. Một dịch vụ thông báo chỉ được dùng khi đơn hàng cần gửi thông báo.

### Điều kiện bắt buộc để sẵn sàng

- Tạo tác và runtime/host tương thích.
- Cấu hình endpoint, cổng lắng nghe và danh tính hợp lệ.
- Đọc được nguồn bí mật và xác thực được cơ sở dữ liệu.
- Schema đơn hàng ở phiên bản được hỗ trợ.
- Có đủ bộ nhớ và tài nguyên để tạo worker.
- Cổng lắng nghe có thể được bind.

### Điều kiện có thể trì hoãn

- Dịch vụ thông báo nếu ứng dụng có thể chấp nhận xử lý đơn mà chưa gửi thông báo ngay và có cơ chế lưu yêu cầu gửi lại.
- Thành phần xuất báo cáo chỉ được nạp khi có yêu cầu xuất.
- Cache có thể được làm nóng sau khi đã sẵn sàng, nếu đường xử lý chưa cần cache hoặc có fallback an toàn.

### Trình tự minh họa

```mermaid
sequenceDiagram
    participant Host as Host / bộ điều phối
    participant App as Dịch vụ đơn hàng
    participant Secret as Nguồn bí mật
    participant DB as Cơ sở dữ liệu
    participant Notify as Dịch vụ thông báo
    Host->>App: Khởi chạy tiến trình
    App->>App: Nạp mã, đọc và xác thực cấu hình
    App->>Secret: Lấy thông tin xác thực
    Secret-->>App: Bí mật / trạng thái lỗi
    App->>DB: Kết nối, xác thực, kiểm tra schema
    DB-->>App: Kết quả kiểm tra
    App->>App: Tạo worker và bind cổng
    App-->>Host: Readiness đạt
    Host->>App: Gửi yêu cầu đơn hàng
    Note over App,Notify: Chỉ khi cần gửi thông báo mới kiểm tra phụ thuộc này
    App->>Notify: Gửi thông báo
    Notify-->>App: Kết quả
```

Nếu cơ sở dữ liệu chưa sẵn sàng, dịch vụ có thể chờ với retry có giới hạn rồi dừng nếu hết thời hạn. Nếu dịch vụ thông báo tạm thời không khả dụng nhưng hệ thống có hàng đợi gửi lại an toàn, dịch vụ đơn hàng vẫn có thể được readiness. Nếu không có cách lưu hoặc xử lý lại thông báo mà nghiệp vụ bắt buộc phải gửi đồng thời, đó có thể là điều kiện readiness.

Ví dụ cho thấy **tính bắt buộc phụ thuộc hợp đồng nghiệp vụ và khả năng phục hồi**, không chỉ phụ thuộc một dịch vụ có tồn tại hay không.

## 14. Danh sách kiểm tra trước khi khởi động

Một checklist tổng quát có thể dùng khi thiết kế startup hoặc điều tra lỗi:

- [ ] **Tạo tác:** tệp/gói đúng phiên bản, nguyên vẹn và có thể đọc được.
- [ ] **Nền tảng:** CPU, OS, ABI, host và runtime tương thích.
- [ ] **Phụ thuộc mã:** thư viện, module, plugin bắt buộc đã có và có thể nạp.
- [ ] **Cấu hình:** các giá trị bắt buộc tồn tại, đúng kiểu, đúng miền và nhất quán.
- [ ] **Bí mật:** nguồn credential truy cập được; không ghi lộ giá trị nhạy cảm.
- [ ] **Danh tính:** tiến trình chạy dưới principal dự kiến.
- [ ] **Quyền:** đọc/ghi tệp, mở cổng và truy cập API cần thiết được cho phép.
- [ ] **Tài nguyên:** RAM, CPU, dung lượng, handle và giới hạn tiến trình đủ cho startup.
- [ ] **Dữ liệu:** schema và trạng thái ban đầu tương thích; migration có quy trình an toàn.
- [ ] **Dịch vụ:** phụ thuộc bắt buộc đáp ứng khả năng cần dùng, không chỉ đơn thuần phản hồi mạng.
- [ ] **Readiness:** tiêu chí sẵn sàng phản ánh đúng công việc có thể nhận.
- [ ] **Khả năng quan sát:** log, metric và thông báo lỗi giúp xác định điều kiện chưa đạt mà không làm lộ bí mật.

Checklist là công cụ thiết kế, không phải yêu cầu mọi chương trình phải kiểm tra tất cả các mục. Hãy bỏ qua mục không liên quan và thêm điều kiện đặc thù của phần mềm.

## 15. Thiết kế thông báo lỗi startup có ích

Một thông báo như «Application failed to start» không đủ giúp vận hành tìm nguyên nhân. Thông báo tốt nên cho biết:

- **Giai đoạn** thất bại: nạp mã, xác thực cấu hình, tạo tài nguyên hay kiểm tra readiness.
- **Điều kiện** chưa đạt: thiếu khóa cấu hình, không truy cập được endpoint, schema không tương thích.
- **Mức độ**: bắt buộc, tùy chọn hay có thể retry.
- **Hành động tiếp theo**: kiểm tra quyền, bổ sung cấu hình, nâng runtime hoặc đợi dịch vụ phụ thuộc.
- **Mã tương quan** hoặc thông tin chẩn đoán an toàn để nối log giữa các thành phần.

Ví dụ:

```text
Startup blocked
Stage: dependency-readiness
Dependency: order-database
Reason: authentication rejected
Retryable: false
Action: verify service identity and credential configuration
```

Đây là ví dụ định dạng thông báo, không phải log từ một hệ thống thật. Không ghi mật khẩu, token, khóa riêng hay toàn bộ chuỗi kết nối có chứa bí mật.

## 16. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Build thành công thì chương trình chắc chắn khởi động được.» | Build không xác nhận mọi điều kiện của máy đích, quyền, dữ liệu và dịch vụ. |
| «Mọi dịch vụ bên ngoài phải hoạt động trước khi ứng dụng bắt đầu.» | Chỉ phụ thuộc thiết yếu cho khả năng cam kết ban đầu cần có ở startup; phụ thuộc chức năng có thể trì hoãn. |
| «Ping được máy chủ là dịch vụ đã sẵn sàng.» | Kết nối mạng không chứng minh xác thực, quyền, schema hoặc khả năng nghiệp vụ đã sẵn sàng. |
| «Tiến trình tồn tại nghĩa là ứng dụng sẵn sàng.» | Tiến trình có thể đang nạp mã hoặc khởi tạo, chưa nhận được công việc. |
| «Readiness và liveness là cùng một kiểm tra.» | Một tiến trình có thể sống nhưng chưa sẵn sàng nhận tải. |
| «Kiểm tra tài nguyên một lần là đủ.» | Tài nguyên có thể thay đổi giữa lúc kiểm tra và lúc sử dụng; cần xử lý kết quả cấp phát thật. |
| «Thiếu bất kỳ dịch vụ tùy chọn nào cũng phải dừng startup.» | Có thể khởi động ở chế độ suy giảm nếu hợp đồng cho phép và trạng thái được công bố rõ. |
| «Retry luôn giúp khắc phục lỗi startup.» | Lỗi sai phiên bản, sai quyền hoặc cấu hình thiếu thường không tự hết; retry cần giới hạn. |
| «Startup chỉ là nạp executable vào bộ nhớ.» | Khởi động còn có thể gồm cấu hình, tài nguyên, dữ liệu, kết nối và kiểm tra readiness. |
| «Ứng dụng đã readiness thì không thể gặp lỗi phụ thuộc nữa.» | Phụ thuộc nạp muộn, hết hạn credential hoặc dịch vụ mất kết nối vẫn có thể gây lỗi sau đó. |

## 17. Tự kiểm tra

**Câu 1.** Một ứng dụng được build thành công nhưng máy đích thiếu runtime cần thiết để thực thi bytecode. Điều kiện nào chưa được đáp ứng?

**Câu 2.** Một dịch vụ có thể nhận yêu cầu tra cứu dữ liệu cục bộ nhưng dịch vụ gửi email đang ngừng hoạt động. Có nhất thiết phải đánh dấu toàn bộ ứng dụng chưa sẵn sàng không?

**Câu 3.** Một endpoint phụ thuộc trả lời kết nối TCP thành công nhưng tài khoản ứng dụng không có quyền đọc dữ liệu. Kiểm tra nào còn thiếu?

**Câu 4.** Tiến trình đã tồn tại nhưng vẫn đang nạp plugin và tạo worker. Có thể kết luận nó đã readiness không?

**Câu 5.** Một chương trình kiểm tra cổng chưa bị sử dụng, nhưng khi bind lại thất bại vì một tiến trình khác vừa chiếm cổng. Vì sao preflight check không bảo đảm kết quả?

**Câu 6.** Một startup script ghi bản ghi khởi tạo vào cơ sở dữ liệu. Tiến trình crash ngay sau khi ghi nhưng trước khi báo readiness; khi được khởi chạy lại, vấn đề gì cần xem xét?

**Câu 7.** Một dịch vụ phụ thuộc cơ sở dữ liệu vừa khởi động. Chiến lược retry nào hợp lý hơn việc thử kết nối liên tục không có giới hạn?

### Gợi ý đáp án

1. **Điều kiện nền tảng/runtime** chưa đạt: máy đích cần engine tương thích hoặc tạo tác phải được đóng gói theo cách không phụ thuộc engine ngoài.
2. **Không nhất thiết.** Nếu gửi email không thuộc khả năng cốt lõi cần cam kết ngay và có cơ chế xử lý an toàn, ứng dụng có thể readiness với chức năng email ở trạng thái suy giảm.
3. Cần kiểm tra **xác thực và quyền truy cập nghiệp vụ/tài nguyên**, không chỉ kết nối mạng.
4. **Chưa đủ bằng chứng.** Tiến trình tồn tại không đồng nghĩa khởi tạo đã hoàn tất; cần kiểm tra tiêu chí readiness.
5. Vì trạng thái tài nguyên có thể thay đổi giữa hai thời điểm; đây là **race condition**. Phải xử lý kết quả bind thực tế.
6. Cần bảo đảm thao tác khởi tạo **idempotent** hoặc có cơ chế phát hiện/khôi phục trạng thái đã thực hiện một phần để tránh tạo dữ liệu trùng.
7. Dùng **retry có giới hạn**, backoff (và jitter nếu nhiều instance), phân biệt lỗi tạm thời với lỗi cấu hình/quyền và dừng khi hết thời hạn.

## 18. Ghi nhớ để học các chủ đề runtime tiếp theo

Khi đánh giá điều kiện đầu vào của quá trình khởi động, hãy lần lượt hỏi:

1. **Có mã và tạo tác đúng không?** Định dạng, phiên bản, tính nguyên vẹn và phụ thuộc nạp mã đã đáp ứng chưa?
2. **Nền tảng có thực thi được không?** CPU, OS, ABI, host và runtime có tương thích không?
3. **Chương trình có thể thiết lập ngữ cảnh của nó không?** Cấu hình, bí mật, danh tính, quyền và tài nguyên đã đủ chưa?
4. **Trạng thái ban đầu có dùng được không?** Dữ liệu, schema, cache và tài nguyên cần thiết đã sẵn sàng chưa?
5. **Phụ thuộc nào thực sự bắt buộc?** Cái nào phải sẵn sàng ngay, cái nào có thể trì hoãn hoặc hoạt động suy giảm?
6. **Khi nào chương trình được xem là sẵn sàng?** Có tiêu chí readiness rõ ràng và có thể quan sát không?

Đối với **runtime của chương trình và phần mềm nói chung**, startup là điểm giao giữa tạo tác, nền tảng thực thi, cấu hình, bảo mật, tài nguyên, dữ liệu và dịch vụ bên ngoài. Phân loại đúng điều kiện bắt buộc, điều kiện có thể thử lại và phụ thuộc chỉ cần khi dùng chức năng giúp chương trình khởi động an toàn, dễ vận hành và dễ chẩn đoán khi triển khai trên những môi trường khác nhau.
