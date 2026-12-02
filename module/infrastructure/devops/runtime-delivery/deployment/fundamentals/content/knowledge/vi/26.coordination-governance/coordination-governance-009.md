# Cải tiến quy trình từ bằng chứng thay vì chỉ tăng số lần triển khai

Tăng số lần triển khai không tự động làm cho việc phát hành tốt hơn. Một nhóm có thể deploy thường xuyên nhưng vẫn mất nhiều thời gian chờ phê duyệt, gặp lỗi lặp lại, phải rollback nhiều lần hoặc khiến người dùng chịu gián đoạn. Ngược lại, một nhóm có thể giảm số lần phát hành trong ngắn hạn để xử lý nút thắt về kiểm thử, dữ liệu hoặc phối hợp giữa các đội, rồi cải thiện tốc độ một cách bền vững.

Cải tiến quy trình triển khai cần bắt đầu từ bằng chứng: thay đổi mất bao lâu để đến production, bước nào tạo thời gian chờ, loại thay đổi nào gây lỗi, thời gian phục hồi ra sao và người dùng thực sự nhận được kết quả gì. Dữ liệu cần được phân tích cùng bối cảnh kỹ thuật và phản hồi của đội vận hành. Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, cách tiếp cận này giúp nhóm cải thiện luồng phát hành mà vẫn bảo vệ độ tin cậy, an toàn dữ liệu và khả năng phục hồi.

## 1. Phân biệt hoạt động, đầu ra và kết quả

Một quy trình cải tiến cần phân biệt ba cấp độ:

- **Hoạt động:** việc nhóm thực hiện, ví dụ số pipeline chạy, số lần deploy hoặc số giờ họp.
- **Đầu ra:** sản phẩm trực tiếp của hoạt động, ví dụ artifact đã build, release đã triển khai hoặc migration đã áp dụng.
- **Kết quả:** tác động mà người dùng và tổ chức nhận được, ví dụ tính năng đến tay người dùng nhanh hơn, ít lỗi hơn hoặc thời gian gián đoạn ngắn hơn.

Số lần deploy là chỉ số hoạt động hoặc thông lượng. Nó không chứng minh release có giá trị, được người dùng tiếp nhận hay vận hành ổn định. Nếu nhóm tăng số lần phát hành bằng cách chia nhỏ thay đổi nhưng bỏ qua kiểm thử, change failure rate có thể tăng. Nếu nhóm tăng tần suất deploy nhưng mỗi lần đều phải chờ phê duyệt thủ công nhiều ngày, lead time vẫn dài.

Mục tiêu cải tiến nên mô tả kết quả cần đạt. Ví dụ: giảm thời gian từ khi thay đổi được review đến khi người dùng có thể sử dụng, đồng thời giữ tỷ lệ lỗi phát hành và SLO trong ngưỡng chấp nhận.

## 2. Xác định vấn đề trước khi chọn giải pháp

Không nên bắt đầu bằng việc chọn công cụ mới hoặc yêu cầu nhóm deploy thường xuyên hơn. Trước tiên, hãy viết rõ vấn đề quan sát được:

- Release bị chậm ở bước nào?
- Thời gian chờ chiếm bao nhiêu trong tổng lead time?
- Lỗi thường xảy ra ở loại thay đổi nào?
- Có bao nhiêu lần triển khai phải rollback, hotfix hoặc chạy lại?
- Người dùng bị ảnh hưởng theo cách nào?
- Nhóm nào phải chờ nhóm khác và vì sao?
- Bằng chứng nào cho thấy đây là nguyên nhân chính?

Một phát biểu vấn đề tốt có phạm vi và khoảng thời gian cụ thể. Ví dụ: “Trong sáu tuần gần đây, thay đổi cấu hình production thường chờ người phê duyệt hơn một ngày, trong khi thời gian thực thi deploy trung vị dưới mười phút.” Phát biểu này gợi ý nút thắt nằm ở luồng phê duyệt và quản trị rủi ro, không phải ở tốc độ của công cụ triển khai.

