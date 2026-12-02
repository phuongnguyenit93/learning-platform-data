# Cân bằng tốc độ xử lý, mức rủi ro và chất lượng bằng chứng

Một hệ thống thanh toán vừa tăng tỷ lệ lỗi từ 0,2% lên 18%. Kỹ sư on-call đề xuất rollback bản phát hành gần nhất, một người khác muốn kiểm tra thêm log để tìm nguyên nhân, còn nhóm dữ liệu cảnh báo rollback có thể không tương thích với schema mới. Trong khi các nhóm tranh luận, giao dịch tiếp tục thất bại. **Quyết định nào vừa nhanh, vừa đủ an toàn, lại dựa trên bằng chứng đáng tin cậy?**

Đây là một trong những năng lực cốt lõi của quản lý sự cố (*incident management*). Trong áp lực thời gian, tổ chức hiếm khi có đầy đủ thông tin. Nhưng hành động quá sớm khi chưa xem rủi ro có thể làm mất dữ liệu; chờ tới lúc chắc chắn nguyên nhân lại có thể khiến nhiều người dùng chịu tác động không cần thiết. Một đội ứng phó tốt biết **bằng chứng nào phải có trước khi hành động, điều chưa biết nào có thể chấp nhận tạm thời, hành động nào cần mức kiểm soát cao hơn và khi nào phải đánh giá lại**.

Trong chương **Tổng quan** của module **DEVOPS_INCIDENT_MANAGEMENT**, bài học này kết nối trực tiếp với phát hiện và đánh giá tác động, phân cấp SEV, Incident Command, điều tra và giảm thiểu, xác nhận khôi phục, truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cập nhật runbook và diễn tập. Đích đến là **khôi phục dịch vụ an toàn và bảo vệ người dùng**, không phải lập kỷ lục thao tác nhanh hay chứng minh một giả thuyết kỹ thuật bằng mọi giá.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **ba sức ép cạnh tranh** trong ứng phó: thời gian tác động tiếp diễn, rủi ro của hành động phục hồi và độ tin cậy của thông tin.
2. Phân biệt **bằng chứng về tác động, bằng chứng ủng hộ giả thuyết, bằng chứng cho phép hành động và bằng chứng xác nhận khôi phục**.
3. Đánh giá một phương án theo **tính đảo ngược, phạm vi ảnh hưởng, rủi ro dữ liệu, thời gian thực hiện, thời gian kiểm chứng và phương án dừng**.
4. Đưa ra quyết định khi chưa rõ nguyên nhân gốc, trong khi vẫn bảo vệ dữ liệu và giữ khả năng điều tra về sau.
5. Ghi nhận quyết định rõ ràng bằng các trường *facts, assumptions, unknowns, options, owner, expected signal, stop condition*.
6. Tổ chức phối hợp giữa Incident Commander, kỹ thuật, dữ liệu, bảo mật, truyền thông và hỗ trợ người dùng.
7. Kiểm chứng hiệu quả của biện pháp giảm thiểu, tuyên bố phục hồi đúng phạm vi và biến kinh nghiệm thành runbook, guardrail và diễn tập.

## 2. Tam giác quyết định: tốc độ – rủi ro – bằng chứng

Hãy hình dung ba câu hỏi phải được trả lời gần như đồng thời:

| Trục | Câu hỏi | Nếu xem nhẹ | Nếu đẩy tới cực đoan |
|---|---|---|---|
| **Tốc độ** | Người dùng còn bị ảnh hưởng trong bao lâu nếu chưa làm gì? | Thiệt hại tiếp tục tăng; mất cơ hội giảm phạm vi sự cố | Can thiệp vội vàng, nhiều thao tác chưa kiểm chứng, khó tìm tác dụng của từng thay đổi |
| **Mức rủi ro** | Hành động dự kiến có thể gây hậu quả mới, khó đảo ngược hoặc làm mất dữ liệu không? | “Sửa” một triệu chứng nhưng tạo lỗi nghiêm trọng hơn | Mọi hành động đều bị trì hoãn vì không có phương án tuyệt đối không rủi ro |
| **Chất lượng bằng chứng** | Chúng ta thực sự biết gì, còn chưa biết gì, và tín hiệu nào chứng minh hành động có ích? | Quyết định theo trực giác hoặc theo người nói to nhất | Chờ bằng chứng hoàn hảo, biến điều tra thành điểm nghẽn của phục hồi |

Ba trục không có mức tối ưu độc lập. Với một hành động **dễ đảo ngược, phạm vi nhỏ**, đội có thể chấp nhận ít bằng chứng nguyên nhân hơn, miễn có cơ sở tác động và cách kiểm tra kết quả. Với một hành động **phá hủy dữ liệu hoặc khó hoàn tác**, cần ngưỡng bằng chứng, quyền phê duyệt và kế hoạch bảo toàn chặt hơn, dù tốc độ quan trọng.

> **Nguyên tắc thực hành:** Thu thập đủ bằng chứng để chọn **hành động tiếp theo an toàn và có thể kiểm chứng**, không nhất thiết đủ bằng chứng để kết luận toàn bộ nguyên nhân gốc.

### 2.1. Cân bằng không có nghĩa chia đều 33% cho mỗi yếu tố

Tình huống có nguy cơ trừ tiền khách hàng hai lần không thể đánh đổi tính đúng đắn dữ liệu lấy vài phút uptime bằng cách tính điểm tùy ý. Một số rủi ro là **ràng buộc bắt buộc**: không được mất dữ liệu không thể tái tạo, không tạo thanh toán trùng, không lộ thông tin nhạy cảm hoặc vượt quyền thực hiện thao tác.

Trong phạm vi các phương án **đáp ứng điều kiện an toàn tối thiểu**, nhóm mới so sánh tốc độ, khả năng kiểm chứng, độ phức tạp và hiệu quả giảm tác động. Đối với hệ thống khác nhau, ràng buộc cũng khác nhau; chủ dịch vụ và người có thẩm quyền phải xác định chúng trước hoặc trong incident.

### 2.2. Chi phí của việc chờ cũng là rủi ro

Nếu 1.500 giao dịch mỗi phút đang thất bại, việc chờ thêm 10 phút để thu một loại log chưa chắc liên quan có thể khiến thêm khoảng 15.000 giao dịch bị ảnh hưởng, **theo giả định lưu lượng và tỷ lệ lỗi không đổi**. Đây là cách nhìn về *cost of delay*.

Tuy nhiên, đừng dùng phép nhân đó như dự báo chắc chắn: lưu lượng, tỷ lệ lỗi và hành vi retry có thể thay đổi. Điều cần làm là ghi **ước lượng có điều kiện**, kiểm tra xu hướng và đặt thời hạn cho bước thu thập bằng chứng.

## 3. Phân biệt bốn loại bằng chứng trong vòng đời incident

Một sai lầm phổ biến là hỏi “đã có đủ bằng chứng chưa?” mà không nói **bằng chứng để làm gì**.

| Loại bằng chứng | Quyết định cần hỗ trợ | Ví dụ | Không bắt buộc chứng minh |
|---|---|---|---|
| **Impact evidence – tác động** | Có incident không, cần SEV nào, ưu tiên luồng nào? | Tỷ lệ checkout thành công giảm, nhiều khách hàng gặp lỗi, dữ liệu ghi sai | Chưa cần biết dòng mã hoặc bên phụ thuộc gây ra |
| **Diagnostic evidence – chẩn đoán** | Giả thuyết nào đáng kiểm tra, phương án nào có triển vọng? | Trace cho thấy timeout tại chặng thanh toán, thay đổi cấu hình gần thời điểm lỗi | Chưa chắc là nguyên nhân gốc cuối cùng |
| **Action-safety evidence – an toàn thao tác** | Có được phép rollback/failover/replay/tạm dừng ghi không? | Cấu hình cũ tương thích, không có migration phá vỡ, có đường hoàn tác, dữ liệu được bảo toàn | Không cần chứng minh mọi cơ chế gây lỗi |
| **Recovery evidence – khôi phục** | Có thể tuyên bố mitigated/restored/closed ở phạm vi nào? | SLI theo vùng phục hồi, giao dịch thử an toàn đạt, queue và dữ liệu được kiểm tra | Không nhất thiết bản sửa lâu dài đã triển khai |

Ví dụ: một thay đổi cấu hình vừa xảy ra và lỗi tăng sau đó là **bằng chứng chẩn đoán** hữu ích. Nhưng trước rollback, phải có **bằng chứng an toàn** về tương thích dữ liệu và khả năng quay về phiên bản trước; sau rollback, phải có **bằng chứng khôi phục** từ hành trình người dùng. Không được dùng một deployment marker thay thế cả ba loại bằng chứng.

