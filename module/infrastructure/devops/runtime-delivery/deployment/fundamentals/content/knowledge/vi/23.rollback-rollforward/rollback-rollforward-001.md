# Hoàn tác và sửa tiếp

## Phân biệt hoàn tác (rollback), sửa tiếp (roll forward) và tắt tính năng

Khi một bản phát hành gây lỗi, nhóm cần chọn cách khôi phục phù hợp với nguyên nhân và trạng thái hệ thống. Có ba lựa chọn thường gặp:

- **Rollback:** đưa ứng dụng, cấu hình hoặc traffic về phiên bản/trạng thái đã hoạt động trước đó.
- **Roll forward:** sửa lỗi bằng một thay đổi mới, triển khai phiên bản tiếp theo và đưa hệ thống tiến lên trạng thái đúng.
- **Tắt tính năng (feature disable):** vô hiệu hóa phần hành vi gây lỗi bằng feature flag hoặc kill switch trong khi giữ nguyên phiên bản ứng dụng đang chạy.

Ba lựa chọn này có thể kết hợp. Ví dụ, nhóm có thể tắt tính năng mới để ngăn lỗi lan rộng, sau đó roll forward bằng bản vá. Trong một số tình huống, rollback artifact là cách phục hồi nhanh nhất; trong tình huống khác, phiên bản cũ không tương thích với dữ liệu đã ghi nên roll forward an toàn hơn.

Quyết định không chỉ dựa trên việc phiên bản nào có lỗi. Cần xem xét phạm vi ảnh hưởng, khả năng tương thích, dữ liệu đã thay đổi, side effect đã xảy ra, thời gian khôi phục và bằng chứng sau hành động. Một rollback thành công về mặt triển khai vẫn có thể để lại dữ liệu sai hoặc giao dịch đã phát sinh.

### 1. Phân biệt ba cách phục hồi

| Cách | Thao tác chính | Khi phù hợp | Giới hạn quan trọng |
|---|---|---|---|
| Rollback | Khôi phục artifact/cấu hình/traffic về trạng thái trước | Phiên bản trước còn tương thích với schema, dữ liệu và dependency | Không tự đảo ngược dữ liệu hoặc side effect đã phát sinh |
| Roll forward | Sửa lỗi và triển khai một phiên bản mới hơn | Phiên bản cũ không an toàn để quay lại, hoặc bản vá nhanh hơn và ít rủi ro hơn | Cần build, kiểm thử và triển khai bản sửa; lỗi có thể tiếp tục trong lúc chờ |
| Feature disable | Tắt một tính năng hoặc đường xử lý qua flag/kill switch | Lỗi được cô lập trong tính năng có cờ điều khiển và đường tắt an toàn | Không sửa lỗi gốc, không đảo ngược side effect và không có tác dụng nếu flag không bao phủ code lỗi |

**Rollback** trả hệ thống về một trạng thái đã biết trước. **Roll forward** đưa hệ thống đến trạng thái mới đã sửa. **Feature disable** thay đổi hành vi được cung cấp mà không nhất thiết thay artifact đang chạy.

Không nên dùng các thuật ngữ này như thể chúng có thể thay thế lẫn nhau. Một feature flag được tắt có thể là biện pháp giảm thiểu tức thời, còn rollback hoặc roll forward là phương án khôi phục tiếp theo.

### 2. Rollback: quay về phiên bản đã biết là ổn định

Rollback ứng dụng thường triển khai lại artifact trước đó hoặc chuyển traffic về backend cũ. Artifact cần được xác định bằng digest/checksum bất biến, không chỉ bằng một tag có thể bị ghi đè.

Các tình huống thường phù hợp:

- Bản mới gây tăng error rate hoặc latency và phiên bản trước vẫn tương thích.
- Lỗi khởi động, cấu hình hoặc dependency chỉ xuất hiện ở artifact mới.
- Canary cho thấy hành vi mới không đạt guardrail.
- Một thay đổi code có thể được loại bỏ bằng cách khôi phục artifact trước.
- Có thể chuyển traffic về stable mà không làm mất các giao dịch đang xử lý.

Rollback có thể thực hiện ở nhiều lớp:

- **Application rollback:** triển khai lại image/package trước.
- **Configuration rollback:** khôi phục config version hoặc tham số trước.
- **Traffic rollback:** chuyển routing về backend/replica stable.
- **Infrastructure rollback:** khôi phục một thay đổi hạ tầng nếu thao tác đảo ngược an toàn.
- **Database/data recovery:** phục hồi hoặc sửa dữ liệu theo kế hoạch riêng; không mặc định đi kèm application rollback.

Trước khi rollback, cần xác minh phiên bản trước có thể đọc schema và dữ liệu hiện tại, có thể tương tác với API/message mới và còn quyền truy cập các dependency hiện tại hay không.

### 3. Roll forward: sửa lỗi và phát hành phiên bản tiếp theo

Roll forward là triển khai một thay đổi mới để đưa hệ thống đến trạng thái đúng. Phiên bản mới có thể là bản vá nhỏ, bản sửa cấu hình, migration bù hoặc một release được xây dựng lại với code đã sửa.

Roll forward phù hợp khi:

- Phiên bản trước không tương thích với schema hoặc dữ liệu đã được ghi bởi phiên bản mới.
- Migration đã thực hiện một thay đổi không thể đảo ngược an toàn.
- Bản mới đã tạo message hoặc side effect mà phiên bản cũ không thể xử lý.
- Lỗi nằm ở cấu hình hoặc dependency mà rollback artifact không giải quyết.
- Bản sửa có thể được kiểm thử và triển khai an toàn nhanh hơn việc khôi phục toàn bộ trạng thái trước.
- Cần giữ một thay đổi bảo mật hoặc dữ liệu đã được áp dụng.

Roll forward vẫn cần kiểm soát như một release: xác định artifact, chạy test phù hợp, đánh giá schema compatibility, triển khai theo phạm vi nhỏ, theo dõi metric và có phương án phục hồi nếu bản sửa tiếp tục lỗi.

Không nên gọi việc sửa trực tiếp một vài instance trong production là roll forward hoàn chỉnh nếu desired state, artifact và cấu hình trong pipeline/Git chưa được cập nhật. Thay đổi thủ công dễ bị controller ghi đè hoặc khiến các instance không đồng nhất.

### 4. Tắt tính năng bằng feature flag hoặc kill switch

Feature flag cho phép chọn hành vi tại runtime. Nếu tính năng mới được bao quanh bởi một flag có đường fallback đã kiểm thử, nhóm có thể tắt tính năng để ngăn người dùng đi vào nhánh lỗi.

Ví dụ:

~~~typescript
if (flags.newShippingCalculation) {
  return calculateShippingV2(order);
}

return calculateShippingV1(order);
~~~

Khi phát hiện V2 tính phí sai, nhóm có thể tắt `newShippingCalculation` để request tiếp theo dùng V1. Artifact vẫn là phiên bản mới, nhưng đường xử lý được chọn thay đổi.

Feature disable phù hợp khi:

- Lỗi được cô lập trong một tính năng hoặc một luồng có flag.
- Fallback path đã được duy trì và kiểm thử.
- Flag có thể thay đổi nhanh, có audit và phạm vi targeting rõ ràng.
- Việc tắt không làm hỏng các tính năng phụ thuộc.
- Hành vi fallback tương thích với dữ liệu và contract hiện tại.

Không nên dựa vào flag nếu lỗi xảy ra trước khi ứng dụng đọc flag, trong startup, ở thư viện dùng chung hoặc ở đường xử lý không được flag bao phủ. Cũng không nên dùng feature flag làm cơ chế authorization duy nhất.

### 5. Kill switch và feature flag không hoàn toàn giống nhau

Release flag thường điều khiển rollout hoặc việc cung cấp một tính năng mới. Kill switch là cơ chế tắt nhanh một hành vi hoặc tích hợp khi cần giảm thiểu sự cố.

