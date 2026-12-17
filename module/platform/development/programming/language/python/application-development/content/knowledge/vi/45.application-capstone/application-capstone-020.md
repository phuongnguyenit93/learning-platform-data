# Diễn tập phát hành, migration và rollback trên staging, xác nhận readiness, CLI, API và worker

> **Trọng tâm bài học:** Dùng hồ sơ phiên bản và bằng chứng tĩnh để quyết định có thể đi tiếp, phải dừng hay có đường quay lui tương thích cho ứng dụng Python gồm CLI, API và worker. **Nguyên tắc cốt lõi:** Chỉ chấp nhận một đích phát hành hoặc phục hồi khi nó tương thích với schema, dữ liệu và mọi job còn lại; readiness xanh hay có hàm downgrade không thay thế được bằng chứng nghiệp vụ.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Mô tả trạng thái phát hành bằng bộ phiên bản ứng dụng, cấu hình, schema và giao thức job thay vì một số phiên bản duy nhất.
- Lập ma trận tương thích cho CLI, API và worker cũ/mới, kể cả lúc chúng cùng tồn tại.
- Phân biệt quay lui ứng dụng, hạ schema, khôi phục dữ liệu và sửa tiếp bằng bản mới.
- Đặt cổng nghiệm thu cho readiness và hành vi nghiệp vụ, có ngưỡng dừng cụ thể trước khi xem kết quả.
- Dùng bộ bằng chứng tĩnh để diễn tập đường đi thành công, đường quay lui và tình huống không được phép quay lui.
- Ghi rõ điều đã được chứng minh, điều còn thiếu và người chịu trách nhiệm quyết định tiếp theo trong mô hình.

Một bản phát hành ứng dụng Python không chỉ thay mã của API. CLI đang được sử dụng, tiến trình web, worker, thông điệp trong hàng đợi, cấu hình và lược đồ cơ sở dữ liệu có thể mang các phiên bản khác nhau trong cùng một khoảng thời gian. Câu hỏi cần trả lời không phải chỉ là “bản mới khởi động được chưa?” mà còn là “trạng thái hỗn hợp này có đúng không, và nếu dừng ở đây thì quay về trạng thái nào an toàn?”.

Bài học thuộc đồ án ứng dụng tổng hợp: nối việc quản lý môi trường và phụ thuộc, đóng gói, cơ sở dữ liệu, API, tác vụ nền và máy chủ ASGI thành một quyết định phát hành có bằng chứng. Các nguyên tắc tương thích cũng áp dụng cho dịch vụ WSGI, nhưng tình huống dưới đây chỉ có một API ASGI.

> **Phạm vi thực hành: diễn tập trên giấy.** Toàn bộ ứng dụng, vai trò, staging, số liệu và bằng chứng trong bài là hư cấu, do đề bài cung cấp. Chỉ đọc bảng, đối chiếu hợp đồng và viết phiếu quyết định. Không triển khai, không thực thi migration hay rollback, không cài đặt hoặc sửa mã/kiểm thử, không gọi CLI/API, không gửi job, không thăm dò máy chủ hoặc truy cập dữ liệu thật. Các nhãn tài nguyên không phải địa chỉ kết nối. Kết quả bài làm không chứng nhận một staging hay production thực tế đã sẵn sàng.

## 1. Bốn khái niệm không được đánh đồng

| Khái niệm | Câu hỏi nó trả lời | Điều nó không tự bảo đảm |
|---|---|---|
| Phát hành theo chặng | Có thể chia thay đổi thành các trạng thái trung gian được kiểm soát không? | Mỗi chặng sẽ an toàn chỉ vì chặng trước xanh |
| Schema migration | Lược đồ đang ở revision nào và thay đổi cấu trúc gì? | Mọi dữ liệu và mọi phiên bản ứng dụng đều tương thích |
| Rollback ứng dụng | Có thể trở lại bộ ứng dụng/cấu hình cũ mà vẫn dùng trạng thái hiện tại không? | Dữ liệu, thông điệp và tác dụng phụ đã tự quay ngược |
| Roll-forward | Có bản sửa tiếp tương thích với trạng thái hiện tại không? | Được bỏ qua cổng nghiệm thu vì đó là bản sửa lỗi |