Tránh diễn giải như “đội vận hành chậm” hoặc “pipeline chưa hiện đại”. Đó là kết luận về con người hoặc giải pháp, chưa phải bằng chứng về cơ chế gây chậm.

## 3. Xây dựng baseline có thể so sánh

Baseline là dữ liệu ban đầu để đánh giá một thay đổi cải tiến có tạo ra kết quả hay không. Cần xác định:

- Phạm vi dịch vụ và môi trường được đo.
- Khoảng thời gian thu thập.
- Định nghĩa chính xác của từng metric.
- Nguồn dữ liệu và cách loại bản ghi trùng.
- Các trường hợp ngoại lệ như release khẩn cấp hoặc thay đổi theo lịch.
- Cách phân nhóm theo loại thay đổi, mức rủi ro và đội sở hữu.

Không nên so sánh hai giai đoạn nếu định nghĩa metric đã thay đổi hoặc dữ liệu thiếu khác nhau. Ví dụ, nếu giai đoạn sau bắt đầu ghi nhận cả lần deploy staging trong khi giai đoạn trước chỉ ghi production, deployment frequency sẽ tăng giả tạo.

Nên dùng cả trung vị và phân vị cao như p75 hoặc p90 khi phân tích thời gian. Trung bình có thể bị chi phối bởi một vài lần phát hành đặc biệt kéo dài. Phân bố thời gian giúp nhìn thấy nhóm thay đổi thường xuyên bị kẹt lâu.

## 4. Các chỉ số DORA và cách đọc đúng

Các chỉ số phân phối phần mềm thường dùng để quan sát tốc độ và độ ổn định gồm:

| Chỉ số | Câu hỏi trả lời | Cách hiểu |
|---|---|---|
| Deployment frequency | Nhóm đưa thay đổi vào production thường xuyên đến đâu? | Đo nhịp phát hành trong phạm vi đã chọn |
| Lead time for changes | Một thay đổi mất bao lâu từ lúc được commit đến khi chạy trong production? | Phản ánh thời gian chờ và thời gian xử lý trong luồng phát hành |
| Change failure rate | Bao nhiêu phần trăm lần triển khai gây suy giảm production cần can thiệp? | Phản ánh rủi ro và chất lượng thay đổi |
| Failed deployment recovery time | Khi release gây lỗi, mất bao lâu để phục hồi dịch vụ? | Phản ánh khả năng phát hiện và phục hồi |

Các định nghĩa cụ thể cần được thống nhất. Chẳng hạn, lead time có thể tính từ commit đến production theo cách tổ chức đã chọn; change failure cần xác định loại sự cố nào được tính là thất bại của một lần deploy. Không được thay đổi mẫu số hoặc loại bỏ các lần rollback chỉ để làm chỉ số đẹp hơn.

Các metric này giúp tìm xu hướng và điểm cần cải thiện. Chúng không nên được dùng để xếp hạng cá nhân hoặc so sánh các đội có kiến trúc, mức rủi ro và cách tính khác nhau.

## 5. Deployment frequency không phải mục tiêu độc lập

Deployment frequency cho biết một dịch vụ được phát hành thường xuyên đến đâu. Tần suất cao có thể phản ánh batch nhỏ, tự động hóa tốt và khả năng phát hành độc lập. Nhưng tần suất cao cũng có thể đến từ việc triển khai lặp lại, nhiều hotfix hoặc một hệ thống tự động phát hành những thay đổi chưa tạo giá trị.

Khi tần suất tăng, cần xem đồng thời:

- Lead time có giảm không?
- Change failure rate có tăng không?
- Thời gian phục hồi có cải thiện không?
- Tỷ lệ rollback và hotfix có thay đổi không?
- Người dùng có nhận được tính năng hoặc sửa lỗi sớm hơn không?
- Chi phí vận hành và gánh nặng trực ca có tăng không?

