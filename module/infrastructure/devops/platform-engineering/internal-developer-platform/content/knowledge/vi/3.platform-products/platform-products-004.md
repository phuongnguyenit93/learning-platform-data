# Ưu tiên phát triển theo tác động, tần suất sử dụng và chi phí duy trì

> **Chương:** Sản phẩm nền tảng  
> **Phạm vi:** Thiết kế và vận hành Internal Developer Platform (IDP) như một sản phẩm nội bộ trong Platform Engineering.  
> **Trọng tâm:** Ra quyết định đầu tư cho service catalog, software template, self-service API, golden path, chính sách bảo vệ và năng lực vận hành bằng bằng chứng về giá trị, nhu cầu lặp lại và chi phí toàn vòng đời.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt mức độ **tác động** của một khả năng nền tảng với mức độ **được sử dụng**, số lượt truy cập và số yêu cầu tính năng.
2. Đo tần suất công việc đủ điều kiện, phạm vi người dùng và khả năng tái sử dụng mà không thiên vị các nhóm đông người hoặc hành trình nhỏ, dễ đếm.
3. Ước tính chi phí phát triển, vận hành, bảo trì, hỗ trợ và ngừng sử dụng của một capability IDP.
4. Áp dụng bảng đánh giá có bằng chứng và công thức ưu tiên tương đối; đọc được những giả định, sai số và trường hợp không nên sử dụng điểm số.
5. Xử lý các yêu cầu bắt buộc về bảo mật, độ tin cậy, tuân thủ và phụ thuộc kỹ thuật trước khi chốt roadmap.
6. Lựa chọn một danh mục đầu tư cân bằng giữa xây mới, sửa trải nghiệm, mở rộng phạm vi và bảo vệ sức khỏe nền tảng.
7. Thiết lập giả thuyết, chỉ số outcome, guardrail và vòng đánh giá để cập nhật quyết định sau khi phát hành.

## 1. Bài toán ưu tiên của nhóm Platform Engineering

Một nhóm phát triển IDP thường nhận nhiều yêu cầu cùng lúc: thêm software template cho runtime mới, triển khai API cấp namespace, cải thiện service catalog, tự động hóa quyền, hỗ trợ production deployment, tối ưu pipeline, xây dashboard chi phí và sửa lỗi workflow. Nguồn lực của nhóm lại có hạn.

Quyết định theo cảm tính dễ dẫn đến hai dạng lệch:

- Ưu tiên tính năng được nhóm có tiếng nói lớn đề xuất, dù chỉ phục vụ một số ít trường hợp.
- Ưu tiên thứ dễ trình diễn hoặc tích hợp với công cụ hiện có, dù không giải quyết được điểm nghẽn quan trọng của người dùng.

Ngược lại, chỉ chọn tính năng có nhiều lượt sử dụng cũng không đủ. Một khả năng cấp quyền khẩn cấp có thể hiếm được dùng nhưng cực kỳ quan trọng khi xảy ra sự cố; công việc bảo mật bắt buộc có thể không có “người dùng tự nguyện” nhưng vẫn phải được triển khai.

Vì vậy, quản trị ưu tiên cần trả lời:

1. **Tác động:** Khả năng này thay đổi kết quả công việc của ai, ở mức nào?
2. **Tần suất:** Tình huống cần khả năng này xảy ra thường xuyên đến đâu, trên bao nhiêu nhóm và hành trình?
3. **Chi phí duy trì:** Phải bỏ ra bao nhiêu nguồn lực để xây, vận hành, hỗ trợ và thay đổi nó trong tương lai?
4. **Điều kiện bắt buộc:** Có rủi ro, nghĩa vụ, phụ thuộc hoặc mục tiêu chiến lược nào khiến quyết định không thể chỉ dựa trên điểm số?
5. **Bằng chứng:** Đã quan sát điều gì, còn điều gì chỉ là giả thuyết?
6. **Kết quả sau đầu tư:** Làm sao biết nên mở rộng, cải tiến, dừng hoặc ngừng hỗ trợ?

**Nguyên tắc:** tối ưu kết quả của nhà phát triển và tổ chức trên tổng nguồn lực khả dụng, trong những ràng buộc an toàn và vận hành đã xác định.

### 1.1. Đơn vị ưu tiên là vấn đề hoặc cơ hội sản phẩm

Một yêu cầu “Tích hợp Terraform Cloud vào portal” là đề xuất giải pháp. Bài toán cần kiểm chứng có thể là “Các nhóm cần chờ hai ngày để cấp tài nguyên dev vì không thể tự gửi và theo dõi yêu cầu hợp lệ”.

Cần mô tả cơ hội trước khi chọn giải pháp:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Người dùng và hoàn cảnh | Ai gặp vấn đề, lúc nào? | Nhóm phát triển tạo môi trường dev cho dịch vụ mới |
| Công việc cần hoàn thành | Họ muốn đạt kết quả gì? | Có namespace, quota và quyền chính xác |
| Trở ngại hiện tại | Bước nào gây lãng phí hoặc rủi ro? | Gửi ticket, chờ duyệt, sao chép cấu hình |
| Outcome mong muốn | Hành vi/kết quả nào cần thay đổi? | Tăng tỷ lệ cấp tài nguyên self-service thành công |
| Phạm vi đủ điều kiện | Loại yêu cầu nào có thể chuẩn hóa? | Dev/test, workload và quota tiêu chuẩn |
| Cơ hội giải pháp | Có thể thay đổi hệ thống bằng cách nào? | API + workflow + policy + trạng thái, hoặc cải tiến quy trình đang có |

Chỉ sau bước này mới so sánh nên xây API, mở rộng template, đổi tài liệu hay tự động hóa một khâu nhỏ.

## 2. Phân biệt impact, reach, frequency và adoption

Những khái niệm này liên quan nhưng không đồng nhất.

| Khái niệm | Ý nghĩa | Ví dụ | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Impact — tác động** | Mức cải thiện khi người dùng hoàn thành công việc | Giảm thời gian chờ deploy; giảm lỗi policy | Dùng số tính năng hoàn thành thay cho outcome |
| **Reach — độ bao phủ** | Số người, nhóm hoặc yêu cầu có thể hưởng lợi trong kỳ | 18/25 nhóm có workload phù hợp | Dùng toàn bộ nhân viên làm mẫu số |
| **Frequency — tần suất** | Số lần công việc thực sự xuất hiện trên một đơn vị thời gian | 55 yêu cầu môi trường tiêu chuẩn/tháng | Dùng số lần mở portal thay cho số lần có nhu cầu |
| **Adoption — mức chấp nhận sử dụng** | Tỷ lệ người dùng đủ điều kiện thực sự chọn capability | 30/40 yêu cầu đủ điều kiện dùng golden path | Nhầm người dùng bị bắt buộc chuyển sang hệ thống với hài lòng |
| **Success — tỷ lệ hoàn tất** | Tỷ lệ hành trình tạo ra kết quả sử dụng được | 27/30 workflow tự phục vụ hoàn tất | Coi API trả HTTP 202 là tài nguyên đã sẵn sàng |
| **Value realization — giá trị đã đạt** | Lợi ích thực tế sau khi khả năng được dùng thành công | Giảm thao tác thủ công và giảm thời gian đến deploy đầu tiên | Ước lượng tiết kiệm trước phát hành rồi báo là kết quả thật |

Một capability có thể có **tần suất thấp nhưng tác động rất cao**: chẳng hạn khả năng khôi phục secret sau sự cố. Một capability khác có thể được truy cập hàng ngày nhưng tác động thấp vì người dùng vẫn phải gửi ticket ở bước cuối.

### 2.1. Không đánh đồng tần suất click với nhu cầu

