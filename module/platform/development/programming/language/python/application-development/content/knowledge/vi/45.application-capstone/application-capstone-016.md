# Rà soát bảo mật theo mô hình đe dọa, ma trận quyền, đầu vào, secret và phụ thuộc

> **Trọng tâm bài học:** nối tài sản, ranh giới tin cậy, chính sách quyền, hợp đồng đầu vào, đầu ra giảm dữ liệu và phê duyệt phụ thuộc thành một hồ sơ rà soát thiết kế có thể đối chiếu. **Nguyên tắc cốt lõi:** mỗi kết luận phải có quy tắc và bằng chứng tài liệu tương ứng; kết quả mong đợi trên giấy không phải bằng chứng hành vi của ứng dụng đang chạy.

## Mục tiêu học tập

- Xác định tài sản và ranh giới tin cậy trong một thiết kế Python đa giao diện.
- Chuyển yêu cầu nghiệp vụ thành ma trận quyền với kết quả `ALLOW` hoặc `DENY` rõ ràng.
- Đặc tả kiểu, giới hạn và quan hệ của đầu vào; tự đối chiếu các dữ liệu sai thông thường, vô hại.
- Lập bằng chứng che hoặc loại bỏ secret mà không sao chép giá trị gốc.
- Đối chiếu danh mục phụ thuộc với phạm vi sử dụng, nguồn gốc và hồ sơ phê duyệt.
- Ghi khoảng trống tài liệu, người chịu trách nhiệm và điều kiện đóng khoảng trống.

Một ứng dụng Python có thể có giao diện dòng lệnh, API, cơ sở dữ liệu và tác vụ nền cùng phục vụ một quy tắc nghiệp vụ. Bản thiết kế cần nói rõ ai được làm gì, dữ liệu nào được nhận, dữ liệu nào không được ghi ra và thành phần phần mềm nào được phê duyệt. Việc chọn máy chủ WSGI hay ASGI không tự trả lời những câu hỏi đó.

Bài thuộc chương **Đồ án ứng dụng tổng hợp** của module **PYTHON_APPLICATION_DEVELOPMENT**, nối các quyết định về môi trường, phụ thuộc, dữ liệu, API, tác vụ nền, kiểm thử và đóng gói thành một hồ sơ rà soát thiết kế trước phát hành. Sản phẩm của bài là tài liệu có thể đối chiếu, không phải một công cụ kiểm tra hệ thống.

> **Phạm vi bắt buộc:** chỉ rà soát trên giấy đối với ứng dụng giả định do nhóm đồ án sở hữu. Dùng sơ đồ, chính sách, bảng dữ liệu giả và kết quả mong đợi tĩnh. Không kết nối ứng dụng, không cài thành phần, không chạy mã hay gửi yêu cầu. Tất cả mã người dùng, tổ chức, hồ sơ, thành phần và phê duyệt dưới đây đều là nhãn học tập hư cấu. Không đưa giá trị bí mật thật vào bài nộp.

## 1. Bối cảnh và cách hiểu bằng chứng

**Mô hình đe dọa** trong bài là mô hình về tài sản, điều kiện bảo vệ và hậu quả khi điều kiện ấy chưa được thiết kế đầy đủ. Không cần mô tả cách gây ra hậu quả. OWASP đề xuất bốn câu hỏi nền tảng: đang xây gì, điều gì có thể không đúng, sẽ xử lý thế nào và căn cứ nào cho thấy đã làm đủ. Sơ đồ luồng dữ liệu và ranh giới tin cậy giúp trả lời câu đầu. [Nguồn: OWASP Threat Modeling](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html).

Phân biệt ba lớp phát biểu:

| Lớp | Ví dụ đúng trong bài | Không được suy ra |
| --- | --- | --- |
| Yêu cầu | Chỉ chủ việc được sửa bản nháp của mình | Hệ thống đã thực thi yêu cầu |
| Bằng chứng thiết kế | Ma trận ghi rõ người, việc, điều kiện và quyết định | Có kết quả quan sát từ ứng dụng |
| Kết luận rà soát | Hồ sơ còn thiếu quy tắc cho một luồng | Đã xác nhận một sự cố thực tế |

Trong bài, chữ **đạt** chỉ có nghĩa là hồ sơ đáp ứng tiêu chí thiết kế đã nêu. Chưa có căn cứ để chứng nhận hành vi khi vận hành hay khẳng định ứng dụng an toàn tuyệt đối.

## 2. Hồ sơ tình huống: Sổ việc Mây

### 2.1. Chức năng và giả định cố định

Nhóm sở hữu ứng dụng giả định **Sổ việc Mây**, quản lý công việc nội bộ cho hai tổ chức hư cấu `ORG-A`, `ORG-B`:

- Thành viên tạo và sửa công việc của mình khi còn ở trạng thái `draft`.
- Điều phối viên xem công việc trong tổ chức để phân công kế hoạch, nhưng không sửa công việc của người khác.
- Người rà soát chỉ đọc nhật ký đã giảm dữ liệu, không đọc nội dung công việc.
- Người vận hành chỉ xem tình trạng kỹ thuật đã giảm dữ liệu và quản lý cấu hình theo hồ sơ riêng; không có quyền nghiệp vụ mặc định.
- Worker tạo bản tổng hợp được giao, chỉ nhận phần dữ liệu tối thiểu theo phạm vi công việc nền.

Bản thiết kế có CLI, API, dịch vụ nghiệp vụ Python dùng chung, cơ sở dữ liệu, hàng đợi và worker. Gói ứng dụng dự kiến có hồ sơ CLI, web và worker; hồ sơ web chọn một giao diện WSGI hoặc ASGI khi triển khai sau này. Bài không chọn hay cấu hình máy chủ cụ thể.

Giả định để không phải truy cập nguồn ngoài tình huống:

1. Danh tính đã được một thành phần định danh của thiết kế xác nhận. Bài chỉ xem thuộc tính danh tính cần cho quyết định quyền, không xem quá trình đăng nhập.
2. Mỗi danh tính con người trong bộ dữ kiện có đúng một vai trò và một tổ chức. Thiếu thuộc tính bắt buộc thì quyết định là `DENY`.
3. Vai trò, trạng thái hoạt động, tổ chức và chủ sở hữu được lấy từ hồ sơ đáng tin của dịch vụ, không lấy từ nội dung tạo công việc.
4. Tác vụ nền không kế thừa vô hạn quyền của người đã lập lịch. Thiết kế yêu cầu đối chiếu lại phạm vi và hiệu lực trước khi tạo kết quả.
5. Ngày nghiệp vụ giả định của toàn bộ ví dụ đầu vào là **2030-06-01**, không phải ngày hiện tại.
6. Xóa công việc, chia sẻ công khai và đổi tổ chức không phải chức năng của bản đồ án này. Chúng không được cấp quyền ngầm.

Các quy tắc trên là lựa chọn của tình huống, không phải quy định chung cho mọi ứng dụng Python.

### 2.2. Dữ liệu nền cho các bảng

| Nhãn | Vai trò hoặc loại | Tổ chức | Thuộc tính liên quan |
| --- | --- | --- | --- |
| `U-A1` | Thành viên | `ORG-A` | Đang hoạt động |
| `U-A2` | Thành viên | `ORG-A` | Đang hoạt động |
| `U-A0` | Thành viên | `ORG-A` | Không còn hoạt động |
| `U-B1` | Thành viên | `ORG-B` | Đang hoạt động |
| `M-A1` | Điều phối viên | `ORG-A` | Đang hoạt động |
| `R-A1` | Người rà soát | `ORG-A` | Đang hoạt động |
| `O-A1` | Người vận hành | `ORG-A` | Đang hoạt động |
| `W-A1` | Danh tính worker | `ORG-A` | Đang hoạt động; được gán `J-A1` |
| `T-A1` | Công việc | `ORG-A` | Chủ `U-A1`, trạng thái `draft` |
| `T-A2` | Công việc | `ORG-A` | Chủ `U-A2`, trạng thái `draft` |
| `T-A3` | Công việc | `ORG-A` | Chủ `U-A1`, trạng thái `submitted` |
| `T-B1` | Công việc | `ORG-B` | Chủ `U-B1`, trạng thái `draft` |
| `J-A1` | Công việc nền | `ORG-A` | Chỉ định `W-A1`; phạm vi tổng hợp còn hiệu lực |
| `J-A2` | Công việc nền | `ORG-A` | Chưa chỉ định cho `W-A1` |

Trạng thái `submitted` chỉ dùng để thể hiện một công việc không còn được sửa. Bài không yêu cầu thiết kế thao tác chuyển trạng thái.

### 2.3. Tài sản và luồng dữ liệu

| Tài sản | Điều cần bảo vệ | Chủ sở hữu theo thiết kế |
| --- | --- | --- |
| Nội dung công việc | Đúng tổ chức, đúng người xem và sửa | Chủ sản phẩm |
| Quan hệ danh tính, vai trò, tổ chức | Chính xác và có hiệu lực tại lúc quyết định | Chủ chính sách quyền |
| Trạng thái và kết quả tác vụ nền | Đúng phạm vi được giao, không trộn tổ chức | Chủ worker |
| Giá trị secret phục vụ kết nối | Không xuất hiện trong mã mẫu, log, lỗi hay hồ sơ nộp | Chủ vận hành secret |
| Nhật ký đã giảm dữ liệu | Có thể giải thích quyết định mà không chứa nội dung nhạy cảm | Chủ quan sát hệ thống |
| Danh mục thành phần và phê duyệt | Truy được thành phần được chọn cho từng hồ sơ đóng gói | Chủ phát hành |

