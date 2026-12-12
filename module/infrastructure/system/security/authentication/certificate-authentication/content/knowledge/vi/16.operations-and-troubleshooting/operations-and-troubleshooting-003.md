# Đồng bộ thời gian và chuẩn bị vận hành khi chứng chỉ sắp hết hạn

Xác minh chứng chỉ số phụ thuộc vào thời gian hiện tại. Một chứng chỉ chỉ hợp lệ trong khoảng `Not Before` đến `Not After`; nếu đồng hồ của máy xác minh chạy nhanh hoặc chậm đáng kể, chứng chỉ có thể bị đánh giá là chưa có hiệu lực hoặc đã hết hạn dù dữ liệu chứng chỉ không thay đổi. Thời gian sai cũng ảnh hưởng đến kiểm tra CRL/OCSP, xác thực TLS, dấu thời gian, nhật ký điều tra và việc phối hợp gia hạn.

Vì vậy, quản lý vòng đời chứng chỉ cần kết hợp hai năng lực vận hành: duy trì thời gian đáng tin cậy trên các hệ thống và chuẩn bị thay thế chứng chỉ trước khi hết hạn. Đồng bộ thời gian chính xác giúp các quyết định xác minh nhất quán; kế hoạch gia hạn có owner, thời hạn dự phòng và kiểm tra sau triển khai giúp tránh gián đoạn dịch vụ.

Bài học tập trung vào vận hành bảo mật chứng chỉ ở mức tổng quát, độc lập với ngôn ngữ lập trình, thư viện, hệ điều hành hoặc nền tảng triển khai.

## Vì sao thời gian chính xác quan trọng với chứng chỉ?

Chứng chỉ X.509 chứa khoảng hiệu lực. Bên xác minh so sánh thời gian hiện tại với hai mốc này và áp dụng chính sách thời gian của mình. Nếu đồng hồ không chính xác, một chứng chỉ hợp lệ có thể bị từ chối hoặc một chứng chỉ đã hết hạn có thể bị chấp nhận trong một khoảng thời gian ngoài dự kiến.

Thời gian còn ảnh hưởng đến các thành phần khác của PKI:

- **CRL:** `thisUpdate` và `nextUpdate` giúp xác định độ mới của danh sách thu hồi.
- **OCSP:** các mốc như `producedAt`, `thisUpdate`, `nextUpdate` và `revocationTime` cần được đánh giá nhất quán.
- **TLS:** thời điểm xác minh chứng chỉ và các thông điệp bắt tay phụ thuộc vào đồng hồ của các bên.
- **Timestamp:** dấu thời gian được dùng để đánh giá thời điểm ký hoặc thời điểm một sự kiện xảy ra.
- **Audit log:** đồng hồ lệch giữa CA, RA, gateway và ứng dụng làm sai thứ tự sự kiện khi điều tra.
- **Gia hạn:** lịch cảnh báo và quyết định chứng chỉ còn bao nhiêu thời gian phụ thuộc vào đồng hồ hiện tại.

Một hệ thống có thể có chứng chỉ, chuỗi CA và khóa hoàn toàn đúng nhưng vẫn gặp lỗi xác thực nếu thời gian bị lệch. Ngược lại, đồng hồ chính xác không làm chứng chỉ hết hạn trở nên hợp lệ; nó chỉ giúp hệ thống đánh giá đúng trạng thái theo dữ liệu và chính sách.

## Khoảng hiệu lực của chứng chỉ

Hai trường thời gian cơ bản trong chứng chỉ là:

- `Not Before`: thời điểm bắt đầu hiệu lực.
- `Not After`: thời điểm kết thúc hiệu lực.

Về nguyên tắc, thời gian xác minh phải nằm trong khoảng hiệu lực do chứng chỉ quy định. Có thể biểu diễn điều kiện cơ bản như sau:

```text
not_before <= current_time <= not_after
```

Đây là cách mô tả logic đơn giản; bộ xác minh thực tế phải tuân theo quy tắc chuẩn, độ chính xác biểu diễn thời gian và chính sách áp dụng. Thời gian trong chứng chỉ được biểu diễn theo định dạng chuẩn của X.509, không phụ thuộc múi giờ hiển thị trên giao diện người dùng.