Để đo tần suất, xác định **đơn vị công việc** và cửa sổ đo. Ví dụ:

- *Tạo dịch vụ mới:* số lần bắt đầu tạo dịch vụ đủ điều kiện mỗi tháng.
- *Cấp namespace:* số yêu cầu cấp tài nguyên tiêu chuẩn mỗi tháng, đã loại yêu cầu trùng khi thử lại.
- *Tìm owner:* số phiên truy tìm owner để hoàn thành một tác vụ, không chỉ tổng request đến API tìm kiếm.
- *Rollback production:* số sự kiện cần rollback hợp lệ trong kỳ, kèm mức ảnh hưởng khi capability không có.
- *Nâng cấp template:* số dịch vụ cần hoặc có thể nâng cấp trong quý, không chỉ số template được lưu trong kho.

Nếu API tự động thử lại một yêu cầu lỗi 20 lần, số request là 20 nhưng nhu cầu cấp tài nguyên của người dùng chỉ là **một**. Mọi thước đo tần suất cần nói rõ cách khử trùng lặp và phân loại lỗi.

### 2.2. Tần suất thấp vẫn có thể cần ưu tiên

Các hoạt động phục hồi sự cố, thu hồi quyền khi nhân sự rời tổ chức hoặc xóa tài nguyên chứa dữ liệu nhạy cảm có thể không phát sinh hàng ngày. Khi xảy ra, hậu quả của việc không có cơ chế an toàn rất lớn.

Với các trường hợp đó, đánh giá **mức độ nghiêm trọng, khả năng xảy ra, nghĩa vụ, thời gian phản ứng và khả năng giảm rủi ro** thay vì chỉ số lần xuất hiện. Đây là lý do bộ tiêu chí ưu tiên cần một lớp kiểm tra rủi ro độc lập với điểm giá trị.

## 3. Đo tác động trên kết quả thực của người dùng

Đối với IDP, tác động có thể xuất hiện ở nhiều khía cạnh:

| Chiều tác động | Outcome có thể đo | Ví dụ của một thay đổi có giá trị |
| --- | --- | --- |
| **Thời gian hoàn thành công việc** | p50/p75/p90 từ bắt đầu đến kết quả dùng được | Tạo dịch vụ từ vài ngày xuống vài giờ |
| **Công sức thao tác** | Phút công việc thủ công mỗi yêu cầu | Không phải sao chép YAML và phối hợp nhiều nhóm |
| **Khả năng tự chủ** | Tỷ lệ hoàn tất không cần nhân sự nền tảng can thiệp | Cấp database dev qua API theo quota |
| **Độ tin cậy** | Tỷ lệ workflow thành công, lỗi theo bước | Pipeline mặc định chạy được qua template |
| **Trải nghiệm / tải nhận thức** | Số lần chuyển công cụ, mức dễ hiểu, phản hồi theo tác vụ | Tìm đúng runbook và owner từ catalog |
| **Bảo mật và tuân thủ** | Sai cấu hình bị ngăn chặn, số ngoại lệ không kiểm soát | IAM và policy tự kiểm tra trong workflow |
| **Vận hành và hỗ trợ** | Ticket lặp lại, thời gian xử lý, số incident liên quan | Lỗi provisioning có nguyên nhân và hướng khắc phục |
| **Chi phí** | Tài nguyên nhàn rỗi, chi phí không gắn owner | Thu hồi môi trường test hết hạn |

### 3.1. Từ output sang outcome

Ví dụ “xây 5 template mới” là **output**. “Nhóm tạo dịch vụ theo template mà không phải tự cấu hình pipeline” là **outcome**. “Rút ngắn thời gian đưa thay đổi ra môi trường thử nghiệm” là tác động rộng hơn, có thể chịu ảnh hưởng từ nhiều yếu tố ngoài IDP.

Khi đánh giá đầu tư, viết giả thuyết:

> Nếu bổ sung software template cho dịch vụ HTTP được sử dụng phổ biến, các nhóm đủ điều kiện sẽ giảm thời gian cấu hình ban đầu và tăng tỷ lệ triển khai thử thành công, vì phần lớn lỗi hiện tại đến từ việc sao chép pipeline và thiếu cấu hình mặc định.

Các chỉ số cần có baseline, nhóm đủ điều kiện, mốc thời gian và guardrail. Tránh đo chỉ thời gian job chạy nếu người dùng phải chờ nhiều giờ để có quyền bắt đầu job.

### 3.2. Tác động có thể đo bằng thời gian nhưng phải hiểu đúng

Ba loại thời gian thường bị trộn lẫn:

- **Elapsed lead time:** thời gian lịch từ khi bắt đầu nhu cầu đến khi hoàn thành; bao gồm chờ và phụ thuộc.
- **Hands-on effort:** công sức chủ động của người dùng và nhóm hỗ trợ.
- **Machine execution time:** thời gian workflow tự động thực thi.

Giảm hai ngày chờ có thể là một cải thiện trải nghiệm lớn nhưng **không được tự quy đổi thành hai ngày lao động tiết kiệm**. Lợi ích kinh tế cần mô hình riêng, dựa trên cách thời gian chờ thực sự ảnh hưởng đến hoạt động của nhóm.

Ví dụ, một API cấp tài nguyên giảm thời gian chờ từ 1 ngày xuống 15 phút nhưng tăng thời gian thao tác từ 5 lên 10 phút. Đối với một nhóm đang bị chặn hoàn toàn bởi chờ phê duyệt, tác động vẫn có thể rất lớn. Đo cả hai loại thời gian trước khi kết luận.

## 4. Ước lượng phạm vi và tần suất nhu cầu

Độ bao phủ và tần suất có quan hệ nhưng không thay thế nhau:

- 15 nhóm chỉ tạo dịch vụ mới mỗi năm một lần: nhiều nhóm được bao phủ, tần suất thấp.
- 3 nhóm tạo hàng trăm môi trường kiểm thử mỗi tháng: ít nhóm nhưng tần suất rất cao.
- Một khả năng rollback hiếm dùng nhưng có tác động bảo vệ lớn khi có sự cố.

Có thể lập bảng phân đoạn theo:

| Nhóm sử dụng | Công việc | Yêu cầu mỗi tháng | Tỷ lệ trong phạm vi dự kiến | Ghi chú |
| --- | --- | ---: | ---: | --- |
| Nhóm ứng dụng web | Cấp namespace dev/test | 60 | 70% | Một số môi trường production ngoài phạm vi |
| Nhóm dữ liệu | Cấp tài nguyên batch | 12 | 25% | Có workload và policy khác |
| Nhóm backend | Tạo service HTTP mới | 18 | 80% | Template phù hợp với phần lớn dự án |
| SRE/on-call | Tìm owner và runbook khi có cảnh báo | 35 | 95% | Rủi ro lớn nếu metadata không chính xác |

**Số liệu hoàn toàn minh họa.** Nếu muốn tính tổng nhu cầu, phải xem các nhóm công việc có bị đếm trùng không; một hành trình tạo service có thể chứa một yêu cầu cấp namespace.

### 4.1. Ước tính tần suất có thể phục vụ

Đặt:

- \(N\): tổng số tác vụ tương ứng trong kỳ;
- \(e\): tỷ lệ tác vụ đủ điều kiện nằm trong phạm vi;
- \(a\): tỷ lệ tác vụ đủ điều kiện dự kiến sử dụng capability;
- \(s\): tỷ lệ sử dụng dẫn đến thành công.

Khi đó:

\[
\text{Lượt hoàn tất thành công dự kiến} = N \times e \times a \times s
\]

