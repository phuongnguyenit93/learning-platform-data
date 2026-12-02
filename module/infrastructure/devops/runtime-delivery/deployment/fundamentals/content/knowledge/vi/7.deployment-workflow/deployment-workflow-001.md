# Xác định yêu cầu, phạm vi và điều kiện thành công của thay đổi

Một yêu cầu triển khai thường bắt đầu bằng một đề nghị như “cập nhật dịch vụ”, “nâng phiên bản database” hoặc “bật tính năng mới”. Những mô tả ngắn này chưa đủ để đội ngũ biết chính xác cần thay đổi điều gì, thành phần nào bị ảnh hưởng, rủi ro nằm ở đâu và khi nào có thể kết luận lần phát hành đã thành công.

Trước khi tạo artifact hoặc chạy pipeline, cần chuyển đề nghị thành một kế hoạch thay đổi có thể thực hiện và xác minh. Kế hoạch đó phải mô tả mục tiêu, phạm vi, tác động, điều kiện tiên quyết, tiêu chí thành công, cách theo dõi và phương án phục hồi. Khi các nội dung này được thống nhất, đội ngũ có thể lựa chọn quy trình triển khai phù hợp và tránh mở rộng phạm vi ngoài dự kiến.

## 1. Bắt đầu từ nhu cầu và kết quả mong muốn

**Yêu cầu thay đổi** mô tả vấn đề cần giải quyết hoặc kết quả cần đạt. Nó cần giải thích vì sao thay đổi có giá trị, ai chịu ảnh hưởng và điều gì sẽ khác sau khi phát hành.

Một yêu cầu tốt trả lời được các câu hỏi:

- Vấn đề hoặc cơ hội hiện tại là gì?
- Ai gặp vấn đề: người dùng, khách hàng, đội vận hành hay hệ thống phụ thuộc?
- Hành vi hiện tại đang diễn ra như thế nào?
- Kết quả mong muốn sau thay đổi là gì?
- Vì sao cần thực hiện vào thời điểm này?
- Có ràng buộc pháp lý, bảo mật, hợp đồng, thời gian hoặc vận hành nào không?

Ví dụ, “nâng cấp API thanh toán” chỉ mô tả một hoạt động. Một yêu cầu rõ hơn có thể là: “Nâng phiên bản thư viện kết nối cổng thanh toán để tiếp tục nhận hỗ trợ bảo mật, đồng thời giữ nguyên khả năng tạo giao dịch, hoàn tiền và đối soát cho các merchant hiện tại”. Cách diễn đạt này nêu được động cơ và các hành vi cần bảo toàn.

Cần phân biệt **giải pháp được đề xuất** với **kết quả cần đạt**. Nhu cầu có thể là giảm thời gian phản hồi, còn giải pháp được đề xuất là tăng số worker. Khi phân tích tác động, đội ngũ cần xác minh giải pháp có thực sự giải quyết nhu cầu và có tạo ra rủi ro mới hay không.

## 2. Ghi nhận trạng thái hiện tại và baseline

Không thể đánh giá thay đổi nếu không biết trạng thái trước khi thay đổi. Baseline là tập hợp thông tin dùng làm mốc so sánh trước và sau phát hành.

Tùy loại thay đổi, baseline có thể gồm:

- Phiên bản ứng dụng, artifact digest, runtime và dependency.
- Sơ đồ thành phần, endpoint, luồng dữ liệu và các kết nối phụ thuộc.
- Cấu hình hiện tại, config revision, secret version reference và feature flag.
- Số lượng instance, capacity, resource limit và cách phân phối lưu lượng.
- Tình trạng schema, migration level, kích thước dữ liệu và backup gần nhất.
- Error rate, latency, throughput, saturation và các chỉ số nghiệp vụ liên quan.
- Trạng thái cảnh báo, sự cố đang mở và các công việc bảo trì đồng thời.

Baseline không nhất thiết phải là một báo cáo dài. Có thể lưu snapshot cấu hình đã loại bỏ secret, kết quả truy vấn metadata, dashboard theo một khoảng thời gian đại diện và định danh artifact hiện tại. Điều quan trọng là có thể truy xuất lại mốc này khi cần so sánh hoặc điều tra.