| Tình trạng thời gian | Kết quả có thể gặp | Hướng kiểm tra |
|---|---|---|
| Đồng hồ đúng và nằm trong khoảng hiệu lực | Chứng chỉ vượt qua kiểm tra thời hạn | Tiếp tục kiểm tra chuỗi, mục đích, tên và trạng thái thu hồi |
| Đồng hồ chạy chậm trước `Not Before` | Chứng chỉ bị báo chưa có hiệu lực | Kiểm tra đồng hồ verifier và thời điểm bắt đầu hiệu lực |
| Đồng hồ chạy nhanh sau `Not After` | Chứng chỉ bị báo hết hạn sớm | Kiểm tra clock skew và nguồn thời gian |
| Đồng hồ chạy chậm khiến thời gian vẫn trước `Not After` sau khi chứng chỉ đã hết hạn thật | Có nguy cơ chấp nhận chứng chỉ ngoài thời hạn | Sửa nguồn thời gian và xác minh lại trạng thái |
| Đồng hồ nhảy lùi hoặc tiến đột ngột | Log, cache và quyết định xác minh có thể không nhất quán | Kiểm tra sự kiện đồng bộ, nguồn thời gian và thay đổi hệ thống |

Không nên khắc phục lỗi thời hạn bằng cách kéo dài thời hạn chấp nhận trong ứng dụng hoặc bỏ qua kiểm tra `Not Before`/`Not After`. Cần xác định đồng hồ nào sai và sửa nguồn gốc của sai lệch.

## UTC, múi giờ và các khái niệm thời gian

Các hệ thống trong một tổ chức có thể hiển thị thời gian theo múi giờ địa phương khác nhau. Để so sánh và phối hợp, nên lưu trữ và trao đổi thời điểm theo UTC, đồng thời chỉ chuyển sang múi giờ địa phương khi hiển thị cho người vận hành.

Phân biệt một số khái niệm:

- **UTC:** chuẩn thời gian tham chiếu dùng để ghi nhận thời điểm nhất quán giữa các hệ thống.
- **Múi giờ địa phương:** quy tắc hiển thị thời gian cho người dùng; không nên dùng làm cơ sở lưu trữ thời điểm sự kiện phân tán.
- **Clock offset/skew:** độ lệch giữa đồng hồ của hệ thống và nguồn thời gian tham chiếu tại một thời điểm.
- **Clock drift:** tốc độ đồng hồ lệch dần theo thời gian do đặc tính bộ dao động và môi trường.
- **Monotonic clock:** đồng hồ chỉ dùng để đo khoảng thời gian trôi qua, không nhất thiết biểu diễn ngày giờ thực; hữu ích cho timeout và duration.
- **Wall clock/realtime clock:** đồng hồ biểu diễn ngày giờ thực, được dùng khi so sánh với `Not Before`, `Not After` và timestamp.

Kiểm tra hiệu lực chứng chỉ cần thời gian thực đáng tin cậy. Đo thời gian timeout hoặc thời lượng một thao tác nên dùng đồng hồ monotonic khi môi trường hỗ trợ, vì wall clock có thể được điều chỉnh. Không nên trộn thời điểm UTC với chuỗi ngày giờ địa phương không có thông tin múi giờ.

### Ví dụ về lỗi múi giờ

Một chứng chỉ hết hạn tại `2026-12-12T10:00:00Z`. Một dashboard hiển thị theo múi giờ UTC+7 sẽ hiển thị `17:00` cùng ngày. Nếu người vận hành đọc `17:00` như UTC, họ có thể lên lịch thay thế muộn hơn bảy giờ. Lịch vận hành nên ghi rõ múi giờ hoặc dùng ISO 8601 có hậu tố `Z` cho UTC.

Ví dụ này cũng cho thấy không nên so sánh chuỗi ngày giờ theo định dạng hiển thị. Hệ thống cần parse thời điểm thành giá trị thời gian chuẩn, so sánh theo UTC và ghi rõ cách hiển thị.

## Đồng bộ thời gian trong hệ thống phân tán

Một tổ chức thường có nhiều thành phần tham gia xác thực: máy trạm, máy chủ, CA, RA, OCSP responder, proxy, gateway, thiết bị mạng, thiết bị đầu cuối và dịch vụ đối tác. Nếu mỗi thành phần dùng nguồn thời gian khác nhau hoặc không được giám sát, một yêu cầu có thể được chấp nhận ở nơi này nhưng bị từ chối ở nơi khác.

Các giao thức và cơ chế đồng bộ thường gặp gồm:

- **NTP:** đồng bộ đồng hồ qua mạng từ các nguồn thời gian tham chiếu.
- **NTS (Network Time Security):** bổ sung xác thực và bảo vệ trao đổi cho NTP trong các môi trường hỗ trợ.
- **PTP (Precision Time Protocol):** cung cấp đồng bộ thời gian chính xác hơn trong một số mạng và môi trường chuyên biệt.
- **Nguồn thời gian nội bộ:** máy chủ thời gian được quản lý tập trung, đồng bộ với nguồn tham chiếu bên ngoài hoặc nguồn chuẩn được tổ chức phê duyệt.