### 3.1. Đừng đánh đồng mức chắc chắn với số lượng log

Mười nghìn dòng log cùng xuất phát từ một collector hỏng không đáng tin hơn một kiểm tra giao dịch đầu cuối được thiết kế đúng. Chất lượng bằng chứng phụ thuộc vào:

- **Liên quan:** đo đúng người dùng, hành trình và rủi ro đang cần quyết định.
- **Chính xác:** định nghĩa metric, đồng hồ hệ thống, mã giao dịch và cách phân loại không sai.
- **Đầy đủ:** có bỏ sót request không tới backend, vùng ít lưu lượng, dữ liệu đến muộn hoặc lỗi phía client?
- **Kịp thời:** dữ liệu là trạng thái hiện tại hay đã trễ 15 phút?
- **Độc lập tương đối:** các nguồn xác nhận có chung một điểm lỗi hoặc cùng pipeline thu thập không?
- **Có thể kiểm tra lại:** liên kết đến query, trace, deployment/change record và bước kiểm tra.
- **Rõ mức bất định:** phân biệt sự thật đã quan sát, suy luận, giả định và điều chưa biết.

Không có một “thang điểm bằng chứng” áp dụng cho mọi hệ thống. Một trace theo correlation ID có thể rất mạnh để hiểu một request, nhưng không đủ đo phạm vi ảnh hưởng của tất cả khách hàng.

### 3.2. Bằng chứng âm tính cũng có giới hạn

“Không thấy lỗi trong log” không có nghĩa “không có lỗi”. Có thể exporter ngừng gửi, sampling loại mẫu, kết nối thất bại trước khi tới backend, hoặc luồng nghiệp vụ bị sai nhưng API vẫn trả HTTP 200. Cần phân biệt:

1. **Có dữ liệu cho thấy yêu cầu thành công.**
2. **Không thấy dữ liệu thất bại vì ít hoặc không có lưu lượng.**
3. **Không có dữ liệu do hệ thống quan sát đang hỏng.**

Các trường hợp này dẫn đến mức tin cậy khác nhau. Khi metric không đáng tin, synthetic checks, client telemetry, dữ liệu nghiệp vụ và phản ánh support trở nên quan trọng hơn.

## 4. Tách dữ kiện, giả thuyết, quyết định và kỳ vọng

Trong kênh incident, các câu sau dễ bị trộn lẫn:

- **Dữ kiện:** “Tỷ lệ checkout thất bại tại vùng A tăng từ 0,3% lên 18% từ khoảng 09:05.”
- **Giả thuyết:** “Có thể cấu hình timeout mới làm request kết thúc trước khi backend trả lời.”
- **Quyết định:** “Sau khi xác minh cấu hình cũ tương thích, sẽ rollback với người thực hiện được chỉ định.”
- **Kỳ vọng:** “Trong 5 phút sau rollback, tỷ lệ lỗi ở vùng A phải giảm đáng kể.”
- **Điều chưa biết:** “Chưa xác định toàn bộ giao dịch timeout có được xử lý thành công ở nhà cung cấp hay không.”

Nếu giả thuyết được kể lại như sự thật, nhóm có thể bỏ qua những nguyên nhân khác. Nếu quyết định không có kỳ vọng đo được, nhóm khó biết biện pháp có hiệu quả hay không.

### 4.1. Bảng quyết định nhanh

| Trường | Ví dụ ghi ngắn |
|---|---|
| **Impact** | Checkout vùng A: 18% yêu cầu hợp lệ thất bại, đang tăng |
| **Known facts** | Triệu chứng xuất hiện sau config rollout; trace có timeout |
| **Hypotheses** | Timeout mới quá ngắn; phụ thuộc payment chậm; retry tăng tải |
| **Unknowns** | Trạng thái một số giao dịch pending, replication và schema sau rollout |
| **Options** | Rollback; tắt nhánh tính năng; giới hạn retry; tiếp tục điều tra |
| **Safety constraints** | Không tạo thanh toán trùng; không được ghi hai nguồn dữ liệu |
| **Selected action** | Tạm dừng retry không an toàn, rollback cấu hình sau xác nhận tương thích |
| **Owner / authority** | Technical lead thực hiện; IC điều phối; data owner xác nhận phần dữ liệu |
| **Expected evidence** | Tỷ lệ good events tăng, giao dịch đầu cuối đúng, pending không tăng bất thường |
| **Stop/rollback condition** | Lỗi tăng, xuất hiện giao dịch trùng, metric bị thiếu hoặc thao tác không đúng phạm vi |
| **Reassessment time** | Đánh giá lại sau bước thao tác và khoảng quan sát đã nêu |

Mục tiêu không phải tạo biểu mẫu khiến người trực phải điền hàng chục trường trước mỗi hành động. Trong sự cố lớn, IC hoặc scribe ghi ngắn vào nguồn trạng thái chung; với tình huống đơn giản và runbook được kiểm chứng, một số điều kiện có thể được **chuẩn hóa từ trước**.

## 5. Quy tắc lựa chọn theo tính đảo ngược và phạm vi ảnh hưởng

Một thao tác khó hoàn tác cần cách đánh giá khác một thao tác có phạm vi hẹp và dễ đảo ngược.

| Hành động | Thường có thể đảo ngược? | Rủi ro cần xem | Cách tiếp cận |
|---|---|---|---|
| Tăng log hoặc mở trace sampling có giới hạn | Thường có, nhưng có chi phí | Tải, chi phí, dữ liệu nhạy cảm, quota | Thu bằng chứng trong khoảng ngắn, đặt giới hạn rồi tắt |
| Tắt feature flag của tính năng phụ | Thường có nếu được thiết kế tốt | Hành vi phụ thuộc, trạng thái phiên, công việc dang dở | Canary/phạm vi nhỏ, theo dõi SLI và luồng chính |
| Giảm traffic vào thành phần lỗi | Thường có nếu có routing phù hợp | Chuyển tải quá mức, khách hàng bị từ chối | Theo dõi capacity và thông báo về suy giảm có kiểm soát |
| Rollback cấu hình hoặc phiên bản ứng dụng | Có điều kiện | Schema, dữ liệu mới, dependency, thay đổi không tương thích | Kiểm tra khả năng tương thích và bằng chứng trước/sau |
| Failover database hoặc mở ghi vùng dự phòng | Khó hoặc có rủi ro cao | Replication lag, split-brain, điểm khôi phục, ghi hai nơi | Quyền phê duyệt, fencing, data owner, kế hoạch kiểm chứng |
| Replay hàng đợi giao dịch, chạy lại thanh toán | Có thể không đảo ngược tác dụng phụ | Trùng đơn/tiền, thứ tự, idempotency | Đối soát và giới hạn thử nghiệm trước khi thực hiện |
| Xóa dữ liệu, sửa trực tiếp production database | Thường khó phục hồi hoàn toàn | Mất bằng chứng, dữ liệu sai và nghĩa vụ tuân thủ | Tạm dừng, sao lưu/kiểm tra, phê duyệt và phương án phục hồi |

**Tính đảo ngược không phải thuộc tính cố định của lệnh.** “Rollback” có vẻ đơn giản nhưng có thể nguy hiểm nếu phiên bản cũ không đọc được dữ liệu do schema mới ghi. “Restart” có thể gây mất trạng thái bộ nhớ hoặc retry không idempotent. Hãy đánh giá rủi ro theo **ngữ nghĩa nghiệp vụ và kiến trúc thật**, không theo tên lệnh.

### 5.1. “Hai chiều” và “một chiều” là cách phân loại sơ bộ

- **Cửa hai chiều:** có thể thử và hoàn tác tương đối an toàn, phạm vi ảnh hưởng được giới hạn, có chỉ số để phát hiện sai. Phù hợp hành động sớm khi bằng chứng chưa hoàn chỉnh.
- **Cửa một chiều:** khó đảo ngược, tạo side effect với dữ liệu, quyền, tiền hoặc sự tin cậy của khách hàng. Cần ngưỡng kiểm chứng và thẩm quyền cao hơn.

Một nhóm tốt cố gắng **biến hành động một chiều thành nhiều bước nhỏ có thể kiểm chứng**: shadow mode, dry-run, canary, chỉ đọc, đối soát mẫu, backup độc lập, khóa một nguồn ghi, rồi mới mở rộng.