Chọn khoảng thời gian baseline phù hợp với chu kỳ hoạt động. Một hệ thống có lưu lượng thay đổi mạnh theo giờ hoặc ngày cần so sánh cùng khung thời gian hoặc điều chỉnh theo mùa vụ. Không nên so sánh một giờ cao điểm sau phát hành với một giờ thấp điểm trước phát hành rồi kết luận thay đổi làm tăng tải.

## 3. Xác định phạm vi thay đổi

Phạm vi xác định chính xác những gì sẽ được thay đổi trong lần triển khai. Phạm vi nên mô tả cả phần bao gồm và phần loại trừ để mọi người hiểu cùng một ranh giới.

### Phần bao gồm

Có thể ghi rõ:

- Dịch vụ, module, API, worker hoặc thành phần hạ tầng được cập nhật.
- Artifact, package, image, version hoặc commit sẽ triển khai.
- Môi trường và khu vực triển khai.
- Cấu hình, feature flag, quyền hoặc secret reference cần thay đổi.
- Schema, dữ liệu hoặc job migration liên quan.
- Nhóm người dùng, tenant hoặc tỷ lệ lưu lượng được tiếp cận.
- Các kiểm tra, dashboard và cảnh báo cần bổ sung.

### Phần loại trừ

Ghi lại các hạng mục không thuộc lần thay đổi này, đặc biệt khi chúng dễ bị hiểu nhầm là một phần của yêu cầu. Ví dụ: cập nhật API nhưng không đổi schema; triển khai service mới nhưng không chuyển traffic; bật tính năng cho một tenant thử nghiệm nhưng chưa mở cho toàn bộ khách hàng.

Một phạm vi tốt đủ cụ thể để xác định file, tài nguyên, dịch vụ và hành vi sẽ bị tác động. Tránh các mô tả như “cập nhật toàn bộ nền tảng” nếu không có danh sách thành phần hoặc ranh giới rõ ràng.

Có thể mô tả phạm vi bằng bảng:

| Hạng mục | Trong phạm vi | Ngoài phạm vi |
|---|---|---|
| Ứng dụng | Orders API phiên bản 4.8 | Reporting API |
| Môi trường | Staging và production khu vực chính | Khu vực dự phòng |
| Dữ liệu | Thêm cột nullable và backfill | Xóa cột cũ |
| Người dùng | 5% traffic canary rồi mở rộng | Tenant thử nghiệm nội bộ khác |
| Tích hợp | Payment gateway sandbox ở staging | Thay đổi hợp đồng với nhà cung cấp |

Phạm vi cần được cập nhật nếu phát hiện phụ thuộc mới hoặc yêu cầu phát sinh. Thay đổi phạm vi có thể làm thay đổi ước lượng rủi ro, kế hoạch kiểm thử, thời gian triển khai và người cần tham gia quyết định.

## 4. Phân tích tác động và phụ thuộc

Một thay đổi ở một thành phần có thể ảnh hưởng đến nhiều thành phần khác. Trước khi triển khai, hãy lần theo luồng phụ thuộc từ thành phần được thay đổi đến nơi nhận hoặc tạo dữ liệu.

Các nhóm tác động thường cần xem xét:

- **Ứng dụng:** API contract, worker, scheduler, background job, phiên bản client.
- **Dữ liệu:** schema, migration, index, transaction, dữ liệu cũ và khả năng tương thích.
- **Hạ tầng:** compute, network, DNS, load balancer, storage và quota.
- **Bảo mật:** identity, role, permission, secret, certificate và trust boundary.
- **Tích hợp:** database, queue, payment provider, email, webhook và API bên ngoài.
- **Người dùng:** hành trình, phân khúc, tenant, khu vực và client version.
- **Vận hành:** monitoring, alert, log, trace, backup, runbook và lịch trực.

Một ma trận tác động giúp nhìn rõ phạm vi phụ thuộc:

| Thành phần | Quan hệ với thay đổi | Cần xác minh |
|---|---|---|
| Orders API | Thành phần được cập nhật | Khởi động, API contract và latency |
| Database | Lưu trạng thái đơn hàng | Schema compatibility, migration và rollback |
| Payment gateway | Dịch vụ ngoài được gọi | Credential, timeout và giao dịch thử nghiệm |
| Message broker | Phát sự kiện đơn hàng | Schema message, retry và consumer compatibility |
| Web client | Gọi API và hiển thị kết quả | Tương thích phiên bản và hành trình đặt hàng |

Cần kiểm tra cả chiều ngược: thành phần nào đang phụ thuộc vào API hoặc schema sắp thay đổi? Một API có thể vẫn phục vụ phiên bản client mới nhưng làm hỏng client cũ chưa được cập nhật. Một message producer có thể phát payload mới trong khi consumer cũ chưa hiểu trường mới.

Với phụ thuộc bên ngoài, ghi rõ chủ sở hữu, endpoint, giới hạn tốc độ, cửa sổ bảo trì và cách liên hệ khi dịch vụ đó gặp sự cố. Không giả định một hệ thống bên ngoài luôn sẵn sàng chỉ vì môi trường thử nghiệm kết nối thành công.

## 5. Đánh giá rủi ro trước khi chọn cách triển khai

Rủi ro là khả năng xảy ra một sự kiện không mong muốn cùng với mức độ ảnh hưởng của nó. Đánh giá rủi ro cần dựa trên tác động thực tế, phạm vi ảnh hưởng và khả năng phát hiện hoặc phục hồi.

Các câu hỏi hữu ích:

- Nếu triển khai thất bại, người dùng nào bị ảnh hưởng và trong bao lâu?
- Có thể mất, nhân đôi hoặc làm sai dữ liệu không?
- Thay đổi có ảnh hưởng đến xác thực, phân quyền hoặc ranh giới bảo mật không?
- Có thể chạy đồng thời phiên bản cũ và mới không?
- Có thay đổi schema hoặc định dạng message không tương thích không?
- Có phụ thuộc nào không thể rollback hoặc có side effect bên ngoài không?
- Có đủ metric, log và trace để phát hiện lỗi nhanh không?
- Có thể giới hạn tác động bằng canary, feature flag hoặc traffic splitting không?
- Thời gian phục hồi dự kiến có đáp ứng mục tiêu dịch vụ không?

Có thể chấm rủi ro theo xác suất và mức ảnh hưởng, nhưng điểm số chỉ hỗ trợ ưu tiên. Một sự kiện ít xảy ra nhưng gây mất dữ liệu không thể được xem nhẹ chỉ vì xác suất thấp. Hãy ghi rõ giả định, tác động lớn nhất, biện pháp giảm thiểu và người chấp nhận rủi ro còn lại.

Ví dụ phân loại định tính:

| Mức | Đặc điểm | Cách kiểm soát thường dùng |
|---|---|---|
| Thấp | Phạm vi nhỏ, dễ đảo ngược, không đổi dữ liệu quan trọng | Pipeline tự động, smoke test và theo dõi cơ bản |
| Trung bình | Ảnh hưởng một dịch vụ hoặc nhóm người dùng, có phụ thuộc | Staging, kiểm thử tích hợp, rollout theo đợt và người chịu trách nhiệm |
| Cao | Ảnh hưởng nhiều dịch vụ, dữ liệu quan trọng hoặc bảo mật | Rehearsal, phê duyệt phù hợp, canary, guardrail và phương án phục hồi đã kiểm chứng |
| Rất cao | Có thể gây gián đoạn lớn, mất dữ liệu hoặc tác động khó đảo ngược | Đánh giá chuyên sâu, kế hoạch phối hợp, cửa sổ triển khai và quyết định quản trị rõ ràng |

Độ phức tạp không chỉ phụ thuộc số dòng code. Một thay đổi một dòng trong policy IAM hoặc DNS có thể tác động đến toàn bộ hệ thống. Ngược lại, một thay đổi lớn trong thành phần cô lập có thể có rủi ro thấp nếu đã được kiểm thử và có khả năng thay thế nhanh.

## 6. Xác định điều kiện tiên quyết và ràng buộc

Điều kiện tiên quyết là những điều phải đúng trước khi bắt đầu hoặc trước khi chuyển sang giai đoạn tiếp theo. Chúng giúp ngăn pipeline triển khai vào một trạng thái không an toàn.