Nếu deployment frequency tăng nhưng change failure rate và incident tăng mạnh, nhóm chưa cải thiện hiệu quả tổng thể. Có thể cần giảm kích thước thay đổi, nâng chất lượng preflight, cải thiện kiểm thử hoặc sửa điểm nghẽn trong quy trình.

## 6. Lead time và phân rã thời gian chờ

Lead time tổng có thể được chia thành các khoảng:

1. Từ lúc tạo thay đổi đến khi mở pull request.
2. Thời gian chờ review.
3. Thời gian sửa theo review.
4. Thời gian CI build và test.
5. Thời gian chờ phê duyệt release.
6. Thời gian chờ cửa sổ triển khai.
7. Thời gian thực thi rollout.
8. Thời gian xác minh sau phát hành.

Tách thời gian xử lý khỏi thời gian chờ giúp tìm đúng nút thắt. Nếu pipeline chỉ chạy mười phút nhưng thay đổi chờ hai ngày để được duyệt, tối ưu build thêm một phút sẽ không tạo khác biệt đáng kể.

Một bảng phân rã có thể cho thấy phần lớn độ trễ đến từ review hoặc chờ môi trường. Khi đó, giải pháp có thể là phân quyền review theo rủi ro, kiểm tra tự động trước khi yêu cầu phê duyệt hoặc chuẩn hóa môi trường. Không nên bỏ phê duyệt cần thiết nếu chưa có cơ chế kiểm soát rủi ro tương đương.

## 7. Change failure rate và phân tích kiểu thất bại

Change failure rate đo tỷ lệ lần triển khai dẫn đến suy giảm production cần can thiệp như rollback, hotfix, tắt feature hoặc xử lý incident. Nhóm cần định nghĩa rõ:

- Một lần deploy được tính theo release, service hay batch?
- Sự cố có cần tác động người dùng hay chỉ cần can thiệp kỹ thuật?
- Một incident liên quan nhiều service được tính thế nào?
- Một lần rollback chủ động vì phát hiện lỗi trước khi người dùng bị ảnh hưởng có được tính không?
- Một release gây nhiều incident được tính một hay nhiều lần thất bại?

Ngoài tỷ lệ tổng, hãy phân loại nguyên nhân: artifact, cấu hình, secret, migration, capacity, routing, dependency, kiểm thử thiếu hoặc thao tác thủ công. Phân loại giúp nhóm chọn biện pháp cụ thể thay vì chỉ yêu cầu “kiểm thử kỹ hơn”.

Không nên giảm change failure rate bằng cách định nghĩa lại thất bại quá hẹp. Mục tiêu là học từ các thay đổi gây rủi ro, không phải làm cho báo cáo ít ghi nhận lỗi hơn.

## 8. Thời gian phục hồi và chất lượng phản ứng

Failed deployment recovery time phản ánh thời gian từ khi một lần triển khai gây lỗi đến khi dịch vụ được phục hồi theo tiêu chí đã thống nhất. Cần xác định mốc bắt đầu và mốc kết thúc rõ ràng.

Các mốc có thể theo dõi:

- Thời điểm tín hiệu đầu tiên cho thấy release gây suy giảm.
- Thời điểm alert được acknowledge.
- Thời điểm xác định release liên quan.
- Thời điểm dừng rollout hoặc giảm traffic.
- Thời điểm rollback hoặc roll-forward bắt đầu.
- Thời điểm dịch vụ đạt lại SLO và kiểm tra nghiệp vụ thành công.

Không nên kết thúc phép đo khi lệnh rollback trả về thành công nếu người dùng vẫn gặp lỗi hoặc queue chưa xử lý hết backlog. Thời gian phục hồi phải phản ánh kết quả phục vụ thực tế.

Để cải thiện, có thể chuẩn hóa dashboard release, runbook, quyền rollback, automation cho traffic shift và cách xác định phiên bản ổn định. Diễn tập giúp phát hiện bước thủ công hoặc thiếu quyền trước khi sự cố thật xảy ra.

## 9. Kết hợp metric phát hành với SLO và trải nghiệm người dùng