Lựa chọn cơ chế phụ thuộc yêu cầu độ chính xác, kiến trúc mạng và mức rủi ro. Dù sử dụng cơ chế nào, cần biết hệ thống đang đồng bộ từ đâu, nguồn đó được tin cậy ra sao, có bao nhiêu nguồn độc lập và cách phát hiện nguồn thời gian bất thường.

### Thiết kế nguồn thời gian

Một thiết kế có thể sử dụng các nguồn tham chiếu độc lập, các máy chủ thời gian nội bộ và các máy khách đồng bộ theo chính sách. Các hệ thống quan trọng nên có phương án dự phòng khi một nguồn không sẵn sàng.

```mermaid
flowchart TD
    A[Nguồn thời gian tham chiếu được phê duyệt] --> B[Máy chủ thời gian nội bộ chính]
    A --> C[Máy chủ thời gian nội bộ dự phòng]
    B --> D[CA / RA / OCSP]
    B --> E[Gateway / dịch vụ xác thực]
    C --> F[Thiết bị và hệ thống dự phòng]
    D --> G[Giám sát offset, drift và trạng thái đồng bộ]
    E --> G
    F --> G
    G --> H[Cảnh báo và quy trình xử lý sai lệch]
```

Sơ đồ là mô hình logic; không bắt buộc mọi thiết bị phải đồng bộ trực tiếp với nguồn bên ngoài. Có thể dùng phân cấp nguồn thời gian để giảm tải và kiểm soát mạng. Điều quan trọng là mọi hệ thống quan trọng có đường đồng bộ được quản lý và có thể quan sát.

### Bảo vệ nguồn thời gian

Nếu kẻ tấn công có thể làm sai lệch đồng hồ, họ có thể gây lỗi xác minh, làm rối nhật ký hoặc tạo điều kiện để một chứng chỉ bị đánh giá sai thời hạn. Nguồn thời gian vì vậy là một thành phần hạ tầng cần được bảo vệ.

Các biện pháp nên cân nhắc:

- Chỉ cho phép đồng bộ từ nguồn thời gian đã được phê duyệt.
- Xác thực hoặc bảo vệ trao đổi thời gian khi giao thức và môi trường hỗ trợ.
- Giới hạn ai được thay đổi cấu hình nguồn thời gian và quyền quản trị đồng hồ.
- Giám sát offset, drift, trạng thái đồng bộ và thay đổi nguồn.
- Dùng nguồn dự phòng độc lập và cảnh báo khi các nguồn bất đồng đáng kể.
- Bảo vệ mạng quản trị và hệ thống thời gian khỏi truy cập trái phép.
- Ghi nhận thay đổi cấu hình và sự kiện đồng bộ để phục vụ điều tra.

Không nên chấp nhận một nguồn thời gian chỉ vì nó phản hồi nhanh. Cần đánh giá danh tính nguồn, tính toàn vẹn, mức độ độc lập và độ tin cậy của đường truyền. Nếu các nguồn tham chiếu bất đồng, hệ thống cần có chính sách chọn nguồn và cảnh báo thay vì âm thầm tin một giá trị bất thường.

## Theo dõi clock skew và drift

Đồng bộ thời gian không chỉ là trạng thái “đang chạy”. Cần đo độ lệch giữa đồng hồ hệ thống và tham chiếu, theo dõi xu hướng drift và phát hiện các lần nhảy thời gian. Ngưỡng cảnh báo nên dựa trên yêu cầu xác minh chứng chỉ, giao thức, độ chính xác của nguồn và mức độ quan trọng của hệ thống.

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa | Khi nào cần cảnh báo |
|---|---|---|
| Offset | Độ lệch hiện tại so với nguồn tham chiếu | Vượt ngưỡng được phê duyệt |
| Drift | Xu hướng lệch tăng hoặc giảm theo thời gian | Tăng liên tục dù trạng thái đồng bộ báo thành công |
| Sync status | Hệ thống có đang đồng bộ với nguồn hợp lệ không | Mất đồng bộ hoặc chuyển sang nguồn không được phê duyệt |
| Source identity | Nguồn thời gian đang được sử dụng | Thay đổi ngoài kế hoạch hoặc nguồn không xác minh được |
| Clock step | Đồng hồ bị nhảy tiến/lùi thay vì điều chỉnh dần | Có thể ảnh hưởng log, phiên, timeout và kiểm tra thời hạn |
| Last successful sync | Thời điểm đồng bộ thành công gần nhất | Quá lâu so với chính sách |