**Ví dụ:** Có 60 yêu cầu cấp tài nguyên/tháng; 70% thuộc cấu hình dev/test tiêu chuẩn; 65% trong số đủ điều kiện dự kiến chọn self-service; 90% lượt chọn thành công.

\[
60 \times 0.70 \times 0.65 \times 0.90 = 24.57
\]

Có thể kỳ vọng khoảng **25 yêu cầu thành công/tháng** ở kịch bản này, chưa phải số thực tế. Không báo “60 người dùng được phục vụ” nếu chỉ có 42 yêu cầu đủ điều kiện và khoảng 25 yêu cầu hoàn tất.

Nếu công cụ tự động loại bỏ 45 phút thao tác thủ công cho mỗi yêu cầu thành công, lợi ích kỹ thuật ước tính:

\[
24.57 \times 0.75 \approx 18.43\ \text{giờ thao tác/tháng}
\]

Con số này không bao gồm thời gian chờ giảm, chi phí vận hành tăng hay tác động gián tiếp. Để quy đổi thành giá trị tài chính cần số liệu phù hợp và tránh đếm đôi lợi ích.

### 4.2. Phân tích người dùng chưa được phục vụ

Đừng chỉ nhìn tỷ lệ chấp nhận của những người đã dùng IDP. Phân biệt:

1. **Không đủ điều kiện** vì workload/môi trường chưa hỗ trợ.
2. **Đủ điều kiện nhưng không biết** capability tồn tại.
3. **Đủ điều kiện nhưng không dùng** do khó tìm, thiếu niềm tin, lỗi hoặc cách cũ tiện hơn.
4. **Đã dùng nhưng chưa hoàn tất** do policy, phụ thuộc, API hoặc tài liệu.
5. **Đã hoàn tất nhưng trải nghiệm kém** do thời gian kéo dài hoặc cần nhiều thao tác.

Nguyên nhân khác nhau dẫn đến ưu tiên khác nhau: mở rộng offering, sửa khả năng khám phá, cải thiện chất lượng workflow hay đào tạo người dùng.

## 5. Chi phí duy trì là một phần của giá quyết định

Một capability được xây trong hai tuần nhưng phải bảo trì template mỗi tháng, xử lý lỗi mỗi ngày và trực sự cố nhiều năm có thể tốn hơn một khả năng cần nhiều thời gian xây ban đầu nhưng ít thay đổi.

Đánh giá **total cost of ownership (TCO)** theo một khoảng thời gian đồng nhất, chẳng hạn 12 hoặc 24 tháng:

\[
\text{TCO}_{H} =
C_{\text{xây dựng}} +
C_{\text{tích hợp}} +
C_{\text{vận hành},H} +
C_{\text{bảo trì},H} +
C_{\text{hỗ trợ},H} +
C_{\text{hạ tầng},H} +
C_{\text{thay đổi/ngừng hỗ trợ},H}
\]

Ở đây \(H\) là kỳ đánh giá. Chỉ cộng các khoản cùng đơn vị (ví dụ person-week hoặc tiền), và tránh cộng trùng cùng nguồn lực vào nhiều dòng.

| Nhóm chi phí | Nội dung thường bị bỏ sót | Ví dụ IDP |
| --- | --- | --- |
| **Phát triển ban đầu** | Discovery, thử nghiệm, thiết kế, automation, kiểm thử | Template generator và API |
| **Tích hợp** | IAM, catalog, workflow, cloud account, CI/CD | Đồng bộ metadata và quyền |
| **Bảo trì** | Nâng version runtime, thư viện, API, policy | Cập nhật template khi runtime EOL |
| **Hạ tầng và giấy phép** | Compute, storage, SaaS, runner, metric/log retention | Runner cho nhiều pipeline |
| **Vận hành và sự cố** | Giám sát, on-call, backup, rollback, thay đổi theo SLO | API provisioning bị kẹt |
| **Hỗ trợ người dùng** | Tài liệu, onboarding, triage, yêu cầu ngoại lệ | Hỏi tại sao quota bị từ chối |
| **Quản trị rủi ro** | Security review, audit, bằng chứng tuân thủ | Tài nguyên dữ liệu nhạy cảm |
| **Vòng đời** | Deprecation, migration, cleanup, chuyển owner | Dừng template phiên bản cũ |

### 5.1. Ví dụ TCO hai năm

Giả sử capability A cần 6 person-week xây ban đầu và 2 person-week tích hợp. Vận hành, bảo trì, tài liệu và hỗ trợ dự kiến 0,4 person-week/tháng. Chưa tính hạ tầng tính bằng tiền, TCO lao động 24 tháng:

\[
6 + 2 + (0.4 \times 24) = 17.6\ \text{person-week}
\]

Capability B chỉ cần 3 person-week xây nhưng hỗ trợ 1 person-week/tháng:

\[
3 + (1 \times 24) = 27\ \text{person-week}
\]

B trông rẻ hơn ở thời điểm phát triển nhưng có chi phí duy trì cao hơn trong hai năm. Ước lượng cần có độ bất định, nhất là khi chưa có telemetry hoặc trải nghiệm vận hành tương tự.

### 5.2. Một capability mới có thể làm tăng tải vận hành ở nơi khác

Ví dụ cấp database self-service giảm ticket tạo database nhưng có thể làm số database tăng nhanh, từ đó tăng chi phí lưu trữ, backup, giám sát, patching và hỗ trợ. Cần xem cả:

- Tài nguyên được tạo rồi ít dùng.
- Tốc độ sinh và xóa, quota và TTL.
- Trách nhiệm backup/restore và incident.
- Phiên bản động cơ database phải hỗ trợ.
- Chi phí chính sách bảo mật và quản lý secret.
- Công sức chuyển dữ liệu khi đổi sản phẩm phía dưới.

Một bản demo provisioning thành công chưa chứng minh năng lực có thể duy trì an toàn ở quy mô tổ chức.

### 5.3. Đặc điểm chi phí của từng nhóm khả năng

| Khả năng | Động lực tăng chi phí | Cách hạn chế |
| --- | --- | --- |
| Software template | Nhiều runtime, version, biến thể và phụ thuộc | Chuẩn hóa biến thể, tự kiểm thử mẫu, lịch bảo trì |
| Self-service API | Quota, idempotency, lỗi bất đồng bộ, tài nguyên tạo dang dở | Hợp đồng trạng thái, policy, reconciliation, cleanup |
| Service catalog | Metadata stale, owner sai, đồng bộ với nhiều nguồn | Định nghĩa nguồn tin cậy, kiểm tra tính đầy đủ, owner rõ |
| Golden path triển khai | Khác biệt giữa môi trường và nhu cầu rollback | Phạm vi hỗ trợ rõ, kiểm thử end-to-end, hỗ trợ từng bậc |
| Policy / guardrails | Thay đổi quy định, ngoại lệ, false positive | Policy-as-code, kiểm thử, giải thích lỗi, quản lý exception |
| Monitoring / observability | Chi phí ingest và lưu trữ, phân quyền, alert noise | Chuẩn nhãn, retention và alert hợp lý, giới hạn dữ liệu |

## 6. Thu thập dữ liệu trước khi chấm điểm

Việc ưu tiên bằng chứng cần phối hợp dữ liệu định tính và định lượng. Không cần đợi có dashboard hoàn chỉnh mới quyết định, nhưng cần phân biệt **đã quan sát**, **suy luận** và **giả định**.