| Đặc điểm | Release flag | Kill switch |
|---|---|---|
| Mục đích | Bật tính năng theo cohort/giai đoạn | Tắt nhanh chức năng gây rủi ro hoặc quá tải |
| Vòng đời | Thường tạm thời, có ngày cleanup | Có thể tồn tại lâu dài nếu có nhu cầu vận hành |
| Quyền điều khiển | Product/release owner theo policy | Thường giới hạn cho on-call/operations hoặc vai trò được ủy quyền |
| Hành vi mặc định | Theo kế hoạch rollout | Phải được thiết kế rõ khi flag service lỗi |
| Kiểm thử | Cả nhánh bật và tắt | Tắt nhanh, trạng thái an toàn và khả năng khôi phục |

Một kill switch nên có runbook, owner, audit log, quyền truy cập giới hạn và test định kỳ. Tắt switch phải có hiệu lực trong thời gian phù hợp với yêu cầu vận hành. Nếu ứng dụng cache flag lâu, cần biết thời gian lan truyền và cách xác minh tất cả instance đã nhận trạng thái mới.

### 6. Cây quyết định chọn cách phục hồi

Khi phát hiện release có vấn đề, trước tiên cần giảm thiểu tác động và thu thập trạng thái. Có thể dùng trình tự quyết định sau:

~~~mermaid
flowchart TD
    A["Phát hiện lỗi sau release"] --> B["Dừng tăng traffic / rollout"]
    B --> C["Đánh giá phạm vi, dữ liệu và side effect"]
    C --> D{"Lỗi có thể cô lập bằng flag?"}
    D -->|Có, fallback an toàn| E["Tắt tính năng / kill switch"]
    D -->|Không| F{"Phiên bản trước tương thích với schema và dữ liệu hiện tại?"}
    E --> G["Xác minh hành vi và metric"]
    G --> H{"Sự cố đã được kiểm soát?"}
    H -->|Có| I["Giữ giảm thiểu, chuẩn bị sửa gốc"]
    H -->|Không| F
    F -->|Có| J["Rollback artifact/config/traffic"]
    F -->|Không| K["Roll forward hoặc migration bù"]
    J --> L["Post-action verification"]
    K --> L
    L --> M["Theo dõi, ghi nhận và đóng incident"]
    I --> M
~~~

Đây là khung quyết định, không phải quy trình tự động áp dụng trong mọi sự cố. Với lỗi bảo mật hoặc dữ liệu nghiêm trọng, có thể cần dừng traffic hoặc cô lập thành phần ngay cả khi chưa xác định được phương án rollback cuối cùng.

### 7. Những điều phải kiểm tra trước khi rollback

Trước khi khôi phục phiên bản cũ, hãy kiểm tra:

- Artifact trước có còn trong registry và có digest đã xác minh không?
- Phiên bản trước có tương thích với schema hiện tại không?
- Dữ liệu mới đã được ghi theo định dạng hoặc semantics mà phiên bản trước không hiểu chưa?
- Message/event mới có đang nằm trong queue hoặc đã được consumer xử lý chưa?
- API contract với service khác có thay đổi không?
- Cấu hình, secret, certificate và IAM policy có còn tương thích không?
- Migration có thay đổi constraint, index hoặc trạng thái dữ liệu không?
- Request đang xử lý có thể hoàn tất hay cần drain/cancel?
- Rollback có làm mất giao dịch mới hoặc gây side effect trùng không?
- Có capacity đủ cho phiên bản cũ khi nhận lại traffic không?

Nếu không trả lời được các câu hỏi quan trọng, cần dừng ở trạng thái HOLD và xác minh thêm. Đừng giả định rollback an toàn chỉ vì nền tảng có lệnh quay về revision trước.

### 8. Rollback ứng dụng không đồng nghĩa rollback database

Đây là khác biệt quan trọng nhất trong các release có migration.

Ví dụ, release mới thêm cột `display_name`, backfill dữ liệu và bắt đầu ghi vào cột này. Nếu cột `customer_name` vẫn còn và ứng dụng mới dual-write tương thích, có thể rollback artifact về phiên bản trước. Nhưng nếu release đã xóa cột cũ hoặc chỉ ghi dữ liệu mới theo định dạng mới, phiên bản trước có thể không hoạt động.

Schema/data có vòng đời riêng:

- **Expand:** thêm cấu trúc mới, giữ cấu trúc cũ.
- **Deploy compatible code:** phiên bản cũ và mới cùng hoạt động được.
- **Backfill/synchronize:** chuyển dữ liệu và xác minh.
- **Switch reads/writes:** chuyển ứng dụng sang cấu trúc mới.
- **Contract:** chỉ xóa cấu trúc cũ khi không còn consumer và rollback window đã kết thúc.

Trong rollback window, nên giữ schema tương thích với phiên bản có thể cần quay lại. Nếu đã qua contract, việc khôi phục có thể cần migration ngược, restore backup hoặc roll forward bằng code mới; mỗi cách có rủi ro khác nhau.

Không chạy migration phá hủy chỉ vì application deployment đã hoàn tất. Contract migration nên là bước riêng có gate, review và bằng chứng không còn consumer cũ.

### 9. Dữ liệu và side effect không tự biến mất khi rollback

Rollback code không xóa những gì phiên bản lỗi đã làm:

- Đơn hàng hoặc giao dịch đã được tạo.
- Email, SMS hoặc webhook đã gửi.
- Message đã phát và được consumer xử lý.
- Dữ liệu đã chuyển đổi hoặc ghi theo schema mới.
- Cache hoặc search index đã được cập nhật.
- Quyền IAM, secret hoặc network rule đã thay đổi.
- Request đã trả kết quả cho người dùng.

Với side effect đã xảy ra, cần xác định tác động và chọn cách xử lý:

- Giữ kết quả nếu nó hợp lệ.
- Tạo thao tác bù (compensation) nếu nghiệp vụ cho phép.
- Đánh dấu giao dịch cần đối soát hoặc xử lý thủ công.
- Phát message bù có idempotency key.
- Khôi phục dữ liệu từ backup/PITR khi cần và đã đánh giá mất mát phát sinh.

Không nên restore toàn database về snapshot cũ chỉ để đảo một lỗi ứng dụng nếu điều đó sẽ làm mất các giao dịch hợp lệ sau snapshot. Phục hồi dữ liệu cần được đánh giá riêng với rollback artifact.

### 10. Rollback, roll forward và compensation

**Compensation** là thao tác nghiệp vụ mới nhằm bù lại một side effect đã xảy ra. Nó không nhất thiết khôi phục byte-for-byte trạng thái trước đó.

Ví dụ:

- Một đơn bị tính phí sai có thể cần điều chỉnh hoặc hoàn tiền qua quy trình tài chính.
- Một event sai đã được consumer xử lý có thể cần event bù để sửa trạng thái downstream.
- Một bản ghi đã chuyển đổi có thể cần migration sửa dữ liệu.
- Một thông báo đã gửi không thể “thu hồi”; có thể cần gửi thông tin đính chính.

| Tình huống | Rollback | Roll forward/compensation |
|---|---|---|
| Code mới gây lỗi nhưng schema vẫn tương thích | Khôi phục artifact cũ | Triển khai bản vá nếu cần giữ code mới |
| Schema đã contract | Có thể không khả thi nếu code cũ cần cột đã xóa | Thêm migration phục hồi tương thích hoặc sửa code |
| Giao dịch sai đã ghi | Không tự xóa an toàn | Đối soát và tạo giao dịch điều chỉnh |
| Message sai đã được xử lý | Không thể thu hồi consumer side effect | Phát message bù hoặc sửa trạng thái downstream |
| Feature flag bật sai cohort | Tắt flag/điều chỉnh targeting | Sửa policy và kiểm tra lại cohort |
| Secret bị lộ | Rollback code không thu hồi secret | Revoke/rotate credential và xác minh consumer |

Một kế hoạch phục hồi tốt xác định rõ thao tác nào có thể đảo ngược, thao tác nào cần compensation và thao tác nào không thể hoàn tác hoàn toàn.

### 11. Rollback qua GitOps

Trong mô hình GitOps, Git là nguồn khai báo desired state. Nếu controller liên tục reconcile, một thay đổi thủ công trực tiếp trên cluster có thể bị ghi đè bởi nội dung trong repository.

Các cách rollback thường gặp:

- Revert commit đã đưa release lỗi vào nhánh môi trường.
- Promote lại manifest trỏ đến artifact digest trước đó.
- Khôi phục config version đã được xác minh.
- Dùng cơ chế rollout/traffic controller để chuyển về backend stable, đồng thời cập nhật desired state tương ứng.

Quy trình cần lưu ý:

1. Xác định commit/revision và artifact digest đang gây lỗi.
2. Chọn revision hoặc manifest đã biết là ổn định.
3. Tạo thay đổi revert/restore qua quy trình review phù hợp.
4. Xác minh diff chỉ tác động đúng service/environment.
5. Để GitOps controller reconcile và kiểm tra actual state.
6. Xác minh traffic, health và nghiệp vụ sau khi reconcile.

Một lệnh sửa trực tiếp cluster có thể hữu ích để containment khẩn cấp, nhưng sau đó cần cập nhật Git để desired state phản ánh trạng thái được giữ lại. Nếu không, controller có thể đưa hệ thống trở lại phiên bản lỗi.

### 12. Rollback trong rolling, blue-green và canary

Chiến lược rollout quyết định rollback diễn ra như thế nào:

**Rolling deployment:** phiên bản mới thay thế dần các replica cũ. Khi phát hiện lỗi, cần dừng rollout, xác định revision đang chạy và khôi phục replica theo phiên bản trước. Trong lúc chuyển đổi có thể tồn tại cả hai phiên bản, nên schema/API compatibility rất quan trọng.

**Blue-green deployment:** hai môi trường hoặc nhóm backend tồn tại song song. Nếu green lỗi và blue vẫn sẵn sàng, có thể chuyển traffic về blue. Tuy nhiên, cần xem xét dữ liệu được green ghi, session, cache và side effect trước khi chuyển.

**Canary/progressive delivery:** chỉ một phần traffic đến phiên bản mới. Khi guardrail fail, dừng tăng traffic và chuyển phần traffic canary về stable. Cần xác minh tỷ lệ routing thực tế và xử lý request đang chạy.

| Chiến lược | Cách phục hồi thường dùng | Rủi ro cần kiểm tra |
|---|---|---|
| Rolling | Dừng rollout, khôi phục revision trước | Hai phiên bản cùng chạy; compatibility và capacity |
| Blue-green | Chuyển route về nhóm stable | Side effect/data do nhóm mới tạo, session và cache |
| Canary | Pause/abort, đưa traffic về stable | Traffic weight, cohort và request đang xử lý |

Không nên giả định chuyển traffic về backend cũ sẽ đảo ngược dữ liệu đã ghi bởi backend mới. Traffic rollback và data recovery là hai quyết định riêng.

### 13. Roll forward có kiểm soát

Roll forward không có nghĩa là bỏ qua kiểm thử vì cần sửa nhanh. Một bản vá khẩn cấp vẫn cần các bước tối thiểu:

1. Xác định nguyên nhân hoặc giả thuyết lỗi có thể kiểm chứng.
2. Chọn thay đổi nhỏ nhất có thể giảm rủi ro.
3. Tạo artifact mới với digest riêng và source revision rõ ràng.
4. Chạy test nhắm vào lỗi, regression test và kiểm tra tương thích.
5. Xác minh cấu hình, migration và dependency.
6. Triển khai vào phạm vi nhỏ hoặc một môi trường canary phù hợp.
7. Kiểm tra post-deployment và guardrail.
8. Promote theo từng bước khi có đủ bằng chứng.
9. Theo dõi stability window và đóng incident khi điều kiện đạt.

Nếu nguyên nhân chưa rõ, có thể trước hết dùng feature flag hoặc traffic control để giảm tác động, sau đó tiếp tục điều tra. Tránh đưa nhiều thay đổi không liên quan vào cùng hotfix vì sẽ khó xác định thay đổi nào khắc phục hoặc gây thêm lỗi.

### 14. Điều kiện kích hoạt rollback hoặc roll forward

Nên xác định tiêu chí trước khi release:

- Error rate vượt ngưỡng trong số cửa sổ liên tiếp đã định.
- p95/p99 latency vượt SLO hoặc tăng đáng kể so với stable.
- Tỷ lệ giao dịch nghiệp vụ thành công giảm.
- Dữ liệu sai, duplicate hoặc vi phạm invariant.
- Authentication/authorization hoặc security boundary bị lỗi.
- Startup/readiness không đạt trong timeout.
- Dependency saturation hoặc queue lag vượt ngưỡng.
- Một region hoặc cohort bị ảnh hưởng vượt phạm vi chấp nhận.
- Migration làm phiên bản cũ không thể hoạt động.

Không phải mọi lỗi đều nên tự động rollback. Một lỗi dữ liệu nghiêm trọng có thể cần dừng ghi hoặc cô lập luồng trước khi đổi phiên bản. Một cảnh báo metric ngắn có thể cần HOLD và thu thập thêm bằng chứng. Policy nên phân biệt:

- **Abort:** dừng các bước rollout tiếp theo.
- **Pause:** giữ trạng thái hiện tại để điều tra.
- **Rollback:** quay lại artifact/config/traffic trước.
- **Roll forward:** triển khai bản sửa mới.
- **Disable:** tắt một tính năng để giảm thiểu.
- **Compensate:** xử lý side effect đã phát sinh.

### 15. Thời gian phục hồi và phạm vi ảnh hưởng

Khi chọn phương án, cân nhắc:

- **Time to mitigate:** thời gian để ngăn lỗi tiếp tục ảnh hưởng.
- **Time to restore:** thời gian để khôi phục dịch vụ ở mức chấp nhận được.
- **Blast radius:** số người dùng, tenant, region hoặc hệ thống bị ảnh hưởng.
- **Data impact:** số bản ghi/giao dịch bị sai hoặc có nguy cơ mất.
- **Compatibility:** phiên bản cũ có chạy được với schema, message và dependency hiện tại không.
- **Reversibility:** thao tác có thể đảo ngược và đã được thử chưa.
- **Confidence:** mức độ chắc chắn về nguyên nhân và hiệu quả của hành động.

Trong incident, biện pháp giảm thiểu nhanh có thể khác phương án sửa triệt để. Ví dụ, tắt một feature flag trong vài giây có thể giảm blast radius, sau đó nhóm có thời gian chuẩn bị roll forward. Điều quan trọng là ghi rõ trạng thái tạm thời và điều kiện quay lại.

### 16. Runbook phục hồi cần chuẩn bị trước release

Mỗi release có rủi ro đáng kể nên có một recovery plan có thể thực thi:

- Phiên bản stable trước đó và artifact digest.
- Cách xác minh artifact/config hiện tại.
- Lệnh hoặc workflow rollback/traffic switch đã thử.
- Schema và data compatibility matrix.
- Các migration đã chạy và khả năng đảo ngược.
- Feature flag/kill switch, owner và trạng thái mặc định.
- Metric, guardrail và ngưỡng kích hoạt.
- Dependency và side effect cần kiểm tra.
- Người có quyền quyết định và người thực hiện.
- Các bước post-action verification.
- Điều kiện roll forward nếu rollback không an toàn.
- Quy trình xử lý dữ liệu/giao dịch đã phát sinh.

Runbook cần chỉ rõ lệnh hoặc đường dẫn workflow theo công cụ của tổ chức. Không nên để người trực phải tự suy luận revision cũ hoặc tìm artifact trong lúc incident.

### 17. Ví dụ: orders-api tính phí vận chuyển sai

Giả sử release `orders-api 8.3.0` triển khai thuật toán phí vận chuyển mới cho 10% traffic. Sau vài phút, dashboard cho thấy tỷ lệ đơn có phí bất thường tăng.

**Bước 1 — Containment:** dừng tăng canary traffic. Nếu flag `newShippingCalculation` có fallback V1 đã kiểm thử, tắt flag cho các cohort bị ảnh hưởng. Xác minh tất cả replica đã nhận trạng thái tắt.

**Bước 2 — Assess:** kiểm tra release digest, config version, cohort, số đơn đã tạo, số đơn đã thanh toán và các event đã phát. Xác định lỗi chỉ nằm ở phép tính hay còn ảnh hưởng đến dữ liệu downstream.