Ngưỡng cho phép không nên đặt tùy tiện. Một hệ thống có thể chấp nhận offset nhỏ nhưng một dịch vụ xác minh nhạy cảm cần giới hạn chặt hơn. Cần kiểm tra cách thư viện hoặc thiết bị xử lý sai lệch thời gian và không giả định mọi bộ xác minh đều có cùng mức dung sai.

### Thời gian dự phòng khi mất nguồn

Khi mất kết nối đến nguồn thời gian, một thiết bị có thể tiếp tục chạy bằng đồng hồ nội bộ hoặc RTC. Sai lệch có thể tăng dần trong thời gian holdover. Chính sách cần quy định thời gian tối đa được phép hoạt động không đồng bộ, cách cảnh báo và hành vi khi vượt giới hạn.

Với hệ thống quan trọng, nên có nguồn dự phòng hoặc quy trình vận hành để khôi phục đồng bộ. Không nên tắt cảnh báo chỉ vì hệ thống vẫn hiển thị một ngày giờ có vẻ hợp lý; cần biết giá trị đó còn được tham chiếu từ nguồn đáng tin cậy hay không.

## Tác động của thời gian sai đến xử lý sự cố chứng chỉ

Khi chứng chỉ bị báo lỗi, kiểm tra thời gian là một bước chẩn đoán quan trọng. Tuy nhiên, phải so sánh thời gian trên hệ thống xác minh với một nguồn độc lập đáng tin cậy trước khi kết luận chứng chỉ có vấn đề.

| Triệu chứng | Nguyên nhân thời gian có thể có | Cách xác minh |
|---|---|---|
| `certificate is not yet valid` | Đồng hồ verifier chạy chậm hoặc chứng chỉ có `Not Before` ở tương lai | So sánh UTC trên verifier với nguồn chuẩn; kiểm tra `Not Before` |
| `certificate has expired` bất ngờ | Đồng hồ chạy nhanh hoặc chứng chỉ thực sự hết hạn | Kiểm tra UTC, `Not After`, nguồn đồng bộ và lịch cấp phát |
| OCSP response bị xem là quá cũ | Đồng hồ verifier chạy nhanh hoặc responder phát hành dữ liệu cũ | Kiểm tra `producedAt`, `thisUpdate`, `nextUpdate` và clock offset |
| CRL bị xem là chưa có hiệu lực hoặc hết hạn | Thời gian verifier sai hoặc CRL không được cập nhật | Kiểm tra chữ ký, issuer, `thisUpdate`, `nextUpdate` và thời gian hệ thống |
| Log sự kiện sai thứ tự giữa các dịch vụ | Đồng hồ các thành phần lệch nhau | Đối chiếu timestamp UTC, offset và nguồn thời gian của từng hệ thống |
| Cảnh báo hết hạn đến quá muộn hoặc quá sớm | Job lập lịch dùng đồng hồ sai hoặc múi giờ nhầm | Kiểm tra scheduler, UTC và thời điểm `Not After` |

Nếu đồng hồ đúng nhưng chứng chỉ thực sự hết hạn, cần thực hiện gia hạn hoặc thay thế. Không dùng điều chỉnh đồng hồ để kéo dài hiệu lực chứng chỉ. Nếu đồng hồ sai, sửa đồng bộ trước, sau đó chạy lại xác minh và ghi nhận nguyên nhân gốc.

## Lập kế hoạch gia hạn trước khi chứng chỉ hết hạn

Gia hạn cần bắt đầu đủ sớm để có thời gian xác minh yêu cầu, phê duyệt, phát hành chứng chỉ mới, triển khai trên mọi điểm sử dụng và xử lý lỗi. Thời gian dự phòng phụ thuộc mức độ quan trọng của dịch vụ, số lượng endpoint, quy trình CA, thời gian phê duyệt và khả năng tự động hóa.

Một kế hoạch gia hạn nên xác định:

- Chứng chỉ và phiên bản đang hoạt động, fingerprint/serial, issuer và `Not After`.
- Dịch vụ, endpoint, thiết bị, môi trường và đối tác đang sử dụng chứng chỉ.
- Owner nghiệp vụ, owner kỹ thuật, nhóm PKI và người dự phòng.
- CA hoặc quy trình đăng ký, yêu cầu thẩm tra và phê duyệt.
- SAN/Subject, Key Usage, EKU, thuật toán, độ mạnh khóa và thời hạn cần có.
- Việc tạo khóa mới hay tiếp tục dùng khóa hiện tại theo chính sách.
- Thời gian phát hành, cửa sổ thay đổi, kế hoạch triển khai và phương án khôi phục.
- Người xác nhận sau triển khai và bằng chứng đóng công việc.