### 5.2. Blast radius là một phần của mức rủi ro

Giả sử có hai phương án giảm tác động tương tự:

- Thay đổi timeout cho **100%** khu vực và tenant trong một lượt.
- Thay đổi timeout ở **một canary đủ đại diện** với khả năng tự dừng.

Nếu phép thử canary đủ nhạy với lỗi cần phát hiện và không vi phạm ràng buộc an toàn, phương án thứ hai có thể hạn chế phạm vi hậu quả. Nhưng canary cũng có giới hạn: lưu lượng ít, sai phân khúc, phụ thuộc chung hoặc lỗi xảy ra chậm sau rollout. **Phạm vi nhỏ không tự động đồng nghĩa không rủi ro**.

## 6. So sánh phương án bằng rủi ro của hành động và rủi ro không hành động

Đội ứng phó thường xem xét rủi ro “nếu làm” nhưng quên rủi ro “nếu tiếp tục chờ”. Một khung phù hợp là so sánh:

1. **Tác động hiện tại:** số lượng, mức nghiêm trọng, xu hướng và các nhóm người dùng.
2. **Chi phí tiếp tục chờ:** tác động dự kiến tăng, error budget bị tiêu hao, backlog và rủi ro dữ liệu.
3. **Lợi ích của hành động:** phạm vi người dùng dự kiến được phục hồi, tốc độ, khả năng duy trì.
4. **Hậu quả xấu của hành động:** mất dữ liệu, trạng thái trùng, gián đoạn mới, làm mất khả năng điều tra.
5. **Mức không chắc chắn:** thiếu số đo nào, việc thu thêm dữ kiện có thay đổi quyết định không?
6. **Khả năng đảo ngược và dừng sớm:** biết ngay khi sai và ngăn lan rộng bằng cách nào?

Có thể hình dung sơ bộ:

\[
\text{Rủi ro kỳ vọng} \approx \Pr(\text{kịch bản xấu}) \times \text{mức thiệt hại}
\]

Nhưng trong incident thường **không có xác suất đáng tin**; công thức chỉ nhắc rằng một sự kiện ít gặp nhưng hậu quả cực lớn vẫn đáng quan tâm. Không nên điền xác suất tưởng tượng như “2% khả năng mất dữ liệu” rồi coi điểm số là chân lý.

### 6.1. Ma trận đánh giá phương án định tính

| Yếu tố | Thấp | Trung bình | Cao |
|---|---|---|---|
| **Rủi ro dữ liệu khi thực hiện** | Không có side effect, có thể đảo ngược | Có trạng thái dở dang, cần kiểm tra | Có thể mất, ghi trùng hoặc làm sai dữ liệu không thể đối soát |
| **Phạm vi ảnh hưởng mới** | Một canary nhỏ, được cô lập | Một dịch vụ/khu vực | Nhiều vùng, luồng cốt lõi hoặc nhiều người dùng |
| **Độ tin cậy của cách kiểm chứng** | Tín hiệu end-to-end rõ, nguồn đo khỏe | Chỉ có một số proxy hữu ích | Không có quan sát đáng tin hoặc tác động bộc lộ rất chậm |
| **Thời gian tới lợi ích** | Vài phút và nhìn được kết quả | Phụ thuộc triển khai/quá trình warm-up | Phải tái tạo hoặc chờ đồng bộ dài |

“Thấp/trung bình/cao” phải được gắn với thang nội bộ. **Không cộng các nhãn thành điểm duy nhất để vượt qua điều kiện an toàn bắt buộc**. Dùng ma trận để mở cuộc trao đổi đúng vấn đề và chỉ định người cần tham gia.

### 6.2. Quyết định có hạn thời gian

IC có thể đặt một mốc đánh giá lại: “Chúng ta có một phương án rollback tương đối an toàn, nhưng cần xác nhận schema trong hai phút; nếu chưa xác nhận được, chuyển sang cô lập traffic và đánh giá phương án khác.” Mốc này là **kỷ luật điều phối**, không phải lý do bỏ qua kiểm chứng dữ liệu.

Đặt thời hạn cho **việc thu thập thông tin ít giá trị**, còn các điều kiện an toàn bắt buộc vẫn phải được đáp ứng hoặc thay bằng một phương án khác an toàn hơn.

## 7. Giá trị của thông tin: điều tra nào đáng thực hiện ngay?

Không phải câu hỏi kỹ thuật nào cũng đáng trả lời trong những phút đầu. Hãy ưu tiên thông tin có khả năng **thay đổi lựa chọn hành động**.

| Câu hỏi muốn kiểm tra | Thời gian ước lượng | Có thể đổi quyết định gì? | Ưu tiên khi incident |
|---|---|---|---|
| Rollback phiên bản cũ có đọc được schema hiện tại không? | Ngắn nếu có dữ liệu change/migration | Quyết định rollback an toàn hay cần phương án khác | Rất cao trước rollback |
| Bao nhiêu giao dịch đang “unknown” ở nhà cung cấp? | Có thể thu gần thời gian thực | Quyết định có cho retry, đối soát hoặc tạm khóa ghi không | Rất cao khi có rủi ro trùng tiền |
| Lỗi có xuất hiện tại canary/phiên bản cũ không? | Có thể nhanh nếu có phân đoạn | Tăng/giảm độ tin cậy giả thuyết rollout | Cao |
| Dòng mã cụ thể gây timeout ở tầng nào? | Có thể nhiều giờ | Hữu ích cho permanent fix, chưa chắc đổi biện pháp rollback | Trung bình hoặc làm song song |
| Tái tạo toàn bộ lịch sử request của một tháng | Có thể rất lâu | Ít khả năng đổi quyết định giảm thiểu tức thời | Sau khôi phục, nếu cần |
| Tỷ lệ lỗi checkout theo vùng hiện tại còn tăng không? | Nhanh | Ảnh hưởng tới SEV, ưu tiên và kiểm chứng hành động | Rất cao, theo dõi liên tục |

### 7.1. Ba câu hỏi trước mỗi tác vụ điều tra

1. **Quyết định nào sẽ được thay đổi bởi kết quả?** Nếu không có quyết định cụ thể, có thể hoãn.
2. **Có thể lấy dữ liệu theo cách ít rủi ro hơn không?** Ví dụ dùng read-only query, metric hoặc trace có sẵn thay vì chạy debug script trên production.
3. **Độ trễ và độ tin cậy dữ liệu có phù hợp với quyết định không?** Một báo cáo batch cách đây một giờ có thể không phản ánh sau rollback.

Khi điều tra nguyên nhân gốc và giảm thiểu có thể chạy song song, IC nên phân vai để **người điều tra không làm chậm người phục hồi**. Giả thuyết vẫn được ghi và kiểm chứng sau.

### 7.2. Thu thập bằng chứng nhưng không làm hỏng hiện trường

Một số thao tác khôi phục có thể xóa log trong bộ nhớ, reset counter, dọn queue hoặc làm mất dấu trạng thái lỗi. Khi không làm tăng tác hại cho người dùng, có thể:

- Chụp mốc các chỉ số quan trọng, deployment/config diff và query liên quan.
- Ghi thời điểm, người thực hiện và mã change trước khi thao tác.
- Lưu correlation ID hoặc transaction ID cần đối soát, không lưu dữ liệu nhạy cảm vào kênh rộng.
- Tránh xóa queue/log hoặc thay đổi trực tiếp dữ liệu chỉ để “làm sạch” dashboard.
- Với nghi ngờ xâm nhập, phối hợp quy trình ứng phó an ninh và bảo toàn bằng chứng.

Nhưng không nên trì hoãn thao tác bảo vệ người dùng **chỉ để thu đủ log thuận tiện cho postmortem**, trừ khi việc bảo toàn có ràng buộc pháp lý/bảo mật và thẩm quyền tương ứng. Thứ tự ưu tiên cần được quyết định theo tình huống thực tế.

## 8. Mức độ chắc chắn cần phù hợp với loại quyết định

Thay vì đòi “100% chắc chắn”, hãy phân biệt:

| Quyết định | Điều tối thiểu cần biết | Điều có thể chờ |
|---|---|---|
| **Khai báo incident** | Có bằng chứng hợp lý về suy giảm/rủi ro và nhu cầu ứng phó | Nguyên nhân gốc, dòng mã gây lỗi |
| **Gán SEV ban đầu** | Hành trình, phạm vi, mức ảnh hưởng, xu hướng, nguy cơ dữ liệu | Con số người dùng cuối cùng chính xác |
| **Dừng rollout mới** | Tín hiệu bất thường đủ đáng tin và thẩm quyền theo policy | Chứng minh lỗi là của bản release |
| **Rollback cấu hình** | Tương thích, phạm vi thao tác, rủi ro dữ liệu, tín hiệu xác nhận | Toàn bộ cơ chế lỗi |
| **Failover có ghi dữ liệu** | Nguồn ghi, replication lag, chống split-brain, điểm khôi phục, quyền quyết định | Tối ưu kiến trúc dài hạn |
| **Replay giao dịch** | Kết quả hiện tại, idempotency và quy tắc chống trùng đã kiểm chứng | Tất cả cải tiến code dài hạn |
| **Tuyên bố restored** | Người dùng thực hiện được hành trình quan trọng, SLI và dữ liệu đạt tiêu chí | Permanent fix và toàn bộ postmortem |
| **Đóng và bàn giao** | Hậu quả còn lại có phạm vi, chủ sở hữu và kế hoạch phù hợp chính sách | Mọi action item đã triển khai xong |

**SEV có thể thay đổi.** Khi dữ liệu mới cho thấy ảnh hưởng lan rộng hoặc rủi ro dữ liệu cao hơn, IC cần tăng cấp/huy động; nếu bằng chứng loại trừ tác động, có thể điều chỉnh. Điều quan trọng là **ghi tại sao quyết định thay đổi**, không coi việc sửa đánh giá ban đầu là một thất bại cá nhân.

## 9. Incident Command giúp tốc độ và chất lượng không xung đột

Trong một incident lớn, nhiều người giỏi cùng thao tác nhưng không phối hợp có thể tạo rủi ro nhiều hơn một người chậm. **Incident Commander (IC)** không nhất thiết là chuyên gia giỏi nhất về root cause; IC giữ nhịp quyết định, bức tranh tác động và đường truyền thông.

| Vai trò | Trách nhiệm trong cân bằng speed–risk–evidence |
|---|---|
| **Incident Commander** | Xác định mục tiêu người dùng, chỉ định vai trò, điều phối lựa chọn, giới hạn thời gian đánh giá và nhịp cập nhật |
| **Technical/Operations Lead** | Đưa phương án kỹ thuật, nêu rủi ro/phương án hoàn tác, thu bằng chứng và chỉ đạo thực hiện |
| **Data Owner/Domain SME** | Đánh giá hậu quả dữ liệu, tính nhất quán, khả năng replay, điều kiện an toàn cho failover/restore |
| **Communications Lead** | Truyền thông điều đã biết/chưa biết, kết quả giảm thiểu và hướng dẫn an toàn một cách nhất quán |
| **Scribe/Timeline Keeper** | Ghi dữ kiện, giả thuyết, quyết định, người thao tác, thời gian, kết quả và điểm đánh giá lại |
| **Support/Business Liaison** | Xác minh tác động thực tới người dùng, nêu trường hợp ưu tiên, theo dõi ticket và hậu quả |
| **Change/Security Authority** | Cung cấp quyền hoặc phê duyệt theo chính sách khi hành động có rủi ro thay đổi/dữ liệu/an ninh cao |

Ở đội nhỏ, một người có thể giữ nhiều vai; điều kiện là **ai chịu trách nhiệm điều phối, ai chịu trách nhiệm thao tác và ai xác nhận kết quả phải được công bố rõ**.

### 9.1. Một nhịp cập nhật có cấu trúc

Trong incident bridge, IC có thể yêu cầu cập nhật ngắn theo trình tự:

1. **Impact:** dịch vụ/người dùng đang ra sao? SLI và rủi ro chính có thay đổi?
2. **Facts:** bằng chứng mới nào đáng tin? Dữ kiện nào cũ hoặc không còn đúng?
3. **Options:** tối đa vài phương án hiện khả thi, kèm rủi ro lớn nhất.
4. **Decision:** chọn phương án nào, ai thực hiện, theo thẩm quyền nào?
5. **Expected signal:** sau bao lâu và dùng gì để biết có hiệu quả?
6. **Next checkpoint:** nếu không đạt thì dừng, đảo ngược hoặc leo thang ra sao?

Thời gian họp không nên kéo dài chỉ vì muốn mọi người đều giải thích toàn bộ giả thuyết. Các nhánh điều tra có thể hoạt động riêng và báo kết quả theo nhịp.

### 9.2. Một người đưa lệnh, nhiều người phản biện rủi ro

Đối với thao tác có khả năng làm thay đổi dữ liệu:

- Người đề xuất giải thích mục tiêu và bằng chứng.
- Một người phù hợp kiểm tra rủi ro quan trọng, ví dụ tương thích schema hoặc nguồn ghi.
- Người có thẩm quyền ra quyết định theo chính sách.
- Người thực hiện xác nhận lệnh, phạm vi và điều kiện dừng.
- Một người quan sát SLI, lỗi dữ liệu và khả năng hoàn tác.

Không có nghĩa mọi thao tác nhỏ cần một hội đồng duyệt. Mục tiêu là **giảm sai sót trong thay đổi nguy hiểm mà không làm nghẽn thao tác an toàn, đã được chuẩn hóa**.

## 10. Vòng lặp quyết định: hành động nhỏ, quan sát, điều chỉnh

~~~mermaid
flowchart TD
    A["Quan sát tác động: SLI, ticket, dữ liệu, nguy cơ"] --> B["Phân biệt fact, hypothesis, unknown"]
    B --> C["Chọn mục tiêu giảm hại và phương án khả thi"]
    C --> D{"Có đáp ứng ràng buộc an toàn?"}
    D -- "Không / chưa biết điều bắt buộc" --> E["Chọn phương án ít rủi ro hơn hoặc kiểm chứng điều kiện thiết yếu"]
    E --> C
    D -- "Có" --> F["Gán owner, expected signal và stop condition"]
    F --> G["Thực hiện thay đổi có kiểm soát"]
    G --> H["Quan sát trước/sau, SLI và kết quả nghiệp vụ"]
    H --> I{"Giảm tác động mà không gây hại mới?"}
    I -- "Không" --> J["Dừng/hoàn tác/leo thang, cập nhật giả thuyết"]
    J --> B
    I -- "Có" --> K["Xác minh restored theo phạm vi và khoảng ổn định"]
    K --> L["Thông báo, bàn giao tồn đọng, postmortem và cải tiến"]
~~~

Vòng lặp giúp hành động khi chưa biết tất cả nhưng **không hành động mù quáng**. Một phương án tốt có kết quả mong đợi và tín hiệu báo sớm nếu sai.

### 10.1. Ví dụ về điểm dừng

Khi bật feature flag fallback:

- **Kỳ vọng:** tỷ lệ thanh toán mới thành công tăng, p95 latency giảm, không tăng giao dịch chưa rõ trạng thái.
- **Dừng:** tỷ lệ lỗi vẫn tăng, phụ thuộc dự phòng quá tải, bắt đầu phát sinh giao dịch trùng hoặc không đo được kết quả.
- **Hành động khi dừng:** tắt flag, khôi phục routing và cập nhật IC về kết quả/giả thuyết.

Điểm dừng cần được định nghĩa **trước thao tác** nếu có thể. Không đợi tới khi nhìn thấy hậu quả rồi mới tranh luận số liệu nào đủ xấu.

### 10.2. Quan sát đủ lâu nhưng không cố chờ một con số phổ quát

Tác động của rollback có thể hiện trong vài phút đối với API đồng bộ nhưng cần nhiều chu kỳ với queue, batch, cache hoặc data replication. Khoảng quan sát phù hợp dựa trên độ trễ của nghiệp vụ, retry và phụ thuộc. Cần phân biệt:

- **Mitigated:** ảnh hưởng đã giảm đáng kể nhưng chưa chứng minh toàn bộ luồng phục hồi.
- **Restored:** dịch vụ chính đạt tiêu chí và ổn định trong phạm vi được công bố.
- **Recovery follow-up:** dữ liệu/đơn hàng/ticket còn tồn cần chủ sở hữu xử lý.
- **Permanent fix:** cơ chế và điều kiện góp phần đã được sửa, triển khai và kiểm chứng lâu dài.

“Alert không còn đỏ” chỉ là một tín hiệu, **không phải toàn bộ bằng chứng phục hồi**.

## 11. Phân biệt speed of mitigation, speed of restoration và speed of learning

Đội ứng phó cần cân bằng các mốc thời gian khác nhau:

| Chỉ số/khái niệm | Ý nghĩa | Cách dùng đúng |
|---|---|---|
| **Time to detect** | Từ khi ảnh hưởng bắt đầu đến khi có tín hiệu được nhận diện theo định nghĩa | Kiểm tra khoảng trống của quan sát và support |
| **Time to acknowledge** | Từ khi cảnh báo được gửi đến lúc người trực xác nhận | Đo hiệu quả đường gọi, chưa đo tác động đã giảm |
| **Time to mitigate** | Từ lúc ảnh hưởng bắt đầu đến khi có giảm thiểu đáng kể | Đo tiến độ bảo vệ người dùng |
| **Time to restore** | Từ lúc ảnh hưởng bắt đầu đến khi đạt tiêu chí dịch vụ restored | Không thay thế kiểm tra hậu quả dữ liệu |
| **Time to reconcile** | Thời gian xử lý các trạng thái nghiệp vụ chưa rõ, nếu có | Không bỏ quên giao dịch sau khi API phục hồi |
| **Lead time for permanent fix** | Thời gian để đưa sửa lỗi lâu dài vào vận hành | Không nên buộc đội chờ fix hoàn chỉnh mới mitigation |
| **Action-item validation** | Cải tiến sau sự cố có thực sự làm giảm rủi ro không | Cần bằng chứng test/diễn tập, không chỉ ticket closed |

Thuật ngữ **MTTR** có nhiều cách giải thích (*restore*, *repair*, *recover*) nên phải nêu định nghĩa khi báo cáo. Việc ép đội chỉ giảm một con số có thể tạo động cơ đóng incident quá sớm, bỏ qua data integrity hoặc ẩn ảnh hưởng thực tế.

## 12. Case study: checkout lỗi sau rollout, rollback có nguy cơ dữ liệu

**Bối cảnh giả định:** Nền tảng thương mại điện tử triển khai cấu hình timeout mới lúc 14:00. Ở lưu lượng cao, một phần request phía client timeout nhưng giao dịch phía provider có thể đã hoàn tất. Các thời điểm, số lượng và tỷ lệ trong bài là ví dụ học tập, không phải báo cáo sự cố thật.

### 12.1. Dữ kiện theo thời gian

| Mốc (UTC+7) | Bằng chứng/diễn biến | Điểm quyết định |
|---|---|---|
| **14:00** | Config timeout được rollout | Có deployment marker; chưa thể kết luận nhân quả |
| **14:04** | Checkout success SLI vùng A giảm, request timeout tăng | Xác minh tác động và phân đoạn |
| **14:07** | Support nhận nhiều ticket về giao dịch không rõ trạng thái | Nhận diện nguy cơ người dùng bấm lại |
| **14:09** | On-call xác nhận qua synthetic check, mở incident theo SEV phù hợp | Phân vai IC, technical lead, communications |
| **14:12** | Technical lead đề xuất rollback, kỹ sư dữ liệu chưa rõ schema mới tương thích không | Đây là điều kiện an toàn cần kiểm chứng |
| **14:15** | Phân tích change cho thấy rollback config **không** đổi schema, không tác động định dạng dữ liệu; các giao dịch pending vẫn cần theo dõi | Có cơ sở an toàn cho rollback config, chưa được phép replay thanh toán |
| **14:18** | Rollback config thực hiện, tiếp tục quan sát giao dịch mới | Kiểm tra cả SLI và trạng thái nghiệp vụ |
| **14:24** | Tỷ lệ lỗi giảm mạnh; synthetic transaction an toàn thành công | Đạt mức mitigated, chưa đủ tuyên bố mọi hậu quả đã xong |
| **14:32** | Các khu vực kiểm tra ổn định, giao dịch mới không phát sinh lỗi tương tự | IC xem xét restored theo tiêu chí |
| **14:38** | 84 giao dịch cũ cần đối soát từ provider | Bàn giao người sở hữu và thông tin hỗ trợ |
| **Sau đó** | Postmortem, kiểm thử timeout, canary/alert và runbook | Chuyển thành phòng vệ dài hạn |

### 12.2. Tại 14:12: quyết định nào hợp lý?

**Phương án A – Rollback ngay không kiểm tra tương thích.** Nhanh nếu mọi thứ thuận lợi, nhưng có thể làm hỏng dữ liệu nếu schema không tương thích. Không đáp ứng điều kiện an toàn khi thông tin thiết yếu còn thiếu.

**Phương án B – Đợi điều tra root cause hoàn chỉnh rồi mới giảm thiểu.** Có thể mất nhiều giờ trong khi giao dịch tiếp tục thất bại. Chưa chắc thông tin tăng thêm giúp quyết định.

**Phương án C – Tạm ngăn retry thiếu an toàn, phân công kiểm tra tương thích có giới hạn, sau đó rollback config nếu đủ điều kiện.** Giữ hoạt động điều tra và giảm thiểu song song, đánh đổi vài phút để giảm rủi ro gây hại mới. Trong bối cảnh giả định, C là cách hợp lý hơn.

Với kiến trúc khác, kết luận có thể khác: rollback không an toàn thì cần phương án cô lập hoặc suy giảm có kiểm soát. **Không có mệnh lệnh “luôn rollback trong incident”**.

### 12.3. Những bằng chứng bắt buộc và chưa bắt buộc

Trước rollback config:

- Phạm vi thay đổi và phiên bản mục tiêu.
- Xác nhận không có migration hoặc thay đổi tương thích ảnh hưởng dữ liệu.
- Ai được quyền thực hiện, điều kiện dừng và khả năng hoàn tác.
- Tín hiệu quan sát sau thao tác: SLI, giao dịch đầu cuối và lỗi dữ liệu.

Có thể điều tra sau:

- Cơ chế chính xác của phân phối độ trễ backend.
- Vì sao kiểm thử staging không phản ánh sản xuất.
- Thiết kế lại timeout/retry, thêm guardrail phát hành.
- Phân tích đầy đủ số giao dịch cũ và phương án sửa dài hạn.

**Đối soát giao dịch pending** vẫn phải được quản lý ngay, vì người dùng cần được bảo vệ; điều này không đồng nghĩa phải kết thúc mọi đối soát trước khi rollback cấu hình.

### 12.4. Nếu metric “đẹp” vì lưu lượng bị chặn?

Sau rollback, giả sử tỷ lệ success của checkout đạt 100%, nhưng traffic giảm xuống 5% bình thường vì DNS/ingress vẫn từ chối phần lớn kết nối. Khi đó, mẫu số metric ứng dụng đã giảm và có thể **che giấu việc dịch vụ vẫn không truy cập được**.

Để tuyên bố restored, cần kiểm tra nguồn lưu lượng, synthetic probes từ khu vực bị ảnh hưởng, error rates ở ingress/client, hành trình nghiệp vụ, backlog và phản ánh khách hàng. **Thay đổi cách thu thập hoặc phân phối traffic có thể làm SLI “tốt lên” mà người dùng chưa được phục vụ tốt hơn.**

## 13. Khi nào nên dừng, leo thang hoặc chọn phương án khác?

Các dấu hiệu đỏ cần đánh giá lại ngay:

1. **Dữ liệu có thể bị hỏng hoặc trùng:** rollback/failover/replay chưa biết nguồn ghi và cơ chế idempotency.
2. **Không có tín hiệu xác minh đáng tin:** hệ thống quan sát chết, không có kênh kiểm tra end-to-end hoặc mẫu số bị sai.
3. **Thao tác có thể xóa bằng chứng hoặc phá hủy dữ liệu:** dọn queue, restore từ backup cũ hoặc thao tác trực tiếp bảng production.
4. **Nhiều nhóm cùng thay đổi hệ thống:** khó quy kết tác dụng, nguy cơ tương tác không mong muốn.
5. **Phạm vi ảnh hưởng đang lan:** phương án trước không cải thiện hoặc tạo lỗi tại phụ thuộc khác.
6. **Không đủ quyền hay chuyên môn:** cần escalation đến data/security/change authority theo chính sách.
7. **Biện pháp phụ thuộc một giả thuyết chưa được xác minh:** có lựa chọn an toàn hơn để giới hạn tác động trong khi điều tra.

### 13.1. “Không có đủ bằng chứng” cần dẫn tới hành động cụ thể

Thay vì “cứ tiếp tục theo dõi”, hãy ghi:

> Chưa thể mở ghi tại vùng B vì không xác nhận được replication lag và vùng A đã bị fence. DR lead chịu trách nhiệm kiểm tra trạng thái nguồn ghi, Data Owner xác nhận điểm khôi phục; trong khi đó giữ ứng dụng ở chế độ chỉ đọc và thông báo các thao tác ghi đang tạm dừng. Đánh giá lại khi có bằng chứng kiểm tra hoặc khi thay đổi phạm vi ảnh hưởng.