Metric phát hành mô tả hiệu quả của luồng thay đổi; SLI/SLO mô tả chất lượng dịch vụ mà người dùng nhận được. Cần đọc chúng cùng nhau.

Ví dụ:

- Deployment frequency tăng, nhưng availability giảm: nhịp phát hành có thể đang vượt khả năng kiểm soát.
- Lead time giảm và SLO giữ ổn định: thay đổi có thể đã được đưa đến người dùng nhanh hơn mà không làm giảm độ tin cậy.
- Change failure rate thấp nhưng thời gian phục hồi dài: nhóm ít gây lỗi nhưng còn yếu trong xử lý sự cố.
- Pipeline xanh nhưng tỷ lệ nghiệp vụ thành công giảm: kiểm thử hiện tại chưa bao phủ hành vi người dùng quan trọng.

Error budget giúp nhóm cân nhắc tốc độ thay đổi với độ tin cậy. Khi dịch vụ tiêu thụ error budget nhanh, tổ chức có thể ưu tiên sửa độ ổn định và giảm rủi ro release. Khi dịch vụ hoạt động ổn định, nhóm có thể tăng nhịp thử nghiệm trong giới hạn policy.

Không nên dùng một metric kỹ thuật thay cho kết quả nghiệp vụ. Với order API, cần theo dõi cả latency và error rate lẫn tỷ lệ tạo đơn thành công, đơn trùng hoặc đơn bị treo.

## 10. Tìm nút thắt trong luồng giá trị

Value stream là toàn bộ đường đi từ ý tưởng hoặc thay đổi đến giá trị được cung cấp cho người dùng. Một luồng triển khai có thể gồm phát triển, review, build, test, bảo mật, phê duyệt, deploy và xác minh.

Để tìm nút thắt:

1. Vẽ các bước thực tế, bao gồm bước chờ và bàn giao.
2. Đo thời gian xử lý và thời gian nằm chờ ở mỗi bước.
3. Đếm số lần quay lại hoặc phải làm lại.
4. Xác định bước có hàng đợi dài hoặc năng lực xử lý thấp.
5. Tìm nguyên nhân của hàng đợi: thiếu quyền, thiếu môi trường, test flaky, phụ thuộc đội khác hoặc thông tin đầu vào không đầy đủ.
6. Chọn một thay đổi nhỏ có thể kiểm chứng.

Ví dụ, nếu 60% lead time nằm ở chờ môi trường staging, tăng số runner build không giải quyết được vấn đề. Cần điều tra provisioning, lịch dùng môi trường, dữ liệu kiểm thử hoặc cơ chế chia sẻ môi trường.

## 11. Giảm kích thước batch thay đổi

Thay đổi lớn thường khó review, khó kiểm thử và khó xác định nguyên nhân khi lỗi. Chia thay đổi thành batch nhỏ có thể:

- Giảm phạm vi tác động của mỗi release.
- Giúp review tập trung hơn.
- Rút ngắn thời gian tìm commit gây lỗi.
- Tạo điều kiện rollback hoặc feature disable độc lập.
- Cho phép phát hành thường xuyên hơn khi các phần thay đổi độc lập.

Tuy nhiên, chia nhỏ không có nghĩa phát hành từng mảnh không tương thích. Các thay đổi cần giữ hợp đồng API, schema và message tương thích trong giai đoạn chuyển tiếp. Có thể dùng feature flag để tách thời điểm deploy code khỏi thời điểm bật tính năng.

Một batch nhỏ vẫn có thể nguy hiểm nếu chứa migration phá hủy dữ liệu hoặc thay đổi quyền diện rộng. Đánh giá rủi ro dựa trên tác động, không chỉ số dòng code hay số file.

## 12. Tự động hóa các kiểm tra lặp lại

Các bước có quy tắc rõ và được thực hiện thường xuyên thường là ứng viên tốt cho tự động hóa:

- Kiểm tra cú pháp manifest và cấu hình.
- Kiểm tra policy, secret reference và quyền.
- Xác minh artifact digest và provenance.
- Chạy unit, integration, contract và smoke test.
- Kiểm tra migration precondition.
- Xác nhận target environment và release intent.
- Theo dõi rollout, readiness và health.
- Thu thập kết quả sau deploy và ghi release metadata.

Tự động hóa cần tạo bằng chứng dễ đọc và có khả năng truy vết. Một pipeline chỉ trả trạng thái đỏ mà không cho biết rule nào thất bại sẽ tạo thêm thời gian điều tra. Một pipeline xanh nhưng không xác minh target thực tế cũng có thể tạo cảm giác an toàn giả.

Không nên tự động hóa một quy trình chưa được hiểu rõ. Trước tiên hãy chuẩn hóa quyết định và điều kiện; sau đó tự động hóa phần lặp lại, có thể kiểm chứng.

## 13. Chất lượng kiểm thử và độ tin cậy của feedback

Kiểm thử nhanh nhưng flaky khiến nhóm mất niềm tin và có thể bỏ qua kết quả. Kiểm thử chậm nhưng không phát hiện lỗi quan trọng cũng không tạo giá trị tương xứng.

Nên phân lớp:

- Unit test nhanh để phản hồi về logic.
- Integration test cho dependency và persistence.
- Contract test cho tương thích API và message.
- End-to-end test cho luồng nghiệp vụ quan trọng.
- Security và policy checks trước khi phát hành.
- Smoke test và synthetic check sau khi triển khai.

Theo dõi thời gian chạy, tỷ lệ flaky, tỷ lệ test phát hiện lỗi production và số lần rerun. Khi test flaky, tìm nguyên nhân như dữ liệu dùng chung, thứ tự thực thi, dependency không ổn định hoặc timeout sai. Không chỉ tăng retry cho đến khi test xanh.

Một bộ test tốt phải đưa ra tín hiệu đáng tin cậy trong thời gian phù hợp với quyết định mà nó bảo vệ.

## 14. Progressive delivery và giảm phạm vi rủi ro

Progressive delivery đưa thay đổi đến một phần traffic hoặc một nhóm người dùng trước, quan sát kết quả rồi mới mở rộng. Canary, staged rollout và feature flag là những cách triển khai theo từng giai đoạn.

Một quy trình có thể:

1. Deploy artifact mới nhưng chưa mở traffic.
2. Chạy kiểm tra startup, readiness và smoke test.
3. Chuyển một tỷ lệ traffic nhỏ hoặc một cohort nội bộ.
4. So sánh error rate, latency và chỉ số nghiệp vụ với baseline.
5. Mở rộng theo các bước đã định.
6. Tự động dừng hoặc rollback khi guardrail bị vi phạm.

Progressive delivery cần metric phân tách được phiên bản mới và cũ. Nếu chỉ xem tổng error rate, lỗi ở canary nhỏ có thể bị che bởi lượng traffic lớn của stable. Cần gắn release/version vào telemetry và bảo đảm sample đủ lớn trước khi kết luận.

## 15. Học từ incident và postmortem không đổ lỗi

Sau một sự cố triển khai, mục tiêu của review là hiểu điều kiện hệ thống khiến sự cố xảy ra và vì sao các lớp kiểm soát không ngăn hoặc phát hiện sớm hơn.

Một postmortem hữu ích gồm:

- Tóm tắt tác động và phạm vi người dùng.
- Timeline có nguồn bằng chứng.
- Release, artifact, cấu hình và migration liên quan.
- Cơ chế kỹ thuật dẫn đến lỗi.
- Các tín hiệu đã có và tín hiệu còn thiếu.
- Những yếu tố làm tăng thời gian phát hiện hoặc phục hồi.
- Hành động khắc phục có owner và thời hạn.
- Cách xác minh hành động đã giảm rủi ro.

Tránh kết luận “do người triển khai bất cẩn” khi hệ thống cho phép một thao tác nguy hiểm mà không có guardrail. Phân tích cần xem cả thiết kế pipeline, quyền, tài liệu, giao diện và áp lực vận hành.