Không nên đợi đến ngày cuối mới bắt đầu. Một lịch cảnh báo tham khảo có thể gồm 90, 60, 30, 14, 7 và 1 ngày trước `Not After`. Đây chỉ là ví dụ; tổ chức cần điều chỉnh theo thời gian xử lý và mức rủi ro. Chứng chỉ tự động gia hạn vẫn cần giám sát kết quả và cảnh báo khi quy trình thất bại.

### Xác định ngưỡng gia hạn theo rủi ro

Không phải mọi chứng chỉ đều cần cùng một lịch. Một chứng chỉ cho dịch vụ quan trọng có nhiều endpoint, phụ thuộc đối tác và cần phê duyệt thủ công nên có thời gian chuẩn bị dài. Một chứng chỉ nội bộ được tự động cấp và triển khai có thể dùng chu kỳ ngắn hơn, nếu đã có giám sát và phương án rollback.

| Yếu tố | Tác động đến lịch chuẩn bị |
|---|---|
| Mức độ quan trọng của dịch vụ | Dịch vụ quan trọng cần khoảng dự phòng và escalation dài hơn |
| Số lượng endpoint | Nhiều điểm sử dụng làm tăng thời gian triển khai và xác minh |
| Thời gian CA/RA xử lý | Quy trình phê duyệt hoặc thẩm tra lâu cần khởi động sớm |
| Phụ thuộc đối tác | Cần thêm thời gian phối hợp và xác nhận hai phía |
| Tự động hóa | Có thể giảm thời gian thao tác nhưng vẫn cần kiểm tra lỗi và cảnh báo |
| Thay đổi khóa hoặc định danh | Có thể cần kiểm thử tương thích và cập nhật trust/authorization |
| Cửa sổ thay đổi | Hệ thống khó triển khai ngoài giờ hoặc chỉ theo lịch cần buffer lớn hơn |

### Gia hạn tự động và trách nhiệm con người

Tự động hóa có thể tạo yêu cầu, hoàn tất challenge, nhận chứng chỉ và triển khai. Tuy nhiên, tự động hóa không loại bỏ trách nhiệm owner. Cần giám sát:

- Lần chạy gia hạn gần nhất và lần chạy tiếp theo.
- Kết quả yêu cầu cấp phát, thẩm tra và phát hành.
- Thời điểm chứng chỉ mới được lưu và triển khai.
- Số endpoint đã cập nhật và số endpoint còn dùng chứng chỉ cũ.
- Cảnh báo khi challenge thất bại, quyền đăng ký hết hạn hoặc CA không sẵn sàng.
- Bằng chứng kiểm tra sau gia hạn và trạng thái công việc.

Nếu dùng giao thức cấp phát tự động như ACME, cần quản lý quyền kiểm soát challenge, tài khoản đăng ký, phạm vi tên được phép và bảo vệ khóa. Không nên coi việc CA tự động cấp chứng chỉ là bằng chứng rằng chứng chỉ đã được triển khai thành công trên mọi endpoint.

## Quy trình gia hạn và triển khai có kiểm soát

Một luồng gia hạn tham khảo:

```mermaid
flowchart TD
    A[Theo dõi Not After và cảnh báo] --> B[Xác nhận owner, endpoint và mục đích]
    B --> C[Kiểm tra thời gian hệ thống và trạng thái hiện tại]
    C --> D[Chuẩn bị yêu cầu, khóa và phê duyệt]
    D --> E[CA phát hành chứng chỉ mới]
    E --> F[Kiểm tra chuỗi, SAN, EKU, thời hạn và trạng thái]
    F --> G[Triển khai theo kế hoạch]
    G --> H[Kiểm tra từng endpoint và luồng nghiệp vụ]
    H --> I{Mọi điểm sử dụng đã đạt?}
    I -- Chưa --> J[Khắc phục, rollback hoặc escalation]
    J --> G
    I -- Đạt --> K[Đánh dấu chứng chỉ cũ nghỉ sử dụng]
    K --> L[Cập nhật inventory và đóng cảnh báo]
```

### Trước khi yêu cầu chứng chỉ mới

Xác nhận thời gian UTC trên hệ thống đăng ký và các thành phần liên quan. Kiểm tra chứng chỉ hiện tại, chủ thể, SAN, issuer, mục đích, trạng thái thu hồi và mọi vị trí sử dụng. Xác nhận owner vẫn đúng và yêu cầu gia hạn không đưa thêm định danh ngoài phạm vi được phê duyệt.