Cách diễn đạt này biến sự không chắc chắn thành **một công việc có chủ sở hữu và phương án bảo vệ hiện tại**, không làm mọi người đứng yên.

### 13.2. Đừng dùng cấp SEV để bỏ qua kiểm soát an toàn

SEV1 yêu cầu tốc độ phản ứng và nguồn lực cao, không có nghĩa kỹ sư được phép chạy lệnh có thể phá dữ liệu mà không kiểm tra. Một số thủ tục khẩn có thể dùng quyền phê duyệt rút gọn hoặc chuẩn hóa trước để không tốn thời gian, nhưng vẫn cần **đúng người, đúng phạm vi, đúng bằng chứng và đường kiểm chứng**.

## 14. Truyền thông khi bằng chứng chưa hoàn chỉnh

Trong incident, communications lead không cần đợi root cause mới cập nhật người dùng. Nhưng cũng không được biến giả thuyết thành kết luận chắc chắn.

### 14.1. Những thông tin nên công bố

- **Điều đã xác nhận:** chức năng, phạm vi, triệu chứng, thời điểm gần đúng.
- **Điều còn đang xác minh:** rủi ro giao dịch pending, nhóm người dùng chưa đo được, tình trạng dữ liệu.
- **Hành động đang tiến hành:** rollback, giới hạn chức năng hoặc khôi phục phụ thuộc ở mức có thể tiết lộ.
- **Hướng dẫn an toàn:** có nên thử lại không, khi nào cần liên hệ hỗ trợ, nơi kiểm tra trạng thái.
- **Mốc cập nhật tiếp theo:** thời gian sẽ có thông tin, kể cả khi chưa biết ETA khôi phục.

### 14.2. Ví dụ thông điệp khi chưa rõ kết quả thanh toán

> **14:16 (UTC+7) — Đang xử lý.** Chúng tôi đã xác nhận một số người dùng tại vùng A gặp lỗi khi hoàn tất thanh toán từ khoảng 14:04. Đội kỹ thuật đang thực hiện biện pháp giảm thiểu và kiểm tra những giao dịch chưa hiển thị kết quả rõ ràng. Nếu giao dịch của bạn đang ở trạng thái “đang xử lý”, vui lòng chưa tạo lại cùng một đơn cho tới khi hệ thống hoặc bộ phận hỗ trợ xác nhận kết quả. Chúng tôi sẽ cập nhật tiếp vào **14:31 (UTC+7)**.

Hướng dẫn không thử lại chỉ phù hợp khi đã được đội nghiệp vụ xác minh an toàn cho trường hợp cụ thể. Nếu người dùng phải làm khác, thông điệp cần phản ánh đúng cách sản phẩm xử lý idempotency và giao dịch pending.

### 14.3. Khi bằng chứng thay đổi, thông điệp cũng phải thay đổi

Ban đầu có thể nói “đang điều tra khả năng liên quan tới bản phát hành gần nhất”. Sau khi có kiểm chứng, có thể nói “đã xác định thay đổi cấu hình timeout góp phần gây lỗi”. Sau khi restored, thông báo **phạm vi và bằng chứng khôi phục**, đồng thời nêu những giao dịch chưa đối soát. Việc điều chỉnh một giả thuyết cũ theo bằng chứng mới **không phải dấu hiệu thiếu năng lực**, miễn thông điệp ghi rõ mức chắc chắn và cập nhật kịp.

## 15. Quy tắc bảo vệ dữ liệu, an ninh và chứng cứ

Một thao tác có thể giúp tăng uptime mà vẫn làm người dùng thiệt hại lâu dài. Với những hoạt động nhạy cảm:

| Vấn đề | Rủi ro | Cách bảo vệ |
|---|---|---|
| **Client timeout nhưng provider có thể đã thanh toán** | Thử lại gây trừ tiền hoặc tạo đơn trùng | Tra transaction ID, bảo đảm idempotency, đối soát trước replay |
| **Failover vùng dữ liệu** | Replication lag, split-brain và ghi hai nguồn | Fencing, kiểm chứng nguồn ghi, điểm phục hồi và quyền quyết định |
| **Restore từ backup** | Mất giao dịch hợp lệ sau điểm backup | Xác định RPO thực, kế hoạch replay có kiểm soát, đối soát |
| **Xóa message trong queue/DLQ** | Mất công việc, phá bằng chứng hoặc trạng thái nghiệp vụ | Phân loại, snapshot/thống kê, quy trình xử lý riêng |
| **Mở debug/log tăng cường** | Lộ token, PII, chi tiết thanh toán hoặc tăng tải | Giới hạn thời gian, mức log, quyền và lọc dữ liệu nhạy cảm |
| **Nghi ngờ xâm nhập** | Thao tác khôi phục phá bằng chứng hoặc tái mở đường tấn công | Kết hợp incident bảo mật, bảo toàn bằng chứng và khôi phục môi trường đủ tin cậy |

Trường hợp có nguy cơ cao về tiền, dữ liệu, bảo mật hoặc nghĩa vụ pháp lý, cần người có thẩm quyền chuyên môn tương ứng; **không để bảng điểm kỹ thuật cho phép bỏ qua ràng buộc bắt buộc**.

## 16. Mẫu decision log có thể dùng trong incident bridge

Ví dụ một bản ghi ngắn bằng YAML; đây là **mẫu minh họa**, không phải schema của công cụ cụ thể:

~~~yaml
incident:
  id: INC-742
  service: checkout
  severity: SEV1
  scope: "Payment failures in region A"
  state: mitigating

decision:
  at: "2026-12-01T14:15:00+07:00"
  decision_id: DEC-03
  commander: checkout-ic
  technical_owner: checkout-oncall
  action: rollback_timeout_configuration

  facts:
    - "Checkout success SLI degraded in region A"
    - "Config release preceded degradation"
    - "Rollback target config compatible with current application schema"
  hypotheses:
    - "Short timeout contributes to checkout failures"
  unknowns:
    - "Final status of some payment attempts"

  safety_conditions:
    - "No destructive schema downgrade"
    - "Prevent unsafe replay of pending payments"
    - "Observe provider and business transaction status"

  expected_signals:
    - "Success SLI improves in affected region"
    - "Safe end-to-end checkout check passes"
    - "Pending payments do not grow unexpectedly"

  stop_conditions:
    - "New duplicate payment evidence"
    - "Unexpected schema or data incompatibility"
    - "Impact expands or measurement becomes unreliable"

  check_after: "5 minutes, then interval appropriate to workflow"
  communications_owner: checkout-comms
  next_public_update_at: "2026-12-01T14:31:00+07:00"
~~~

Trong vận hành, mã incident/change, quyền tác vụ và liên kết nguồn dữ liệu cần được lưu theo hệ thống của tổ chức. Không đưa token, mật khẩu, dữ liệu giao dịch nhạy cảm hoặc thông tin cá nhân vào hồ sơ dùng chung. Giá trị lớn nhất của decision log là giúp ca sau hiểu **tại sao phương án được chọn, dựa trên điều gì và cách đánh giá nó**.

### 16.1. Ghi quyết định trong khi bận xử lý

Một khuôn mẫu ngắn có thể dùng trực tiếp trên kênh incident:

~~~text
[14:15] DEC-03
Impact: 18% checkout failures in region A, increasing.
Facts: rollout precedes error; schema compatibility for config rollback verified.
Hypothesis: short timeout causes client failures.
Decision: stop unsafe retry, rollback config, observe transaction outcomes.
Owner: Technical Lead; IC coordinating; Data Owner monitoring pending states.
Expected: checkout SLI improves, end-to-end payment succeeds, pending stable.
Stop: duplicate payments, increased failures, unexpected data changes.
Recheck: after rollout/rollback completion and a defined observation interval.
~~~

Không nhất thiết phải viết dài hơn. Một ghi chú đúng thời điểm, đủ phân biệt sự thật/giả thuyết và kết quả, có thể giúp cả incident bridge và postmortem hơn một biên bản đầy đủ nhưng viết nhiều ngày sau.

## 17. Runbook theo ngưỡng bằng chứng và mức rủi ro

Runbook ứng phó không nên chỉ ghi một lệnh như “restart tất cả pods”. Nó cần cho người trực biết **khi nào dùng, điều kiện an toàn, xác minh ra sao và khi nào dừng**.