| Nguồn | Trả lời tốt câu hỏi | Cạm bẫy |
| --- | --- | --- |
| Ticket và yêu cầu hỗ trợ | Vấn đề nào lặp lại và cần can thiệp? | Không ghi nhận người âm thầm chấp nhận khó khăn |
| Quan sát journey | Người dùng mắc kẹt ở bước nào? | Mẫu nhỏ và tác động quan sát |
| Phỏng vấn JTBD | Vì sao người dùng chọn cách hiện tại? | Người dùng có thể mô tả giải pháp thay vì vấn đề |
| Telemetry portal/API | Ai bắt đầu, hoàn tất, thất bại ở đâu? | Click và API call không phải kết quả công việc |
| CI/CD và deployment events | Thời gian, retry, lỗi deploy | Không phản ánh thời gian trước khi pipeline bắt đầu |
| Sự cố, cảnh báo, security review | Rủi ro, tác động và guardrail chưa đủ | Sự kiện hiếm khó ước lượng xác suất |
| Dữ liệu FinOps | Sử dụng, tài nguyên vô chủ, chi phí | Phân bổ sai owner hoặc thiếu đơn giá |
| Báo cáo bảo trì | Công sức version upgrade, support, trực sự cố | Có thể chưa tính chi phí của nhóm phụ thuộc |

### 6.1. Bản ghi cơ hội nên có những gì?

Ví dụ mẫu **opportunity card**:

~~~yaml
id: opportunity-namespace-self-service
title: Tu cap namespace dev/test
users:
  - app-teams
job: "Co moi truong de deploy dich vu thu nghiem"
observedProblem:
  summary: "Yeu cau tieu chuan can ticket thu cong"
  evidence:
    - "ticket-review-2026-11"
    - "developer-journey-interview"
baseline:
  eligibleRequestsPerMonth: 42
  manualInterventionRate: 0.85
  p75LeadTimeHours: 20
hypothesis:
  outcome: "Tang ti le hoan tat tu phuc vu, giam thoi gian cho"
  measure: "end-to-end-completion"
candidateCapabilities:
  - resource-provisioning
proposedScope:
  environments: [dev, test]
  exclusions: [production, custom-networking]
constraints:
  - iam
  - quota
  - audit
confidence: medium
owner: platform-product
status: discovery
~~~

Đây là schema minh họa cho tư duy ưu tiên, không phải định dạng chuẩn của công cụ hoặc dữ liệu thật. Nên lưu nguồn bằng chứng và thời điểm thu thập vì nhu cầu có thể thay đổi.

## 7. Tạo một mô hình ưu tiên đủ minh bạch

Không có công thức phổ quát cho mọi IDP. Một mô hình đơn giản có thể giúp nhóm thảo luận nhất quán:

\[
\text{Priority Index} =
\frac{\text{Reach Score} \times \text{Impact Score} \times \text{Confidence}}
{\text{Delivery Effort} + \text{Maintenance Effort}_{12m}}
\]

Trong ví dụ này:

- **Reach Score (1–5):** xếp hạng dựa trên số nhóm hoặc số tác vụ đủ điều kiện trong cùng một kỳ, có quy tắc quy đổi công khai.
- **Impact Score (1–5):** mức cải thiện dự kiến về thời gian, công sức, độ tin cậy và trải nghiệm trong những công việc tương ứng.
- **Confidence (0–1):** mức độ tin cậy của bằng chứng, không phải tỷ lệ thành công kỹ thuật.
- **Delivery Effort:** công sức xây, tích hợp, kiểm tra và phát hành, dùng đơn vị person-week.
- **Maintenance Effort 12m:** công sức vận hành và duy trì trong 12 tháng đầu, cũng dùng person-week.

**Điểm chỉ dùng để xếp thứ tự tương đối trong nhóm ứng viên có cách ước lượng nhất quán.** Điểm không phải ROI tài chính, và phép nhân các thang 1–5 không tạo ra mức chính xác khoa học. Các vấn đề bắt buộc, phụ thuộc và giới hạn nguồn lực cần được xem xét riêng.

### 7.1. Ví dụ so sánh năm cơ hội đầu tư

Tất cả số liệu và kết quả dưới đây là **giả định để minh họa phương pháp**.

| Ứng viên | Reach | Impact | Confidence | Xây (person-week) | Duy trì 12 tháng (person-week) | Điểm tham khảo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A. Chuẩn hóa owner/runbook trong service catalog | 5 | 3 | 0,90 | 4 | 3 | **1,93** |
| B. Template HTTP kèm pipeline chuẩn | 4 | 4 | 0,90 | 6 | 4 | **1,44** |
| C. Cấp namespace dev/test tự phục vụ | 5 | 5 | 0,80 | 10 | 8 | **1,11** |
| D. Tự động xoay vòng secret đặc thù | 3 | 5 | 0,70 | 7 | 12 | **0,55** |
| E. Dashboard thống kê tương tác portal nâng cao | 2 | 2 | 0,50 | 5 | 5 | **0,20** |

Cách tính ứng viên A:

\[
\frac{5\times3\times0.90}{4+3}=\frac{13.5}{7}\approx1.93
\]

Ứng viên C:

\[
\frac{5\times5\times0.80}{10+8}=\frac{20}{18}\approx1.11
\]

Khi chỉ xét điểm, A và B đứng trước C. Tuy nhiên, điều đó **không buộc** nhóm phải xây A rồi B rồi C: C có thể là điều kiện cần để hoàn thành golden path, hoặc một lỗi cấp namespace có thể là nút thắt lớn nhất. Ngược lại, D có thể là yêu cầu bảo mật bắt buộc và được triển khai trước mọi ứng viên khác. Điểm chỉ giúp phát hiện những giả định cần thảo luận.

### 7.2. Phân biệt ba loại công việc trước khi so sánh

| Loại | Cách đưa vào kế hoạch |
| --- | --- |
| **Nghĩa vụ bắt buộc** | Security, compliance, xử lý sự cố, lỗi critical, cam kết hợp đồng; xử lý theo mức nguy hiểm/thời hạn và năng lực vận hành |
| **Đầu tư sản phẩm có lựa chọn** | Các capability/golden path có thể so sánh theo reach, impact, confidence, TCO |
| **Khám phá / giảm bất định** | Phỏng vấn, đo baseline, prototype, spike; ưu tiên theo giá trị thông tin và chi phí nghiên cứu |

Việc đặt một bản vá bảo mật critical vào cùng bảng điểm với dashboard trang chủ có thể dẫn đến quyết định vô nghĩa. Tách loại không có nghĩa luôn gạt bỏ đầu tư sản phẩm: cân bằng năng lực trong kỳ và công bố cách lựa chọn minh bạch.

## 8. Khi nào dùng RICE, WSJF hoặc Cost of Delay?

Các framework hỗ trợ trao đổi, không thay thế bằng chứng.

### 8.1. RICE cho khả năng có tác động dễ lượng hóa

RICE thường được diễn đạt:

\[
\text{RICE}=\frac{\text{Reach}\times\text{Impact}\times\text{Confidence}}{\text{Effort}}
\]

Dùng khi ứng viên có phạm vi đủ điều kiện và chi phí tương đối rõ. Với IDP, nếu chỉ đưa effort phát triển vào mẫu số, mô hình dễ thiên vị những tính năng đòi hỏi bảo trì dài hạn. Có thể mở rộng effort theo cùng kỳ như ví dụ ở mục 7, miễn ghi rõ đó là **biến thể nội bộ**, không gọi nhầm là định nghĩa gốc của RICE.

### 8.2. Cost of Delay cho cơ hội bị ảnh hưởng mạnh bởi thời gian

**Cost of Delay** đặt câu hỏi: nếu trì hoãn quyết định này một tháng, chúng ta mất gì?

Ví dụ có thể gồm:

- Mỗi tháng tiếp tục 40 yêu cầu phải cấp tài nguyên thủ công.
- Một runtime quan trọng sắp hết hỗ trợ và cần chuyển đổi trước hạn.
- Chính sách bảo mật có thời hạn bắt buộc.
- Một nhóm sản phẩm sắp ra mắt, cần golden path trước thời điểm phát triển tăng mạnh.