**Bước 3 — Chọn hướng:** nếu schema và dữ liệu vẫn tương thích, có thể rollback artifact về `8.2.x`. Nếu phiên bản mới đã ghi dữ liệu mà bản cũ không đọc được, giữ feature disabled và chuẩn bị roll forward.

**Bước 4 — Phục hồi:** triển khai artifact cũ hoặc bản vá mới theo phương án đã chọn. Kiểm tra readiness, route, order success và tính đúng của phí.

**Bước 5 — Data compensation:** lập danh sách đơn có phí sai, đối soát theo quy tắc nghiệp vụ và thực hiện điều chỉnh/hoàn tiền theo quy trình được phép. Rollback ứng dụng không tự sửa các đơn đã phát sinh.

**Bước 6 — Verify:** theo dõi error rate, p95, tỷ lệ đơn thành công, phân bố phí và phản hồi từ consumer. Chỉ đóng incident khi dữ liệu bị ảnh hưởng đã được xử lý hoặc có owner theo dõi.

Ví dụ cho thấy feature disable có thể giảm tác động nhanh, rollback có thể khôi phục code, còn compensation xử lý giao dịch đã phát sinh. Một phương án không thay thế toàn bộ các phương án còn lại.

### 18. Ví dụ: migration không thể rollback an toàn

Giả sử release `billing-api 4.0` chuyển dữ liệu từ `amount_cents` sang một biểu diễn tiền tệ mới và đã ngừng ghi cột cũ. Sau khi release ổn định một phần, nhóm phát hiện cách làm tròn sai với một số loại tiền tệ.

Rollback artifact về phiên bản 3.x có thể không an toàn vì:

- Phiên bản cũ chỉ đọc `amount_cents`.
- Một số bản ghi mới chỉ có dữ liệu trong cấu trúc mới.
- Message đã phát có payload theo schema mới.
- Một consumer downstream đã xử lý giá trị mới.

Hướng xử lý có thể là tắt luồng tính toán mới nếu có flag tương thích, dừng các giao dịch bị ảnh hưởng, rồi roll forward bằng bản sửa. Nhóm cần migration/reconciliation để bảo đảm dữ liệu cũ và mới thống nhất, sau đó đối soát giao dịch đã phát sinh.

Không nên restore database về snapshot trước migration nếu điều đó làm mất các giao dịch hợp lệ phát sinh sau snapshot. Phục hồi dữ liệu phải tính đến RPO, transaction log và quy trình đối soát.

### 19. Kiểm chứng sau hành động phục hồi

Sau rollback, roll forward hoặc feature disable, cần xác minh trạng thái thực tế thay vì chỉ dựa vào kết quả command:

- Đúng artifact digest/config version đang chạy.
- Đúng số replica và tất cả instance đạt readiness.
- Routing/traffic weight phản ánh phương án đã chọn.
- Feature flag đã có giá trị mong muốn trên mọi instance/cohort.
- Không còn request mới đi vào nhánh lỗi.
- Database schema và migration history ở trạng thái đã biết.
- Message queue, worker và consumer xử lý đúng.
- Các side effect và giao dịch trong cửa sổ sự cố đã được đánh giá.
- Error rate, latency, saturation và business metric trở lại ngưỡng.
- Log/trace cho thấy không còn lỗi cùng nguyên nhân.
- Các cảnh báo hoặc dashboard vẫn hoạt động và có nhãn release chính xác.

Nếu metric chưa có dữ liệu hoặc chưa đủ thời gian quan sát, trạng thái nên là HOLD/UNKNOWN. Không đóng incident chỉ vì endpoint health trả 200.

### 20. Những sai lầm thường gặp

**Rollback ngay mà không kiểm tra schema/data compatibility.** Phiên bản cũ có thể không đọc được dữ liệu mới. Xác minh compatibility trước khi đổi artifact.

**Cho rằng rollback code sẽ hoàn tác giao dịch.** Message, email, payment hoặc đơn hàng đã phát sinh vẫn tồn tại. Cần compensation hoặc đối soát.

**Tắt flag và cho rằng lỗi đã được sửa.** Feature disable chỉ giảm thiểu đường xử lý. Cần tìm nguyên nhân và lên kế hoạch sửa hoặc loại bỏ flag.