~~~text
RUNBOOK: Checkout degradation – safe mitigation decision

Kích hoạt:
- SLI thanh toán hợp lệ suy giảm nghiêm trọng, synthetic check lỗi,
  hoặc support xác nhận nhiều khách hàng cùng không hoàn tất giao dịch.

A. TRIAGE (impact evidence)
1. Xác minh hành trình, khu vực/tenant, eligible traffic, good/bad events.
2. Đối chiếu client, ingress, app, provider; xem telemetry có trễ không.
3. Kiểm tra incident hiện có, đánh giá SEV, xác định IC và roles.

B. OPTIONS (diagnostic + safety evidence)
4. Xem deployment/config gần nhất nhưng giữ giả thuyết mở.
5. Liệt kê phương án: rollback, feature flag, load shedding, read-only.
6. Với từng phương án: ai chịu ảnh hưởng, có đảo ngược được không?
7. Kiểm tra schema, transaction state, idempotency, quyền và guardrails.

C. DECIDE & EXECUTE
8. IC xác định mục tiêu, thẩm quyền và checkpoint.
9. Technical lead chỉ định một người thực hiện và người quan sát.
10. Ghi kỳ vọng, stop condition, rollback plan trước thao tác có rủi ro.
11. Thực hiện theo phạm vi đã kiểm soát; không thay đổi chồng chéo.

D. VERIFY (recovery evidence)
12. So sánh SLI và kết quả nghiệp vụ trước/sau, theo vùng và traffic.
13. Kiểm tra giao dịch pending/unknown, queue/DLQ và độ ổn định.
14. Nếu tác động không giảm hoặc có hậu quả mới, dừng/đảo ngược/leo thang.

E. COMMUNICATE & LEARN
15. Cập nhật trạng thái đã xác nhận, hướng dẫn an toàn và mốc tiếp theo.
16. IC xác nhận restored theo phạm vi; giao owner cho hậu quả còn lại.
17. Postmortem không đổ lỗi, sửa guardrail, runbook và diễn tập.
~~~

Runbook cần được thử trong môi trường hoặc kịch bản phù hợp, cập nhật khi kiến trúc, quyền hoặc giao thức của nhà cung cấp thay đổi. Một runbook tự tin nhưng lỗi thời **làm tăng rủi ro do bằng chứng và hướng dẫn không còn đúng**.

## 18. Postmortem không đổ lỗi: đánh giá chất lượng quyết định trong bối cảnh

Sau sự cố, mọi người đã biết kết quả. Điều đó dễ tạo ra **hindsight bias**: “Rõ ràng phải rollback ngay từ đầu!” Nhưng lúc 14:12, đội có thể chưa biết schema có tương thích hoặc thao tác replay có gây trùng tiền không. Đánh giá tốt phải dựa trên những gì người tham gia **thực sự có thể biết tại thời điểm quyết định**, không áp kiến thức có sau incident trở lại quá khứ.

Một postmortem có thể đặt câu hỏi:

1. Tín hiệu tác động có đủ sớm và đủ chính xác không? Có nhóm người dùng nào bị che khuất trong metric tổng hợp?
2. Những phương án nào được xem xét và tại sao? Có ghi lý do loại một phương án không?
3. Phần bằng chứng nào thật sự đổi quyết định? Phần nào thu thập tốn thời gian nhưng không hữu ích ngay?
4. Quy trình rollback/failover có giới hạn phạm vi và điều kiện an toàn rõ không?
5. Có hành động nào chồng chéo làm khó đánh giá kết quả không?
6. Việc xác minh restored có dựa trên hành trình người dùng, dữ liệu và khoảng ổn định không?
7. Người dùng có được hướng dẫn đúng và cập nhật kịp không?
8. Những rào chắn nào cần bổ sung để lần sau hành động an toàn hơn **mà không cần chờ lâu**?

### 18.1. Ví dụ action items nối tốc độ, an toàn và bằng chứng

| Điểm yếu phát hiện | Hành động | Người sở hữu theo vai trò | Bằng chứng hoàn thành |
|---|---|---|---|
| Đợi SME mới biết config cũ tương thích | Tự động kiểm tra backward compatibility trong pipeline | Release/Platform | Pipeline chặn rollback không an toàn trong bài test đại diện |
| Không biết bao nhiêu giao dịch pending | Dashboard và queue đối soát theo transaction ID | Payment operations | Diễn tập liệt kê và đối soát mẫu không tạo giao dịch trùng |
| SLI toàn cầu che lỗi vùng nhỏ | SLI và alert theo vùng/nhóm giao dịch | SRE/Observability | Tái hiện kịch bản khu vực lỗi và alert đúng ngưỡng |
| IC không biết ai đang thay đổi production | Decision log/change marker dùng chung | Incident process owner | Diễn tập mọi thay đổi có owner, mốc và tín hiệu |
| Rollback đúng nhưng không có tiêu chí restored | Runbook có end-to-end check, backlog và khoảng quan sát | Checkout on-call | Diễn tập chỉ công bố restored sau khi kiểm tra đủ |
| Support gửi hướng dẫn retry không nhất quán | Mẫu thông điệp trạng thái giao dịch chưa rõ | Support/Communications | Tabletop cho thấy hướng dẫn không gây thanh toán trùng |

Action items nên có **người sở hữu, mức ưu tiên, hạn xử lý và phép thử hiệu quả**. “Hãy cẩn thận hơn”, “hãy điều tra nhanh hơn” hoặc “thêm một dashboard bất kỳ” không trực tiếp sửa cơ chế hệ thống.

## 19. Diễn tập quyết định khi thông tin thay đổi

Một bài tabletop hữu ích không đưa toàn bộ sự thật ngay từ đầu. Người điều phối **tiết lộ dữ kiện theo từng lượt** để đội thực hành quyết định và đánh giá lại.

### 19.1. Kịch bản 5 lượt

**Lượt 1 – Tác động nhưng chưa rõ nguyên nhân.** Checkout success SLI giảm mạnh tại một khu vực; backend health check xanh; support báo thanh toán chập chờn. Nhóm phải đánh giá SEV, mở/không mở incident, chỉ định người điều phối và định nghĩa mục tiêu bảo vệ người dùng.

**Lượt 2 – Giả thuyết rollout.** Deployment marker nằm gần mốc bắt đầu lỗi. Một người đòi rollback ngay, một người muốn đợi root cause. Nhóm phải tách sự thật khỏi giả thuyết, chọn kiểm chứng giá trị cao và đưa phương án giảm thiểu song song.

**Lượt 3 – Rủi ro dữ liệu.** Có khả năng client timeout nhưng provider đã ghi thanh toán. Nhóm phải chỉ rõ nguy cơ retry và những điều kiện an toàn trước khi replay/rollback/failover.

**Lượt 4 – Bằng chứng bất ngờ.** SLI backend cải thiện sau thay đổi nhưng client synthetic check vẫn lỗi vì DNS. Nhóm phải đánh giá lại kết luận, kiểm tra mẫu số, phạm vi và nguồn đo độc lập.

**Lượt 5 – Dịch vụ đã phục hồi phần lớn.** Giao dịch mới ổn định nhưng còn 80 giao dịch pending. Nhóm phải phân biệt restored với hậu quả tồn đọng, quyết định truyền thông, bàn giao và action items.

### 19.2. Cách chấm kết quả diễn tập

| Năng lực | Câu hỏi đánh giá |
|---|---|
| **Tốc độ** | Có nhận diện tác động sớm và huy động đúng người không? Có rút ngắn chờ đợi không tạo giá trị không? |
| **Rủi ro** | Có xác định hành động khó đảo ngược và điều kiện dừng trước khi làm không? |
| **Bằng chứng** | Có phân biệt fact/hypothesis/unknown và kiểm tra nguồn dữ liệu không? |
| **Điều phối** | Có một người điều phối và người thao tác được chỉ định? Có thay đổi chồng chéo không? |
| **Khôi phục** | Có tiêu chí end-to-end, dữ liệu, SLI và khoảng ổn định không? |
| **Truyền thông** | Có cập nhật người dùng đúng mức chắc chắn và hướng dẫn an toàn không? |
| **Học hỏi** | Runbook/guardrail nào cần thay đổi; ai chịu trách nhiệm và test lại thế nào? |

Diễn tập không nên đánh giá theo “ai đoán đúng root cause nhanh nhất”. Hãy đánh giá **quyết định an toàn dựa trên bằng chứng có sẵn và khả năng thay đổi phương án khi dữ kiện mới xuất hiện**.