Ví dụ:

- Artifact đã được build, ký hoặc xác minh checksum và truy xuất được nguồn gốc.
- Bộ kiểm thử bắt buộc đạt và không còn lỗi chặn phát hành.
- Môi trường đích đúng, đủ capacity và không có thay đổi xung đột.
- Secret, certificate, quyền và network rule đã sẵn sàng.
- Backup hoặc snapshot hoàn thành và có thể khôi phục theo yêu cầu.
- Migration đã được diễn tập trên dữ liệu đại diện.
- Phiên bản ứng dụng cũ và mới tương thích trong giai đoạn rollout.
- Người trực, chủ sở hữu dịch vụ và kênh liên lạc sẵn sàng.
- Cửa sổ bảo trì, giới hạn nhà cung cấp hoặc yêu cầu nghiệp vụ được đáp ứng.

Ràng buộc có thể bao gồm thời gian downtime tối đa, giới hạn tải, thứ tự triển khai giữa các dịch vụ, thời gian lưu giữ phiên bản cũ, thời điểm không được phát hành hoặc yêu cầu tuân thủ.

Cần chuyển các điều kiện quan trọng thành kiểm tra tự động nếu có thể. Ví dụ, pipeline có thể xác minh digest artifact, kiểm tra migration status, đánh giá quota và chặn nếu environment không đúng. Các điều kiện cần phán đoán của con người phải có người chịu trách nhiệm và bằng chứng rõ ràng.

## 7. Viết tiêu chí thành công có thể đo lường

**Tiêu chí thành công** xác định bằng chứng nào cho phép kết luận thay đổi đạt mục tiêu. Tiêu chí cần cụ thể, đo được, gắn với thời điểm và có ngưỡng pass/fail.

Không nên dùng các câu như “ứng dụng chạy bình thường” hoặc “không có vấn đề”. Hãy mô tả chính xác điều cần quan sát, trong khoảng thời gian nào và từ nguồn dữ liệu nào.

Một bộ tiêu chí thường có bốn nhóm:

### Tiêu chí kỹ thuật

- Artifact và version đúng với candidate đã phê duyệt.
- Tất cả instance mục tiêu đạt readiness trong thời gian quy định.
- Tỷ lệ lỗi và latency không vượt guardrail.
- CPU, memory, connection pool và queue lag nằm trong giới hạn.
- Các dependency quan trọng kết nối được.
- Log, metric, trace và alert hoạt động.

### Tiêu chí chức năng và dữ liệu

- Các API contract và hành trình quan trọng hoạt động đúng.
- Migration hoàn tất và dữ liệu đạt điều kiện đối soát.
- Không có message bị mất hoặc xử lý trùng ngoài chính sách.
- Quyền truy cập và hành vi bảo mật đúng theo yêu cầu.
- Phiên bản client được hỗ trợ vẫn tương thích.

### Tiêu chí nghiệp vụ

- Người dùng hoàn thành được tác vụ quan trọng.
- Tỷ lệ giao dịch thành công không giảm ngoài ngưỡng.
- Giá trị tính toán, trạng thái đơn hàng hoặc kết quả báo cáo chính xác.
- Chỉ số mục tiêu cải thiện hoặc ít nhất không suy giảm ngoài dự kiến.

### Tiêu chí vận hành

- Runbook và quy trình hỗ trợ sẵn sàng.
- Cảnh báo được định tuyến đến đúng nhóm trực.
- Có thể xác định phiên bản đang chạy và config revision.
- Phương án dừng rollout, rollback hoặc forward-fix đã sẵn sàng.

Ví dụ tiêu chí cho một thay đổi của Orders API:

| Tiêu chí | Ngưỡng minh họa | Nguồn xác minh | Cửa sổ |
|---|---|---|---|
| Đúng artifact | Digest khớp candidate | Deployment record | Trước và sau deploy |
| Readiness | 100% replica mục tiêu Ready | Orchestrator | Trong 5 phút |
| HTTP 5xx | Không tăng quá 0,5 điểm phần trăm so với baseline | Metrics | 15 phút canary |
| p95 latency | Không vượt 400 ms | APM dashboard | 15 phút canary |
| Tạo đơn hàng | Test giao dịch hợp lệ hoàn tất và dữ liệu nhất quán | Synthetic test và DB verification | Sau mỗi đợt |
| Payment success | Không giảm quá 1 điểm phần trăm so với baseline | Business metrics | 30 phút hoặc đủ mẫu |
| Alerting | Cảnh báo thử nghiệm đến đúng nhóm trực | Alert test record | Trước promotion |

Các con số trên chỉ là ví dụ để minh họa cách viết tiêu chí. Mỗi dịch vụ cần chọn ngưỡng theo SLO, baseline, đặc điểm lưu lượng và mức độ rủi ro. Một cửa sổ quan sát cố định có thể chưa đủ nếu lưu lượng thấp; cần xác định cả thời gian tối thiểu và số lượng mẫu cần thiết.

## 8. Phân biệt tiêu chí chấp nhận, guardrail và điều kiện dừng

Ba loại điều kiện này phục vụ những quyết định khác nhau:

- **Acceptance criteria (tiêu chí chấp nhận):** kết quả cần đạt để xác nhận yêu cầu thay đổi đã được đáp ứng.
- **Guardrail:** giới hạn bảo vệ chất lượng dịch vụ hoặc người dùng trong khi rollout, chẳng hạn error rate, latency, payment success hoặc queue lag.
- **Stop condition (điều kiện dừng):** tín hiệu buộc đội ngũ dừng hoặc tạm dừng rollout, ví dụ lỗi nghiêm trọng, mất tính toàn vẹn dữ liệu, vượt ngưỡng guardrail hoặc không xác định được trạng thái hệ thống.

Ví dụ, mục tiêu của thay đổi là giảm p95 latency từ 500 ms xuống dưới 400 ms. Acceptance criterion có thể yêu cầu p95 dưới 400 ms sau khi đủ lượng request trong khoảng đánh giá. Guardrail yêu cầu HTTP 5xx không tăng quá 0,5 điểm phần trăm và payment success không suy giảm quá 1 điểm phần trăm. Stop condition kích hoạt ngay nếu phát hiện giao dịch ghi nhận sai số tiền hoặc dữ liệu bị mất.

Một thay đổi có thể chưa đạt mục tiêu cải thiện nhưng vẫn chưa vượt guardrail. Khi đó cần quyết định tiếp tục thử nghiệm, dừng để tối ưu hoặc chấp nhận không phát hành tùy mục tiêu. Ngược lại, nếu guardrail bị vi phạm, không nên tiếp tục chỉ vì một chỉ số khác đang tốt hơn.

## 9. Lập kế hoạch rollout, xác minh và phục hồi

Sau khi hiểu yêu cầu và rủi ro, chọn chiến lược triển khai phù hợp. Các lựa chọn thường gồm:

- **Rolling deployment:** thay instance theo từng nhóm, cần tương thích giữa phiên bản cũ và mới trong giai đoạn chuyển tiếp.
- **Blue-green:** triển khai môi trường mới song song, kiểm tra rồi chuyển traffic; cần quản lý dữ liệu và session dùng chung.
- **Canary:** mở phiên bản mới cho một tỷ lệ traffic nhỏ, đánh giá guardrail rồi mở rộng.
- **Feature flag:** deploy mã trước và bật tính năng theo nhóm người dùng hoặc điều kiện.
- **Maintenance window:** tạm dừng hoặc giới hạn dịch vụ trong khoảng thời gian đã thông báo khi không thể triển khai liên tục.

Kế hoạch cần nêu thứ tự thao tác, thời lượng dự kiến, người thực hiện, tín hiệu xác minh và quyết định tại từng điểm. Ví dụ, không chuyển sang bước mở rộng traffic cho đến khi canary đạt readiness, smoke test và guardrail trong cửa sổ quan sát đã định.

Phương án phục hồi cần trả lời:

- Khi nào dừng rollout?
- Ai có quyền quyết định và ai thực hiện?
- Rollback bằng cách nào: đổi traffic, tắt flag, khôi phục artifact hay phục hồi dữ liệu?
- Có thay đổi nào không thể đảo ngược không?
- Phiên bản cũ có tương thích với dữ liệu đã được phiên bản mới ghi không?
- Làm sao xác minh dịch vụ đã trở lại trạng thái ổn định?
- Nếu rollback không an toàn, có phương án forward-fix hoặc giảm tác động nào?

Rollback không phải lúc nào cũng là đưa binary cũ trở lại. Migration dữ liệu, side effect với nhà cung cấp, token đã phát hành hoặc message đã gửi có thể không thể hoàn tác. Những thay đổi này cần phương án riêng như expand-and-contract, idempotent operation, compensating action hoặc forward-fix.

## 10. Xác định vai trò và quyền quyết định

Một kế hoạch triển khai cần chỉ rõ ai sở hữu từng quyết định. Nếu trách nhiệm mơ hồ, đội ngũ có thể biết có lỗi nhưng không biết ai được phép dừng rollout hoặc ai chịu trách nhiệm xác minh dữ liệu.

Có thể phân vai như sau:

| Vai trò | Trách nhiệm chính |
|---|---|
| Change owner | Mô tả mục tiêu, phạm vi, tác động và phối hợp các bên |
| Developer / service owner | Artifact, thay đổi ứng dụng, kiểm thử và xử lý lỗi |
| Platform / DevOps / SRE | Hạ tầng, pipeline, rollout, health và quan sát |
| QA / Test owner | Kịch bản kiểm thử, kết quả và lỗi còn mở |
| Data owner | Migration, backup, đối soát và tính toàn vẹn dữ liệu |
| Security / approver | Đánh giá quyền, secret, policy và rủi ro thuộc phạm vi |
| Release coordinator | Điều phối thời gian, thông tin, checkpoint và quyết định theo quy trình |
| Incident commander hoặc on-call lead | Điều phối xử lý khi rollout gây sự cố |

Một người có thể đảm nhiệm nhiều vai trò ở nhóm nhỏ, nhưng trách nhiệm và quyền quyết định vẫn cần được nêu rõ. Với thay đổi có tác động lớn, nên có người điều phối và người thực hiện tách biệt để giảm nhầm lẫn trong lúc xử lý sự cố.

## 11. Ví dụ: xác định phạm vi và tiêu chí cho một lần nâng cấp API

Giả sử đội ngũ nâng Orders API từ phiên bản 4.7 lên 4.8 để sửa lỗi tính phí vận chuyển và cập nhật thư viện bảo mật.

**Mục tiêu:** tính phí đúng theo khu vực giao hàng và duy trì khả năng tạo, cập nhật, hủy đơn hàng.

**Phạm vi:** Orders API; cấu hình bảng phí; một migration thêm trường mã vùng; staging và production khu vực chính; rollout canary 5% traffic.

**Ngoài phạm vi:** thay đổi Payment API, redesign giao diện và xóa trường phí cũ.

**Tác động và phụ thuộc:** database đơn hàng, web client, worker gửi sự kiện, message consumer và dashboard tính phí.

**Điều kiện tiên quyết:** candidate có digest cố định; regression test đạt; staging rehearsal hoàn tất; migration tương thích với phiên bản 4.7; backup được xác minh; dashboard và người trực sẵn sàng.

**Tiêu chí chấp nhận:** các bộ test tính phí theo khu vực đạt; đơn hàng mới lưu đúng mã vùng và số phí; luồng hủy đơn không bị ảnh hưởng.

**Guardrail:** error rate, p95 latency, queue lag và tỷ lệ tạo đơn thành công không vượt ngưỡng đã định.

**Điều kiện dừng:** phát hiện tính phí sai, ghi nhận trùng đơn, mất message hoặc vượt guardrail.

**Phục hồi:** tắt flag tính phí mới hoặc chuyển traffic về phiên bản ổn định; giữ schema theo hướng tương thích; nếu dữ liệu đã ghi sai, chạy quy trình đối soát và sửa dữ liệu có kiểm soát.

Ví dụ cho thấy một yêu cầu triển khai có thể chuyển thành các hành động, kiểm tra và quyết định cụ thể. Các bên liên quan có thể xem cùng một kế hoạch để biết phạm vi nào được phép thay đổi và bằng chứng nào cần có trước khi mở rộng phát hành.