Sơ đồ sau là sơ đồ khái niệm, không có địa chỉ hay dịch vụ thật:

```mermaid
flowchart TD
    U["Người dùng với ý định nghiệp vụ"] --> A["API hoặc bộ điều hợp CLI"]
    A -->|"F1 / B1: dữ liệu theo hợp đồng"| S["Dịch vụ nghiệp vụ Python"]
    S -->|"F2 / B2: dữ liệu đã có quyết định quyền"| D["Cơ sở dữ liệu"]
    S -->|"F3 / B3: phạm vi công việc nền"| Q["Hàng đợi"]
    Q --> W["Worker được giao việc"]
    W --> K["Kết quả tổng hợp đúng phạm vi"]
    S -->|"F4 / B4: trường được phép"| L["Nhật ký giảm dữ liệu"]
    A -->|"F4 / B4: trường được phép"| L
    W -->|"F4 / B4: trường được phép"| L
    V["Kho quản lý secret"] -->|"F5 / B5: đúng danh tính dịch vụ"| S
    V -->|"F5 / B5: đúng danh tính worker"| W
    N["Hồ sơ nguồn và phụ thuộc"] -->|"F6 / B6: đối chiếu phê duyệt"| P["Hồ sơ đóng gói dự kiến"]
```

**Ranh giới tin cậy** là chỗ có thay đổi về chủ thể kiểm soát hoặc giả định tin cậy, không nhất thiết là một đường mạng. Hai thành phần trong cùng máy vẫn có thể có quyền và trách nhiệm khác nhau.

| Ranh giới | Câu hỏi rà soát tài liệu | Kiểm soát thiết kế cần mô tả |
| --- | --- | --- |
| `B1` | CLI và API có cùng ý nghĩa của một thao tác không? | Cùng hợp đồng đầu vào và chính sách nghiệp vụ; CLI không có quyền rộng hơn chỉ vì là công cụ nội bộ |
| `B2` | Trường chủ sở hữu, tổ chức có nguồn ở đâu? | Dịch vụ gắn từ danh tính đã xác nhận; bộ ghi dữ liệu chỉ nhận trường đã được duyệt |
| `B3` | Worker biết phạm vi và thời hạn hợp lệ bằng tài liệu nào? | Hợp đồng công việc nền, danh tính worker và điều kiện hiệu lực riêng |
| `B4` | Dữ liệu nào được phép rời miền nghiệp vụ sang miền log? | Danh sách trường log được giữ; không chuyển toàn bộ đối tượng công việc |
| `B5` | Ai được dùng secret nào? | Quan hệ chủ thể sử dụng với nhãn secret, mục đích và vòng đời; không ghi giá trị |
| `B6` | Thành phần trong hồ sơ đóng gói được duyệt từ nguồn nào? | Danh mục, quan hệ phụ thuộc, định danh nội dung và phê duyệt gắn cùng bản hồ sơ |

Một mũi tên thiếu người chịu trách nhiệm hoặc hợp đồng dữ liệu là một khoảng trống hồ sơ, không tự động là sự cố đã xảy ra.

## 3. Từ mô hình đến bảng rủi ro thiết kế

### 3.1. Viết rủi ro bằng điều kiện bảo vệ

Dùng mẫu: **Tài sản cần bảo vệ → điều kiện cần đúng → hậu quả nếu chưa bảo đảm → kiểm soát dự kiến → bằng chứng thiết kế cần có**.

| Mã | Điều kiện bảo vệ cần đúng | Hậu quả nghiệp vụ nếu chưa bảo đảm | Kiểm soát đích | Hồ sơ đối chiếu |
| --- | --- | --- | --- | --- |
| `R-Q1` | Mỗi thao tác chỉ dùng dữ liệu trong tổ chức được phép | Nội dung không còn được giữ riêng theo tổ chức | Quyết định quyền xét vai trò, tổ chức và quan hệ sở hữu | `E-QUYEN` |
| `R-Q2` | Mọi đường vào dùng cùng quy tắc sửa bản nháp | Dữ liệu có thể không còn theo quy trình đã thống nhất | Hợp đồng nghiệp vụ chung cho CLI và API | `E-LUONG`, `E-QUYEN` |
| `R-I1` | Kiểu và giới hạn đầu vào được xác định | Kế hoạch chứa giá trị không có nghĩa nghiệp vụ | Lược đồ và điều kiện chéo, không tự đổi kiểu âm thầm | `E-DAUVAO` |
| `R-S1` | Log và lỗi chỉ giữ trường đã được phép | Tài liệu quan sát chứa thông tin không cần thiết | Hợp đồng log giảm dữ liệu và bảng redaction | `E-CHE` |
| `R-D1` | Mọi thành phần được chọn có nguồn gốc và phê duyệt khớp bản | Quyết định phát hành không truy được căn cứ | Danh mục và hồ sơ phê duyệt từng thành phần | `E-PHUTHUOC` |
| `R-J1` | Worker chỉ xử lý phạm vi còn hiệu lực được giao | Bản tổng hợp không còn đúng phạm vi nghiệp vụ | Quy tắc quyền cho tác vụ nền và phần dữ liệu tối thiểu | `E-JOB` |

Các hồ sơ `E-*` là nhãn cho tài liệu giả định sẽ có trong bài nộp, không phải tệp được yêu cầu tạo hoặc kết quả thu từ hệ thống đang chạy.

### 3.2. Ưu tiên mà không tạo độ chính xác giả

Trong bài này, dùng ba mức xử lý nội bộ:

- **Chặn hồ sơ phát hành:** thiếu quy tắc quyết định quyền, thiếu hợp đồng không ghi secret hoặc có thành phần được chọn nhưng chưa được duyệt.
- **Phải làm rõ trước khi duyệt hồ sơ:** quy tắc đã có nhưng thiếu trường, điều kiện hoặc liên kết bằng chứng để người khác kết luận cùng cách.
- **Cải thiện tài liệu:** cách trình bày khó đọc nhưng không làm đổi quyết định và không thiếu bằng chứng bắt buộc.

Đây là thang ưu tiên tự đặt cho đồ án, không phải điểm số xác suất hay chứng nhận theo một chuẩn bên ngoài. Không dùng phép nhân các số tùy ý để biến thiếu thông tin thành một con số có vẻ chính xác. Khi chưa đủ căn cứ, ghi **chưa đủ bằng chứng thiết kế**.

## 4. Ma trận quyền và các quyết định tĩnh

### 4.1. Quyền là quan hệ, không chỉ là tên vai trò