## 20. Bài tập tự đánh giá

### Bài tập A – Đủ bằng chứng để khai báo incident?

Synthetic check thanh toán thất bại ở hai vùng, SLI thành công giảm từ 99,9% xuống 78% trong 5 phút; chưa biết nguyên nhân.

**Câu hỏi:** Có nên chờ root cause mới khai báo?

**Gợi ý:** Không. Có bằng chứng tác động đáng kể, đủ để triage và khai báo theo chính sách, phân SEV và huy động. Root cause có thể điều tra song song với giảm thiểu.

### Bài tập B – Rollback cấu hình có điều kiện

Checkout lỗi sau rollout. Cấu hình cũ có thể áp dụng trong vài phút nhưng nhóm chưa biết phiên bản mới có thay đổi schema hay không.

**Câu hỏi:** Thu thập bằng chứng nào trước? Có thể làm gì trong khi chờ?

**Gợi ý:** Kiểm tra change/migration và tương thích dữ liệu, người thực hiện và cách quan sát rollback. Song song, có thể ngăn retry không an toàn, giới hạn ảnh hưởng theo runbook, thu SLI/ticket và chuẩn bị truyền thông. Không tự động rollback nếu nguy cơ phá dữ liệu chưa được loại trừ.

### Bài tập C – Số đo cải thiện chưa chứng minh phục hồi

Sau khi bật fallback, lỗi HTTP 5xx giảm từ 10% xuống 0%, nhưng lượng request đến backend giảm 90% và khách hàng vẫn báo không đăng nhập được.

**Câu hỏi:** Tại sao chưa thể tuyên bố restored?

**Gợi ý:** Mẫu số có thể bị thay đổi hoặc request lỗi thất bại trước backend. Cần kiểm tra client/ingress, traffic, synthetic checks, SLI theo hành trình và kết quả người dùng, không chỉ 5xx backend.

### Bài tập D – Chọn giữa hai phương án

Phương án 1: restart toàn bộ worker ngay; chưa kiểm tra job đang chạy và retry. Phương án 2: tạm dừng intake mới trong phạm vi nhỏ, kiểm tra queue/job state rồi restart theo nhóm.

**Câu hỏi:** Khi nào phương án 2 phù hợp hơn?

**Gợi ý:** Khi restart toàn bộ có nguy cơ mất/trùng tác vụ hoặc không thể đánh giá tác động. Phương án 2 giới hạn blast radius và thu bằng chứng an toàn. Nhưng cần cân nhắc tác động của việc tạm dừng intake đến người dùng và chọn giới hạn phù hợp.

### Bài tập E – Burn rate cao có nghĩa phải SEV1?

Một SLO thành công 99,9% có burn rate 20× trong 10 phút, nhưng lưu lượng ít và chỉ một tính năng phụ. Một dịch vụ khác có burn rate 3× nhưng xảy ra giao dịch trùng tiền.

**Câu hỏi:** Có thể xếp SEV dựa riêng burn rate không?

**Gợi ý:** Không. Phải xét số người/giao dịch, chức năng cốt lõi, dữ liệu, xu hướng và nguy cơ. Burn rate giúp đo mức lệch so với SLO, không thay đánh giá tác động. Trùng tiền có thể nghiêm trọng dù tỷ lệ lỗi nhỏ.

### Bài tập F – Chi phí chờ và giá trị thông tin

On-call muốn thu mọi trace trong 60 phút để xác định root cause trước khi tắt một feature flag đã có runbook và rollback an toàn. Trong lúc đó, lỗi đang lan rộng.

**Câu hỏi:** Cần hỏi điều gì để quyết định có chờ?

**Gợi ý:** Dữ liệu thêm có thể thay đổi lựa chọn flag không? Hành động có rủi ro gì? Có tín hiệu kiểm chứng hiệu quả và điều kiện dừng không? Có thể tắt flag với phạm vi kiểm soát rồi tiếp tục điều tra song song không? Nếu thông tin thêm không thay đổi quyết định an toàn, chờ lâu có thể gây hại.

### Bài tập G – Giao dịch đang ở trạng thái không rõ

Client trả timeout, nhưng provider trả kết quả chậm. Một người đề xuất replay toàn bộ 500 giao dịch pending.

**Câu hỏi:** Tại sao không nên replay ngay?

**Gợi ý:** Timeout không chứng minh giao dịch thất bại. Cần truy vấn trạng thái nguồn có thẩm quyền, idempotency key, tính duy nhất, phương án đối soát và thử nghiệm phạm vi nhỏ. Replay mù có thể gây giao dịch trùng không đảo ngược.

### Bài tập H – Đánh giá một quyết định sau sự cố

Nhóm mất 7 phút để xác minh schema trước rollback. Sau khi biết kết quả là an toàn, người quản lý phê bình “mất 7 phút vô ích”.

**Câu hỏi:** Cách đánh giá nào tốt hơn?

**Gợi ý:** Xem thông tin tại thời điểm đó và hậu quả nếu rollback sai. Xác định bước kiểm tra nào thật sự bắt buộc, có thể tự động hóa trước, có thể thực hiện song song hay không. Không dùng hindsight bias để coi rủi ro lúc ấy là không tồn tại.

## 21. Checklist quyết định trong incident

Trước mỗi thay đổi đáng kể, đặc biệt khi ảnh hưởng đang tăng:

- [ ] **Mục tiêu:** Hành trình người dùng nào cần bảo vệ trước, kết quả giảm thiểu mong đợi là gì?
- [ ] **Ảnh hưởng:** Phạm vi, tỷ lệ lỗi, số lượng sự kiện, xu hướng, nhóm người dùng và nguy cơ dữ liệu đã được ghi?
- [ ] **Tín hiệu:** Metric/log/trace có mới, đủ mẫu, đúng phân đoạn và có nguồn xác minh khác khi cần?
- [ ] **Dữ kiện:** Điều gì đã quan sát, điều gì chỉ là giả thuyết và điều gì chưa biết?
- [ ] **Phương án:** Có ít nhất một lựa chọn giảm ảnh hưởng an toàn; có thể hành động theo canary/phạm vi nhỏ không?
- [ ] **Rủi ro:** Tính đảo ngược, blast radius, dữ liệu, bảo mật, nghĩa vụ và phụ thuộc đã được xem xét?
- [ ] **Chi phí chờ:** Bằng chứng tiếp theo có đổi quyết định không, cần bao lâu, người dùng tiếp tục chịu tác động gì?
- [ ] **Thẩm quyền:** Ai quyết định, ai thao tác, ai phản biện rủi ro và ai quan sát kết quả?
- [ ] **Kiểm chứng trước:** Điều kiện an toàn quan trọng đã được xác minh, đặc biệt schema, idempotency và nguồn ghi?
- [ ] **Dừng:** Có stop condition/rollback plan và đường leo thang khi điều kiện không đạt?
- [ ] **Sau thao tác:** Đã so sánh SLI, kết quả nghiệp vụ và dữ liệu trước/sau trong khoảng quan sát phù hợp?
- [ ] **Truyền thông:** Đã nêu điều xác nhận/chưa biết, hướng dẫn an toàn và mốc cập nhật tiếp theo?
- [ ] **Khôi phục:** Phạm vi restored được diễn đạt chính xác; các giao dịch/queue/ticket tồn đọng có owner?
- [ ] **Học hỏi:** Decision log, postmortem, runbook, guardrail và bài diễn tập đã có kế hoạch cải tiến và phép thử?

Ba câu hỏi cốt lõi giúp giữ quyết định đi đúng hướng:

> **Nếu tiếp tục chờ, người dùng chịu thêm tác hại gì?**  
> **Nếu hành động ngay, tác hại mới tệ nhất có thể là gì và ngăn bằng cách nào?**  
> **Bằng chứng tối thiểu nào giúp chọn hành động an toàn và chứng minh kết quả?**

Cân bằng tốc độ, mức rủi ro và chất lượng bằng chứng **không phải chọn một trong ba**, mà là thiết kế quy trình để **hành động nhanh ở nơi có thể đảo ngược, thận trọng ở nơi có hậu quả không thể đảo ngược, và liên tục cập nhật quyết định bằng dữ kiện mới**. Khi Incident Command giữ nhịp chung, kỹ thuật xác định giới hạn an toàn, support phản ánh tác động thực và postmortem chuyển bài học thành guardrail kiểm chứng được, đội DevOps có thể khôi phục dịch vụ nhanh hơn mà vẫn bảo vệ người dùng và dữ liệu.