Không phải mọi incident đều cần một báo cáo dài. Sự cố nhỏ vẫn có thể tạo một ghi chú học tập ngắn nếu nó phát hiện một lỗ hổng trong quy trình.

## 16. Chuyển phát hiện thành hành động có thể kiểm chứng

Một hành động cải tiến cần nêu rõ vấn đề, thay đổi dự kiến và cách đo kết quả. Ví dụ:

| Phát hiện | Hành động | Bằng chứng hoàn thành |
|---|---|---|
| Job cũ ghi đè release mới | Thêm freshness check và concurrency guard | Kiểm thử hai pipeline hoàn tất ngược thứ tự |
| Rollback chậm vì thiếu quyền | Thiết kế quyền rollback có phạm vi và thời hạn | Diễn tập rollback trong môi trường đại diện |
| Migration chờ lock lâu | Thêm lock preflight và giới hạn transaction | Đo lock wait trước/sau trên workload thử |
| Smoke test không phát hiện lỗi nghiệp vụ | Thêm kiểm tra tạo và truy vấn đơn | Test phát hiện lỗi mô phỏng trong staging |
| Alert thiếu release context | Gắn release ID và digest vào telemetry | Incident thử nghiệm truy ngược được release |

Mỗi hành động nên có owner, deadline, mức ưu tiên và tiêu chí đóng. “Cải thiện monitoring” hoặc “tăng chất lượng test” quá rộng để xác minh.

## 17. Thử nghiệm cải tiến theo từng thay đổi nhỏ

Khi chưa chắc giải pháp nào hiệu quả, hãy coi cải tiến quy trình như một thử nghiệm:

1. Nêu giả thuyết có thể kiểm chứng.
2. Chọn phạm vi thử nghiệm, chẳng hạn một service hoặc một loại release.
3. Ghi baseline và thời gian quan sát.
4. Thay đổi một hoặc một nhóm nhỏ yếu tố có quan hệ rõ.
5. Đo kết quả và tác động phụ.
6. So sánh với baseline hoặc nhóm đối chứng phù hợp.
7. Quyết định mở rộng, điều chỉnh hoặc hoàn tác cải tiến.

Ví dụ giả thuyết: “Nếu tự động kiểm tra policy và manifest trước khi yêu cầu phê duyệt, thời gian chờ review sẽ giảm mà không làm tăng số lần policy violation lọt production.” Kết quả cần đo thời gian review, số lần bị trả lại và lỗi sau phát hành.

Nếu đồng thời thay công cụ CI, quy trình review, cấu trúc branch và chiến lược rollout, nhóm sẽ khó xác định yếu tố nào tạo ra thay đổi. Nên giới hạn phạm vi để học được điều có ý nghĩa.

## 18. Tránh tối ưu sai do Goodhart's law

Khi một chỉ số trở thành mục tiêu cứng, con người có thể tối ưu con số thay vì kết quả mà chỉ số đại diện. Ví dụ:

- Tăng deployment frequency bằng cách chia release không có giá trị.
- Giảm lead time bằng cách bỏ thời gian review cần thiết.
- Giảm change failure rate bằng cách không ghi nhận incident liên quan đến deploy.
- Giảm recovery time bằng cách đánh dấu incident resolved trước khi dịch vụ thực sự phục hồi.
- Tăng tỷ lệ pipeline xanh bằng cách bỏ qua test thất bại hoặc cho phép retry vô hạn.

Để tránh điều này:

- Dùng một nhóm metric cân bằng thay vì một con số đơn lẻ.
- Giữ định nghĩa và mẫu số minh bạch.
- Kết hợp dữ liệu định lượng với review định tính.
- Không dùng metric cấp đội để xếp hạng cá nhân.
- Theo dõi tác động người dùng và SLO.
- Kiểm tra các hành vi không mong muốn sau khi đặt mục tiêu.

Metric là công cụ đặt câu hỏi, không phải mục tiêu thay thế chất lượng sản phẩm.