Xác thực xác nhận danh tính; phân quyền quyết định danh tính ấy được làm thao tác nào trên dữ liệu nào. OWASP khuyến nghị quyền tối thiểu, mặc định từ chối và xem xét quyền ở mỗi yêu cầu. Trong hồ sơ này, mỗi đường vào phải trỏ về cùng chính sách dịch vụ. [Nguồn: OWASP Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Một quyết định cần đủ: **chủ thể + thao tác + tài nguyên + tổ chức + quan hệ sở hữu + trạng thái + hiệu lực**. Với `W-A1`, thêm quan hệ được giao công việc nền. Thiếu thông tin cần thiết hoặc không có quy tắc cho phép rõ ràng thì `DENY`.

Quy tắc đích của Sổ việc Mây:

| Mã quy tắc | Chủ thể | Quyền được cấp và điều kiện |
| --- | --- | --- |
| `P-CREATE` | Thành viên, điều phối viên đang hoạt động | Tạo việc trong chính tổ chức mình; dịch vụ gắn chính người tạo làm chủ; trạng thái ban đầu `draft` |
| `P-READ-OWN` | Thành viên đang hoạt động | Đọc công việc của mình trong cùng tổ chức |
| `P-READ-ORG` | Điều phối viên đang hoạt động | Đọc công việc trong tổ chức mình |
| `P-EDIT-DRAFT` | Thành viên hoặc điều phối viên đang hoạt động | Sửa các trường cho phép của công việc do mình làm chủ, cùng tổ chức, trạng thái `draft` |
| `P-AUDIT` | Người rà soát đang hoạt động | Đọc nhật ký đã giảm dữ liệu của chính tổ chức, không đọc nội dung công việc |
| `P-OPS` | Người vận hành đang hoạt động | Đọc thông tin tình trạng kỹ thuật đã giảm dữ liệu trong phạm vi vận hành được giao |
| `P-JOB` | Worker đang hoạt động | Nhận phần dữ liệu tối thiểu và tạo kết quả của công việc nền đúng tổ chức, được giao đích danh, phạm vi còn hiệu lực |
| `P-DEFAULT` | Mọi trường hợp còn lại | `DENY` |

Điều phối viên không có quyền sửa việc người khác. Người vận hành không đồng nghĩa với người quản trị nội dung. Worker không có quyền dùng các thao tác con người. Các giới hạn này là chủ ý thiết kế để quyền cấp ra có lý do cụ thể.

### 4.2. Phiếu kết quả mong đợi

Đọc từng hàng như một bài tính từ dữ kiện, **không thực hiện thao tác**. `ALLOW` nghĩa là chính sách dự kiến cho phép nếu các điều kiện đầu vào liên quan cũng hợp lệ, không phải xác nhận thao tác đã thành công. `DENY` không cần thử trên ứng dụng để hoàn thành phiếu.

| Ca | Chủ thể | Thao tác và tài nguyên trong dữ kiện | Kỳ vọng | Căn cứ |
| --- | --- | --- | --- | --- |
| `Q01` | `U-A1` | Tạo việc mới cho chính mình trong `ORG-A` | `ALLOW` | `P-CREATE` |
| `Q02` | `U-A1` | Đọc `T-A1` | `ALLOW` | `P-READ-OWN` |
| `Q03` | `U-A1` | Đọc `T-A2` | `DENY` | Không là chủ, không có vai trò điều phối |
| `Q04` | `M-A1` | Đọc `T-A2` | `ALLOW` | `P-READ-ORG` |
| `Q05` | `M-A1` | Đọc `T-B1` | `DENY` | Khác tổ chức |
| `Q06` | `U-A1` | Sửa tiêu đề `T-A1` | `ALLOW` | `P-EDIT-DRAFT` |
| `Q07` | `U-A1` | Sửa tiêu đề `T-A3` | `DENY` | Trạng thái không còn `draft` |
| `Q08` | `M-A1` | Sửa tiêu đề `T-A1` | `DENY` | Không là chủ |
| `Q09` | `R-A1` | Đọc nhật ký giảm dữ liệu của `ORG-A` | `ALLOW` | `P-AUDIT` |
| `Q10` | `R-A1` | Đọc nội dung `T-A1` | `DENY` | Không có quyền nội dung |
| `Q11` | `O-A1` | Đọc tình trạng kỹ thuật giảm dữ liệu được giao | `ALLOW` | `P-OPS` |
| `Q12` | `O-A1` | Đọc nội dung `T-A1` | `DENY` | Quyền vận hành không phải quyền nội dung |
| `Q13` | `U-A0` | Tạo công việc | `DENY` | Danh tính không hoạt động |
| `Q14` | `W-A1` | Nhận phần dữ liệu của `J-A1` theo hợp đồng | `ALLOW` | `P-JOB` |
| `Q15` | `W-A1` | Nhận phần dữ liệu của `J-A2` | `DENY` | Không được giao |
| `Q16` | `W-A1` | Sửa tiêu đề `T-A1` như thành viên | `DENY` | Không thuộc quyền worker |
| `Q17` | Chưa có danh tính xác nhận | Tạo việc | `DENY` | Thiếu danh tính bắt buộc |
| `Q18` | `U-A1` | Xóa `T-A1` | `DENY` | Không có chức năng và quy tắc cho phép |

Phiếu phải chỉ ra cả quyết định cho phép lẫn từ chối thông thường. Chỉ có hàng `ALLOW` thì chưa thể hiện ranh giới của quyền. Một vai trò mới hoặc thao tác mới làm bảng hết hiệu lực tại phần thay đổi; không tự kế thừa tất cả quyền của vai trò gần giống.

### 4.3. Liên hệ với CLI, API và worker

Trong `E-LUONG`, ghi rõ CLI và API chỉ chuyển ý định vào dịch vụ, không tự đặt `owner_label`, `org_label` hay vai trò. Trong `E-JOB`, ghi nhãn công việc nền, tổ chức, worker được giao, phạm vi dữ liệu và điều kiện còn hiệu lực. Không chuyển toàn bộ hồ sơ danh tính hay secret vào hàng đợi.

Giả sử quyền của một công việc nền không còn hiệu lực trước khi tạo kết quả: chính sách đích là `DENY` và không tạo kết quả nghiệp vụ mới cho công việc đó. Đây là quy tắc trên giấy, không phải một bài diễn tập vận hành. Hồ sơ chưa nêu điều kiện này phải được bổ sung trước khi coi phần worker là đầy đủ.

## 5. Đặc tả đầu vào bằng lược đồ và ví dụ vô hại

### 5.1. Hợp đồng tạo công việc

Kiểm tra đầu vào phải xét cả kiểu, cấu trúc lẫn ý nghĩa nghiệp vụ. Chuỗi có dạng ngày chưa chắc là ngày tồn tại; số nguyên chưa chắc nằm trong giới hạn được chấp nhận. Việc một mã có định dạng hợp lệ cũng không cấp quyền truy cập mã đó. [Nguồn: OWASP Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).

Lược đồ sau là **đặc tả thiết kế**, không phải mã để chạy. CLI và API cùng ánh xạ về hợp đồng này:

| Trường | Bắt buộc | Kiểu và quy tắc chính xác |
| --- | --- | --- |
| `title` | Có | Chuỗi Unicode; chuẩn hóa NFC, bỏ khoảng trắng U+0020 ở hai đầu rồi đếm 1–80 điểm mã Unicode |
| `priority` | Có | Số nguyên từ 1 đến 5, không tự chuyển từ chuỗi; giá trị boolean không được coi là số nguyên |
| `estimate_minutes` | Có | Số nguyên từ 15 đến 480, không tự chuyển kiểu; không nhận boolean |
| `labels` | Không | Mảng 0–3 phần tử, mỗi phần tử là một chuỗi thuộc `planning`, `writing`, `review`; không trùng; mặc định mảng rỗng khi thiếu |
| `due_date` | Không | Chuỗi ngày lịch hợp lệ dạng `YYYY-MM-DD`, không trước 2030-06-01; thiếu hoặc `null` nghĩa là chưa đặt hạn |

Quy tắc cấp đối tượng:

- Không nhận trường ngoài năm trường đã liệt kê. Trường bắt buộc thiếu hoặc có `null` đều không hợp lệ.
- Không thay giá trị sai bằng giá trị mặc định. Mặc định chỉ áp dụng cho trường tùy chọn bị thiếu như đã mô tả.
- `owner_label`, `org_label`, trạng thái và thời điểm tạo là thuộc tính do dịch vụ xác định, không nằm trong đầu vào tạo việc.
- Nếu một quy tắc không đạt, hợp đồng dự kiến từ chối toàn bộ ý định tạo việc, không lưu một phần.
- Lỗi chỉ mô tả mã quy tắc và tên trường, không chép lại giá trị đầu vào.

NFC và cách đếm ở đây là lựa chọn của đồ án để các bộ điều hợp thống nhất. Người dùng vẫn được nhập tiếng Việt có dấu. Không áp dụng quy tắc chỉ nhận chữ ASCII cho một trường tiêu đề tự do.

Dữ liệu nền hợp lệ để đọc trên giấy:

```json
{
  "title": "Soạn hướng dẫn sử dụng",
  "priority": 3,
  "estimate_minutes": 60,
  "labels": ["writing"],
  "due_date": "2030-06-10"
}
```

### 5.2. Bảng tự đối chiếu giá trị biên

Mỗi hàng dưới đây độc lập: bắt đầu lại từ dữ liệu nền rồi chỉ áp dụng thay đổi trong hàng. Chữ `REJECT` là kết quả mong đợi của hợp đồng đầu vào, khác với `DENY` của ma trận quyền.

| Ca | Thay đổi vô hại so với dữ liệu nền | Kỳ vọng tĩnh | Lý do |
| --- | --- | --- | --- |
| `I01` | Không đổi | `ACCEPT` | Đủ trường và đúng quy tắc |
| `I02` | Bỏ `title` | `REJECT` | Thiếu trường bắt buộc |
| `I03` | `title` là chuỗi chỉ gồm ba dấu cách U+0020 | `REJECT` | Sau bỏ khoảng trắng, độ dài bằng 0 |
| `I04` | Tiêu đề có đúng 80 chữ `a` | `ACCEPT` | Ở biên trên; chỉ mô tả độ dài, không cần tạo chuỗi |
| `I05` | Tiêu đề có 81 chữ `a` | `REJECT` | Vượt giới hạn độ dài |
| `I06` | `priority` bằng 0 | `REJECT` | Dưới cận dưới |
| `I07` | `priority` bằng chuỗi `"3"` | `REJECT` | Sai kiểu, không tự chuyển |
| `I08` | `priority` bằng `true` | `REJECT` | Boolean không được nhận như số nguyên |
| `I09` | `estimate_minutes` bằng 15 | `ACCEPT` | Đúng cận dưới |
| `I10` | `estimate_minutes` bằng 481 | `REJECT` | Vượt cận trên |
| `I11` | `estimate_minutes` bằng 60.5 | `REJECT` | Không phải số nguyên |
| `I12` | `labels` bằng `["planning", "planning"]` | `REJECT` | Trùng phần tử |
| `I13` | `labels` bằng `["meeting"]` | `REJECT` | Không thuộc tập lựa chọn |
| `I14` | `labels` bằng `null` | `REJECT` | Không phải mảng; khác trường bị thiếu |
| `I15` | Bỏ `labels` | `ACCEPT` | Mặc định mảng rỗng |
| `I16` | `due_date` bằng `"2030-02-30"` | `REJECT` | Không tồn tại trong lịch |
| `I17` | `due_date` bằng `"2030-05-31"` | `REJECT` | Trước ngày nghiệp vụ giả định |
| `I18` | `due_date` bằng `"2030-06-01"` | `ACCEPT` | Đúng ngày nhỏ nhất được nhận |
| `I19` | `due_date` bằng `null` | `ACCEPT` | Được khai báo rõ trong hợp đồng |
| `I20` | Có thêm trường `color` bằng `"blue"` | `REJECT` | Trường ngoài lược đồ |

Trong Python, cần đặc biệt viết rõ khác biệt boolean với số nguyên ở mức hợp đồng; chỉ ghi “là số” không đủ diễn tả ý định. Ví dụ này không khẳng định mặc định của một thư viện xác thực dữ liệu cụ thể.

### 5.3. Điều kiện để kết luận phần đầu vào đầy đủ

Người rà soát phải tìm được nguồn của từng trường, quy tắc thiếu và `null`, thứ tự chuẩn hóa, giới hạn và ý nghĩa lỗi. Tài liệu CLI có thể nhận tham số dạng văn bản ở giao diện, nhưng phải mô tả bước phân tích thành dữ liệu chuẩn trước khi đi vào hợp đồng chung. Không vì CLI nhận văn bản mà âm thầm đổi hợp đồng API.

Bảng trên chỉ đối chiếu dữ liệu thông thường với lược đồ. Nó không chứng minh giới hạn tài nguyên hay mọi biện pháp bảo vệ khác. Nếu thiết kế chưa có ngân sách kích thước dữ liệu tại ranh giới, ghi một việc cần chủ thiết kế làm rõ; không tự suy ra rằng giới hạn độ dài trường đã thay thế toàn bộ hợp đồng nhận dữ liệu.

## 6. Secret và bằng chứng giảm dữ liệu

### 6.1. Quản lý bằng nhãn và trách nhiệm

Secret là giá trị cần giữ kín để một thành phần sử dụng quyền được cấp. Hồ sơ học tập chỉ dùng **nhãn mô tả secret**, không chứa giá trị, một phần giá trị hay thông tin kết nối thật. OWASP nhấn mạnh quản lý tập trung, chủ sở hữu, quyền tối thiểu và vòng đời secret. [Nguồn: OWASP Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).

| Nhãn hư cấu | Mục đích trong thiết kế | Chủ thể được sử dụng | Dữ liệu có thể ghi trong hồ sơ |
| --- | --- | --- | --- |
| `BI-MAT-GIA-A` | Kết nối dịch vụ nghiệp vụ với kho dữ liệu | Danh tính dịch vụ nghiệp vụ | Chủ sở hữu, phạm vi, nhãn bản, chính sách vòng đời |
| `BI-MAT-GIA-B` | Kết nối worker với tài nguyên được giao | Danh tính worker | Mục đích, phạm vi, chủ trách nhiệm |

Các nhãn này không phải tên biến môi trường, đường dẫn kho secret hay thông tin truy cập. Tài liệu thiết kế cần nói rõ ai cấp, ai dùng, ai duyệt thay đổi và ai chịu trách nhiệm thu hồi khi không còn cần. Bài chỉ rà soát các trách nhiệm đó, không thực hiện cấp hoặc thu hồi.

### 6.2. Hợp đồng log và lỗi

OWASP liệt kê mật khẩu, token truy cập, chuỗi kết nối và khóa bí mật trong nhóm dữ liệu thường không được ghi trực tiếp vào log. Bằng chứng tốt phải cho thấy dữ liệu nào bị loại bỏ, không chỉ tuyên bố “đã có log an toàn”. [Nguồn: OWASP Logging, Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

Thiết kế Sổ việc Mây chọn cách chỉ giữ danh sách trường log được phép. Đây là chính sách của tình huống:

| Vị trí dữ liệu trong hợp đồng giả | Quy tắc ra log hoặc lỗi | Căn cứ cần ghi trong `E-CHE` |
| --- | --- | --- |
| Trường mật khẩu, token hoặc giá trị secret | Loại bỏ hoàn toàn | Tên loại dữ liệu và quy tắc loại bỏ, không có giá trị gốc |
| Thuộc tính lồng chứa thông tin kết nối | Chỉ giữ trạng thái thành công hoặc không thành công | Không giữ chuỗi kết nối hay bản sao cấu hình |
| Nội dung `title` và toàn bộ đối tượng công việc | Không ghi trong log quyết định quyền | Chỉ giữ nhãn tài nguyên hư cấu trong bài |
| Mã quy tắc đầu vào không đạt | Giữ mã và tên trường | Không kèm giá trị người dùng nhập |
| Nhãn sự kiện, thao tác, quyết định | Giữ nếu thuộc hợp đồng | Có thể liên hệ quyết định với ma trận |
| Bản mô tả lỗi gửi người dùng | Mã lỗi chung và tên trường khi thích hợp | Không có chi tiết cấu hình, secret hay bản ghi công việc |

Ví dụ **đầu ra dự kiến** của một sự kiện quyết định quyền:

```json
{
  "event_label": "SU-KIEN-GIA-01",
  "event_type": "permission_decision",
  "actor_label": "U-A1",
  "resource_label": "T-A1",
  "operation": "edit_title",
  "decision": "ALLOW",
  "rule_label": "P-EDIT-DRAFT",
  "correlation_label": "LIEN-KET-GIA-01"
}
```

Đây là mẫu tĩnh tự soạn, không phải log thu thập. Không có bản “trước khi che” chứa giá trị secret. `E-CHE` thay phần đó bằng tên loại trường, quyết định giữ hoặc bỏ và người duyệt hợp đồng.

Ví dụ **lỗi đầu vào dự kiến** cho trường sai kiểu:

```json
{
  "error_code": "INVALID_FIELD_TYPE",
  "field": "priority"
}
```

### 6.3. Phiếu bằng chứng redaction

| Mã | Mẫu thiết kế cần đọc | Điều kiện đạt trên giấy |
| --- | --- | --- |
| `S01` | Mẫu log quyết định quyền | Có thao tác, quyết định, mã quy tắc; không có nội dung công việc hoặc giá trị bí mật |
| `S02` | Mẫu lỗi đầu vào | Có mã lỗi và tên trường; không lặp lại giá trị đầu vào |
| `S03` | Mẫu lỗi kết nối giả định | Chỉ trạng thái kỹ thuật và nhãn liên hệ được phép; không có cấu hình kết nối |
| `S04` | Mẫu cấu trúc có thuộc tính lồng | Quy tắc loại bỏ bao phủ cả trường bên trong, không chỉ trường cấp ngoài |
| `S05` | Phần quyền đọc nhật ký | Chỉ người rà soát đúng tổ chức được đọc phần nhật ký đã giảm dữ liệu |

Che một giá trị trong báo cáo không chứng minh rằng bản gốc chưa từng được ghi ở nơi khác. Vì vậy, kết luận chỉ là **hợp đồng đầu ra dự kiến không chứa loại dữ liệu bị cấm**. Không viết “đã xác nhận không có secret trong toàn bộ hệ thống”.

## 7. Phụ thuộc: danh mục, phạm vi và nguồn gốc phê duyệt

### 7.1. Phân biệt các loại hồ sơ

Trong hệ sinh thái Python, `pyproject.toml` mô tả phụ thuộc dự án và phụ thuộc tùy chọn; phụ thuộc phục vụ công cụ xây dựng thuộc phần cấu hình xây dựng. Các khai báo này không tự đóng vai trò quyết định phê duyệt của nhóm. [Nguồn: Python Packaging User Guide](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/).

Với đồ án, phân biệt:

- **Khai báo:** dự án dự định cần loại thành phần nào và trong hồ sơ nào.
- **Danh mục được chọn:** danh sách thành phần cụ thể của bản hồ sơ dự kiến, gồm cả quan hệ gián tiếp.
- **Nguồn gốc:** tài liệu liên hệ thành phần hoặc sản phẩm đóng gói với nguồn và quá trình tạo ra nó.
- **Phê duyệt:** ai đã chấp thuận đúng thành phần, nhãn bản, phạm vi dùng và căn cứ nào.

Theo SLSA, provenance là thông tin có thể xác minh để truy nguồn một sản phẩm phần mềm và cách nó được tạo ra. Có một chuỗi chữ ghi “nguồn” chưa đủ để bảo đảm nguồn ấy đã được xác minh. Hồ sơ minh họa dưới đây không phải attestation SLSA và không tuyên bố đạt cấp SLSA nào. [Nguồn: SLSA Provenance](https://slsa.dev/spec/v1.2/provenance).

### 7.2. Danh mục minh họa hoàn toàn hư cấu

**Mọi giá trị trong bảng là nhãn bịa cho bài học**, không phải tên gói, phiên bản, kho phân phối, định danh băm hoặc phiếu phê duyệt thật. Không dùng chúng làm thông tin cài đặt.

| Thành phần giả | Nhãn bản giả | Quan hệ | Phạm vi dự kiến | Nhãn hồ sơ nguồn giả | Nhãn quyết định giả |
| --- | --- | --- | --- | --- | --- |
| `GOI-GIA-A` | `BAN-GIA-A1` | Trực tiếp | Chạy: CLI, web, worker | `NGUON-GIA-A` | `DUYET-GIA-A`: đã có chữ ký duyệt trong tình huống |
| `GOI-GIA-B` | `BAN-GIA-B1` | Gián tiếp qua `GOI-GIA-A` | Chạy: CLI, web, worker | `NGUON-GIA-B` | `DUYET-GIA-B`: đã có chữ ký duyệt trong tình huống |
| `GOI-GIA-C` | `BAN-GIA-C1` | Trực tiếp phục vụ đóng gói | Chỉ lúc xây dựng | `NGUON-GIA-C` | `DUYET-GIA-C`: đã duyệt đúng phạm vi xây dựng |
| `GOI-GIA-D` | `BAN-GIA-D1` | Tùy chọn của hồ sơ web | Chạy: chỉ web | `NGUON-GIA-D` | Chưa có quyết định phê duyệt |

Bản dự kiến phát hành có cả web, vì vậy `GOI-GIA-D` đang được chọn. Không được bỏ qua dòng này chỉ vì nó là thành phần tùy chọn trong khai báo. Ngược lại, thành phần chỉ phục vụ xây dựng vẫn phải có hồ sơ quản trị riêng nhưng không được mô tả sai là thư viện chạy của CLI.

Một phiếu phê duyệt mẫu cần các trường sau, chỉ điền bằng nhãn hư cấu khi làm bài:

| Trường | Ví dụ nhãn hư cấu hoặc ý nghĩa |
| --- | --- |
| Thành phần, nhãn bản, phạm vi | `GOI-GIA-A`, `BAN-GIA-A1`, CLI + web + worker |
| Nguồn và định danh nội dung | `NGUON-GIA-A`, `NOI-DUNG-GIA-A1`; nhãn mô tả, không phải băm có thể kiểm chứng |
| Quan hệ nguồn đến sản phẩm | `HO-SO-TAO-GIA-A`; ghi nguồn đầu vào, nhãn luồng đóng gói và nhãn sản phẩm |
| Người đề nghị, người duyệt | `DE-NGHI-GIA-A`, `NGUOI-DUYET-GIA-A` |
| Lý do cần, giới hạn sử dụng | Chức năng giả định được hỗ trợ, hồ sơ nào được dùng |
| Căn cứ và trạng thái | Nhãn tài liệu đã đọc, điểm còn thiếu, đã duyệt hoặc đang chờ |
| Điều kiện xem xét lại | Đổi nhãn bản, nguồn, nội dung, phạm vi hoặc quan hệ phụ thuộc |

Giấy phép sử dụng và tình trạng duy trì có thể là các mục cần chủ phát hành ghi căn cứ. Nếu chưa có thông tin trong bộ hồ sơ học tập thì ghi **chưa cung cấp**, không gán giấy phép hay kết luận chất lượng cho một thành phần hư cấu.

### 7.3. Đối chiếu mà không cài đặt hay thu thập từ môi trường

Chỉ đọc bảng hồ sơ giả định và đối chiếu sáu câu hỏi:

1. Mỗi dòng được chọn đã có nhãn bản và phạm vi dùng rõ chưa?
2. Thành phần gián tiếp có chỉ rõ thành phần cha không?
3. Nhãn nguồn, nhãn nội dung và nhãn sản phẩm có liên hệ về cùng bản hồ sơ không?
4. Quyết định phê duyệt có khớp đúng nhãn bản và phạm vi, thay vì chỉ khớp tên thành phần không?
5. Hồ sơ web, CLI và worker có nêu rõ thành phần nào được đưa vào không?
6. Dòng chưa được duyệt đã có người xử lý và điều kiện đóng rõ chưa?

Kết luận cho bảng minh họa: **giữ cổng hồ sơ phát hành có web** vì `GOI-GIA-D` chưa có phê duyệt. Chưa đủ căn cứ để kết luận thành phần ấy có vấn đề kỹ thuật; điều được xác nhận chỉ là thiếu quyết định cần thiết. Không thay nhãn bản hay bổ sung thành phần thật để giải quyết bài trên giấy.

## 8. Tổ chức một phiên rà soát thiết kế

### 8.1. Trình tự làm việc

1. **Chốt phạm vi:** ghi tên ứng dụng giả, chức năng được xét, nhãn bản hồ sơ và những phần không được đánh giá. Không mang dữ liệu của một hệ thống thật vào phiên này.
2. **Đi theo tài sản và luồng:** mỗi mũi tên có nguồn, đích, dữ liệu được chuyển, ranh giới và chủ trách nhiệm.
3. **Đối chiếu quyền:** tính từng hàng `Q01–Q18` từ chính sách; người khác phải có thể giải thích cùng kết quả bằng cùng dữ kiện.
4. **Đối chiếu đầu vào:** tính từng hàng `I01–I20` độc lập; tách quyền truy cập khỏi tính hợp lệ dữ liệu.
5. **Đọc đầu ra giảm dữ liệu:** so hợp đồng log, lỗi và cấu trúc lồng với bảng `S01–S05`, không cần giá trị bí mật.
6. **Đối chiếu phụ thuộc:** chỉ dùng danh mục và phiếu giả được cung cấp; ghi rõ dòng thiếu căn cứ.
7. **Ghi quyết định:** mỗi điểm mở có chủ trách nhiệm, sản phẩm tài liệu cần sửa và điều kiện đánh giá lại.

Không đặt trạng thái “đạt” chỉ vì các cột đã được điền. Cần kiểm tra liên kết: một rủi ro có kiểm soát đích, kiểm soát ấy có quy tắc rõ, quy tắc ấy có hàng đối chiếu và có người duyệt hồ sơ.

### 8.2. Mẫu ghi một điểm mở

```text
Mã: PHAT-HIEN-GIA-01
Phạm vi: hồ sơ phụ thuộc của bản dự kiến có web
Quan sát tài liệu: GOI-GIA-D / BAN-GIA-D1 chưa có quyết định phê duyệt
Liên hệ: R-D1, B6, E-PHUTHUOC
Ý nghĩa: chưa đủ căn cứ chấp thuận danh mục được chọn
Ưu tiên: chặn hồ sơ phát hành
Chủ xử lý: CHU-PHATHANH-GIA
Sản phẩm cần bổ sung: phiếu quyết định khớp nhãn bản, nguồn và phạm vi web
Điều kiện đóng: người rà soát đọc lại đúng phiếu và xác nhận liên kết đầy đủ
Trạng thái: đang mở; chưa có kết luận về hành vi vận hành
```

Không viết “đã sửa” chỉ vì đã có đề xuất sửa tài liệu. Nếu điều kiện đóng còn thiếu, điểm mở vẫn mở. Cũng không dùng mức “chặn hồ sơ” để khẳng định rằng đã phát hiện sự cố bên ngoài bộ hồ sơ.

### 8.3. Cổng nghiệm thu hồ sơ

| Nhóm | Điều kiện chấp nhận trong phạm vi bài |
| --- | --- |
| Mô hình | Có tài sản, luồng, ranh giới, giả định và người chịu trách nhiệm |
| Quyền | Mọi thao tác đã nêu có quyết định; đủ tổ chức, sở hữu, trạng thái và hiệu lực; trường hợp còn lại mặc định từ chối |
| Đầu vào | Có quy tắc trường và đối tượng; thiếu, `null`, kiểu, biên và điều kiện ngày được diễn tả nhất quán |
| Secret | Không có giá trị bí mật; mẫu đầu ra và quyền đọc log khớp chính sách giảm dữ liệu |
| Phụ thuộc | Mọi thành phần được chọn, kể cả gián tiếp, có phạm vi và căn cứ duyệt khớp bản |
| Quyết định | Không còn điểm mở loại chặn; các giới hạn đánh giá được ghi nguyên vẹn |

Mức chấp nhận này chỉ là **đủ hồ sơ thiết kế theo phạm vi**. Việc kiểm thử chức năng, đánh giá vận hành hay quyết định triển khai thật không được tiến hành hoặc suy diễn từ bài này.

## Sản phẩm mẫu: biên bản rà soát đầu-cuối trên giấy

### Kịch bản và đầu vào đã chốt

Biên bản hư cấu `BIEN-BAN-GIA-R1` xét Sổ việc Mây với bản thiết kế `THIET-KE-GIA-R1`, có CLI, web và worker. Dùng nguyên dữ kiện mục 2, ngày nghiệp vụ 2030-06-01, chính sách mục 4, hợp đồng mục 5, mẫu giảm dữ liệu mục 6 và danh mục A–D ở mục 7. Không bổ sung phê duyệt cho `GOI-GIA-D`.

Luồng nghiệp vụ minh họa là `U-A1` tạo công việc với dữ liệu nền ở mục 5.1, sau đó xem xét độc lập quyền của `W-A1` đối với công việc nền có sẵn `J-A1`. Không giả định thao tác tạo việc tự tạo `J-A1`. Tất cả hàng sau là điều kiện chấp nhận do người rà soát tính từ tài liệu, không phải sự kiện đã xảy ra.

### Sản phẩm đầu ra hoàn chỉnh

**Biên bản `BIEN-BAN-GIA-R1`**

| Mục | Given: dữ kiện đã có | When: bước đối chiếu trên giấy | Then: kết quả mong đợi và căn cứ |
| --- | --- | --- | --- |
| Phạm vi | Bản R1 có CLI, API, kho dữ liệu, hàng đợi, worker và log | Đọc các luồng trong sơ đồ | Dùng `B1–B6`; tài sản và chủ trách nhiệm theo mục 2.3; không xét đăng nhập hay vận hành thật |
| Quyền tạo việc | `U-A1` hoạt động, là thành viên `ORG-A` | So ý định tạo việc của chính mình với `P-CREATE` | `ALLOW`; tổ chức, chủ và trạng thái `draft` do dịch vụ gắn, không nhận từ dữ liệu tạo việc |
| Đầu vào | Dữ liệu nền có tiêu đề hợp lệ, `priority=3`, `estimate_minutes=60`, một nhãn `writing`, hạn 2030-06-10 | Đối chiếu năm trường và quy tắc đối tượng | `ACCEPT` theo `I01`; bản ghi dự kiến giữ các trường đã duyệt và thuộc tính dịch vụ gắn; không kết luận đã lưu |
| Nhánh biên | Cùng ý định tạo việc, chỉ đổi `priority` sang chuỗi `"3"` | Đọc quy tắc kiểu của `priority` | `REJECT`; dự kiến không lưu một phần; mẫu lỗi chỉ có `INVALID_FIELD_TYPE` và tên trường `priority` |
| Quyền worker | `W-A1` được giao `J-A1`, cùng tổ chức, phạm vi còn hiệu lực | Đối chiếu `P-JOB`, không dùng quyền của người tạo việc | `ALLOW` với phần dữ liệu tối thiểu của `J-A1`; nếu hiệu lực không còn thì `DENY`, không tạo kết quả mới |
| Secret và log | Hợp đồng `S01–S05` không chứa giá trị bí mật | Đọc mẫu đầu ra và quy tắc loại bỏ ở mọi cấp thuộc tính | Giữ nhãn sự kiện, thao tác, quyết định, quy tắc và nhãn liên hệ được phép; bỏ nội dung công việc, giá trị secret và cấu hình kết nối; không tạo bản gốc nhạy cảm để so sánh |
| Phụ thuộc | A, B, C đã duyệt theo dữ kiện mục 7; D được chọn cho web nhưng chưa duyệt | So từng nhãn bản, quan hệ, nguồn và phạm vi với quyết định | D còn thiếu quyết định; liên hệ `R-D1`, `B6`, `E-PHUTHUOC`; không suy ra chất lượng kỹ thuật của D |
| Kết luận | Phần quyền và đầu vào có quy tắc; D vẫn thiếu căn cứ bắt buộc | So cổng hồ sơ ở mục 8.3 | **Chưa duyệt hồ sơ phát hành R1 có web**; giữ điểm `PHAT-HIEN-GIA-01` mở |

**Phần xử lý điểm mở của biên bản:** chủ `CHU-PHATHANH-GIA` cần bổ sung phiếu quyết định khớp `GOI-GIA-D`, `BAN-GIA-D1`, `NGUON-GIA-D` và phạm vi web, đồng thời liên kết nhãn nội dung với hồ sơ tạo sản phẩm theo mẫu mục 7.2. Điều kiện đóng là người rà soát đọc được đầy đủ liên kết và quyết định chấp thuận đúng phạm vi. Nếu quyết định không chấp thuận, không được đánh dấu điểm mở đã đóng theo hướng cho phép phát hành; cần một bản thiết kế khác và rà soát lại phạm vi thay đổi. Biên bản hiện tại không giả định quyết định tương lai.

**Giới hạn kết luận:** đây là sản phẩm rà soát tài liệu hoàn chỉnh dù kết quả là chưa duyệt. Không có cài đặt, thực thi, kết nối, thu log hoặc đánh giá một ứng dụng thật trong biên bản.

### Phân tích lựa chọn thiết kế

1. **Tách quyền khỏi dữ liệu hợp lệ:** `ALLOW` chỉ giải quyết chủ thể và phạm vi, còn `ACCEPT` giải quyết hợp đồng dữ liệu. Nhờ tách hai quyết định, nhánh `priority` sai kiểu không bị coi là hợp lệ chỉ vì người tạo có quyền.
2. **Dùng chính sách nghiệp vụ chung:** CLI và API dẫn về cùng `P-CREATE` và cùng hợp đồng. Việc gắn tổ chức, chủ và trạng thái ở dịch vụ làm rõ nguồn của các thuộc tính có thẩm quyền tại `B1–B2`.
3. **Độc lập hóa quyền worker:** `J-A1` có phạm vi và hiệu lực riêng tại `B3`; biên bản không suy từ quyền của người dùng sang quyền không giới hạn của worker.
4. **Giữ bằng chứng tối thiểu nhưng truy được căn cứ:** bảng redaction giải thích loại trường bị bỏ mà không cần giá trị gốc; danh mục gắn đúng nhãn bản và nguồn với quyết định. Vì thế thiếu phê duyệt D là lý do chặn cụ thể, không phải kết luận bảo mật chung chung.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả đối với hồ sơ | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ vẽ API và cơ sở dữ liệu, bỏ CLI, hàng đợi hoặc log | Đồng nhất sơ đồ thiết kế với một giao diện; thiếu hợp đồng tại `B1`, `B3`, `B4` | Ghi cả CLI và API về dịch vụ; thêm hàng đợi, worker, log cùng dữ liệu chuyển và chủ trách nhiệm như mục 2.3 |
| Ghi “điều phối viên được đọc” mà không ghi tổ chức | Chỉ xét tên vai trò; không giải thích được vì sao `Q04` và `Q05` khác nhau | Ghi “đang hoạt động, cùng tổ chức” trong `P-READ-ORG`; đối chiếu `Q04=ALLOW`, `Q05=DENY` từ dữ kiện tĩnh |
| Dùng một cột “hợp lệ” cho cả `DENY` và `REJECT` | Trộn quyền với lược đồ; người đọc không biết thiếu quyền hay dữ liệu sai | Tách phiếu quyền và đầu vào; ví dụ quyền tạo việc `ALLOW` nhưng chuỗi `"3"` vẫn `REJECT` theo hợp đồng |
| Mô tả `priority` là “số” hoặc coi thiếu và `null` luôn giống nhau | Hợp đồng không đủ chính xác để CLI và API cùng diễn giải | Ghi số nguyên 1–5, không boolean, không chuyển chuỗi; thiếu `labels` nhận `[]`, còn `labels=null` bị từ chối |
| Đính kèm bản log chứa giá trị secret rồi che một vài ký tự | Hiểu bằng chứng redaction là phải sao chép dữ liệu gốc; báo cáo vẫn chứa thông tin không được phép | Chỉ nêu loại trường, quyết định giữ/bỏ và mẫu đầu ra tự soạn; áp dụng quy tắc cả thuộc tính lồng, không có giá trị gốc hoặc một phần giá trị |
| Cho rằng ghi tên gói “đã duyệt” là đủ hoặc bỏ D vì là tùy chọn | Không gắn phê duyệt với bản và danh mục thực sự được chọn; cổng hồ sơ thiếu căn cứ | Đối chiếu thành phần, nhãn bản, nguồn, nội dung và phạm vi; giữ điểm chặn cho D khi bản có web chưa có phiếu khớp |
| Kết luận “ứng dụng đã an toàn” sau khi điền xong bảng | Nhầm bằng chứng thiết kế với kết quả vận hành; người duyệt có thể dựa vào kết luận vượt phạm vi | Viết “đủ/chưa đủ hồ sơ thiết kế theo bản và phạm vi”; ghi điểm mở, chủ xử lý, điều kiện đóng và giới hạn chưa đánh giá hành vi thực tế |

## Bài thực hành

Làm độc lập từng bài bằng sơ đồ và bảng trên giấy, không kết nối, cài đặt hoặc thực thi bất cứ thứ gì. Các nhãn mới dưới đây cũng hoàn toàn hư cấu. Thứ tự đi từ mô tả ranh giới, xử lý biên, hoàn thiện bằng chứng đến tổng hợp hồ sơ.

### Bài 1. Tài sản và ranh giới của một luồng hẹp

**Đầu vào:** luồng giả định gồm người dùng → bộ điều hợp CLI → dịch vụ Python → kho công việc; dịch vụ chỉ gửi nhãn sự kiện, thao tác và quyết định sang log. Tài sản là nội dung công việc, thuộc tính danh tính và nhật ký giảm dữ liệu. Dịch vụ có trách nhiệm gắn tổ chức và chủ từ hồ sơ đáng tin. Log không nhận nội dung công việc.

**Đầu ra:** một sơ đồ có đủ năm thành phần; bảng ba dòng cho ranh giới CLI–dịch vụ, dịch vụ–kho và dịch vụ–log. Mỗi dòng ghi tài sản liên quan, điều kiện bảo vệ và vai trò chịu trách nhiệm theo thiết kế. Giải thích bằng hai câu vì sao cùng máy không làm mất ranh giới tin cậy.

### Bài 2. Tính các biên vô hại của lược đồ

**Đầu vào:** hợp đồng mục 5.1, ngày nghiệp vụ 2030-06-01 và dữ liệu nền ở mục đó. Sáu ca độc lập lần lượt chỉ đổi: (a) `priority=5`; (b) `priority=6`; (c) `estimate_minutes=false`; (d) `labels=[]`; (e) `due_date="2030-05-31"`; (f) `title` gồm đúng hai dấu cách U+0020. Không áp dụng thay đổi của ca trước sang ca sau.

**Đầu ra:** bảng sáu dòng `ACCEPT` hoặc `REJECT`, kèm quy tắc quyết định từng dòng; viết mẫu lỗi dự kiến cho ca (c) chỉ có mã loại sai và tên trường. Nêu rõ bảng này có hay không đủ để quyết định quyền tạo việc.

### Bài 3. Ghép bằng chứng giảm dữ liệu và nguồn gốc

**Đầu vào:** một hợp đồng log nháp chỉ liệt kê tên trường, không có giá trị: `event_label`, `operation`, `decision`, `title`, `configuration.connection_secret`. Chính sách cho phép ba trường đầu, cấm hai trường cuối. Danh mục giả chỉ có `GOI-GIA-X / BAN-GIA-X1`, dùng lúc chạy web, nguồn `NGUON-GIA-X`, nội dung `NOI-DUNG-GIA-X1`; phiếu `DUYET-GIA-X0` lại ghi `BAN-GIA-X0`. Chưa có hồ sơ liên hệ nguồn với sản phẩm, chưa cung cấp giấy phép.

**Đầu ra:** bảng năm dòng giữ/bỏ trường; mẫu log dự kiến chỉ có nhãn hư cấu; một điểm mở phụ thuộc có chủ xử lý, tài liệu còn thiếu và điều kiện đóng. Kết luận liệu có thể duyệt dòng X từ dữ kiện hiện có hay không. Không tự gán giấy phép hoặc coi X là thành phần có lỗi kỹ thuật.

### Bài 4. Rà soát tổng hợp hồ sơ NHAP-GIA-R0

Đây là một bộ hồ sơ nháp riêng tên `NHAP-GIA-R0`, không phải thay đổi ngầm vào bộ quy tắc đích ở trên. Giữ nguyên dữ kiện người dùng và công việc của mục 2. Hồ sơ nháp có đúng năm mô tả sau:

1. Bảng quyền ghi “điều phối viên đọc công việc” nhưng không có cột tổ chức. Không có quy tắc worker.
2. Trường `priority` được mô tả là “số từ 1 đến 5”, không nói về chuỗi hoặc boolean. `due_date` chỉ ghi “dạng ngày”, không ghi ngày nhỏ nhất.
3. Hợp đồng log dự kiến giữ toàn bộ đối tượng công việc, ngoài ra chưa có bảng trường được phép. Hồ sơ không chứa dữ liệu thực tế hay giá trị secret.
4. Danh mục ghi `GOI-GIA-A` được duyệt, nhưng phiếu không ghi nhãn bản hoặc phạm vi. `GOI-GIA-B` được ghi là quan hệ gián tiếp của A và chưa có phiếu.
5. Không có kết luận cho hồ sơ web đang chọn `GOI-GIA-D`; thành phần này chưa có phê duyệt như bảng minh họa.

Yêu cầu bài nộp bằng tài liệu, không cần mã hoặc công cụ:

- Vẽ lại sơ đồ tối thiểu và đánh dấu `B1`, `B3`, `B4`, `B6`; mỗi ranh giới ghi một điều kiện bảo vệ.
- Hoàn thiện tám quyết định tĩnh: `Q02`, `Q03`, `Q04`, `Q05`, `Q07`, `Q10`, `Q14`, `Q15`. Giải thích quy tắc cho từng hàng.
- Hoàn thiện hợp đồng `priority`, `due_date`; tự đối chiếu `I07`, `I08`, `I16`, `I18`, `I19` theo hợp đồng đích.
- Soạn một mẫu log giảm dữ liệu chỉ có nhãn giả, không kèm bản gốc nhạy cảm.
- Ghi ít nhất một điểm mở cho quyền, một cho đầu vào, một cho log và một cho phụ thuộc. Mỗi điểm có chủ xử lý và điều kiện đóng.
- Kết luận hồ sơ có thể được duyệt hay chưa, chỉ trong phạm vi thiết kế trên giấy.

Không cộng dồn các ca đầu vào; mỗi hàng dùng lại dữ liệu nền. Không tự tìm gói thay thế, tự thêm dữ liệu người dùng hay tra thông tin về một ứng dụng thật.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

### Bài 1

Sơ đồ đủ là người dùng → bộ điều hợp CLI → dịch vụ Python → kho công việc, kèm nhánh dịch vụ → log. Ba dòng bảng có thể viết:

| Ranh giới | Tài sản và điều kiện bảo vệ | Chủ trách nhiệm thiết kế |
| --- | --- | --- |
| CLI–dịch vụ | Thuộc tính danh tính và nội dung tạo việc; hợp đồng đầu vào chung, tổ chức/chủ từ hồ sơ đáng tin | Chủ dịch vụ nghiệp vụ |
| Dịch vụ–kho | Nội dung công việc và thuộc tính tổ chức/chủ; chỉ ghi trường đã duyệt sau quyết định quyền | Chủ dữ liệu nghiệp vụ |
| Dịch vụ–log | Nhật ký giảm dữ liệu; chỉ ba trường được phép, không nhận nội dung công việc | Chủ quan sát hệ thống |

Ranh giới là thay đổi quyền kiểm soát và giả định tin cậy chứ không chỉ vị trí máy. CLI, bộ ghi dữ liệu và nơi nhận log vẫn có trách nhiệm, quyền và hợp đồng khác nhau khi cùng máy.

### Bài 2

| Ca | Kỳ vọng | Giải thích |
| --- | --- | --- |
| (a) | `ACCEPT` | 5 là số nguyên đúng cận trên của `priority` |
| (b) | `REJECT` | 6 vượt cận trên, không tự thay bằng 5 |
| (c) | `REJECT` | Boolean không được nhận cho `estimate_minutes` |
| (d) | `ACCEPT` | Mảng nhãn rỗng đúng giới hạn 0–3 |
| (e) | `REJECT` | Ngày có thật nhưng trước ngày nghiệp vụ đã chốt |
| (f) | `REJECT` | Sau bỏ khoảng trắng U+0020 ở hai đầu, độ dài tiêu đề bằng 0 |

Mẫu lỗi dự kiến cho (c): `{"error_code": "INVALID_FIELD_TYPE", "field": "estimate_minutes"}`. Không kèm giá trị đầu vào vì hợp đồng lỗi chỉ cho phép mã và tên trường. Bảng này không quyết định quyền: còn cần danh tính, vai trò, tổ chức và quy tắc `P-CREATE`.

### Bài 3

| Trường trong hợp đồng nháp | Quyết định và lý do |
| --- | --- |
| `event_label` | Giữ: nhãn sự kiện thuộc danh sách cho phép |
| `operation` | Giữ: cho biết thao tác được xét |
| `decision` | Giữ: giải thích kết quả chính sách |
| `title` | Bỏ: nội dung công việc không thuộc hợp đồng log |
| `configuration.connection_secret` | Bỏ: thuộc tính lồng chứa loại dữ liệu bị cấm; không cần và không ghi giá trị |

Mẫu đầu ra tự soạn: `{"event_label": "SU-KIEN-GIA-X", "operation": "create_task", "decision": "ALLOW"}`. Mẫu chỉ minh họa ba trường được phép, không chứng minh có thao tác thật.

Điểm mở `MO-GIA-X`: chưa đủ căn cứ phê duyệt X vì nhãn bản của phiếu không khớp và thiếu liên kết nguồn–sản phẩm. Chủ `CHU-PHATHANH-GIA-X` cần phiếu khớp X/X1, phạm vi web, nguồn, nội dung và hồ sơ tạo sản phẩm; giấy phép ghi **chưa cung cấp** và cần căn cứ quản trị tương ứng trước khi kết luận. Chỉ đóng sau khi người rà soát đọc được liên kết đầy đủ và quyết định đúng phạm vi. Hiện **chưa duyệt dòng X**; sai khác hồ sơ không phải bằng chứng lỗi kỹ thuật của thành phần.

### Bài 4

**Quyền:** kết quả theo thứ tự tám ca là `ALLOW`, `DENY`, `ALLOW`, `DENY`, `DENY`, `DENY`, `ALLOW`, `DENY`. Điều phối viên được đọc `T-A2` do cùng `ORG-A`, không được đọc `T-B1`; người rà soát không có quyền nội dung; worker cần quan hệ được giao công việc nền. Bảng nháp không đủ để tự suy ra các giới hạn này, nên phải cập nhật chính sách và liên kết hồ sơ trước khi đóng điểm mở.

**Đầu vào:** năm ca theo thứ tự là `REJECT`, `REJECT`, `REJECT`, `ACCEPT`, `ACCEPT`. Chuỗi và boolean không phải kiểu được nhận cho `priority`; ngày không tồn tại bị từ chối; ngày đúng cận dưới và `null` được xử lý như hợp đồng đã định. Đáp án là kỳ vọng từ lược đồ, không phải kết quả chạy bộ xác thực dữ liệu.

**Log:** có thể dùng mẫu ở mục 6.2 nhưng phải ghi rằng đó là đầu ra thiết kế tự soạn. Loại bỏ toàn bộ nội dung công việc khỏi log quyết định quyền; chỉ giữ nhãn và dữ kiện đã được phép. Thiếu giá trị thực tế trong hồ sơ không có nghĩa là đã chứng minh mọi nơi ghi log đều thực hiện đúng.

**Phụ thuộc:** tên thành phần đơn lẻ không đủ để duyệt một nhãn bản cụ thể. Bổ sung liên kết nhãn bản, nguồn, nội dung, phạm vi và người duyệt cho A; bổ sung phiếu cho B; D đang được chọn cho web nhưng chưa được duyệt nên vẫn là điểm chặn. Không gán kết luận kỹ thuật cho những thành phần hư cấu.

**Kết luận mẫu:** “`NHAP-GIA-R0` chưa đủ điều kiện duyệt hồ sơ phát hành. Cần làm rõ phạm vi quyền theo tổ chức và worker, hoàn thiện kiểu và ngày ở hợp đồng đầu vào, thay hợp đồng log toàn đối tượng bằng danh sách trường được phép, và hoàn tất liên kết phê duyệt thành phần. Rà soát này chỉ dùng tài liệu giả định; chưa đánh giá hành vi của một ứng dụng đang vận hành.”

Để đủ sản phẩm Bài 4, có thể kèm bảng điểm mở tối thiểu sau. Mỗi dòng cần được đọc lại khi nhận tài liệu bổ sung, không tự đóng chỉ vì đã phân công.

| Điểm mở | Chủ xử lý giả định | Sản phẩm và điều kiện đóng |
| --- | --- | --- |
| Quyền thiếu tổ chức và worker | `CHU-QUYEN-GIA` | Chính sách có phạm vi tổ chức, quan hệ giao việc, hiệu lực; tám hàng quyền có căn cứ khớp; sơ đồ ghi `B1`, `B3` với hợp đồng tương ứng |
| Đầu vào thiếu kiểu/ngày | `CHU-HOPDONG-GIA` | `priority` là số nguyên 1–5, không chuỗi/boolean; `due_date` đúng lịch, từ 2030-06-01, thiếu hoặc `null` được nhận; năm hàng khớp hợp đồng |
| Log dự kiến giữ toàn đối tượng | `CHU-LOG-GIA` | Có danh sách trường được phép, mẫu tự soạn chỉ chứa nhãn, quy tắc thuộc tính lồng; `B4` chỉ chuyển dữ liệu giảm thiểu |
| Phê duyệt A, B, D thiếu căn cứ | `CHU-PHATHANH-GIA` | A khớp bản/phạm vi; B có phiếu riêng và quan hệ cha; D có quyết định khớp; `B6` liên hệ nguồn–nội dung–sản phẩm với phê duyệt |

Sơ đồ có thể dùng các thành phần ở mục 2.3; tại `B1` ghi hợp đồng chung, `B3` ghi phạm vi worker, `B4` ghi danh sách trường log, `B6` ghi liên kết phê duyệt đúng bản. Mẫu log giảm dữ liệu ở mục 6.2 đáp ứng phần sản phẩm khi ghi rõ đây là mẫu tĩnh tự soạn; không cần một bản dữ liệu gốc để che.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ranh giới tin cậy không nhất thiết là một đường mạng?
2. Xác thực đã xác nhận danh tính có đủ để kết luận `ALLOW` không? Còn cần những thuộc tính nào trong tình huống này?
3. `ALLOW` và `ACCEPT` giải quyết hai câu hỏi khác nhau như thế nào?
4. Vì sao thiếu `labels` được nhận nhưng `labels=null` không được nhận theo hợp đồng của bài?
5. Một mẫu log tự soạn đã bỏ secret cho phép kết luận đến đâu, và không cho phép kết luận điều gì?
6. Vì sao một thành phần tùy chọn hoặc gián tiếp vẫn cần xuất hiện trong danh mục được chọn, và khi nào cần xem xét lại phê duyệt?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Ranh giới xuất hiện khi chủ thể kiểm soát, quyền hoặc giả định tin cậy thay đổi. Các thành phần cùng máy vẫn cần hợp đồng riêng vì không có cùng nhiệm vụ và quyền truy cập dữ liệu.
2. Chưa đủ: cần thao tác, tài nguyên, vai trò, tổ chức, quan hệ sở hữu, trạng thái và hiệu lực theo quy tắc liên quan. Worker còn cần quan hệ được giao công việc; danh tính hợp lệ không tự cấp quyền nghiệp vụ.
3. `ALLOW` là kết quả chính sách về chủ thể được làm gì trên tài nguyên nào; `ACCEPT` là kết quả dữ liệu đáp ứng hợp đồng. Một người có quyền vẫn có thể đưa dữ liệu sai kiểu nên cần cả hai lớp căn cứ độc lập.
4. Hợp đồng quy định mặc định mảng rỗng khi trường bị thiếu; `null` là giá trị hiện diện nhưng không phải mảng. Không tự chuyển `null` thành mặc định vì sẽ làm mất ý nghĩa quy tắc đã chốt.
5. Chỉ kết luận mẫu đầu ra dự kiến khớp hợp đồng giảm dữ liệu đã đọc. Không suy ra toàn bộ hệ thống chưa từng ghi secret hoặc mọi nơi đều tuân thủ, vì không có bằng chứng hành vi vận hành.
6. Tùy chọn vẫn được quản trị khi hồ sơ đang xét chọn nó; gián tiếp vẫn thuộc danh mục dù không do dự án khai báo trực tiếp. Đổi nhãn bản, nguồn, nội dung, phạm vi hoặc quan hệ phụ thuộc đều có thể làm căn cứ cũ không còn khớp nên cần xem xét lại.

</details>

## Checklist nghiệm thu

- [ ] Ghi tên ứng dụng hư cấu, nhãn bản thiết kế, chức năng trong/ngoài phạm vi và giới hạn chỉ rà soát trên giấy.
- [ ] Mỗi tài sản có điều kiện bảo vệ và chủ trách nhiệm; các luồng có nguồn, đích, dữ liệu và ranh giới `B1–B6` tương ứng.
- [ ] CLI, API và worker có hợp đồng rõ; quyền worker gắn việc được giao và hiệu lực, không kế thừa quyền vô hạn.
- [ ] Phiếu quyền có đủ cả `ALLOW` và `DENY`, chỉ ra tổ chức, sở hữu, trạng thái và quy tắc mặc định từ chối khi cần.
- [ ] Hợp đồng đầu vào ghi kiểu, giới hạn, chuẩn hóa, thiếu, `null`, trường ngoài lược đồ và các thuộc tính do dịch vụ gắn.
- [ ] Mỗi hàng dữ liệu biên được tính độc lập từ dữ liệu nền, phân biệt `REJECT` với `DENY` và không đổi ngày nghiệp vụ giả định.
- [ ] Mẫu log/lỗi và bảng redaction chỉ chứa nhãn giả; không có giá trị secret, một phần giá trị, nội dung công việc hoặc cấu hình kết nối, kể cả trong thuộc tính lồng.
- [ ] Danh mục chứa cả trực tiếp, gián tiếp và tùy chọn đang chọn, phân biệt phạm vi lúc xây dựng với lúc chạy CLI/web/worker.
- [ ] Mỗi quyết định phụ thuộc khớp thành phần, nhãn bản, nguồn, nội dung và phạm vi; phần chưa cung cấp được ghi rõ, không tự điền phê duyệt.
- [ ] Mỗi điểm mở có chủ xử lý, sản phẩm cần bổ sung và điều kiện đóng; kết luận chặn hồ sơ có web khi D vẫn chưa được duyệt.
- [ ] Kết luận nêu đúng bản hồ sơ, không tuyên bố đã quan sát, kiểm thử hoặc chứng nhận an toàn cho ứng dụng thật.

## 9. Giữ hồ sơ có ích khi đồ án thay đổi

Một bản rà soát có ích phải đi cùng một nhãn bản thiết kế. Khi thêm vai trò, thêm thao tác, thay cấu trúc dữ liệu, bổ sung worker hoặc đổi danh mục đóng gói, cập nhật đúng phần liên quan rồi rà lại các liên kết từ tài sản đến điều kiện chấp nhận. Không dùng bản kết luận cũ cho phạm vi mới chỉ vì tên ứng dụng không đổi.

Các đầu ra quan trọng nhất của bài không phải số dòng checklist, mà là năm liên kết có thể giải thích:

1. **Tài sản → ranh giới:** dữ liệu nào cần giữ riêng khi đi qua đâu.
2. **Chủ thể → quyết định:** quy tắc nào làm một thao tác được phép hoặc bị từ chối.
3. **Đầu vào → ý nghĩa:** dữ liệu được nhận theo kiểu và quy tắc nào.
4. **Secret → đầu ra giảm dữ liệu:** trường nào tuyệt đối không thuộc hồ sơ quan sát.
5. **Thành phần → phê duyệt:** bản nào được chọn, từ đâu và ai chấp thuận đúng phạm vi.

Khi một liên kết chưa có căn cứ, ghi rõ điểm mở thay vì điền một kết luận lạc quan. Đó là giá trị cốt lõi của rà soát bảo mật thiết kế trong đồ án ứng dụng Python.

## Tài liệu tham khảo

- [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html): tra bốn câu hỏi nền tảng, mô hình hệ thống và việc cập nhật mô hình khi thiết kế thay đổi.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): tra quyền tối thiểu, mặc định từ chối và các thuộc tính cần xét khi mô tả quyết định quyền.
- [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html): tra kiểu/cấu trúc, ý nghĩa nghiệp vụ, giới hạn và phân biệt dữ liệu hợp lệ với quyền truy cập.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): tra chủ sở hữu, mục đích, quyền sử dụng và vòng đời secret; bài chỉ dùng khái niệm để rà soát hồ sơ.
- [OWASP Logging Cheat Sheet: Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude): tra nhóm dữ liệu không nên ghi trực tiếp và đối chiếu hợp đồng đầu ra giảm dữ liệu.
- [Python Packaging User Guide: Writing your pyproject.toml](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/): tra cách phân biệt khai báo phụ thuộc dự án, tùy chọn và công cụ xây dựng, không phải nguồn quyết định phê duyệt nội bộ.
- [SLSA v1.2: Provenance](https://slsa.dev/spec/v1.2/provenance): tra ý nghĩa thông tin truy nguồn sản phẩm phần mềm; các nhãn hư cấu trong bài không phải bằng chứng provenance đã xác minh.