Chi phí trì hoãn thường khó quy ra tiền. Có thể dùng bậc định tính hoặc khoảng ước lượng nếu dữ liệu chưa đủ. Đừng biến “khẩn cấp theo ý kiến người đề xuất” thành Cost of Delay mà không có sự kiện hoặc hệ quả cụ thể.

### 8.3. WSJF khi cần so sánh chuỗi công việc và thời gian triển khai

**Weighted Shortest Job First (WSJF)** trong một số cách áp dụng được mô tả như:

\[
\text{WSJF}=\frac{\text{Cost of Delay}}{\text{Job Size}}
\]

Các thành phần Cost of Delay có thể được đánh giá theo giá trị người dùng/kinh doanh, độ khẩn cấp theo thời gian và khả năng giảm rủi ro/mở khóa cơ hội. Khi áp dụng cho platform, hãy làm rõ cách tính và **phụ thuộc kỹ thuật**. Một công việc nhỏ có điểm WSJF cao nhưng không thể phát hành độc lập có thể phải ghép với một bước khác để tạo giá trị.

### 8.4. Đừng dùng nhiều framework chỉ để hợp thức hóa kết quả

Nhóm nên chọn một cách đánh giá đủ đơn giản và dùng liên tục. Khi công thức tạo thứ tự trái trực giác, hỏi:

1. Mẫu số và đơn vị của các ứng viên có giống nhau không?
2. Đã tính chi phí duy trì, hỗ trợ và hạ tầng chưa?
3. Dữ liệu tần suất có đếm trùng request, retry hoặc thao tác con không?
4. Có nghĩa vụ bắt buộc hoặc mốc thời gian không?
5. Có phụ thuộc khiến một hạng mục chưa thể tạo giá trị riêng không?
6. Có chi phí cơ hội hoặc rủi ro lớn bị bỏ sót không?

Mục tiêu của framework là khiến **lý do quyết định kiểm chứng được**, không phải tạo một con số có vẻ khách quan.

## 9. Độ bất định và phân tích độ nhạy

Ước lượng ban đầu hiếm khi chắc chắn. Một tính năng có thể có impact cao trong các cuộc phỏng vấn nhưng frequency chưa xác định; chi phí bảo trì của API chưa biết do chưa có traffic thực tế.

### 9.1. Dùng khoảng giá trị thay cho một số giả định

Ví dụ với khả năng self-service namespace:

| Giả định | Kịch bản thấp | Kịch bản cơ sở | Kịch bản cao |
| --- | ---: | ---: | ---: |
| Yêu cầu đủ điều kiện/tháng | 25 | 42 | 60 |
| Tỷ lệ adoption | 40% | 65% | 80% |
| Tỷ lệ thành công | 75% | 90% | 95% |
| Lượt hoàn tất thành công/tháng | 7,5 | 24,57 | 45,6 |

Tính toán chỉ mang tính minh họa. Khoảng lớn cho thấy thứ tự ưu tiên có thể thay đổi mạnh khi adoption hoặc độ tin cậy tăng/giảm. Một đợt pilot nhỏ giúp kiểm chứng sẽ có giá trị hơn cố tinh chỉnh điểm tới hai chữ số thập phân.

### 9.2. Chọn thí nghiệm theo giá trị thông tin

Đối với giả thuyết chưa chắc chắn, có thể triển khai một bài kiểm tra ít tốn kém:

- Phỏng vấn thêm những nhóm **không dùng** template để xem có nhu cầu thực.
- Theo dõi một tuần số lần yêu cầu cấp tài nguyên, loại yêu cầu và bước chờ.
- Xây proof of concept hẹp cho một runtime và một môi trường, đo tỷ lệ hoàn tất.
- Thử tạo tài liệu có hướng dẫn và hướng sửa lỗi trước khi xây giao diện lớn.
- Làm spike kỹ thuật cho phần khó nhất: IAM, idempotency, cleanup hay policy.

Nếu thí nghiệm giúp tránh một capability có TCO cao nhưng ít nhu cầu, nó đã tạo giá trị dù chưa phát hành tính năng nào.

## 10. Phụ thuộc và giá trị của hành trình hoàn chỉnh

Nhiều khả năng IDP có giá trị mạnh nhất khi kết hợp:

~~~mermaid
flowchart LR
    A["Tạo HTTP service"] --> B["Khởi tạo repository"]
    A --> C["Cấp namespace dev/test"]
    A --> D["Pipeline build/test/deploy"]
    A --> E["Đăng ký service catalog"]
    A --> F["Log/metric cơ bản"]
    C --> G["IAM + quota + policy"]
    D --> G
    E --> H["Owner và runbook"]
~~~

Có thể xảy ra tình huống:

- Cải thiện catalog owner có điểm cao vì rẻ và được dùng rộng.
- Cấp namespace có điểm tương đối thấp vì xây phức tạp.
- Nhưng hành trình “Tạo và triển khai dịch vụ mới” chưa thể hoàn tất tự phục vụ nếu vẫn thiếu khả năng cấp namespace.

Khi đó, ưu tiên theo **giá trị của cả hành trình**, không đơn giản cộng điểm từng capability. Có thể quyết định xây một bản namespace hẹp theo quota dev/test để mở khóa golden path, thay vì một API tổng quát hỗ trợ mọi loại tài nguyên.

### 10.1. Đầu tư nền tảng chung có giá trị theo số hành trình tái sử dụng

Ví dụ một API quản lý ownership có thể phục vụ provisioning, audit, catalog và cleanup. Impact trực tiếp của API có thể khó đo vì người dùng không gọi nó như một tác vụ riêng. Hãy đánh giá:

- Bao nhiêu hành trình sẽ bị chặn nếu thiếu thành phần này?
- Có giảm nhân đôi quy trình ở các capability khác không?
- Có giảm chi phí duy trì hay rủi ro chung không?
- Có cách phát hành theo từng phần để tạo giá trị sớm không?

**Không cộng toàn bộ giá trị của mỗi golden path vào cùng API** nếu điều đó đếm trùng một lợi ích. Dùng dependency graph và mô tả đóng góp tương đối.

### 10.2. Chọn lát cắt nhỏ nhưng đủ từ đầu đến cuối

Một lát MVP có thể chỉ hỗ trợ:

- Một loại HTTP service phổ biến.
- Một hoặc hai runtime được kiểm thử.
- Môi trường dev/test, không nhận production.
- Quota chuẩn.
- Tạo repository, namespace, pipeline và lần deploy thử thành công.
- Owner, log cơ bản, trạng thái lỗi và hướng hỗ trợ.

Giới hạn phạm vi giúp giảm chi phí duy trì ban đầu nhưng không cắt các kiểm soát cốt lõi: quyền, policy, quota, audit, quản lý secret và khả năng thu hồi phải phù hợp với rủi ro.

## 11. Guardrail và công việc bắt buộc không nên bị chấm thấp

Với IDP, đội nền tảng không thể chỉ tối ưu giá trị thấy ngay của người dùng. Một rủi ro vượt quyền hoặc backup không được kiểm chứng có thể tác động tới toàn bộ hệ thống.

Một phương pháp ra quyết định:

~~~mermaid
flowchart TD
    A["Nhận cơ hội / yêu cầu"] --> B{"Bắt buộc theo rủi ro,\nnghĩa vụ hoặc incident?"}
    B -->|Có| C["Đánh giá mức nghiêm trọng,\nhạn và giảm thiểu"]
    B -->|Không| D["Xác minh nhu cầu và baseline"]
    D --> E["Ước lượng impact,\nfrequency, TCO"]
    E --> F{"Có bằng chứng đủ?"}
    F -->|Chưa| G["Discovery / pilot nhỏ"]
    G --> D
    F -->|Có| H["So sánh giá trị và phụ thuộc"]
    C --> I["Cân đối năng lực + lên kế hoạch"]
    H --> I
    I --> J["Thực hiện và đo outcome + guardrail"]
    J --> K["Giữ / cải tiến / mở rộng / dừng"]
~~~

Ví dụ các hạng mục có thể được xử lý bằng quy trình rủi ro độc lập:

- Vá lỗ hổng nghiêm trọng trong template hoặc runner dùng chung.
- Khắc phục API cấp quyền sai hoặc bỏ qua policy.
- Sửa quy trình thu hồi secret không có dấu kiểm toán.
- Đảm bảo owner và runbook của dịch vụ quan trọng luôn truy tìm được.
- Thực hiện nghĩa vụ ngừng hỗ trợ phiên bản runtime có rủi ro.

Các hạng mục này vẫn cần ước lượng công sức và thứ tự thực hiện, nhưng **không trì hoãn chỉ vì ít lượt click**.

## 12. Cân bằng đầu tư trong roadmap sản phẩm IDP

Một roadmap tốt làm rõ **vấn đề, kết quả và điều kiện thành công** của mỗi khoản đầu tư.

Có thể chia năng lực nhóm theo danh mục công việc, ví dụ:

| Dòng công việc | Mục đích | Dấu hiệu hoàn tất |
| --- | --- | --- |
| **Reliability, security, commitments** | Bảo vệ những gì đã được công bố và giảm rủi ro | SLI/SLO và guardrail đạt mục tiêu; lỗi nghiêm trọng xử lý |
| **Cải tiến hành trình hiện có** | Tăng tỷ lệ hoàn tất, giảm thời gian và hỗ trợ thủ công | Outcome theo cohort tốt lên |
| **Mở rộng phạm vi phục vụ** | Thêm runtime, môi trường, nhóm người dùng có nhu cầu đủ lớn | Độ bao phủ tăng mà vận hành vẫn ổn định |
| **Discovery / technical enabler** | Giảm bất định hoặc mở khóa khả năng dùng lại | Giả thuyết được kiểm chứng; dependency rõ |
| **Quản lý vòng đời / giảm TCO** | Ngừng cung cấp phần lỗi thời, giảm biến thể và tài nguyên mồ côi | Chi phí và tải vận hành giảm, không làm đứt gãy người dùng |

Tỷ lệ nguồn lực phân bổ cho các dòng là quyết định theo tình trạng từng tổ chức; không có tỷ lệ phổ quát bắt buộc. Khi incident tăng hoặc SLO giảm, phần dành cho độ tin cậy có thể cần tăng, kéo theo hoãn tính năng mới.

### 12.1. Ví dụ roadmap theo mục tiêu, không theo danh sách công cụ

| Horizon | Vấn đề / outcome | Hạng mục có thể triển khai | Điều kiện để chuyển tiếp |
| --- | --- | --- | --- |
| **Now** | Giảm lỗi tìm owner và runbook | Cập nhật nguồn metadata, sửa đồng bộ catalog | Tỷ lệ owner hợp lệ đạt ngưỡng thí điểm |
| **Now** | Kiểm chứng tạo dịch vụ tự phục vụ | Template HTTP + workflow namespace dev hẹp | Có người dùng thật deploy thành công |
| **Next** | Giảm hỗ trợ thủ công cho các nhóm đủ điều kiện | Trạng thái API, lỗi dễ sửa, quota và docs | Tỷ lệ hoàn tất và p75 cải thiện, guardrail ổn định |
| **Later / discovery** | Tìm hiểu nhu cầu cấp database production | Phỏng vấn, đánh giá backup/restore, chi phí và compliance | Có bằng chứng và chủ sở hữu vận hành |
| **Continuous** | Giữ hệ thống đáng tin và không vượt chi phí | Version upgrades, incident reviews, cleanup | SLO và giới hạn chi phí được đáp ứng |

Các mốc “Now / Next / Later” là thứ tự giả định, không phải hứa ngày phát hành. Công bố mức cam kết cùng giả thuyết để người dùng không nhầm ý tưởng với dịch vụ đã hỗ trợ.

### 12.2. Quyết định cải tiến, mở rộng hay ngừng đầu tư

Khi capability đang chạy, so sánh bốn tín hiệu:

| Tình trạng | Độ bao phủ nhu cầu | Thành công trong phạm vi | Hành động ưu tiên |
| --- | --- | --- | --- |
| Phạm vi hẹp nhưng hoạt động tốt | Thấp | Cao | Xem nhu cầu mở rộng offering |
| Phạm vi rộng nhưng trải nghiệm lỗi | Cao | Thấp | Sửa workflow, tài liệu, reliability |
| Phạm vi hẹp và trải nghiệm lỗi | Thấp | Thấp | Thu hẹp, sửa nền tảng hoặc kiểm tra lại JTBD |
| Phạm vi rộng và hoạt động tốt | Cao | Cao | Duy trì, kiểm soát TCO, cải tiến chọn lọc |

Thực tế vẫn cần đánh giá tính quan trọng của các nhóm chưa được phục vụ, chi phí dài hạn và mức độ tin cậy của dữ liệu.

## 13. Ví dụ xuyên suốt: ưu tiên roadmap cho một IDP

**Bối cảnh giả định:** Công ty Đại Phong có 20 nhóm phát triển sử dụng Kubernetes. Nhóm nền tảng gồm năm kỹ sư, cùng chịu trách nhiệm hạ tầng đang chạy và phát triển IDP.

Trong một tháng, họ quan sát:

- 50 yêu cầu tạo namespace dev/test; 35 yêu cầu thuộc cấu hình tiêu chuẩn.
- 24 yêu cầu khởi tạo dịch vụ HTTP.
- Nhiều người không tìm được owner/runbook trong service catalog vì metadata lỗi thời.
- Một nhóm ít sử dụng runtime đặc thù đề xuất template mới.
- Security phát hiện quyền cấp tài nguyên đang quá rộng và cần khắc phục.

Nhóm lập backlog sơ bộ gồm: sửa policy quyền, cải thiện owner/catalog, template HTTP, self-service namespace, template runtime hiếm và dashboard tương tác portal.

### 13.1. Thứ tự quyết định

**Bước 1 — Điều kiện bắt buộc:** Trước hết đánh giá mức nghiêm trọng và thời hạn xử lý quyền quá rộng. Nếu là rủi ro cần khắc phục ngay, thực hiện theo cơ chế security và bảo đảm kiểm soát đủ trước khi mở self-service. Điều này không phụ thuộc điểm popularity.

**Bước 2 — Khảo sát nhu cầu:** Phân biệt yêu cầu namespace tiêu chuẩn với những trường hợp production có mạng đặc thù; ghi số lượng, thời gian chờ, công sức hỗ trợ và tỷ lệ thất bại. Xác minh số người thực sự cần template HTTP.

**Bước 3 — Đánh giá chi phí:** Template runtime phổ biến có thể tự kiểm thử khi nâng cấp; runtime hiếm cần đội platform duy trì một pipeline, bộ kiểm thử và hình ảnh container riêng, làm tăng chi phí lâu dài. Self-service namespace cần bảo đảm IAM, quota, idempotency và cleanup.

**Bước 4 — Xét dependency:** Template HTTP mà không có đường cấp namespace vẫn phải chờ ticket. Nhóm chọn kết hợp một bản namespace self-service nhỏ với template HTTP để tạo một hành trình hoàn chỉnh, đồng thời sửa độ chính xác metadata của catalog.