Theo chính sách, quyết định có tạo khóa mới hay không. Tạo khóa mới có thể giảm rủi ro tích lũy khi khóa cũ đã tồn tại lâu hoặc có nghi vấn; tiếp tục dùng khóa hiện tại chỉ nên được chấp nhận khi chính sách cho phép và khóa vẫn được bảo vệ. Khóa riêng phải được bảo vệ trong suốt quá trình tạo yêu cầu, phát hành và triển khai.

### Kiểm tra chứng chỉ mới trước triển khai

Không chỉ kiểm tra tệp chứng chỉ có tồn tại. Cần xác minh:

- Chữ ký và đường dẫn đến trust anchor được chấp nhận.
- Subject và SAN khớp chính xác với dịch vụ hoặc chủ thể dự kiến.
- `Not Before` và `Not After` phù hợp, không có lỗi thời gian.
- Key Usage và EKU phù hợp với vai trò máy chủ, máy khách hoặc mục đích khác.
- Thuật toán và tham số khóa đáp ứng chính sách.
- Khóa công khai trong chứng chỉ tương ứng với khóa riêng được triển khai.
- Chứng chỉ trung gian cần thiết có sẵn và chuỗi được trình bày đúng.
- Trạng thái thu hồi và các ràng buộc chính sách khác có thể được xác minh.

### Triển khai và xác minh sau gia hạn

Triển khai chứng chỉ mới theo từng nhóm endpoint hoặc giai đoạn nếu kiến trúc cho phép. Với dịch vụ có nhiều nút, cần xác minh từng nút hoặc có bằng chứng tập trung đáng tin cậy rằng toàn bộ nút đã nhận cấu hình mới.

Sau triển khai, kiểm tra từ góc nhìn của client hoặc relying party:

- Endpoint thực sự trình bày chứng chỉ mới.
- Tên dịch vụ khớp SAN và chuỗi tin cậy đầy đủ.
- TLS hoặc mTLS bắt tay thành công theo chính sách.
- CRL/OCSP và các cơ chế trạng thái hoạt động đúng.
- Ứng dụng thực hiện được luồng nghiệp vụ cần thiết.
- Không có endpoint, thiết bị hoặc đối tác nào tiếp tục dùng chứng chỉ cũ ngoài kế hoạch.

Chỉ đóng cảnh báo khi chứng chỉ mới được xác minh ở mọi điểm sử dụng trong phạm vi và chứng chỉ cũ đã được gỡ hoặc đánh dấu nghỉ theo quy trình. Việc CA đã cấp chứng chỉ mới không đủ để kết luận gia hạn hoàn tất.

## Quản lý thời gian chồng lấn và rollback

Trong quá trình thay chứng chỉ, chứng chỉ cũ và mới có thể cùng tồn tại trong một khoảng chuyển đổi được kiểm soát. Khoảng chồng lấn giúp các endpoint và client chuyển đổi theo từng giai đoạn, nhưng cần có giới hạn và ngày kết thúc.

Kế hoạch chuyển đổi nên nêu:

- Thời điểm bắt đầu và kết thúc giai đoạn chồng lấn.
- Endpoint nào được cập nhật trước và cách xác nhận.
- Trust store hoặc client nào cần nhận CA trung gian mới.
- Cách quay lại cấu hình trước nếu chứng chỉ mới gây lỗi tương thích.
- Điều kiện dừng rollback và điều kiện tiếp tục triển khai.
- Thời điểm gỡ chứng chỉ cũ, khóa cũ và cấu hình không còn cần thiết.

Rollback không nên khôi phục một chứng chỉ đã hết hạn hoặc bị thu hồi. Nếu chứng chỉ mới không hoạt động, phải đánh giá nguyên nhân và chọn phương án hợp lệ theo chính sách; không bỏ qua kiểm tra thời hạn hoặc trạng thái để giữ dịch vụ chạy.

## Cảnh báo, escalation và quản lý owner

Cảnh báo chỉ hữu ích khi được gửi đến đúng người và gắn với một hành động cụ thể. Mỗi chứng chỉ cần owner nghiệp vụ, owner kỹ thuật hoặc nhóm vận hành, cùng người dự phòng. Nếu không xác định được owner, bản ghi cần được chuyển đến nhóm quản trị danh mục để phân loại thay vì âm thầm bỏ qua.

Một cảnh báo nên chứa:

- Tên dịch vụ, môi trường và vị trí triển khai.
- Subject/SAN, issuer, serial hoặc fingerprint để nhận diện chứng chỉ.
- Thời điểm `Not After` theo UTC và số ngày/giờ còn lại.
- Mức độ quan trọng, tác động dự kiến và lịch gia hạn.
- Owner chính, nhóm kỹ thuật, người dự phòng và nhóm PKI.
- Trạng thái công việc, thời hạn phản hồi và bước tiếp theo.