Alembic xác định đường đi giữa các revision và có các hàm `upgrade()`/`downgrade()` do dự án định nghĩa. Có đường đi xuống trong đồ thị revision không có nghĩa dữ liệu mất đi sẽ được tái tạo. Đặc biệt, dữ liệu nghiệp vụ cần cách xử lý riêng; tài liệu Alembic nêu rằng việc đảo ngược data migration có thể khó hoặc kéo theo xóa dữ liệu. Vì vậy phải xét tính đảo ngược về ngữ nghĩa, không chỉ sự tồn tại của hàm. [Alembic Tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html), [Alembic: Data Migrations](https://alembic.sqlalchemy.org/en/latest/cookbook.html#data-migrations-general-techniques).

Trong bài này, **rollback mặc định chỉ là thay lại bộ ứng dụng và cấu hình tương thích**, giữ schema mở rộng. Không có thao tác hạ schema trong diễn tập. Khôi phục từ bản sao lưu là một phương án phục hồi riêng: phải xét dữ liệu phát sinh sau mốc sao lưu, công việc trong hàng đợi và tác dụng phụ đã xảy ra. Không dùng nhãn “có backup” để suy ra “có thể rollback ngay”.

## 2. Hồ sơ ứng dụng hư cấu: Sổ Phiếu

Nhóm sở hữu toàn bộ ứng dụng **Sổ Phiếu**, công cụ nội bộ quản lý phiếu công việc. Không có khách hàng, dữ liệu cá nhân hoặc dịch vụ bên ngoài thật trong bộ đề.

- CLI đọc phiếu và nộp yêu cầu tạo phiếu qua API, không ghi trực tiếp vào cơ sở dữ liệu.
- API Python phục vụ qua máy chủ ASGI, dùng SQLAlchemy và PostgreSQL theo mô hình giả định.
- Worker Celery nhận job tạo bản ghi thông báo trong một **hộp thư giả lập nội bộ**. Không có email, SMS hay webhook thật.
- Một môi trường phụ thuộc đã khóa và một bộ gói đã định danh được dùng cho cả ba loại tiến trình. Đề không yêu cầu dựng lại hoặc cài chúng.
- Kho phiếu, outbox ghi ý định thông báo và sổ chống trùng là các phần của mô hình dữ liệu. Đề giả định việc ghi phiếu và outbox cùng giao dịch; không suy ra điều đó chỉ từ phản hồi HTTP.
- Tên staging trong mô hình là `STG-PAPER`. Đây là nhãn trên giấy, không phải host, tài khoản, namespace hay đích chạy lệnh.

### 2.1. Bộ phiên bản phải đi cùng nhau

| Thành phần | Bản nền R17 | Ứng viên R18 |
|---|---|---|
| Phiên bản ứng dụng | 1.7.0 | 1.8.0 |
| Mã bộ gói bất biến trong đề | B17 | B18 |
| CLI/API/worker | C17/A17/W17 | C18/A18/W18 |
| Bộ cấu hình | K17 | K18 |
| Schema chấp nhận | S17 hoặc S18 | Chỉ S18 |
| Giao thức job tạo/đọc | Q1/Q1 | Q1/Q1 |
| Khác biệt nghiệp vụ | Chưa biết trường `request_ref` | Có thể đọc/ghi trường tham chiếu tùy chọn |

B17, B18, K17 và K18 là mã đối chiếu hư cấu, **không phải checksum thật**. Một hồ sơ thật còn cần định danh nội dung đã kiểm chứng, nguồn gói, bản khóa phụ thuộc, phiên bản Python, mục tiêu nền tảng và dấu vết kiểm thử. Trong bài, thẻ F0 bên dưới cung cấp các điều này dưới dạng giả định tĩnh để tập trung vào quyết định phát hành.

K17 và K18 giữ nguyên ý nghĩa xác thực và kết nối phụ thuộc trong mô hình. K18 có thêm cấu hình hiển thị tham chiếu; cấu hình này không làm đổi giao thức job. Khi quay về R17, mục tiêu là **B17 + K17 + S18 + Q1**, không phải “mọi thứ trở về số 17”. Không hoàn nguyên một cấu hình kết nối theo trí nhớ.

### 2.2. Dữ liệu mẫu và thay đổi schema

| Mốc schema | Cấu trúc liên quan | Dữ liệu trong bộ đề |
|---|---|---|
| S17 | Phiếu có `id`, `title`, `status`; outbox và sổ chống trùng đã tồn tại | Có P-100, trạng thái `open` |
| S18 | Giữ nguyên mọi trường S17; thêm `request_ref` dạng chuỗi, được để trống | P-100 có `request_ref = null`; phiếu mới P-101 có `request_ref = REF-101` |
| S19 | Chỉ là ý tưởng của đợt sau: có thể yêu cầu tham chiếu bắt buộc | Không có dữ liệu hoặc bằng chứng thực hiện; ngoài phạm vi đợt này |

Các điều kiện tương thích của **riêng ứng dụng hư cấu**:

1. A17 và W17 bỏ qua cột bổ sung; chỉ cập nhật các cột chúng biết, không ghi đè `request_ref`.
2. A18 hiểu giá trị trống; khi thiếu tham chiếu, nó dùng `id` của phiếu làm nhãn dự phòng. P-100 vẫn hợp lệ, không bắt buộc backfill để mở đường R18.
3. Hợp đồng API cũ giữ nguyên các trường bắt buộc. C17 đã có bằng chứng bỏ qua trường phản hồi bổ sung; không được giả định mọi CLI ngoài mô hình cũng làm như vậy.
4. R18 vẫn phát Q1. Không có đổi tên task, đổi kiểu tham số bắt buộc hoặc bật Q2 trong lần phát hành này.
5. R17 chấp nhận phiếu mới do R18 tạo ra trên S18, dù không hiển thị tham chiếu mới. Không có tác dụng nghiệp vụ nào bắt buộc R17 phải hiểu tham chiếu để xử lý đúng phiếu.

Thêm cột cho phép trống là lựa chọn thiết kế của ví dụ, **không phải bảo đảm migration luôn không khóa bảng hoặc không ảnh hưởng hiệu năng**. Một bản phát hành thật còn cần đánh giá kế hoạch DDL theo hệ quản trị, kích thước dữ liệu, thời gian khóa và mức tải. Ở đây chỉ đọc thẻ bằng chứng F1, không thực hiện DDL.

## 3. Ma trận tương thích là điều kiện để có đường lui

Ký hiệu “đạt” dưới đây là kết luận được đề cung cấp cho mô hình, không phải kết quả người học vừa chạy.

| Tổ hợp | Đọc phiếu cũ | Đọc phiếu mới | Ghi hợp lệ, không mất tham chiếu | Kết luận |
|---|---|---|---|---|
| A17/W17 trên S17, Q1 | Đạt | Không áp dụng | Đạt với hợp đồng R17 | Nền trước phát hành |
| A17/W17 trên S18, Q1 | Đạt | Đạt | Đạt; giữ nguyên cột không biết | Có thể giữ làm đường lui |
| A18/W18 trên S17, Q1 | Không được chấp nhận | Không được chấp nhận | Không được chấp nhận | Chặn ở readiness; không mở lưu lượng |
| A18/W18 trên S18, Q1 | Đạt, có fallback | Đạt | Đạt | Tổ hợp ứng viên |
| C17 dùng A18 trên S18 | Đạt | Đạt | Nộp yêu cầu qua hợp đồng cũ được giữ | Cho phép CLI cũ tồn tại |
| C18 dùng A17 trên S18 | Đạt theo chế độ tương thích | Đạt nhưng không có phần hiển thị mới | Chỉ dùng hợp đồng cũ | Cho phép trong cửa sổ quay lui |
| W17 gặp Q2 | Chưa có bằng chứng | Chưa có bằng chứng | Chưa có bằng chứng | Cấm đưa vào đường quay lui |

Đừng chỉ kiểm tra “bản mới đọc dữ liệu cũ”. Trong giai đoạn chuyển tiếp còn phải xét:

- Bản cũ đọc dữ liệu mới, bản cũ ghi lên hàng đã có trường mới.
- CLI cũ gặp API mới và CLI mới gặp API cũ.
- Worker cũ gặp job đã chờ trước khi nâng cấp, worker mới gặp Q1 do API cũ phát.
- Job bị giao lại sau chuyển phiên bản và sổ chống trùng được cả hai worker hiểu giống nhau.
- Các yêu cầu đã bắt đầu và job đang xử lý khi quyết định đổi hướng được đưa ra.

Chỉ được gọi một tổ hợp là tương thích khi có bằng chứng cho các hành vi cần dùng. “Chưa có bằng chứng” là **chưa đạt cổng**, không tự đổi thành “chắc sẽ được”.

### Cửa sổ quay lui và bước contract

S18 là bước **expand**: thêm khả năng mà chưa bỏ hợp đồng cũ. Việc chuyển người dùng sang khả năng mới là một bước riêng. Bước **contract** như xóa trường cũ, đổi nghĩa trạng thái hoặc bắt buộc dữ liệu mới phải thuộc một đợt khác.

Trong mô hình, chỉ xét contract khi đã đóng cửa sổ R17, kiểm kê hết CLI/producer/consumer cũ, xử lý xong job cũ và xác minh mọi dữ liệu cần thiết. Còn phải chứng minh đường phục hồi phù hợp cho schema mới. Không gộp S19 vào R18 chỉ vì “migration S18 đã xong”. Backfill, nếu cần ở đợt sau, phải có quy tắc tiếp tục/dừng, đối chiếu và xử lý lỗi riêng; bài này không đưa ra hoặc chạy quy trình backfill.

## 4. Readiness và nghiệm thu nghiệp vụ trả lời các câu hỏi khác nhau

- **Startup**: ứng dụng đã hoàn thành khởi tạo hay chưa?
- **Liveness**: tiến trình còn có thể hoạt động, hay đang ở trạng thái cần phục hồi tiến trình?
- **Readiness**: phiên bản này hiện đủ điều kiện nhận loại công việc dự kiến hay chưa?
- **Acceptance**: một luồng nghiệp vụ, gồm cả tác dụng nền, có đáp ứng hợp đồng không?

Tài liệu Kubernetes phân biệt ba loại probe và gắn readiness với việc nhận lưu lượng; readiness thất bại không đồng nghĩa phải khởi động lại tiến trình. Đây là cách tham khảo ý nghĩa tín hiệu, không phải yêu cầu dùng Kubernetes hoặc tạo probe trong bài. [Kubernetes: Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Với Sổ Phiếu, hợp đồng tĩnh quy định:

| Loại tiến trình | Điều kiện đủ cho cổng readiness của mô hình | Bằng chứng nghiệp vụ cần thêm |
|---|---|---|
| API | Đúng B18/K18, khởi tạo xong, phụ thuộc bắt buộc dùng được, schema S18 | Luồng tạo/đọc phiếu, từ chối yêu cầu sai, ghi outbox đúng |
| CLI | Không dùng tín hiệu readiness HTTP; xác định đúng bộ gói/cấu hình, tương thích API mục tiêu | Exit code, stdout/stderr và kết quả nghiệp vụ đúng |
| Worker | Đúng bộ gói, kết nối phụ thuộc cần thiết, nhận đúng Q1, có năng lực xử lý mô hình | Job hoàn thành, số tác dụng phụ, độ trễ, xử lý giao lại |

Các thẻ của API dùng nhãn đường dẫn `/ready` và `/live` để mô tả hợp đồng; **không có URL để gọi**. `/ready` trả 200 khi đủ điều kiện và 503 khi không đủ điều kiện trong mô hình. Không diễn giải HTTP 200 của `/live` thành “cơ sở dữ liệu, hàng đợi và nghiệp vụ đều đúng”.

Job nền không hoàn tất chỉ vì API trả 202. Thẻ nghiệm thu phải nối được yêu cầu → phiếu → outbox → job → tác dụng trong hộp thư giả lập. Cũng không dùng “worker có heartbeat” để thay thế bằng chứng worker thật sự hiểu Q1.

## 5. Cổng nghiệm thu và ngưỡng dừng được chốt trước

Đây là **ngưỡng học tập do tình huống quy định**, không phải khuyến nghị mặc định cho mọi hệ thống. Mỗi cửa sổ W là một bộ dữ liệu tĩnh tương đương 5 phút quan sát trong mô hình. Các tỷ lệ API tính trên 1.000 yêu cầu nghiệp vụ hợp lệ của đúng cohort ứng viên, không trộn probe, yêu cầu cố tình sai hoặc lưu lượng R17 vào mẫu.

| Cổng | Điều kiện đạt | Điều kiện dừng |
|---|---|---|
| G0: định danh/phạm vi | Mã bộ gói, cấu hình, schema nền và phạm vi STG-PAPER khớp F0 | Lệch định danh hoặc thiếu hồ sơ |
| G1: migration expand | F1 kết luận S18 đã được mô phỏng đầy đủ; giữ mọi bất biến; R17 trên S18 đạt | Revision sai, trạng thái dở dang hoặc thiếu đối chiếu |
| G2: readiness | Ba snapshot liên tiếp cho tổ hợp chuẩn đều đạt; các ca âm bị chặn đúng | Có lần không sẵn sàng mà vẫn được coi là sẵn sàng; thiếu snapshot |
| G3: CLI/API/worker | Mọi ca bắt buộc trong F3 đạt, không mất phiếu/ý định job, không lặp tác dụng | Bất kỳ vi phạm tính đúng đắn nào |
| G4: sức khỏe mỗi cửa sổ | API 5xx ≤ 1%; API p95 ≤ 300 ms; tuổi job chờ lâu nhất ≤ 30 s; tác dụng trùng = 0 | Vượt bất kỳ ngưỡng nào |
| G5: mở rộng chặng | Hai cửa sổ liên tiếp ở cùng chặng đều đạt G4; G0–G3 còn đúng | Chưa đủ hai cửa sổ, hoặc một cổng khác bị mất hiệu lực |
| G6: kết thúc/quay lui | Có bằng chứng hậu chuyển hướng cho CLI/API/worker và đối chiếu job/dữ liệu | Chỉ thấy lưu lượng đổi hướng nhưng thiếu kết quả nghiệp vụ |

Tỷ lệ 5xx = số phản hồi 5xx / số yêu cầu hợp lệ trong mẫu. p95 do thẻ cung cấp từ phân bố độ trễ của mẫu; không lấy trung bình các p95 của nhiều tiến trình để tạo p95 chung. Thiếu mẫu, trộn cohort hoặc thiếu mốc gắn với bản phát hành thì ghi **INCOMPLETE**, không ghi PASS.

Sai lệch tính đúng đắn như mất phiếu, lặp thông báo hoặc mở quyền ngoài hợp đồng là lý do dừng ngay, không đợi gom đủ cửa sổ. Trong mô hình, một ngưỡng sức khỏe bị vượt cũng đủ dừng mở rộng. Dừng mở rộng chưa tự quyết định rollback: trước hết còn phải xét tương thích của trạng thái đang có.

## 6. Kịch bản phát hành theo chặng trên giấy

Mỗi dòng dưới đây là một **trạng thái giả định để xét**, không phải danh sách thao tác cần thực hiện trên máy. “10%” và “50%” chỉ là nhãn cohort được mô phỏng; bài không thay định tuyến thật.

| Chặng | Trạng thái dự kiến | Cổng được đọc | Kết quả trên giấy nếu không đạt |
|---|---|---|---|
| P0: chốt nền | C17/A17/W17, K17, S17, Q1 | G0, F0 và kết quả nền | Giữ quyết định NO-GO |
| P1: expand | Vẫn R17, K17; schema S18, Q1 | G1; R17 đọc/ghi trên S18 | Không đưa R18 vào nếu thiếu bằng chứng |
| P2: ứng viên cô lập | C18/A18/W18, K18, S18; chưa nhận cohort nghiệp vụ chung | G2 và G3 | Sửa hồ sơ/ứng viên ở đợt khác; không bỏ qua cổng |
| P3: cohort 10% | R17 và R18 cùng tồn tại trên S18, chỉ Q1 | G4–G5; kiểm tra job theo cohort | Dừng mở rộng, xét đường lui |
| P4: cohort 50% | Vẫn có đường quay về R17 trên S18 | G4–G5 và ma trận còn hiệu lực | Dừng mở rộng, chọn hướng có căn cứ |
| P5: cohort 100% | R18 phục vụ toàn bộ mẫu; S18 và Q1 được giữ | Hai cửa sổ G4, sau đó G6 | Chưa tuyên bố hoàn thành nếu chưa có hậu kiểm |
| P6: bàn giao | Giữ hồ sơ phát hành và cửa sổ quay lui còn mở | Chủ sở hữu chấp nhận giới hạn đã biết | Không tự mở đợt contract S19 |

Không cần cho worker và API cùng một “tỷ lệ nâng cấp”. Worker tiêu thụ theo hàng đợi và khả năng tương thích, không tự chia theo phần trăm HTTP. Các thẻ F4 tách cohort API R18 với nhóm job Q1 được gắn dấu trong mô hình. Nhờ giữ Q1, trạng thái W17/W18 hỗn hợp đã có căn cứ ở ma trận. Nếu đổi giao thức, phải thiết kế lại đường chuyển tiếp và cung cấp bằng chứng mới.

Trong một lần phát hành thực tế, người có quyền vận hành sẽ phải quản lý chuyển tiếp yêu cầu đang chạy và việc worker ngừng nhận việc mới, hoàn tất hoặc bàn giao việc đang giữ theo chính sách đã kiểm chứng. Ở bài này, các trạng thái đó chỉ được ghi trong thẻ hậu kiểm, không hướng dẫn dừng tiến trình, phát tín hiệu hay giao lại job.

## 7. Bộ bằng chứng tĩnh dùng cho diễn tập

**Mọi kết quả F0–F5 đều là dữ kiện giả lập do đề cung cấp, không phải log đã thu từ hệ thống.** Người học không cần tạo môi trường, chạy bài kiểm thử hoặc tìm thêm nguồn dữ liệu. Trong thực tế, các thẻ tương ứng phải có nguồn, thời điểm, định danh bản phát hành và người xác nhận; ở đây tên người là vai trò hư cấu.

### F0 — Thẻ định danh và nền

```text
Phạm vi: STG-PAPER; dữ liệu tổng hợp; đích thông báo: hộp thư giả lập
Bản nền: B17 / K17; ứng viên: B18 / K18
Mỗi bộ gói gồm đúng CLI, API, worker cùng phiên bản đã nêu
Python của mô hình: 3.12; bản khóa phụ thuộc của từng bộ: có trong hồ sơ giả lập
Đối chiếu định danh bộ gói và khóa phụ thuộc: khớp (giả định của đề)
Bằng chứng kiểm thử của B17 và B18: đã được duyệt trong hồ sơ giả lập
Nền: S17; Q1; API, CLI và worker nền đạt hợp đồng cũ
Kho phiếu: P-100; outbox tồn đọng: 0; job đang xử lý: 0
Sổ chống trùng: không có khóa của P-101
Phương án B17 + K17 trên S18: được F1 và F3 bao phủ
Vai trò duyệt: điều phối phát hành; người ghi chép: thư ký diễn tập
```

“Đã được duyệt” trong F0 chỉ là giả định đầu vào của bài, không phải lý do bỏ qua kiểm tra bằng chứng chức năng dưới đây. Không có chìa khóa, token hoặc quyền truy cập nào được cung cấp.

### F1 — Thẻ kết quả migration expand mô phỏng

| Quan sát trong mô hình | Giá trị được cấp |
|---|---|
| Cặp revision | S17 → S18; không có nhánh ngoài dự kiến |
| Phần thay đổi | Thêm cột `request_ref` cho phép trống; không xóa/đổi tên cột |
| Migration dở dang hoặc bộ thực hiện cạnh tranh | Không có trong trạng thái giả định này |
| Phiếu trước/sau | 1/1; P-100 giữ nguyên id, title, status |
| Tham chiếu P-100 sau expand | `null` |
| Outbox/sổ chống trùng trước và sau | Không thay đổi |
| R17 trên S18 | Đọc và cập nhật trạng thái P-100 đạt; không làm đổi tham chiếu |
| Đánh giá khóa/độ trễ của expand | Được chấp nhận trong hồ sơ mô phỏng; không suy ra kết quả cho DB thật |

F1 không chứng minh việc hạ S18 về S17 là cần thiết hay an toàn. Đặc biệt khi P-101 đã mang REF-101, xóa cột sẽ loại bỏ thông tin mà quay lui ứng dụng không đòi hỏi phải xóa.

### F2 — Thẻ readiness và ca âm

Các ca âm độc lập với mẫu chuẩn, không cộng vào ba snapshot chuẩn hoặc mẫu tải F4.

| ID | Tổ hợp/điều kiện giả lập | `/live` | `/ready` | Đánh giá |
|---|---|---|---|---|
| R-A1 | A18/K18/S18, mọi phụ thuộc bắt buộc đủ | 200 | 200 | Snapshot chuẩn thứ nhất |
| R-A2 | Cùng tổ hợp chuẩn | 200 | 200 | Snapshot chuẩn thứ hai |
| R-A3 | Cùng tổ hợp chuẩn | 200 | 200 | Snapshot chuẩn thứ ba |
| R-N1 | A18 nhưng schema S17 | 200 | 503 | Chặn tổ hợp không tương thích |
| R-N2 | A18/S18 nhưng DB giả lập không sẵn sàng | 200 | 503 | Liveness không đại diện cho DB |
| R-N3 | A18 thiếu cấu hình bắt buộc | Không được công nhận đã khởi tạo | Không được công nhận ready | Không nhận lưu lượng |

Worker chuẩn có ba thẻ tương ứng: đúng W18, nhận Q1, có kết nối phụ thuộc và không có job treo trong mô hình. Đây mới là điều kiện ban đầu; kết quả xử lý vẫn phải đọc F3. CLI không có thẻ HTTP.

### F3 — Thẻ nghiệm thu CLI, API và worker

Cột “đầu vào” chỉ mô tả tình huống; **không phải câu lệnh để sao chép thực thi**. Các ca độc lập trừ chuỗi P-101 được chỉ rõ.

| ID | Đầu vào/kết quả cần kiểm tra | Bằng chứng tĩnh được cấp |
|---|---|---|
| C-01 | C18 hiển thị trợ giúp và phiên bản | Exit 0; stdout có hướng dẫn và phiên bản 1.8.0; stderr rỗng; không tạo phiếu/job |
| C-02 | C18 nhận tùy chọn không hợp lệ | Exit 2; stderr có lỗi sử dụng; stdout rỗng; không tạo phiếu/job |
| C-03 | C18 yêu cầu xem P-100 qua A18 | Exit 0; id P-100, status `open`, nhãn dự phòng P-100; không ghi dữ liệu |
| A-01 | A18 nhận yêu cầu tạo phiếu hợp lệ, có quyền, khóa nghiệp vụ K-101 | HTTP 202; trả P-101, mã truy vết T-101; 1 phiếu và 1 ý định outbox được ghi cùng nhau |
| A-02 | Đọc P-101 sau A-01 | HTTP 200; P-101 có status `open`, tham chiếu REF-101 |
| A-03 | Yêu cầu tạo thiếu quyền xác thực | HTTP 401; không có phiếu hay outbox mới |
| A-04 | Yêu cầu tạo có quyền nhưng thiếu title | HTTP 422; không có phiếu hay outbox mới |
| W-01 | W18 xử lý Q1 cho P-101/T-101 | Job J-101 hoàn tất; 1 tác dụng trong hộp thư giả lập; khóa chống trùng N-101 được ghi |
| W-02 | Một giao lại giả lập của cùng ý định N-101 | Kết quả “đã xử lý”; số tác dụng tổng vẫn là 1, không phải 2 |
| X-01 | C17 đọc P-101 qua A18 | Exit 0; bỏ qua trường phản hồi bổ sung, id/status đúng |
| X-02 | C18 dùng chế độ tương thích với A17/S18 | Đọc P-100/P-101 đạt; không yêu cầu A17 hiểu khả năng chỉ có ở R18 |
| X-03 | W17 nhận Q1 do A18 tạo | Đọc được, chống trùng theo N-101; không tạo tác dụng lần hai |
| X-04 | A17 cập nhật status của P-101 trên S18 | Status hợp lệ; REF-101 còn nguyên dù A17 không hiển thị nó |

C-02 là hợp đồng ứng dụng dùng quy ước thông thường của `argparse`: đầu vào sai dẫn đến thông báo trên stderr và mã thoát 2. Không áp đặt mã này cho mọi CLI hoặc mọi loại lỗi nghiệp vụ. [Python 3.12: argparse, exit_on_error](https://docs.python.org/3.12/library/argparse.html#exit-on-error).

W-02 và X-03 là bằng chứng cho chính hợp đồng chống trùng của Sổ Phiếu, không phải tuyên bố Celery bảo đảm exactly-once. Tài liệu Celery khuyến nghị task có tính idempotent; thời điểm xác nhận thông điệp và các trường hợp worker bị mất ảnh hưởng khả năng giao lại. Chỉ bật late acknowledgment không tự loại bỏ tác dụng trùng hoặc bảo đảm mọi lần lỗi đều được giao lại. [Celery: Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html).

### F4 — Các nhánh tải giả lập

Các nhánh **độc lập**. Không cộng dồn W của nhánh A vào nhánh B hoặc C. Mỗi dòng có 1.000 yêu cầu API hợp lệ thuộc R18 và 100 job Q1 duy nhất của cohort theo dõi; job giao lại ở F3 không nằm trong 100 job này. “Tác dụng” là số bản ghi hợp lệ trong hộp thư giả lập, mỗi job có đúng một ý định.

| Nhánh | Chặng/cửa sổ | 5xx | p95 API | Tuổi job chờ lớn nhất | Job hoàn tất/100 | Tác dụng | Trùng |
|---|---|---:|---:|---:|---:|---:|---:|
| A | 10%/W1 | 3 | 210 ms | 12 s | 100 | 100 | 0 |
| A | 10%/W2 | 4 | 220 ms | 14 s | 100 | 100 | 0 |
| A | 50%/W1 | 5 | 240 ms | 18 s | 100 | 100 | 0 |
| A | 50%/W2 | 6 | 250 ms | 20 s | 100 | 100 | 0 |
| A | 100%/W1 | 7 | 260 ms | 21 s | 100 | 100 | 0 |
| A | 100%/W2 | 8 | 270 ms | 22 s | 100 | 100 | 0 |
| B | 10%/W1 | 3 | 210 ms | 12 s | 100 | 100 | 0 |
| B | 10%/W2 | 4 | 220 ms | 14 s | 100 | 100 | 0 |
| B | 50%/W1 | 25 | 420 ms | 65 s | 80 | 80 | 0 |

Ở B/50%/W1, 20 job còn chờ; không có job đang chạy ở thời điểm thẻ chốt. API R17 đối chứng cùng cửa sổ có 4/1.000 phản hồi 5xx và p95 215 ms. Thẻ vẫn chưa xác định nguyên nhân gốc của suy giảm R18. Không suy ra “đã mất 20 job”: chúng còn chờ và phải được đối chiếu sau chuyển hướng.

### F5 — Thẻ bổ sung cho đường lui và đường bị chặn

**F5-B: trạng thái sau quyết định quay lui giả lập ở nhánh B.** Đây là kết quả một nhánh mô phỏng sẵn, không phải kết quả thao tác của người học.

```text
Trước đổi hướng: R18 + K18 trên S18; tất cả ý định còn lại là Q1
Tại ranh giới chuyển tiếp: không có yêu cầu/job đang chạy; 20 job Q1 đang chờ
Sau đổi hướng: B17 + K17 trên S18; không producer R18 nào còn phát việc
Q1 đã chờ: W17 xử lý đủ 20/20; không thông điệp lạ, không job thất lạc
Đối chiếu cohort 50%/W1 của B: 100 job hoàn tất, 100 tác dụng duy nhất
Sổ chống trùng giữ nguyên; tác dụng trùng = 0; không xóa/khôi phục phiếu
C17/A17 đọc và cập nhật P-101 đạt; REF-101 được giữ nguyên
C18 ở chế độ tương thích đọc P-101 qua A17 đạt
Hai cửa sổ hậu chuyển hướng: 4/1000 và 5/1000 phản hồi 5xx;
p95 lần lượt 220 ms và 225 ms; tuổi job chờ lớn nhất 14 s và 15 s
Readiness và toàn bộ ca CLI/API/worker áp dụng cho đích R17/S18: đạt
```

**F5-C: thẻ ngoại lệ độc lập.** Một đề xuất thay đổi khác ghi nhận producer mới đã phát một job Q2 đang chờ. W17 chỉ được chứng minh đọc Q1; không có thẻ tương thích Q2. Không có bằng chứng mất dữ liệu hay tác dụng trùng. Có một đề xuất R19 có thể đọc cả Q1/Q2 trên S18, nhưng **chưa có bộ gói được xác nhận hoặc bằng chứng nghiệm thu R19**. Thẻ này không thuộc nhánh A hay B và không thay đổi hợp đồng “R18 chỉ phát Q1” của hai nhánh đó.

## 8. Chọn rollback hay roll-forward bằng trạng thái thực có

Tại một cổng đỏ, dùng cây quyết định sau dưới dạng câu hỏi trên phiếu:

1. **Có sai lệch tính đúng đắn hoặc ảnh hưởng không còn được kiểm soát không?** Ghi STOP và phạm vi ảnh hưởng. Không đẩy tiếp chỉ để đạt tỷ lệ 100%.
2. **Đích cũ có hiểu schema, dữ liệu, cấu hình và mọi job còn lại không?** Nếu có bằng chứng đầy đủ, quay lui ứng dụng có thể là lựa chọn ít thay đổi hơn.
3. **Có điều gì khiến đích cũ không an toàn?** Ví dụ job Q2 chưa được W17 hiểu hoặc dữ liệu đã đổi nghĩa. Chặn đường lui đó, không xóa job để làm ma trận trông có vẻ xanh.
4. **Có bản sửa tiếp đã được định danh và nghiệm thu trên trạng thái hiện tại chưa?** Nếu chưa, ghi HOLD/INCOMPLETE. Không đưa “có thể làm R19” thành “GO R19”.
5. **Sau lựa chọn, bằng chứng nào đóng được vòng?** Cần readiness, CLI, API, worker, job tồn và dữ liệu; chuyển lại lưu lượng không đủ.

Với nhánh B, bộ B17/K17 dùng được trên S18 và Q1; đường quay lui không cần hạ schema. F5-B xác nhận khả năng xử lý phần việc còn lại và giữ tham chiếu. Với nhánh C, không có căn cứ quay toàn bộ về W17 trong khi Q2 còn chờ. Roll-forward tương thích là một hướng thiết kế cần đánh giá, **chưa phải quyết định được chấp nhận** khi chưa có ứng viên và bằng chứng.

Nếu một thẻ cho biết dữ liệu đã bị biến đổi không thể đảo ngược, câu trả lời không phải tự động “restore backup”. Phải nêu phần dữ liệu và tác dụng nào không thể tái lập, giới hạn phục hồi, sự chấp thuận cần có và hồ sơ còn thiếu. Bài này không mô phỏng phục hồi dữ liệu và không cung cấp quy trình thực thi nó.

Sơ đồ sau là luồng **phân loại phiếu trên giấy**, không phải quy trình vận hành hay chỉ dẫn thực thi rollback. “Có bằng chứng” luôn là bằng chứng trong đúng nhánh đang đọc.

```mermaid
flowchart TD
    A["Đọc trạng thái và thẻ của một nhánh"] --> B{"G0–G4 đủ bằng chứng và đạt?"}
    B -->|Có| C{"Đã đủ hai cửa sổ cùng chặng?"}
    C -->|Chưa| D["HOLD mở rộng; ghi phần còn thiếu"]
    C -->|Đủ| E["GO xét chặng kế; kết thúc còn cần G6"]
    B -->|Không| F["STOP mở rộng; xác định cổng đỏ"]
    F --> G{"Đích cũ tương thích mọi trạng thái tồn?"}
    G -->|Có bằng chứng| H["Ghi phương án ROLLBACK-APP tương thích"]
    G -->|Không hoặc thiếu| I{"Ứng viên sửa tiếp đã được nghiệm thu?"}
    I -->|Chưa| J["HOLD; nêu hồ sơ ứng viên còn thiếu"]
    I -->|Có| K["Ghi phương án roll-forward tương thích"]
    H --> L["Đọc thẻ hậu chuyển hướng và đối chiếu G6"]
    K --> L
```

## Sản phẩm mẫu: phiếu quyết định hoàn chỉnh cho nhánh B

**Bối cảnh và đầu vào:** Thư ký diễn tập tổng hợp F0–F3, riêng các dòng nhánh B của F4 và thẻ F5-B. Nhánh B đã qua hai cửa sổ 10%; tại 50%/W1 có 25/1.000 phản hồi 5xx, p95 420 ms, tuổi job 65 s và 80/100 job hoàn tất. Không dùng số liệu nhánh A hoặc ngoại lệ C để điền phiếu này.

**Sản phẩm đầu ra:** Phiếu dưới đây ghi đủ từ nền, migration expand, readiness, nghiệm thu CLI/API/worker đến quyết định và hậu kiểm. Mọi chữ PASS chỉ có hiệu lực trong mô hình hư cấu.

| Trường phiếu | Nội dung đã điền |
|---|---|
| Mã nhánh và mốc quyết định | B; quyết định dừng tại 50%/W1, sau đó đọc kết quả quay lui giả lập F5-B |
| Phạm vi | STG-PAPER; diễn tập trên giấy; không thực hiện thao tác hệ thống |
| Đường đi trước cổng đỏ | P0: R17/K17/S17/Q1 → P1: R17/K17/S18/Q1 → P2: R18/K18/S18/Q1; tại chặng 50%, R17 và R18 cùng tồn tại trên S18/Q1 |
| Cổng đầu vào | G0 PASS theo F0; G1 PASS theo F1; G2 PASS theo F2 với ba snapshot chuẩn và ba ca âm bị chặn; G3 PASS theo đủ C/A/W/X trong F3 |
| Cổng đỏ và phép đối chiếu | G4 FAIL tại B/50%/W1: 25/1.000 = 2,5% > 1%; 420 ms > 300 ms; 65 s > 30 s; trùng = 0 không bù được ba ngưỡng vượt. G5 không cho mở rộng |
| Quyết định | STOP mở rộng; chọn ROLLBACK-APP **mô phỏng**, không ghi GO 100% hoặc kết luận nguyên nhân gốc |
| Đích tương thích | B17 + K17 trên S18/Q1; F1 và X-01–X-04 bao phủ các quan hệ cũ/mới cần dùng; không hạ schema hoặc loại bỏ tham chiếu |
| Việc tại ranh giới | F5-B ghi không có yêu cầu/job đang chạy, còn 20 job Q1 đang chờ; giữ nguyên sổ chống trùng và đối chiếu theo đúng cohort lỗi |
| Đối chiếu sau đổi hướng | W17 hoàn tất 20/20 job còn chờ; cohort đủ 100 job và 100 tác dụng duy nhất, trùng = 0; P-101 vẫn giữ REF-101; không producer R18 nào còn phát việc |
| Bằng chứng hậu chuyển hướng | F5-B xác nhận readiness, CLI/API/worker áp dụng cho đích R17/S18 đạt. Hai cửa sổ có 5xx 0,4% và 0,5%, p95 220/225 ms, tuổi job 14/15 s; đều đạt G4, đủ đóng G6 cho nhánh B |
| Điều chưa chứng minh và điều kiện xét lại | Chưa có nguyên nhân gốc của R18; chưa có hồ sơ ứng viên sửa lỗi. Chưa chứng minh vận hành, thời gian phục hồi hoặc năng lực staging thật. Chỉ xét phát hành lại khi có hồ sơ ứng viên và bằng chứng cổng tương ứng |
| Vai trò duyệt và bàn giao | Điều phối phát hành hư cấu duyệt kết thúc nhánh quay lui ứng dụng mô phỏng; thư ký lưu phiếu. Không mở contract S19; cửa sổ quay lui R17 vẫn được giữ |

**Ba lựa chọn thiết kế của phiếu:**

1. **Tách thời điểm quyết định khỏi hậu kiểm:** STOP được suy ra ngay từ F4/B/50%/W1, không đợi biết F5-B rồi mới hợp thức hóa. F5-B chỉ đóng vòng cho phương án đã có tiền điều kiện tương thích.
2. **Ghi đích bằng bộ trạng thái thay vì chỉ phiên bản:** B17/K17/S18/Q1 làm rõ phần ứng dụng/cấu hình quay lui và phần schema/giao thức được giữ. Nhờ vậy không vô tình biến rollback ứng dụng thành mất REF-101 do hạ schema.
3. **Đối chiếu tác dụng cùng job:** 80 job ban đầu cộng 20 job còn chờ được xác nhận bằng tổng 100 tác dụng duy nhất của chính cohort. Chỉ nhìn API hết lỗi hoặc worker có heartbeat sẽ bỏ sót phần việc nền chưa được chứng minh.

**Nhánh ngoại lệ:** Nếu đang xét thẻ C thay vì B, Q2 còn chờ làm mất căn cứ cho đích W17; không được sao chép quyết định ROLLBACK-APP của B. Phiếu C phải ghi STOP/HOLD và thiếu bằng chứng consumer Q2; đề xuất R19 chưa có bộ gói/ma trận/nghiệm thu nên cũng chưa thể thành GO roll-forward. Đây là hai nhánh độc lập, không phải một bước tiếp theo đã xảy ra trong B.

## Bài thực hành

### Đề bài: điều phối một buổi diễn tập không dùng máy chủ

Dùng đúng F0–F5, ma trận và các ngưỡng đã cho. Chỉ ghi kết quả vào bài làm của bạn, không tạo hoặc vận hành hạ tầng. Một người có thể lần lượt đóng vai điều phối, người phản biện và người ghi chép.

Tám bài độc lập dưới đây đi từ nhận diện trạng thái, tính cổng đến xử lý ngoại lệ và tổng hợp. Mỗi bài dùng trực tiếp các thẻ được chỉ định, không cần đáp án bài trước hoặc kết quả do người học tự chạy.

1. **Bộ trạng thái.** Đầu vào: bảng phiên bản, các chặng P0–P2, F1 và ma trận. Đầu ra: viết bộ trạng thái ở P0, P1, P2 và đích quay lui của R18. Giải thích tại sao đích quay lui vẫn là S18.
2. **Cổng ban đầu.** Đầu vào: định nghĩa G0–G3 và F0–F3. Đầu ra: bảng bốn cổng kèm ID bằng chứng và kết luận. Với G2, tách kết quả chuẩn và ba ca âm; với G3, chỉ rõ vì sao 202 chưa đủ kết luận.
3. **Nhánh A.** Đầu vào: sáu dòng A trong F4, G4–G6 và giả định G0–G3 còn đúng. Đầu ra: tính tỷ lệ 5xx của từng cửa sổ, đối chiếu G4–G5 và quyết định có thể chuyển chặng nào; ghi phần còn thiếu để kết thúc đợt. Không dùng dữ liệu chặng sau để hợp thức hóa quyết định chặng trước.
4. **Nhánh B tại cổng đỏ.** Đầu vào: ba dòng B trong F4, G4–G5 và ma trận S18/Q1. Đầu ra: chỉ ra cổng đỏ đầu tiên, tính tỷ lệ lỗi và ghi quyết định tại đúng mốc đó. Có 20 job chưa hoàn tất thì cần bằng chứng nào trước khi kết thúc?
5. **Hậu kiểm B.** Đầu vào: F5-B, G4 và G6. Đầu ra: kết luận phần nào đã được xác nhận trong mô hình, dẫn số liệu job/tác dụng, dữ liệu và hai cửa sổ hậu chuyển hướng. Nêu những gì bài diễn tập không chứng minh cho môi trường thật.
6. **Ngoại lệ C.** Đầu vào: riêng F5-C và dòng W17/Q2 trong ma trận. Đầu ra: trả lời có được quay toàn bộ sang W17 không và có được ghi GO R19 không. Ghi chính xác bằng chứng còn thiếu thay vì đề xuất bỏ qua cổng.
7. **Phản biện kết luận thiếu căn cứ.** Đầu vào: định nghĩa migration, rollback và readiness tại mục 1 và 4. Đầu ra: hai đoạn phản biện các câu “Có hàm downgrade nên hạ schema là an toàn” và “Readiness 200 nghĩa worker đã xử lý xong job”; mỗi đoạn nêu loại bằng chứng phải có thêm.
8. **Tổng hợp phiếu B.** Đầu vào: F0–F3, riêng nhánh B của F4, F5-B và mẫu dưới đây. Đầu ra: viết phiếu kết thúc ngắn, điền đủ mọi trường và dùng từ “mô phỏng” trong kết luận; không cần kết quả của các bài 1–7.

```text
Mã nhánh và mốc quyết định:
Phạm vi: STG-PAPER, chỉ diễn tập trên giấy
Bộ trạng thái trước quyết định:
Cổng/ID bằng chứng và phép đối chiếu:
Quyết định: GO / STOP / HOLD / ROLLBACK-APP (mô phỏng)
Đích tương thích, schema và giao thức được giữ:
Yêu cầu/job đang chạy, đang chờ và cách đối chiếu bằng thẻ:
Bằng chứng hậu chuyển hướng:
Điều chưa được chứng minh; điều kiện để xét lại:
Vai trò duyệt hư cấu và kết luận bàn giao:
```

<details>
<summary>Đáp án gợi ý cho 8 bài thực hành</summary>

**1. Trạng thái.** P0 là R17/K17/S17/Q1. P1 là R17/K17/S18/Q1. P2 là R18/K18/S18/Q1 với cohort ứng viên cô lập. Đích quay lui là B17/K17/S18/Q1. S18 được giữ vì ma trận có bằng chứng R17 dùng được; loại bỏ cột tham chiếu không giúp khắc phục lỗi ứng dụng và có thể làm mất REF-101.

**2. Các cổng ban đầu.** F0 đủ cho G0 trong giả định đề. F1 đủ cho G1 trong mô hình và có đối chiếu dữ liệu nền. F2 có ba snapshot chuẩn đạt, đồng thời ba ca âm không bị nhận nhầm là ready. Các ca C/A/W/X ở F3 đáp ứng G3. Kết quả 202 của A-01 chỉ chứng minh yêu cầu được nhận theo hợp đồng; phải nối với outbox, J-101, sổ chống trùng và tác dụng duy nhất để nghiệm thu luồng nền.

**3. Nhánh A.** Tỷ lệ 5xx lần lượt là 0,3%; 0,4%; 0,5%; 0,6%; 0,7%; 0,8%. Mỗi chặng có hai cửa sổ đạt cả tỷ lệ lỗi, p95, tuổi job và không trùng. Có thể ghi GO sang chặng kế tiếp sau cửa sổ thứ hai của từng chặng, với điều kiện G0–G3 còn hiệu lực. Sau 100%/W2, số liệu tải đạt nhưng để kết thúc toàn bộ đợt vẫn cần hồ sơ G6 và quyết định bàn giao cho nhánh A. **Không lấy F5-B của nhánh khác để điền phần thiếu của A.**

**4. Nhánh B.** Hai cửa sổ 10% đạt. Tại 50%/W1, 25/1.000 = 2,5%, p95 420 ms và tuổi job 65 s đều vượt ngưỡng. STOP mở rộng ngay; không chờ W2 hoặc chuyển 100%. Có thể lựa chọn ROLLBACK-APP trên giấy vì các tiền điều kiện Q1/S18 và đích B17/K17 đã có căn cứ. Không hạ schema, không xóa 20 job còn chờ và không coi chúng đã mất.

**5. Đóng vòng B.** F5-B có trạng thái ranh giới không còn việc đang chạy, 20 job còn chờ và đối chiếu sau đó đủ 100 job/100 tác dụng duy nhất của cohort lỗi. CLI cũ/mới theo chế độ tương thích, API, readiness và worker của đích đều đạt; hai cửa sổ hậu chuyển hướng đạt G4. Vì vậy có thể kết thúc **nhánh quay lui ứng dụng mô phỏng**, giữ cửa sổ contract đóng. Chưa xác định nguyên nhân gốc của R18 và chưa chứng minh bất kỳ thao tác, thời gian phục hồi, dung lượng hoặc quyền truy cập nào trên staging thật.

**6. Nhánh C.** Không được ghi “toàn bộ về W17 an toàn”: Q2 chưa có consumer cũ tương thích được chứng minh. Không được ghi GO R19: mới có đề xuất, thiếu định danh bộ gói, ma trận R19/S18/Q1/Q2, bằng chứng chức năng, xử lý giao lại và hậu kiểm. Kết luận phù hợp là STOP/HOLD, ghi rõ phần tương thích bị thiếu và yêu cầu một hồ sơ ứng viên mới. Không xóa Q2 hoặc đổi nhãn giao thức để vượt cổng.

**7. Hai phản biện.** Hàm downgrade mô tả một khả năng kỹ thuật đã được lập trình, không chứng minh thông tin mới sẽ còn nguyên hoặc các tác dụng đã được đảo ngược. Readiness là điều kiện nhận việc, không phải kết quả hoàn tất nghiệp vụ của CLI/API/worker.

Vế thứ nhất cần bằng chứng bảo toàn dữ liệu và tương thích của đích phục hồi, không chỉ đồ thị revision. Vế thứ hai cần chuỗi ý định outbox → job hoàn tất → tác dụng duy nhất, kèm hành vi CLI/API và đối chiếu giao lại như F3; một snapshot readiness không cung cấp các bằng chứng đó.

**8. Ví dụ kết luận ngắn cho B.** “STOP tại B/50%/W1: 2,5% lỗi 5xx, p95 420 ms, tuổi job 65 s. Chọn quay lui ứng dụng mô phỏng về B17/K17, giữ S18/Q1. F5-B xác nhận đủ 20 job còn chờ được hoàn tất, không trùng, REF-101 còn nguyên và các cổng hậu chuyển hướng đạt. Kết thúc nhánh diễn tập, chưa chấp nhận phát hành lại R18; còn thiếu điều tra nguyên nhân và hồ sơ ứng viên sửa lỗi.”

Khi điền đủ mẫu, phần đầu ghi phạm vi STG-PAPER/chỉ trên giấy; bộ trước quyết định có R17/R18 cùng tồn tại trên S18/Q1, ứng viên B18/K18; G0–G3 theo F0–F3 và G4 FAIL theo F4/B. Phần ranh giới ghi không có yêu cầu/job đang chạy, còn 20 Q1; phần hậu kiểm ghi cohort đủ 100 job/100 tác dụng duy nhất và hai cửa sổ F5-B đạt. Phần bàn giao ghi điều phối phát hành hư cấu duyệt, thư ký ghi chép, chưa mở contract S19. Các trường này giữ kết luận gắn với đúng trạng thái và giới hạn, thay vì biến đoạn tóm tắt thành một chứng nhận vận hành thật.

</details>

## Câu hỏi tự kiểm tra

1. Startup, liveness và readiness khác nhau ở quyết định nào? Một lỗi readiness có tự chứng minh cần khởi động lại tiến trình không?
2. Vì sao thêm cột cho phép trống vẫn chưa đủ để khẳng định một thay đổi DDL không khóa hoặc không làm chậm cơ sở dữ liệu?
3. Vì sao không thể lấy trung bình p95 của hai tiến trình làm p95 chung cho cohort phát hành?
4. “50% cohort API” có đồng nghĩa “50% worker phải là bản mới” không? Yếu tố nào quyết định worker cũ/mới có thể cùng tồn tại?
5. Vì sao có bản sao lưu chưa đủ để gọi một phương án phục hồi dữ liệu là chấp nhận được sau khi đã có job và tác dụng nghiệp vụ mới?
6. Nếu tỷ lệ 5xx vẫn dưới ngưỡng nhưng có bằng chứng một tác dụng trùng, phải ưu tiên kết luận nào? Vì sao một chỉ số xanh không bù được lỗi đó?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Khác câu hỏi cần trả lời.** Startup xét khởi tạo xong; liveness xét khả năng tiến trình tiếp tục hoạt động; readiness xét đủ điều kiện nhận việc dự kiến. Không tự kết luận phải khởi động lại từ lỗi readiness: phụ thuộc tạm thời không đủ có thể làm ứng dụng chưa nhận việc được dù tiến trình còn hoạt động. Đây là phân biệt ý nghĩa tín hiệu, không phải yêu cầu vận hành trong bài. [Kubernetes: Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).
2. **Tương thích logic khác chi phí DDL.** Giá trị trống giúp giữ hợp đồng dữ liệu của ví dụ, nhưng tác động khóa/độ trễ còn phụ thuộc hệ quản trị, cách thay đổi, kích thước và tải. F1 chỉ cung cấp đánh giá đã được chấp nhận cho mô hình này; không suy ra kết quả cho cơ sở dữ liệu thật.
3. **Phân vị không phải đại lượng cộng tuyến tính.** Hai p95 đã làm mất thông tin về phân bố và số mẫu gốc; trung bình chúng không cho biết mốc bao phủ 95% toàn bộ mẫu. Trong bài chỉ dùng p95 mà thẻ của đúng cohort/cửa sổ cấp, không tự tạo p95 chung từ các giá trị tóm tắt.
4. **Không đồng nghĩa.** Tỷ lệ API mô tả cohort yêu cầu, còn worker nhận việc theo hàng đợi và giao thức. Khả năng đọc Q1, dữ liệu, cấu hình và quy tắc chống trùng đã được chứng minh mới cho phép W17/W18 cùng tồn tại; một phần trăm HTTP không chứng minh các điều đó.
5. **Bản sao lưu có ranh giới thời gian và phạm vi.** Dữ liệu phát sinh sau mốc sao lưu, job đang chờ/đang chạy và tác dụng đã xảy ra có thể không được tái lập hoặc đảo ngược cùng nhau. Cần nêu giới hạn phục hồi, phần chênh lệch, bằng chứng đối chiếu và sự chấp thuận phù hợp; không tự chọn khôi phục dữ liệu chỉ vì có backup.
6. **STOP vì sai lệch tính đúng đắn.** Hợp đồng đòi tác dụng trùng bằng 0; một tác dụng trùng đã vi phạm bất biến nghiệp vụ và G3/G4, dù tỷ lệ lỗi HTTP vẫn xanh. Các cổng là điều kiện đồng thời, không phải điểm số lấy trung bình để bù trừ.

</details>

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao sai | Cách ghi đúng trên phiếu |
|---|---|---|
| Chỉ ghi “version 1.8.0” | Không biết schema, cấu hình, CLI và worker nào đang tồn tại | Ghi bộ trạng thái cùng ma trận hỗn hợp |
| Schema ở revision đích nên mọi thứ đạt | Revision không chứng minh dữ liệu và hành vi đúng | Kèm bất biến dữ liệu, khả năng đọc/ghi và ca nghiệp vụ |
| Readiness xanh nên mở 100% | Chưa có hai cửa sổ và bằng chứng worker | Giữ đúng thứ tự G0–G6 |
| Dùng tổng lỗi của R17+R18 | Có thể che lỗi cohort nhỏ R18 | Mẫu và định danh phải gắn với cohort cần xét |
| HTTP 202 đồng nghĩa đã thông báo | Công việc còn ở outbox/hàng đợi | Đối chiếu ý định, job, sổ chống trùng, tác dụng |
| Quay code cũ rồi mặc định hết lỗi | Còn job/dữ liệu mới hoặc request đang chạy | Chỉ đóng vòng khi có thẻ hậu chuyển hướng |
| Hạ schema cùng lúc quay app | Tăng thay đổi và có thể loại bỏ thông tin mới | Giữ S18 khi đích cũ đã tương thích |
| Có đề xuất roll-forward là được dùng ngay | Chưa có bộ gói và bằng chứng cho trạng thái hiện tại | HOLD cho tới khi có hồ sơ ứng viên đầy đủ |
| Biến “thiếu bằng chứng” thành “không có lỗi” | Không đo không đồng nghĩa đạt | Đánh dấu INCOMPLETE và ghi điều cần xác minh |
| Dùng thẻ mô phỏng làm chứng nhận thật | Không có thao tác hoặc phép đo thực tế nào trong bài | Giới hạn kết luận ở quyết định diễn tập |

## Checklist nghiệm thu

- [ ] Phiếu ghi rõ STG-PAPER, dữ liệu hư cấu và kết luận chỉ có hiệu lực trên giấy; không ghi nhận đã triển khai hay đã đo một hệ thống thật.
- [ ] Bộ trạng thái nêu đủ CLI/API/worker, bộ gói, cấu hình, schema và giao thức job ở đầu chặng và đích được xét.
- [ ] Đối chiếu F1 ghi rõ S18 giữ các trường cũ, P-100 còn nguyên, tham chiếu cho phép trống và không thay đổi outbox/sổ chống trùng.
- [ ] G2 dẫn đủ ba snapshot chuẩn cùng ba ca âm riêng; không coi `/live` xanh hoặc thiếu snapshot là readiness đạt.
- [ ] G3 bao phủ C-01–C-03, A-01–A-04, W-01–W-02 và X-01–X-04; không lấy HTTP 202 thay kết quả worker.
- [ ] Mỗi tỷ lệ 5xx dùng đúng 1.000 yêu cầu hợp lệ của cohort/cửa sổ; không trộn R17, nhánh A/B/C hoặc ca âm vào mẫu.
- [ ] Mỗi quyết định mở rộng chỉ dựa vào hai cửa sổ cùng chặng đã có; p95, tuổi job và số trùng đều được đối chiếu riêng với G4.
- [ ] Nhánh B dừng ngay ở 50%/W1; phương án quay lui ghi B17/K17/S18/Q1 và giữ REF-101, không kèm hạ schema hoặc xóa job.
- [ ] Hậu kiểm B ghi 20/20 job chờ đã được bao phủ trong tổng 100 job/100 tác dụng duy nhất; kèm readiness, CLI/API/worker và hai cửa sổ F5-B đạt.
- [ ] Nhánh C chặn đích W17 khi Q2 chưa được chứng minh tương thích; đề xuất R19 còn thiếu hồ sơ được ghi HOLD, không ghi GO.
- [ ] Không tuyên bố nhánh A đã hoàn tất G6 bằng thẻ F5-B; mọi phần thiếu bằng chứng đều được ghi INCOMPLETE và nêu điều kiện xét lại.
- [ ] Phiếu có vai trò duyệt hư cấu, điều chưa chứng minh, điều kiện phát hành lại và xác nhận chưa mở contract S19; toàn bộ bài làm chỉ đọc thẻ và viết kết luận.

## Tổng kết

Một buổi diễn tập tốt không cần kết thúc bằng GO. Giá trị của nó nằm ở việc chỉ ra **đúng mốc phải dừng, đúng đích còn tương thích và đúng bằng chứng còn thiếu**. Với ứng dụng Python có CLI, API và worker, đường lui là một phần của thiết kế hợp đồng và dữ liệu từ trước phát hành, không phải một câu lệnh bổ sung sau khi có sự cố.

## Tài liệu tham khảo

Các nguồn sau dùng để tra cứu khái niệm; không thực hiện lệnh, cấu hình probe hay thao tác hệ thống trong tài liệu. Thẻ F0–F5 và ngưỡng G0–G6 vẫn là dữ kiện cố định của riêng bài diễn tập, không phải bảo đảm từ các công nghệ này.

1. [Alembic Tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html)  
   Tra cứu môi trường migration, quan hệ revision và vai trò các hàm `upgrade()`/`downgrade()`; phân biệt đường đi schema với kết luận an toàn dữ liệu.
2. [Alembic Cookbook: Data Migrations — General Techniques](https://alembic.sqlalchemy.org/en/latest/cookbook.html#data-migrations-general-techniques)  
   Tra cứu sự khác biệt giữa schema migration và data migration, cùng giới hạn khi đảo ngược dữ liệu; hỗ trợ đánh giá giữ schema mở rộng hay cần hồ sơ phục hồi riêng.
3. [Kubernetes: Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)  
   Tra cứu ý nghĩa ba loại tín hiệu sức khỏe và sự khác biệt giữa chưa nhận lưu lượng với cần khởi động lại; bài không yêu cầu dùng Kubernetes hay tạo probe.
4. [Python 3.12: argparse — exit_on_error](https://docs.python.org/3.12/library/argparse.html#exit-on-error)  
   Tra cứu hành vi báo lỗi đầu vào qua stderr và mã thoát 2 theo mặc định của parser, làm cơ sở đọc thẻ C-02 chứ không khái quát cho mọi lỗi CLI.
5. [Celery User Guide: Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html)  
   Tra cứu tính idempotent, thời điểm acknowledgment và giới hạn giao lại; dùng để phân biệt bằng chứng chống trùng của ứng dụng với bảo đảm exactly-once không tồn tại mặc định.