**Bước 5 — Chọn pilot và chỉ số:** Thử với ba nhóm sử dụng dev/test; đo từ lúc bắt đầu yêu cầu đến lần deploy thử đầu tiên, tỷ lệ hoàn tất không cần can thiệp, lượng hỗ trợ và các lỗi policy.

### 13.2. Mô hình lợi ích và chi phí giả định

Đối với capability cấp namespace:

| Giả định | Giá trị |
| --- | ---: |
| Tổng yêu cầu/tháng | 50 |
| Yêu cầu đủ điều kiện | 35 |
| Adoption dự kiến trong 3 tháng đầu | 60% |
| Tỷ lệ workflow hoàn tất | 90% |
| Yêu cầu hoàn tất self-service/tháng | 35 × 0,60 × 0,90 = **18,9** |
| Công sức thao tác thủ công tránh được mỗi yêu cầu | 40 phút |
| Công sức tránh được/tháng | 18,9 × 40/60 = **12,6 giờ** |

Đây là **kịch bản dự báo**, chưa bao gồm thời gian chờ được rút ngắn, chi phí duy trì API hay việc nhu cầu có thể tăng khi tự phục vụ dễ hơn. Nhóm vẫn cần ước lượng TCO và theo dõi số tài nguyên tồn đọng, quota, lỗi chính sách sau khi phát hành.

### 13.3. Từ pilot đến quyết định tiếp theo

Giả sử sau pilot:

| Chỉ số | Trước pilot | Sau pilot | Diễn giải |
| --- | ---: | ---: | --- |
| Yêu cầu thuộc phạm vi | 30 | 28 | Mẫu nhỏ, cần theo dõi nhiều kỳ |
| Hoàn tất không cần platform can thiệp | 6/30 (20%) | 20/28 (71,4%) | Tăng tự phục vụ trong scope |
| p75 thời gian từ bắt đầu đến namespace READY | 1 ngày làm việc | 35 phút | Cần nhất quán mốc đo |
| Ticket cấp namespace | 22 | 8 | Tín hiệu giảm tải hỗ trợ |
| Tài nguyên thiếu owner | 2 | 0 | Tiến bộ nhưng chưa chứng minh không có rủi ro |

Sau pilot, nhóm phát hiện API thường thất bại do chưa giải thích quota rõ, còn service catalog thỉnh thoảng không cập nhật owner. Quyết định tiếp theo có thể là **sửa thông báo quota và đồng bộ catalog**, thay vì mở rộng ngay sang production hoặc thêm runtime thứ ba.

Nhóm cũng có thể quyết định không xây dashboard analytics mới vì chưa rõ quyết định sản phẩm nào cần nó. Họ giữ instrumentation tối thiểu đủ để đo outcome, rồi cân nhắc dashboard nâng cao khi nhu cầu phân tích thực sự xuất hiện.

### 13.4. Bản ghi quyết định giúp học từ quá khứ

Mỗi quyết định đầu tư nên có ngắn gọn:

~~~yaml
decisionId: idp-priority-2026-001
problem: "Cac nhom cho cap namespace dev/test thu cong"
chosenInvestment: "namespace self-service - dev/test scope"
alternatives:
  - "Improve ticket workflow"
  - "Broad infrastructure provisioning portal"
evidence:
  eligibleDemandPerMonth: 35
  majorPain: "Manual approval and handoff"
assumptions:
  expectedAdoption: 0.60
  expectedSuccess: 0.90
  maintenance: "To be validated during pilot"
guardrails:
  - iam-policy
  - quota
  - audit
  - owner-required
success:
  - "Increase end-to-end completion without manual intervention"
  - "Reduce p75 request-to-ready"
reviewAfter: "Pilot cohort and next monthly review"
owner: platform-product
status: planned
~~~

Các giá trị trong mẫu chỉ là minh họa. Lưu cả phương án không chọn và lý do giúp người review sau này phân biệt quyết định sai với tình huống thực tế đã thay đổi.

## 14. Kiểm tra hiệu quả sau phát hành

Ưu tiên là một vòng lặp, không kết thúc khi chuyển ticket sang “Done”.

~~~mermaid
flowchart LR
    A["Nghiên cứu nhu cầu + baseline"] --> B["Ước lượng impact, reach, TCO"]
    B --> C["Chọn pilot và guardrail"]
    C --> D["Phát hành + hỗ trợ"]
    D --> E["Đo outcome, sử dụng, chi phí, lỗi"]
    E --> F{"Đáng mở rộng?"}
    F -->|Có| G["Mở rộng phạm vi có điều kiện"]
    F -->|Chưa| H["Cải tiến / thu hẹp / dừng"]
    G --> A
    H --> A
~~~

Một buổi review theo nhịp phù hợp (chẳng hạn hàng tháng hoặc sau mỗi pilot) nên có:

- Baseline và kết quả hiện tại: số lượt đủ điều kiện, số lượt hoàn tất, thời gian p75, công sức hỗ trợ.
- Phân khúc: nhóm mới so với nhóm quen, loại workload, môi trường, phiên bản offering.
- Điểm ma sát: lỗi theo bước, trường hợp từ bỏ, yêu cầu ngoại lệ.
- Guardrail: quyền, policy, tài nguyên vô chủ, quota, chi phí, sự cố.
- Nỗ lực duy trì: thời gian sửa lỗi, nâng cấp, hỗ trợ, hạ tầng và công việc tồn đọng.
- Quyết định: tiếp tục, điều chỉnh scope, mở rộng, gộp với capability khác hoặc deprecate.

Nếu một capability hiếm được dùng, tìm nguyên nhân trước khi xóa. Có thể nó phục vụ yêu cầu hiếm nhưng bắt buộc; hoặc người dùng không tìm thấy; hoặc cách dùng chưa đủ tin cậy.

## 15. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Ưu tiên theo số người xin tính năng trong cuộc họp | Nhóm có tiếng nói lớn chi phối backlog | Đo job, nhu cầu đủ điều kiện, tần suất và tác động |
| Dùng số page view, click hoặc API call làm giá trị | Lặp request và retry làm phình số liệu | Đếm hành trình và kết quả người dùng |
| Chỉ tính công phát triển | Tăng gánh nặng nâng cấp, on-call, support | So sánh TCO trong cùng kỳ |
| Quy đổi mọi thời gian chờ thành lao động tiết kiệm | Tạo ROI ảo | Tách elapsed time và hands-on effort |
| Đánh giá điểm số đến hai chữ số như kết quả khách quan | Che giấu giả định yếu | Dùng khoảng, confidence và thảo luận độ nhạy |
| So roadmap tính năng với security incident bằng một điểm | Có thể trì hoãn xử lý rủi ro nghiêm trọng | Áp dụng lớp đánh giá bắt buộc |
| Xây từng API rời rạc có điểm cao | Người dùng vẫn không hoàn tất journey | Xem dependency và cắt lát dọc |
| Tập trung nhóm dễ phục vụ, bỏ nhóm có trách nhiệm quan trọng | Portfolio có adoption đẹp nhưng thiếu bao phủ thiết yếu | Theo dõi coverage theo phân khúc và rủi ro |
| Mở rộng self-service quá nhanh | Tài nguyên mồ côi, tăng chi phí, incident | Bắt buộc owner, IAM, quota, TTL và cleanup |
| Không xem lại sau release | Tiếp tục đầu tư dù không có outcome | Đặt kỳ đo, giả thuyết và điều kiện điều chỉnh |
| Bỏ qua version và ngừng hỗ trợ | Tích lũy nhiều template, API cũ | Có lifecycle, migration, deprecation rõ |

## 16. Bài tập thực hành