**Roll forward bằng nhiều thay đổi cùng lúc.** Khó xác định thay đổi nào có tác động. Giữ hotfix nhỏ và gắn với lỗi đã xác nhận.

**Dùng tag mutable để rollback.** Tag có thể trỏ đến artifact khác. Lưu digest của phiên bản stable và xác minh trước khi deploy.

**Chỉ sửa trực tiếp production trong GitOps.** Controller có thể reconcile ngược lại. Cập nhật desired state trong Git và xác minh trạng thái hội tụ.

**Không dừng rollout khi đang điều tra.** Traffic tiếp tục tăng vào phiên bản lỗi. Pause/abort trước khi thu thập thêm bằng chứng.

**Tự động rollback khi bất kỳ metric nào vượt ngưỡng.** Metric nhiễu hoặc thiếu dữ liệu có thể gây rollback không cần thiết. Phân biệt FAIL với HOLD và dùng guardrail có ngữ cảnh.

**Quên worker, batch và consumer.** Chỉ rollback API không dừng các tác vụ nền đang chạy phiên bản hoặc logic mới. Kiểm tra toàn bộ thành phần tham gia.

**Đóng incident ngay sau khi health check xanh.** Cần xác minh business outcome và dữ liệu đã phát sinh trong thời gian lỗi.

### 21. Danh sách kiểm tra trước release

Trước khi phát hành, nhóm nên xác nhận:

- [ ] Artifact stable trước đó có digest bất biến và còn trong registry.
- [ ] Có quy trình rollback ứng dụng/config/traffic đã được thử.
- [ ] Đã kiểm tra phiên bản cũ tương thích với schema và dữ liệu trong rollback window.
- [ ] Migration được phân loại rõ: expand, backfill, switch hoặc contract.
- [ ] Side effect và dữ liệu có thể phát sinh đã có kế hoạch đối soát/compensation.
- [ ] Feature flag/kill switch có fallback an toàn, owner, quyền và cách xác minh trạng thái.
- [ ] Có điều kiện pause, abort, rollback và roll forward.
- [ ] Metric/guardrail theo release và business flow đã sẵn sàng.
- [ ] Có runbook, người quyết định và người thực hiện.
- [ ] Có bước post-action verification và stability window.

### 22. Danh sách kiểm tra khi xảy ra sự cố

- [ ] Dừng tăng traffic và hạn chế rollout tiếp tục.
- [ ] Xác định artifact, config, môi trường, cohort và thời điểm bắt đầu lỗi.
- [ ] Đánh giá blast radius, dữ liệu và side effect.
- [ ] Kiểm tra flag/kill switch có thể cô lập lỗi an toàn không.
- [ ] Xác minh phiên bản trước có tương thích với schema/dữ liệu hiện tại không.
- [ ] Chọn rollback, roll forward, feature disable hoặc kết hợp.
- [ ] Xác định tác vụ nền, queue consumer và service phụ thuộc bị ảnh hưởng.
- [ ] Thực hiện hành động theo runbook và ghi lại người quyết định.
- [ ] Xác minh artifact, routing, readiness, flag và migration state sau hành động.
- [ ] Đối soát dữ liệu/giao dịch phát sinh trong cửa sổ sự cố.
- [ ] Theo dõi metric và business outcome đủ thời gian.
- [ ] Ghi nhận nguyên nhân, phạm vi ảnh hưởng và hành động phòng ngừa.

### Kết luận

Rollback, roll forward và feature disable là ba công cụ phục hồi với mục tiêu khác nhau. Rollback quay về artifact hoặc trạng thái đã biết; roll forward sửa lỗi bằng thay đổi mới; feature disable tắt một hành vi có thể điều khiển để giảm thiểu tác động. Trước khi chọn, cần kiểm tra schema, dữ liệu, message, side effect và khả năng tương thích của phiên bản cũ. Sau hành động, phải xác minh artifact, routing, health và kết quả nghiệp vụ, đồng thời xử lý các giao dịch đã phát sinh. Một recovery plan tốt chuẩn bị sẵn cả phương án quay lại lẫn phương án sửa tiếp, để quyết định trong incident dựa trên trạng thái thực tế thay vì giả định.