## 19. Phối hợp giữa phát triển, vận hành, bảo mật và sản phẩm

Quy trình triển khai đi qua nhiều vai trò. Nếu mỗi nhóm tối ưu phần việc riêng, toàn bộ luồng có thể chậm hơn:

- Phát triển tối ưu tốc độ merge nhưng gửi thay đổi lớn khó vận hành.
- Vận hành yêu cầu phê duyệt thủ công cho mọi release để giảm rủi ro.
- Bảo mật kiểm tra muộn khiến phát hiện policy violation ngay trước production.
- Sản phẩm thay đổi ưu tiên liên tục khiến release scope không ổn định.

Nên thống nhất:

- Ai sở hữu service và chịu trách nhiệm production.
- Ai phê duyệt loại thay đổi nào dựa trên rủi ro.
- Những kiểm tra nào tự động và những ngoại lệ nào cần người quyết định.
- Khi nào cần phối hợp migration, network hoặc security.
- Cách chia sẻ lịch phát hành và thông tin thay đổi.
- Ai điều phối khi release gây incident.

Mô hình ownership rõ giúp giảm bàn giao và tránh tình trạng một bước bị chờ vì không biết ai có quyền quyết định.

## 20. Quản trị thay đổi theo rủi ro

Không phải mọi thay đổi cần cùng một mức phê duyệt. Có thể phân loại theo tác động:

| Loại thay đổi | Ví dụ | Kiểm soát phù hợp |
|---|---|---|
| Rủi ro thấp, dễ đảo ngược | Sửa nội dung hoặc cấu hình không ảnh hưởng dữ liệu | Kiểm tra tự động, review theo ownership |
| Rủi ro trung bình | Thay đổi logic API hoặc resource limits | Test tích hợp, preflight, rollout theo giai đoạn |
| Rủi ro cao | Migration dữ liệu, thay đổi network hoặc identity | Review chuyên môn, backup/restore plan, cửa sổ và hậu kiểm |
| Khẩn cấp | Hotfix để khôi phục dịch vụ | Quy trình emergency có audit và review sau sự cố |

Phân loại phải dựa trên phạm vi tác động, khả năng phát hiện lỗi và khả năng phục hồi. Một thay đổi nhỏ về quyền truy cập có thể có rủi ro cao; một thay đổi lớn nhưng cô lập và dễ rollback có thể có mức rủi ro khác.

Governance tốt giúp quyết định đúng mức cần thiết, tránh cả hai cực: kiểm soát quá nhẹ hoặc mọi thay đổi đều phải đi qua cùng một quy trình nặng.

## 21. Nhịp review và vòng phản hồi liên tục

Cải tiến cần có nhịp xem xét ổn định:

- **Sau mỗi release quan trọng:** kiểm tra kết quả rollout, guardrail và phản hồi người dùng.
- **Sau incident:** lập timeline, phân tích cơ chế và tạo action item.
- **Hàng tuần hoặc theo chu kỳ nhóm:** xem lead time, hàng đợi, test flaky và release bị chặn.
- **Hàng tháng hoặc theo quý:** đánh giá xu hướng DORA, SLO, change failure và năng lực phục hồi.
- **Sau mỗi thử nghiệm cải tiến:** quyết định giữ, sửa hoặc hoàn tác thay đổi quy trình.

Không cần họp chỉ để đọc dashboard. Mỗi lần review nên tập trung vào một câu hỏi và một quyết định: nút thắt nào đang giới hạn luồng, thay đổi nào cần thử, hoặc rủi ro nào cần giảm trước khi tăng nhịp phát hành.

## 22. Ví dụ: cải thiện quy trình triển khai của order API

Trong một tháng, nhóm order API ghi nhận lead time trung vị là ba ngày. Thời gian deploy thực tế chỉ khoảng mười hai phút; phần lớn thời gian nằm ở chờ review, chờ staging và kiểm tra thủ công. Change failure rate ở mức ổn định nhưng hai incident gần nhất đều liên quan đến cấu hình thiếu tương thích.