Một nhóm IDP có ba kỹ sư phát triển và một phần thời gian của SRE. Bốn yêu cầu đầu tư trong quý tới:

1. **Template Java mới:** 12 yêu cầu tạo dịch vụ/tháng; hiện mỗi yêu cầu mất trung bình 90 phút thao tác cấu hình. Chi phí xây khoảng 4 person-week và duy trì khoảng 2 person-week/năm.
2. **API cấp namespace dev/test:** 45 yêu cầu/tháng, 60% có thể tự động theo policy; giảm khoảng 30 phút thao tác cho mỗi yêu cầu thành công và có thể giảm đáng kể thời gian chờ. Xây 8 person-week, duy trì 6 person-week/năm.
3. **Cải thiện độ chính xác service catalog:** khoảng 150 lượt tra cứu owner có tác vụ thực sự/tháng; 20% trường hợp thông tin owner sai hoặc thiếu. Xây 3 person-week, duy trì 2 person-week/năm.
4. **Template cho runtime rất hiếm:** 3 yêu cầu/quý, giúp giảm 2 giờ thao tác mỗi yêu cầu; xây 3 person-week và duy trì 4 person-week/năm.

Ngoài ra, nhóm phát hiện một lỗ hổng IAM có thể cấp quyền không đúng cho tài nguyên production.

### Yêu cầu

1. Viết lại từng yêu cầu thành **problem statement** và **outcome**. Với catalog, cần hỏi thêm tác hại của thông tin owner sai.
2. Chỉ ra phần nào là **công việc bắt buộc vì rủi ro**; giải thích vì sao không đưa nó vào bảng xếp hạng popularity thông thường.
3. Ước tính số yêu cầu nằm trong phạm vi của API namespace mỗi tháng; nêu giả định còn thiếu để ước lượng lượt thành công thực tế.
4. So sánh TCO năm đầu của bốn ứng viên theo person-week, chỉ rõ phần nào chưa được tính.
5. Thiết kế một bảng chấm reach, impact, confidence rồi dùng công sức tổng để xếp thứ tự tham khảo. Không cần trùng một đáp án duy nhất; phải giải thích lý do chọn điểm.
6. Chọn một **lát đầu tư có thể pilot** trong quý và nêu dependency bắt buộc.
7. Đặt hai outcome metric, hai guardrail và một tiêu chí dừng hoặc điều chỉnh.
8. Đề xuất cách đưa kết quả pilot trở lại quyết định roadmap.

### Gợi ý tính toán và hướng xử lý

**API namespace:** Có 45 yêu cầu/tháng và 60% đủ điều kiện, tức **27 yêu cầu/tháng** thuộc phạm vi tiềm năng. Cần thêm adoption và success rate để ước tính lượt tự phục vụ thành công. Nếu giả sử adoption 70% và tỷ lệ thành công 90%:

\[
27\times 0.70\times 0.90=17.01
\]

Khoảng **17 yêu cầu hoàn tất/tháng** là dự báo có điều kiện; thời gian thao tác được loại bỏ tương ứng khoảng \(17\times 0.5=8.5\) giờ/tháng, chưa tính giảm thời gian chờ.

**TCO lao động năm đầu (chưa tính tích hợp bổ sung, hạ tầng, license, incident, migration):**

| Ứng viên | Xây (person-week) | Duy trì 12 tháng (person-week) | Tổng tối thiểu |
| --- | ---: | ---: | ---: |
| Template Java | 4 | 2 | 6 |
| API namespace | 8 | 6 | 14 |
| Chất lượng owner/catalog | 3 | 2 | 5 |
| Template runtime hiếm | 3 | 4 | 7 |

Lỗ hổng IAM cần xử lý theo mức độ nghiêm trọng và chính sách tổ chức trước khi mở quyền tự phục vụ. Với danh mục còn lại, catalog có thể đem lại hiệu quả rộng với chi phí thấp, nhưng API namespace mở khóa hành trình tạo service trọn vẹn. Có thể pilot phiên bản API hẹp cho dev/test, kết hợp template Java đang có hoặc bản cải tiến nhỏ, đồng thời sửa metadata owner cần thiết cho audit.

**Điều kiện thành công pilot:** tăng tỷ lệ hoàn tất tự phục vụ trong phạm vi đủ điều kiện và giảm p75 từ lúc bắt đầu yêu cầu đến khi namespace READY. Guardrail gồm sai quyền/vi phạm policy và tài nguyên không có owner hoặc vượt quota. Nếu tỷ lệ lỗi tăng, workflow không cung cấp trạng thái hoặc chi phí hỗ trợ vượt dự báo, cần sửa hoặc thu hẹp trước khi mở rộng.

## 17. Checklist trước khi chốt ưu tiên

| Câu hỏi | Đầu ra mong đợi |
| --- | --- |
| Có hiểu người dùng và công việc? | JTBD và vấn đề rõ; không chỉ tên công cụ |
| Có baseline thực tế? | Tần suất, thời gian, lỗi, hỗ trợ và phân khúc |
| Outcome có đo được? | Chỉ số, mẫu số, mốc start/end và kỳ đo |
| Phạm vi đủ điều kiện rõ? | Workload, environment, quyền, quota và ngoại lệ |
| Reach và frequency tách biệt? | Đếm nhóm/người và số job, loại retry trùng |
| Có tính chi phí duy trì? | TCO theo cùng kỳ, bao gồm hỗ trợ, nâng cấp và vận hành |
| Đã ghi bất định? | Confidence, khoảng ước lượng và cần học gì thêm |
| Có nghĩa vụ bắt buộc? | Security, incident, compliance và thời hạn được đánh giá riêng |
| Dependency đã rõ? | Hành trình có thể hoàn tất, enabler được xác định |
| Có pilot phù hợp? | Phạm vi hẹp nhưng sử dụng được từ đầu tới cuối |
| Có guardrail? | Policy, audit, owner, quota, chi phí và reliability |
| Có trách nhiệm và kỳ review? | Owner quyết định, đo sau phát hành và cách điều chỉnh |

## 18. Ghi nhớ

- **Impact** phản ánh mức cải thiện của công việc và kết quả người dùng; **frequency** là số lần nhu cầu xuất hiện; **reach** là phạm vi được hưởng lợi. Ba thước đo này khác với lượt click và lượt gọi API.
- Hãy đánh giá **giá trị dự kiến sau khi người dùng sử dụng thành công**. Đo rõ tác vụ đủ điều kiện, tỷ lệ adoption, success và thời gian thực sự tiết kiệm.
- Chi phí quyết định không dừng ở việc phát triển: tính **bảo trì, vận hành, hạ tầng, hỗ trợ, nâng cấp, bảo mật và ngừng hỗ trợ** trên cùng kỳ thời gian.
- RICE, WSJF hoặc bảng điểm nội bộ chỉ là công cụ hỗ trợ thảo luận. Chúng không thay thế nghĩa vụ bảo mật, phụ thuộc kỹ thuật, kinh nghiệm và phân tích bất định.
- Một **golden path hoàn chỉnh** có thể tạo giá trị cao hơn nhiều API hoặc template rời rạc có điểm đẹp trên giấy.
- Ra quyết định bằng vòng lặp **khám phá → giả thuyết → ưu tiên → pilot → đo outcome và guardrail → điều chỉnh**. Khi nhu cầu, chi phí hoặc sự tin cậy thay đổi, thứ tự ưu tiên cũng nên thay đổi.

**Câu hỏi tự kiểm tra:** Vì sao một API provisioning được gọi hàng nghìn lần/tháng vẫn có thể là khoản đầu tư kém hơn việc sửa độ chính xác owner trong service catalog? Bạn cần những dữ liệu nào để đưa ra quyết định hợp lý?