| Tình huống | Hành động |
|---|---|
| Owner đã xác nhận kế hoạch và chứng chỉ còn đủ thời gian | Theo dõi tiến độ và giữ lịch nhắc |
| Đến ngưỡng chuẩn bị nhưng chưa có ticket hoặc owner chưa xác nhận | Tạo công việc, yêu cầu ngày hoàn tất và thông báo nhóm quản lý |
| Gần hết hạn, dịch vụ quan trọng hoặc nhiều endpoint | Escalate đến quản lý dịch vụ và nhóm PKI; tăng tần suất theo dõi |
| Gia hạn tự động thất bại | Mở cảnh báo vận hành, xác định lỗi challenge/quyền/CA và thực hiện quy trình dự phòng |
| Chứng chỉ đã hết hạn nhưng vẫn được sử dụng | Xử lý ưu tiên cao, thay thế hợp lệ và đánh giá tác động dịch vụ |
| Không có owner hoặc không thể xác định endpoint | Chuyển nhóm quản trị tài sản/PKI, xác minh trước khi đóng |

Không nên đóng cảnh báo chỉ vì email đã được gửi hoặc chứng chỉ mới đã được cấp. Cần có xác nhận owner, trạng thái triển khai và bằng chứng kiểm tra. Ngoại lệ trì hoãn gia hạn phải có người phê duyệt, lý do, thời hạn, biện pháp giảm thiểu và ngày xem xét lại.

## Đồng bộ thời gian và gia hạn trong tình huống sự cố

Khi có lỗi xác minh hoặc chứng chỉ sắp hết hạn, không nên xử lý hai vấn đề độc lập nếu chúng có thể liên quan. Ví dụ, một gateway báo chứng chỉ hết hạn trong khi các dịch vụ khác vẫn chấp nhận. Nguyên nhân có thể là đồng hồ gateway chạy nhanh, nhưng cũng có thể endpoint đang trình bày một chứng chỉ cũ.

Quy trình chẩn đoán nên gồm:

1. Ghi nhận thời điểm lỗi và đồng hồ UTC của hệ thống gặp lỗi.
2. So sánh offset với nguồn thời gian độc lập đã được phê duyệt.
3. Kiểm tra trạng thái đồng bộ, nguồn hiện tại, lần đồng bộ thành công gần nhất và thay đổi cấu hình.
4. Đọc `Not Before`/`Not After` của chứng chỉ đang thực sự được trình bày tại endpoint.
5. Kiểm tra chuỗi CA, CRL/OCSP, cache và trạng thái chứng chỉ.
6. Sửa đồng hồ nếu sai, sau đó xác minh lại; nếu chứng chỉ thực sự hết hạn, thực hiện gia hạn.
7. Ghi nhận nguyên nhân gốc, hệ thống bị ảnh hưởng và bằng chứng xác nhận khôi phục.

Nếu đồng hồ bị điều chỉnh lớn, cần đánh giá tác động đến log, token, session, job lập lịch và các hệ thống dựa vào thời gian. Điều chỉnh thời gian có thể làm một số sự kiện trông như xảy ra trước hoặc sau thực tế; không được sửa hoặc xóa log để che sai lệch. Hãy lưu thông tin offset và thời điểm điều chỉnh để hỗ trợ điều tra.

## Các lỗi vận hành thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Mỗi hệ thống dùng nguồn thời gian tùy ý | Kết quả xác minh và log không nhất quán | Chuẩn hóa nguồn thời gian và phân cấp đồng bộ |
| Dùng giờ địa phương không kèm múi giờ | Lập lịch gia hạn sai thời điểm | Lưu và trao đổi thời điểm UTC; ghi rõ múi giờ khi hiển thị |
| Chỉ kiểm tra trạng thái dịch vụ đồng bộ | Đồng hồ có thể lệch dù dịch vụ vẫn chạy | Theo dõi offset, drift, nguồn và lần đồng bộ thành công |
| Chấp nhận nguồn thời gian không xác minh | Kẻ tấn công có thể gây sai lệch thời gian | Bảo vệ nguồn, xác thực trao đổi khi hỗ trợ và giám sát thay đổi |
| Bỏ qua lỗi `not yet valid` bằng cách nới kiểm tra | Chấp nhận sai chứng chỉ hoặc che lỗi đồng hồ | Sửa nguồn thời gian và xác minh lại theo chuẩn |
| Chờ đến sát ngày hết hạn mới gia hạn | Không đủ thời gian phê duyệt và triển khai | Cảnh báo theo ngưỡng rủi ro và có buffer |
| Chỉ theo dõi ngày hết hạn, không theo dõi endpoint | Chứng chỉ mới đã cấp nhưng một số endpoint vẫn dùng bản cũ | Kiểm kê vị trí và xác minh sau triển khai |
| Đóng cảnh báo khi CA phát hành chứng chỉ | Dịch vụ có thể vẫn trình bày chứng chỉ cũ | Chỉ đóng khi mọi điểm sử dụng đã được kiểm tra |
| Gia hạn tự động nhưng không giám sát | Thất bại có thể không được phát hiện trước khi hết hạn | Theo dõi job, kết quả, endpoint và cảnh báo lỗi |
| Rollback về chứng chỉ hết hạn hoặc bị thu hồi | Khôi phục lỗi xác thực hoặc rủi ro bảo mật | Chỉ dùng phương án thay thế còn hợp lệ theo chính sách |
| Không cập nhật owner | Cảnh báo không được xử lý khi người phụ trách thay đổi | Duy trì owner chính, nhóm và người dự phòng |