Nhóm không đặt mục tiêu tăng gấp đôi số lần deploy ngay. Họ thực hiện:

**Bước 1 – Phân tích dữ liệu:** tách lead time theo review, CI, staging, approval và rollout. Xác định staging là nút thắt lớn thứ hai sau review.

**Bước 2 – Xác định nguyên nhân:** staging dùng chung cho nhiều nhánh, dữ liệu kiểm thử thường bị thay đổi và không có cơ chế đặt lịch hoặc tạo môi trường preview.

**Bước 3 – Đặt giả thuyết:** môi trường preview theo pull request và bộ contract test tự động sẽ giảm thời gian chờ staging mà vẫn phát hiện lỗi tương thích cấu hình.

**Bước 4 – Thử nghiệm:** áp dụng cho một service trong hai tuần; giữ nguyên cách tính lead time, change failure và SLO.

**Bước 5 – Đánh giá:** thời gian chờ staging giảm, số lần test bị chặn do dữ liệu dùng chung giảm, nhưng chi phí môi trường preview tăng. Nhóm điều chỉnh TTL và cleanup để kiểm soát chi phí.

**Bước 6 – Mở rộng:** sau khi xác minh không làm tăng lỗi production, nhóm áp dụng cho các service có nhu cầu tương tự. Deployment frequency tăng như một kết quả của luồng chờ ngắn hơn, không phải mục tiêu được ép riêng.

Ví dụ cho thấy cải tiến bắt đầu từ việc đo và hiểu nguyên nhân, sau đó thử giải pháp trong phạm vi nhỏ và xem cả lợi ích lẫn chi phí phát sinh.

## 23. Checklist cải tiến quy trình dựa trên bằng chứng

Trước khi thay đổi quy trình triển khai, nhóm có thể rà soát:

- [ ] Vấn đề được mô tả bằng dữ liệu, phạm vi và khoảng thời gian cụ thể.
- [ ] Đã phân biệt hoạt động, đầu ra và kết quả đối với người dùng.
- [ ] Baseline có định nghĩa metric, nguồn dữ liệu và cách xử lý ngoại lệ rõ ràng.
- [ ] Deployment frequency, lead time, change failure và recovery time được đọc cùng nhau.
- [ ] Metric phát hành được đối chiếu với SLO, error budget và kết quả nghiệp vụ.
- [ ] Lead time được phân rã thành thời gian xử lý và thời gian chờ.
- [ ] Nguyên nhân lỗi được phân loại theo artifact, config, data, routing, dependency và process.
- [ ] Thay đổi cải tiến có giả thuyết, owner, phạm vi và tiêu chí thành công.
- [ ] Thử nghiệm có baseline và giới hạn tác động.
- [ ] Không dùng metric để xếp hạng cá nhân hoặc khuyến khích hành vi làm đẹp số.
- [ ] Kiểm thử và automation tạo feedback nhanh, đáng tin cậy.
- [ ] Thay đổi rủi ro cao có guardrail, phương án phục hồi và phê duyệt phù hợp.
- [ ] Incident review tập trung vào cơ chế hệ thống và hành động có thể kiểm chứng.
- [ ] Action item có owner, deadline và bằng chứng hoàn thành.
- [ ] Kết quả cải tiến được xem lại sau một khoảng thời gian đủ đại diện.
- [ ] Có theo dõi tác động phụ như chi phí, tải trực và độ phức tạp vận hành.

Cải tiến quy trình triển khai không phải cuộc đua tăng số lần phát hành. Nhóm cần đo thời gian từ thay đổi đến giá trị, tỷ lệ thay đổi gây lỗi, thời gian phục hồi và chất lượng dịch vụ; sau đó tìm nút thắt bằng dữ liệu, thử một giải pháp có giả thuyết và xác minh kết quả. Khi metric được dùng để học hỏi thay vì tạo áp lực làm đẹp con số, nhóm có thể tăng tốc độ phát hành đồng thời giữ độ tin cậy và trách nhiệm vận hành.