## 12. Mẫu bản ghi thay đổi trước triển khai

Có thể dùng mẫu sau cho mỗi change request. Những trường không liên quan có thể ghi “Không áp dụng”, nhưng cần giữ rõ chủ sở hữu và lý do.

```text
CHANGE ID:
Tên thay đổi:
Change owner:
Ngày / cửa sổ triển khai:

1. MỤC TIÊU
Vấn đề hiện tại:
Kết quả mong muốn:
Lý do và mức độ ưu tiên:

2. BASELINE
Artifact / version hiện tại:
Môi trường và thành phần hiện tại:
Config revision:
Chỉ số kỹ thuật và nghiệp vụ:

3. PHẠM VI
Thành phần / tài nguyên được thay đổi:
Môi trường / khu vực:
Nhóm người dùng / traffic:
Hạng mục bao gồm:
Hạng mục loại trừ:

4. TÁC ĐỘNG VÀ PHỤ THUỘC
Ứng dụng / API:
Dữ liệu / schema:
Hạ tầng / network:
Bảo mật / quyền:
Dịch vụ phụ thuộc:
Người dùng / quy trình:

5. RỦI RO VÀ ĐIỀU KIỆN TIÊN QUYẾT
Rủi ro chính:
Biện pháp giảm thiểu:
Backup / migration:
Điều kiện phải đạt trước khi bắt đầu:

6. KẾ HOẠCH TRIỂN KHAI
Artifact candidate:
Chiến lược rollout:
Các bước và người thực hiện:
Cửa sổ quan sát:
Điểm quyết định tiếp tục / dừng:

7. TIÊU CHÍ THÀNH CÔNG
Acceptance criteria:
Guardrails:
Stop conditions:
Nguồn dữ liệu và cửa sổ đo:
Người xác minh:

8. PHỤC HỒI
Điều kiện kích hoạt:
Rollback / feature flag / forward-fix:
Giới hạn không thể đảo ngược:
Cách xác minh sau phục hồi:

9. KẾT QUẢ
Phiên bản thực tế:
Kết quả từng tiêu chí:
Sai lệch và sự cố:
Quyết định cuối:
Người xác nhận và thời điểm:
```

Mẫu này nên được lưu cùng change record hoặc release record để có thể truy xuất sau phát hành. Không đưa password, token hoặc giá trị secret vào bản ghi; chỉ ghi reference, version và trạng thái đã xác minh.

## 13. Checklist trước khi bắt đầu triển khai

- [ ] Mục tiêu và lý do thay đổi được mô tả rõ.
- [ ] Baseline trước phát hành có thể truy xuất.
- [ ] Phạm vi bao gồm và loại trừ được xác định.
- [ ] Các thành phần, dữ liệu, người dùng và dịch vụ phụ thuộc đã được đánh giá.
- [ ] Rủi ro, tác động và biện pháp giảm thiểu được ghi lại.
- [ ] Điều kiện tiên quyết và ràng buộc đã được kiểm tra.
- [ ] Acceptance criteria có thể đo lường và có nguồn xác minh.
- [ ] Guardrail và stop condition có ngưỡng cụ thể.
- [ ] Chiến lược rollout và cửa sổ quan sát phù hợp.
- [ ] Rollback hoặc forward-fix đã được xem xét cùng thay đổi dữ liệu.
- [ ] Người thực hiện, người xác minh và người quyết định được chỉ định.
- [ ] Kết quả và bằng chứng sẽ được lưu vào change/release record.

Một thay đổi chỉ có thể được triển khai có kiểm soát khi đội ngũ hiểu rõ vì sao cần thay đổi, chính xác những gì sẽ bị tác động và bằng chứng nào chứng minh kết quả đạt yêu cầu. Xác định mục tiêu, phạm vi, baseline, rủi ro và tiêu chí thành công từ đầu giúp pipeline thực hiện đúng kế hoạch, giúp người vận hành biết khi nào cần tiếp tục hoặc dừng, và giúp tổ chức đánh giá được giá trị thực tế sau phát hành.