## Kiểm thử và tiêu chí review

Một quy trình vận hành tốt cần kiểm thử cả độ chính xác thời gian và khả năng gia hạn trước hạn. Các tình huống nên bao gồm:

1. **Clock skew:** đồng hồ verifier chạy nhanh hoặc chậm trong giới hạn kiểm thử; xác nhận kết quả thời hạn và cảnh báo đúng.
2. **Mất đồng bộ:** nguồn thời gian chính không truy cập được; xác nhận chuyển nguồn dự phòng, holdover và cảnh báo.
3. **Nguồn bất thường:** nguồn thời gian thay đổi hoặc các nguồn tham chiếu bất đồng; xác nhận hệ thống phát hiện và không âm thầm tin giá trị sai.
4. **Múi giờ:** cùng một thời điểm UTC được hiển thị ở nhiều múi giờ nhưng lịch gia hạn không thay đổi.
5. **CRL/OCSP freshness:** kiểm tra `thisUpdate`, `nextUpdate`, `producedAt` và xử lý khi dữ liệu quá cũ.
6. **Cảnh báo trước hạn:** các ngưỡng cảnh báo được kích hoạt đúng theo `Not After` và thời gian UTC.
7. **Owner không phản hồi:** nhắc lại và escalation đến đúng nhóm theo SLA.
8. **Gia hạn tự động thất bại:** hệ thống tạo cảnh báo và kích hoạt quy trình dự phòng đủ sớm.
9. **Chứng chỉ mới:** kiểm tra chuỗi, SAN, EKU, Key Usage, khóa tương ứng và thời hạn trước triển khai.
10. **Triển khai nhiều endpoint:** xác nhận mọi nút và đối tác đã chuyển sang chứng chỉ mới.
11. **Rollback:** chứng minh phương án khôi phục không dùng chứng chỉ hết hạn hoặc bị thu hồi.
12. **Audit:** dựng lại được dòng thời gian từ yêu cầu gia hạn, phát hành, triển khai đến xác minh bằng timestamp UTC.

Khi review, hãy xác nhận có nguồn thời gian được phê duyệt, nguồn dự phòng, ngưỡng offset/drift, giám sát và owner. Với từng chứng chỉ, cần có `Not After`, vị trí sử dụng, mức quan trọng, owner, lịch cảnh báo, quy trình gia hạn và bằng chứng kiểm tra sau triển khai. Cần có runbook cho cả lỗi đồng hồ lẫn chứng chỉ thực sự hết hạn.

## Kết luận

Thời gian đáng tin cậy là điều kiện nền tảng để xác minh thời hạn chứng chỉ, CRL/OCSP, timestamp và nhật ký nhất quán. Hệ thống nên đồng bộ theo UTC từ nguồn được phê duyệt, có dự phòng và giám sát offset, drift cùng thay đổi nguồn. Khi chứng chỉ sắp hết hạn, cần bắt đầu gia hạn theo mức rủi ro, gắn owner, chuẩn bị thời gian phê duyệt và triển khai, kiểm tra chứng chỉ mới trước khi cài đặt và xác minh mọi endpoint sau chuyển đổi. Chỉ đóng cảnh báo khi chứng chỉ mới thực sự hoạt động và chứng chỉ cũ đã được xử lý. Khi gặp lỗi thời hạn, hãy kiểm tra đồng hồ và chứng chỉ đang được trình bày trước khi quyết định nguyên nhân; không bỏ qua kiểm tra thời hạn hoặc dùng điều chỉnh đồng hồ để kéo dài hiệu lực.
