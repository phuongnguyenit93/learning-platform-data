# Thống nhất quyền sở hữu hợp đồng giữa các nhóm

Trong hệ thống có nhiều service, một thay đổi HTTP nhỏ có thể ảnh hưởng tới nhiều nhóm: provider sửa response, consumer dùng field đó để quyết định nghiệp vụ, platform team quản lý CI, còn release team chịu trách nhiệm triển khai. Nếu không xác định ai sở hữu hợp đồng, các nhóm dễ tranh luận về ai được sửa, ai phải xác minh, ai phê duyệt thay đổi và ai chịu trách nhiệm khi production gặp lỗi tích hợp.

Quyền sở hữu hợp đồng cần được phân định theo **nguồn hợp đồng, ranh giới service và trách nhiệm của từng participant**. Một nhóm phải chịu trách nhiệm duy trì nội dung hợp đồng mà nhóm đó kiểm soát; nhóm còn lại xác nhận nhu cầu sử dụng và kiểm tra khả năng tương thích. Hai bên cùng phối hợp, nhưng không nên chia trách nhiệm mơ hồ đến mức không ai chịu trách nhiệm cuối cùng.

Bài thuộc chương **Vận hành và quản trị**, trong module thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Bài trình bày mô hình ownership xuyên nhóm, phân công vai trò consumer/provider, quản lý source of truth, quyền truy cập, review, versioning, xử lý breaking changes và vận hành bằng chứng contract testing trong CI/CD.

## 1. Vì sao cần thống nhất quyền sở hữu hợp đồng?

Giả sử order-service gọi inventory-service để kiểm tra tồn kho. Provider muốn đổi response từ:

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

thành:

```json
{
  "sku": "SKU-42",
  "quantityAvailable": 5
}
```

Nhóm inventory có thể xem đây là đổi tên field nội bộ. Nhưng order-service đang deserialize field availableQuantity và dùng nó để quyết định có nhận đơn hay không. Nếu đổi tên mà không phối hợp, consumer có thể nhận null, dùng giá trị mặc định hoặc thất bại khi deserialize.

Các câu hỏi cần có câu trả lời trước khi thay đổi:

- Nhóm nào sở hữu schema hoặc contract source?
- Ai được quyền sửa request/response expectation?
- Consumer nào đang phụ thuộc vào field sẽ đổi?
- Ai chạy provider verification?
- Ai xác nhận consumer đã sẵn sàng?
- Ai publish artifact hoặc Pact version?
- Ai quyết định thời điểm ngừng hỗ trợ contract cũ?
- Ai xử lý khi CI báo compatibility failure nhưng hai nhóm không thống nhất nguyên nhân?

Contract testing cung cấp bằng chứng kỹ thuật, còn ownership cung cấp cơ chế ra quyết định. Thiếu một trong hai, kết quả kiểm thử dễ bị bỏ qua hoặc không có người chịu trách nhiệm hành động.

## 2. Contract là thỏa thuận tại ranh giới service

Một contract mô tả điều hai service thống nhất khi giao tiếp qua một boundary. Với HTTP, nó có thể bao gồm method, path, query, headers, request body, response status, response headers, schema và matching rules.

Contract không phải bản sao toàn bộ model nội bộ của provider. Nó cũng không phải tài liệu riêng của consumer. Nó mô tả phần giao tiếp mà participant cần dựa vào.

Ví dụ inventory-service có model nội bộ gồm warehouse metadata, audit fields và replenishment policy. order-service chỉ cần SKU và quantity khả dụng. Contract nên tập trung vào những field order-service sử dụng, trừ khi có yêu cầu nghiệp vụ hoặc governance khác.

Ba trách nhiệm cần phân biệt:

1. **Contract source ownership:** ai quản lý file nguồn, cấu trúc, review và version.
2. **Implementation ownership:** ai bảo đảm service thực hiện đúng contract.
3. **Usage ownership:** ai bảo đảm client dùng đúng contract và xử lý response phù hợp.

Ba trách nhiệm này có thể thuộc các nhóm khác nhau. Cần ghi rõ thay vì gọi chung là owner của API.

## 3. Mô hình consumer/provider ownership

Với một interaction Pact:

- Consumer team sở hữu consumer code và nhu cầu tương tác mà consumer test ghi nhận.
- Provider team sở hữu implementation, provider states và khả năng đáp ứng các interactions đã công bố.
- Hai nhóm cùng review thay đổi có ảnh hưởng đến boundary.
- Platform/DevEx team cung cấp Broker, artifact repository, CI templates và policy enforcement.
- API governance team (nếu có) định nghĩa quy ước dùng chung, không thay thế trách nhiệm của service teams.

Với Spring Cloud Contract theo hướng provider-driven, provider team thường sở hữu contract DSL và generated provider tests. Consumer team sở hữu việc dùng stubs và xác nhận client tương thích.

Với OpenAPI design-first, API/product owner hoặc provider team có thể sở hữu OpenAPI document; consumer teams review và phản hồi về nhu cầu sử dụng. Dù công cụ khác nhau, implementation owner vẫn phải chứng minh provider đáp ứng mô tả đã phát hành.

## 4. Một owner chịu trách nhiệm cuối cùng cho mỗi nguồn hợp đồng

Mỗi contract source cần một owner có tên nhóm rõ ràng. Có thể có nhiều reviewer và contributor, nhưng phải biết ai chịu trách nhiệm khi:

- Contract không còn đúng với implementation.
- Pull request thay đổi field hoặc status.
- Consumer mới cần interaction.
- Provider ngừng hỗ trợ một version.
- Pact verification bị fail.
- Artifact được publish sai version.
- Contract cần rollback hoặc khôi phục.

Một service có thể có nhiều consumer; không nên gán toàn bộ ownership cho tất cả các nhóm. Thay vào đó:

- Provider team chịu trách nhiệm duy trì provider-owned contract hoặc xác minh provider theo consumer contracts.
- Mỗi consumer team chịu trách nhiệm cho Pact mà consumer của mình tạo.
- Contract registry/Broker lưu participant identity và version evidence.
- Một service owner hoặc API owner được chỉ định để điều phối thay đổi có ảnh hưởng rộng.

Owner phải là team hoặc role được tổ chức công nhận, không nên phụ thuộc vào một cá nhân duy nhất. Khi nhân sự chuyển nhóm, ownership vẫn phải tiếp tục.

## 5. RACI mẫu cho hoạt động contract testing

RACI giúp phân biệt người thực hiện (Responsible), người chịu trách nhiệm cuối cùng (Accountable), người được tham vấn (Consulted) và người được thông báo (Informed).

| Hoạt động | Consumer team | Provider team | Platform/DevEx | API governance |
|---|---|---|---|---|
| Viết Pact consumer interaction | R/A | C | I | I |
| Duy trì provider contract DSL của SCC | C | R/A | I | C |
| Duy trì OpenAPI provider spec | C | R/A hoặc API owner A | I | C |
| Viết provider state handler | I/C | R/A | I | I |
| Chạy consumer Pact test | R/A | I | C | I |
| Chạy provider verification | C | R/A | C | I |
| Publish Pact lên Broker | R/A cho consumer Pact | R/A cho provider result | C | I |
| Publish SCC stubs JAR | I | R/A | C | I |
| Duy trì Broker/repository | I | I | R/A | C |
| Đánh giá breaking change | R cho tác động consumer | R cho đề xuất provider | C | A khi policy yêu cầu |
| Phê duyệt deprecation | C | A cho provider API | I | C/A theo governance |
| Xử lý incident tích hợp | R cho consumer symptom | R cho provider behavior | C | I/C |

RACI chỉ là mẫu. Tổ chức cần điều chỉnh theo cấu trúc thật, nhưng mỗi dòng nên có một Accountable rõ ràng. Nếu cả ba nhóm đều là A, khi có xung đột thường không ai có quyền quyết định.

## 6. Ai sở hữu Pact contract?

Trong consumer-driven contract testing, consumer test tạo Pact document. Do đó consumer team sở hữu:

- Consumer participant name.
- Interaction mà consumer cần.
- Request method/path/query/header/body.
- Response expectations và matching rules.
- Provider state description mà provider cần triển khai.
- Consumer version và branch metadata.
- Việc publish Pact từ consumer CI.
- Quyết định khi nào consumer không còn dùng interaction cũ.

Provider team không nên tự sửa Pact document để làm provider verification xanh. Nếu Pact không phản ánh đúng nhu cầu consumer, consumer team phải thay đổi consumer test và publish Pact mới.

Provider team có trách nhiệm phản hồi khi Pact mô tả điều provider không thể hoặc không nên hỗ trợ. Hai nhóm thương lượng thay đổi contract trước khi implementation được sửa. Broker lưu các version để kết quả được truy nguyên.

## 7. Ai sở hữu provider verification trong Pact?

Provider team sở hữu quá trình chứng minh implementation đáp ứng Pact interactions đã publish:

- Cấu hình provider verifier.
- Chọn consumer versions/branches cần xác minh.
- Chuẩn bị provider state handlers.
- Khởi động provider trong môi trường test.
- Chạy verification trên implementation thật.
- Publish verification results gắn với provider version.
- Điều tra mismatch và sửa implementation hoặc thương lượng contract change.

Consumer team cần hỗ trợ giải thích interaction và xác nhận expectation khi có tranh chấp. Nhưng consumer team không nên phải sửa provider code hoặc tự chịu trách nhiệm cho kết quả verification của provider.

Một provider verification PASS chỉ có ý nghĩa với provider version và Pact version được kiểm tra. Không dùng kết quả của build cũ để tuyên bố một provider build mới đã được xác minh.

## 8. Ai sở hữu Spring Cloud Contract source và stubs?

Trong workflow Spring Cloud Contract provider-driven phổ biến:

- Provider team sở hữu contract DSL.
- Provider team review thay đổi method/path/status/schema/matcher.
- SCC plugin sinh provider tests và stub mappings.
- Provider team bảo đảm generated tests chạy trên implementation thật.
- Provider pipeline publish stubs JAR sau khi gate đạt.
- Consumer team chọn và pin stubs version trong test của mình.

Stub Runner chỉ tải và khởi chạy stub. Nó không quyết định artifact đã được provider xác minh hay chưa. Vì vậy provider team và platform team phải thống nhất repository/promotion policy để consumer không tải nhầm candidate chưa qua gate.

Nếu một tổ chức dùng SCC theo cách consumer-driven hoặc có nhiều source contract, cần ghi rõ owner theo từng source và không giả định mọi file đều do provider sở hữu.

## 9. Ai sở hữu OpenAPI?

OpenAPI có thể được quản lý design-first hoặc code-first.

**Design-first:** API owner/provider team quản lý spec như source contract; consumer teams review operation và schema trước khi implementation thay đổi.

**Code-first:** provider team duy trì annotations/DTO/controller làm nguồn tạo spec, nhưng vẫn phải chịu trách nhiệm về nội dung OpenAPI artifact được phát hành.

Dù cách nào, một người/nhóm phải chịu trách nhiệm cho OpenAPI version và schema dialect, operation IDs và path naming, error response conventions, security requirements, reusable components và external references, breaking-change review, artifact generation/publication và runtime conformance evidence.

Không coi file OpenAPI được sinh tự động là không có owner. Nếu generated spec sai, code annotations hoặc generation configuration vẫn thuộc trách nhiệm một nhóm.

## 10. Quy định source of truth cho từng boundary

Một service có thể đồng thời có OpenAPI, Pact và SCC contracts. Nếu không chỉ định vai trò, các file có thể mô tả cùng một endpoint nhưng khác nhau.

Nên tạo một registry hoặc service catalog entry cho mỗi boundary, ghi:

| Trường | Ví dụ |
|---|---|
| Provider | inventory-service |
| API boundary | Inventory HTTP API |
| Contract source | OpenAPI design spec |
| Consumer-driven evidence | Pact interactions từ order-service, shipping-service |
| Provider verification | Pact verifier và/hoặc SCC generated tests |
| Stub distribution | SCC stubs JAR hoặc Pact mock server |
| Contract owner | Inventory team |
| Consumer contacts | Order team, Shipping team |
| Compatibility policy | Backward-compatible additions; breaking changes cần migration |
| Deprecation policy | Notice, overlap period, removal approval |

Source of truth không có nghĩa chỉ được dùng một công cụ. Nó có nghĩa mỗi loại thông tin có một nơi authoritative và cách đồng bộ được xác định. Ví dụ OpenAPI mô tả API public tổng thể; Pact là bằng chứng consumer-specific; SCC contract DSL có thể là nguồn tạo provider tests/stubs cho một số interactions. Nếu cả hai spec cùng mô tả một operation, cần quy định cách phát hiện drift.

## 11. Tránh hai nguồn hợp đồng mâu thuẫn

Một lỗi governance phổ biến là:

- OpenAPI nói field availableQuantity là integer.
- Pact consumer test cho phép string hoặc number.
- SCC DSL tạo stub trả field quantityAvailable.
- Implementation thực tế trả một kiểu khác.

Mỗi tài liệu có thể hợp lệ riêng nhưng tổ hợp không còn nhất quán.

Cần một quy trình drift check:

1. Xác định boundary và operation tương ứng.
2. Liên kết OpenAPI operation với Pact/SCC interaction.
3. So sánh method, path, headers, request/response fields và types.
4. Đánh dấu khác biệt có chủ ý và owner phê duyệt.
5. Chặn release nếu drift làm mất khả năng tương thích đã cam kết.
6. Lưu revision và bằng chứng cho từng nguồn.

Không cần buộc mọi consumer Pact phải chứa toàn bộ OpenAPI schema. Pact có thể cố ý kiểm tra subset mà consumer sử dụng. Drift check phải hiểu sự khác nhau giữa subset theo nhu cầu consumer và mâu thuẫn với API contract.

## 12. Quyền sửa và quyền phê duyệt

Quyền ghi vào repository không đồng nghĩa với quyền phê duyệt mọi thay đổi. Branch protection và CODEOWNERS có thể yêu cầu reviewer từ nhóm sở hữu contract.

Một policy thực tế:

- Consumer team review thay đổi Pact của chính consumer.
- Provider team review implementation và provider-owned contract.
- Thay đổi public OpenAPI cần API owner/provider approval.
- Thay đổi breaking cần đại diện consumer bị ảnh hưởng review hoặc migration plan.
- Platform team quản lý quyền publish Broker/repository và CI policy.
- Không cho pipeline release ghi đè artifact version bất biến.

Có thể dùng CODEOWNERS cho thư mục contract, schema và provider verifier config. Nếu repository chứa nhiều service, ownership có thể theo folder/module thay vì toàn repo.

## 13. Phân quyền trên Pact Broker

Pact Broker lưu nhiều participant versions và verification results. Quyền nên phản ánh trách nhiệm:

| Vai trò | Quyền thường cần |
|---|---|
| Consumer CI | Publish Pact của consumer participant; đọc kết quả liên quan |
| Provider CI | Đọc Pact được chọn; publish provider verification result |
| Release pipeline | Đọc compatibility/deployment data |
| Platform administrators | Quản trị Broker, backup, retention, access |
| Developer | Đọc contract/result theo phạm vi tổ chức |
| External partner | Chỉ truy cập participant/project được chia sẻ |

Không nên dùng một token admin chung trong mọi pipeline. Token bị lộ từ consumer build không nên có khả năng xóa participant hoặc ghi verification result giả cho provider.

Tách credential theo participant/automation identity, lưu trong secret store và luân chuyển theo policy. Audit log cần cho biết actor nào publish Pact, verification result hoặc deployment record.

## 14. Phân quyền trên Maven artifact repository

Với Spring Cloud Contract, stubs JAR thường được publish lên Maven-compatible repository. Quyền truy cập nên tách:

- Provider publish job: ghi stubs artifact thuộc provider.
- Consumer CI: chỉ đọc artifact cần dùng.
- Developer: đọc artifact theo quyền dự án.
- Release pipeline: đọc version đã được promote.
- Repository admin: quản lý retention, immutability và access.

Consumer không cần quyền publish stub của provider. Nếu consumer có thể ghi đè artifact cùng tọa độ/version, provenance bị phá vỡ và các consumer khác có thể tải nội dung không còn tương ứng với provider build ban đầu.

Release repository cần immutability hoặc chính sách từ chối redeploy cùng release coordinates. Candidate/snapshot có thể dùng repository riêng để tránh nhầm với artifact đã xác minh.

## 15. Quy trình thay đổi contract có owner rõ

Một thay đổi contract nên đi qua các bước:

1. Người đề xuất mô tả lý do và boundary bị ảnh hưởng.
2. Owner xác định source of truth và participant liên quan.
3. Consumer teams đánh giá code path/field/status mà họ sử dụng.
4. Provider team đánh giá implementation và khả năng hỗ trợ.
5. Contract source được cập nhật trong pull request.
6. Contract validation, consumer tests và provider verification chạy theo workflow.
7. Compatibility evidence được publish.
8. Release owner quyết định promotion/deployment.
9. Service catalog và deprecation notice được cập nhật nếu cần.

Không bắt buộc mọi thay đổi nhỏ đều cần hội đồng kiến trúc. Nhưng các thay đổi có thể phá consumer phải có người chịu trách nhiệm quyết định và có bằng chứng trước release.

## 16. Phân biệt thay đổi additive và breaking

Thay đổi additive thường có thể tương thích, nhưng phải xét hành vi consumer và schema policy.

| Thay đổi | Rủi ro | Owner cần tham gia |
|---|---|---|
| Thêm optional response field | Thường thấp nếu consumer bỏ qua field lạ | Provider; consumer khi field có liên quan |
| Thêm required request field | Cao với consumer cũ | Provider + tất cả consumer bị ảnh hưởng |
| Xóa response field | Cao nếu consumer đang dùng | Provider + consumer owners |
| Đổi field type | Cao | Provider + consumer owners |
| Thêm enum value | Có thể ảnh hưởng exhaustive handling | Provider + consumer owners |
| Đổi status code | Cao nếu consumer dựa vào status cũ | Provider + consumer owners |
| Thêm optional query parameter | Thường thấp | Provider; consumer liên quan |
| Đổi auth requirement | Cao, có thể ảnh hưởng toàn bộ caller | Provider + security + consumer owners |
| Đổi path/method | Cao | Provider + mọi consumer |

Breaking-change checker chỉ là một tín hiệu. Owner cần xem consumer code, matching rules và deployment reality. Ví dụ thêm enum value có thể không phá JSON schema nhưng làm switch expression ở consumer thất bại.

## 17. Consumer mới phải được đăng ký trước khi phụ thuộc API

Khi một nhóm mới muốn gọi provider, nên đăng ký dependency trong service catalog hoặc contract registry:

- Consumer participant name.
- Provider participant name.
- Mục đích nghiệp vụ.
- Operations được sử dụng.
- Data classification.
- Owner và contact.
- Môi trường triển khai.
- Version/branch strategy.
- Contract test location.
- On-call ownership.

Việc đăng ký giúp provider biết ai có thể bị ảnh hưởng khi đổi API. Nó cũng hỗ trợ deprecation: không thể thông báo đúng các consumer nếu không có danh sách participant/owner cập nhật.

Pact Broker có thể cung cấp participant/version evidence, nhưng không phải lúc nào cũng là service catalog đầy đủ. Cần liên kết Broker với registry hoặc hệ thống quản lý service dependencies nếu tổ chức có.

## 18. Consumer team chịu trách nhiệm cho nhu cầu thực tế

Consumer team phải giữ Pact interactions phản ánh code hiện tại:

- Không giữ interactions đã không còn được gọi.
- Không thêm field mà consumer không dùng chỉ để sao chép provider DTO.
- Không dùng matcher quá rộng khiến request sai vẫn được chấp nhận.
- Không publish Pact từ test thất bại.
- Không tái sử dụng consumer version cho các commit khác nhau.
- Ghi branch metadata nhất quán.
- Có owner chịu trách nhiệm khi provider hỏi về interaction.

Nếu consumer đổi code và không còn gọi endpoint cũ, team cần cập nhật Pact và deployment metadata để provider có thể đánh giá deprecation an toàn.

Một Pact cũ còn tồn tại trên Broker không nhất thiết có nghĩa consumer version đó vẫn đang được deploy. Cần deployment records hoặc policy xác định version nào còn active.

## 19. Provider team chịu trách nhiệm cho behavior đã công bố

Provider team cần:

- Duy trì contract/spec đúng với behavior dự định hỗ trợ.
- Chạy generated tests hoặc verifier trên implementation thật.
- Chuẩn bị provider states ổn định, cô lập.
- Không bỏ qua verification mismatch bằng cách tắt test.
- Gắn result với provider version/commit.
- Publish stubs/spec sau khi gate đạt.
- Theo dõi consumer dependencies trước khi deprecate.
- Có rollback/compatibility plan.

Provider có thể từ chối một interaction không phù hợp với kiến trúc hoặc policy, nhưng cần trao đổi với consumer và đề xuất giải pháp thay thế. Không sửa consumer Pact một cách đơn phương.

## 20. Vai trò của platform/DevEx team

Platform team tạo điều kiện để service teams thực hiện ownership mà không phải tự xây toàn bộ tooling:

- Vận hành Pact Broker.
- Vận hành Maven repository cho stubs JAR.
- Cung cấp CI templates và credential patterns.
- Thiết lập branch protection và publish permissions.
- Quản lý retention, backup và audit.
- Cung cấp dashboards về verification/publish failures.
- Hỗ trợ nâng cấp Pact JVM, SCC plugin và build integrations.
- Duy trì documentation và incident runbooks.

Platform team không nên trở thành owner nghiệp vụ của mọi contract. Họ sở hữu hạ tầng và guardrails; service teams vẫn chịu trách nhiệm nội dung contract và behavior của service.

## 21. Vai trò của API governance hoặc architecture group

Ở tổ chức lớn, API governance có thể quy định:

- Naming conventions và operation IDs.
- Error response format.
- Pagination/filtering patterns.
- Security scheme standards.
- Versioning/deprecation policy.
- Schema evolution rules.
- Data classification.
- Compatibility review thresholds.
- Required evidence before production release.

Nhóm governance nên đưa ra policy có thể tự động hóa ở CI, ví dụ lint rules hoặc breaking-change checks. Nếu mọi pull request đều phải chờ một nhóm trung tâm phê duyệt thủ công, quy trình có thể trở thành bottleneck.

Governance đặt ranh giới và xử lý ngoại lệ có ảnh hưởng rộng; service owners quyết định chi tiết triển khai trong ranh giới đó.

## 22. Thỏa thuận thời gian phản hồi khi contract mismatch

Một mismatch có thể chặn provider release hoặc consumer release. Hai nhóm nên có kỳ vọng phản hồi rõ:

- Consumer team phản hồi câu hỏi về intent của Pact trong khoảng thời gian đã thống nhất.
- Provider team phân loại mismatch và đưa ra hướng xử lý.
- Platform team xử lý lỗi Broker/repository/CI infrastructure.
- Release owner biết ai có quyền quyết định tiếp tục hoặc dừng promotion.
- Incident severity quyết định kênh escalation và thời hạn phản hồi.

Không nên biến một ngưỡng thời gian thành lý do tự động bỏ qua verification. Nếu cần ngoại lệ khẩn cấp, phải có người phê duyệt, phạm vi version/environment rõ và thời hạn hết hiệu lực.

## 23. Xử lý khi consumer và provider bất đồng

Một mismatch có thể đến từ:

1. Consumer Pact mô tả nhu cầu sai hoặc quá chặt.
2. Provider implementation không đáp ứng contract đã công bố.
3. Provider spec/DSL và Pact mô tả khác nhau.
4. Test fixture/state handler sai.
5. Validator hoặc matcher được cấu hình sai.
6. Consumer code đã thay đổi nhưng Pact cũ chưa được cập nhật.

Quy trình giải quyết:

- Chia sẻ request/response và exact participant versions.
- Xác định source contract có thẩm quyền.
- Xác định test có thực sự chạy vào đúng provider build không.
- Phân biệt test infrastructure failure với behavior mismatch.
- Để owner của source đề xuất sửa đổi.
- Consumer/provider review impact.
- Chạy lại verification và lưu evidence mới.

Không giải quyết tranh chấp bằng cách tắt test hoặc sửa artifact được publish. Nếu cần thay contract, tạo version mới và giữ lại history.

## 24. Quản lý provider states như một phần ownership

Provider state trong Pact là một interface giữa contract và test setup của provider. Nếu consumer khai báo state tên “SKU-42 exists with available stock”, provider team phải cung cấp handler chuẩn bị trạng thái tương ứng.

Provider team sở hữu:

- Tên state và semantics.
- Setup dữ liệu test.
- Cleanup/reset sau interaction.
- Isolation giữa các states.
- Khả năng chạy song song.
- Mapping state parameters sang fixture.
- Tài liệu cho consumer khi state cần thay đổi.

Consumer team không nên giả định provider state là một API production endpoint. State handler chỉ phục vụ provider verification và không phải behavior mà consumer gọi khi chạy production.

Nếu đổi tên state hoặc required parameters, provider và consumer cần phối hợp để không làm Pact verification thất bại vì setup contract bị lệch.

## 25. Quản lý generated tests và base class trong SCC

Với Spring Cloud Contract, provider team thường sở hữu:

- Contract DSL.
- Plugin configuration.
- Generated test base class.
- Test profile/fixtures.
- HTTP test mode (MockMvc hoặc HTTP thật).
- Provider test execution.
- Stub mappings và stubs JAR publication.

Generated tests là output của build, không nên được sửa bằng tay. Nếu base class hoặc fixture sai, provider team sửa test infrastructure; nếu expected interaction sai, owner sửa contract source.

Platform team có thể cung cấp template base class, nhưng provider team chịu trách nhiệm đảm bảo nó khởi động đúng provider module và test đúng implementation boundary.

## 26. Branch và version ownership

Mỗi participant cần version strategy nhất quán:

- Consumer version thường gắn với commit SHA hoặc immutable build ID.
- Provider version phải nhận diện chính xác build được verify/deploy.
- Branch metadata dùng để chọn Pact versions phù hợp.
- Release tags giúp truy nguyên bản phát hành.
- Deployment records thể hiện version nào đang chạy ở environment nào.

Không tái sử dụng cùng version string cho hai nội dung khác nhau. Không publish lại Pact/provider verification result cho một version nhưng thay đổi source phía sau.

Branch naming cũng là một phần ownership: team phải thống nhất cách normalize branch names và quy tắc khi branch bị rename/delete. Nếu selectors bỏ sót branch đang hoạt động, provider có thể verify thiếu consumer version.

## 27. Deprecation cần owner và consumer inventory

Provider không nên xóa endpoint/field chỉ vì không thấy request trong một test gần đây. Deprecation cần:

1. Provider owner đề xuất mốc ngừng hỗ trợ.
2. Registry/Broker/deployment records xác định consumer liên quan.
3. Provider thông báo consumer owners.
4. Consumer teams xác nhận đã migrate hoặc ngừng dùng.
5. Compatibility checks xác nhận version còn active.
6. Release owner xác định thời điểm removal.
7. Provider giữ rollback path nếu policy yêu cầu.
8. Service catalog cập nhật trạng thái API.

Một Pact không còn được publish có thể vẫn tương ứng với consumer version đang chạy production. Broker history và deployment records cần được xem cùng nhau.

## 28. Ownership khi có nhiều consumer

Một provider có thể được gọi bởi hàng chục consumer. Không nên yêu cầu provider team phải hiểu chi tiết nghiệp vụ của từng consumer, nhưng provider cần biết interactions nào đang được sử dụng.

Mỗi consumer team duy trì Pact riêng, chịu trách nhiệm consumer version/branch, review thay đổi ảnh hưởng consumer và thông báo khi ngừng sử dụng interaction.

Provider team theo dõi tất cả consumers đã đăng ký, verify Pact versions được policy chọn, phân loại breaking change, lập migration/deprecation timeline và không xóa behavior đang được consumer active sử dụng nếu chưa có quyết định.

Broker selectors có thể giảm số Pact cần verify trong mỗi build, nhưng selection policy phải phản ánh nhánh và version thực sự cần hỗ trợ. Không chọn latest một cách tùy tiện nếu có nhiều consumer branches.

## 29. Ownership trong multi-repository và multi-team CI/CD

Khi consumer/provider nằm ở repository riêng, không thể dựa vào một pull request để đồng bộ tất cả thay đổi. Cần artifact và event flow rõ:

1. Consumer pipeline publish Pact version.
2. Provider pipeline phát hiện hoặc chọn Pact version mới.
3. Provider chạy verification.
4. Provider publish result.
5. Provider release pipeline đánh giá compatibility/deployment gate.
6. Consumer pipeline tải stubs hoặc dùng Pact mock server cho test của mình.
7. Dashboard liên kết consumer/provider build.

Webhook có thể thông báo Pact mới, nhưng xử lý phải idempotent. Một event gửi lại không nên tạo publish/deploy trùng. Nếu webhook lỗi, provider pipeline vẫn cần cơ chế reconcile hoặc polling để không bỏ sót Pact mới.

## 30. Bằng chứng cần lưu cho mỗi release

Một release có thể cần liên kết:

| Bằng chứng | Owner tạo | Mục đích |
|---|---|---|
| Consumer Pact | Consumer CI | Ghi nhu cầu interaction |
| Consumer test report | Consumer CI | Chứng minh client test đã chạy |
| Provider verification result | Provider CI | Chứng minh provider đáp ứng Pact |
| SCC generated test report | Provider CI | Chứng minh provider đáp ứng SCC contracts |
| Stubs JAR + digest | Provider CI | Artifact cho consumer test |
| OpenAPI spec + digest | Provider/API owner | Mô tả public API |
| Compatibility Matrix | Pact Broker | Tập hợp consumer/provider verification |
| Deployment record | Release pipeline | Xác định version đang chạy |
| Source commit/build URL | Mỗi pipeline | Truy nguyên code và artifact |

Không cần mọi dự án lưu mọi loại bằng chứng. Chọn theo công cụ và policy đang dùng, nhưng không đánh đồng stub artifact với verification result hoặc document validation với runtime conformance.

## 31. Chỉ số vận hành cho contract ownership

Các chỉ số hữu ích có thể gồm:

- Tỷ lệ provider builds chạy verification thành công.
- Thời gian từ consumer publish Pact tới provider verification.
- Số mismatch chưa được owner nhận xử lý.
- Số release bị chặn bởi compatibility gate.
- Tỷ lệ artifact stubs có provenance đầy đủ.
- Số consumer active chưa được đăng ký owner.
- Số contract không có update/review trong thời gian dài.
- Thời gian xử lý breaking change.
- Số trường hợp CI dùng version động không truy nguyên.
- Tỷ lệ deprecation có xác nhận từ consumer owners.

Không nên tối ưu bằng cách giảm số verification failures bằng cách tắt gate hoặc nới matcher. Mục tiêu là phát hiện sớm, phân loại nhanh và giảm thời gian giải quyết mismatch thực sự.

## 32. Anti-pattern trong quản trị ownership

**Một nhóm contract team sở hữu mọi hợp đồng:** nhóm trung tâm trở thành bottleneck và không hiểu hết nhu cầu consumer. Service teams vẫn cần sở hữu boundary của mình.

**Provider sửa Pact của consumer:** làm mất tính consumer-driven và có thể che expectation sai. Consumer owner phải sửa Pact source.

**Consumer publish stub provider:** làm mờ nguồn gốc và có thể phát hành behavior chưa được provider xác minh.

**Không có service catalog:** provider không biết consumer active để thông báo breaking changes.

**Dùng token admin chung:** khó audit và tăng blast radius khi credential lộ.

**Dùng version latest:** không biết chính xác artifact nào đã được test.

**Tất cả nhóm đều Accountable:** không có người quyết định khi xung đột.

**Tắt verification để release kịp:** biến contract gate thành bước trang trí.

**Chỉ có spec, không có runtime tests:** không có bằng chứng implementation tuân thủ.

**Chỉ có Pact, không có deployment records:** không biết consumer version nào còn chạy production.

## 33. Ví dụ quy trình thay đổi field giữa hai nhóm

Giả sử inventory team muốn đổi availableQuantity thành quantityAvailable.

### Trước thay đổi

- Inventory team sở hữu provider implementation.
- Order team sở hữu Pact consumer interactions.
- Order client đọc availableQuantity.
- Provider verification PASS cho Pact version đang dùng.

### Đề xuất

Inventory team tạo change request, ghi lý do, consumer bị ảnh hưởng và kế hoạch tương thích. Order team xác nhận field đang được sử dụng và đánh giá effort.

### Chọn cách triển khai tương thích

Provider có thể thêm field mới trong một giai đoạn:

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5,
  "quantityAvailable": 5
}
```

Provider cập nhật OpenAPI/SCC source nếu có, chạy provider tests và publish version mới. Order team cập nhật client để đọc field mới, thay đổi Pact consumer test và publish consumer version mới. Provider verification chạy với Pact mới.

### Gỡ field cũ

Chỉ sau khi consumer inventory/deployment records cho thấy các consumer active đã migrate, provider mới đề xuất bỏ field cũ. Breaking-change review và release gate xác nhận trước removal.

Ở đây provider team chịu trách nhiệm migration của API, consumer team chịu trách nhiệm cập nhật code và Pact, platform cung cấp Broker/CI evidence, API governance xử lý policy/ngoại lệ.

## 34. Runbook khi contract gate thất bại

Khi CI báo verification failure, owner xử lý theo thứ tự:

1. Ghi provider version, consumer version, Pact version hoặc SCC contract revision.
2. Xác định request/response mismatch cụ thể.
3. Kiểm tra provider test target và test fixture/state handler.
4. Xác nhận đúng artifact/branch đã được chọn.
5. Phân loại lỗi: contract expectation, provider behavior, test infrastructure hay stale artifact.
6. Giao issue cho owner tương ứng.
7. Nếu thay contract, tạo version mới; không sửa artifact đã publish.
8. Chạy lại consumer/provider tests.
9. Publish evidence mới.
10. Chỉ mở gate sau khi policy được đáp ứng hoặc ngoại lệ có người phê duyệt và thời hạn.

Nếu lỗi là Broker/repository outage, platform team xử lý hạ tầng. Không tự động coi outage là PASS; pipeline có thể retry có giới hạn hoặc giữ release ở trạng thái pending theo policy.

## 35. Mẫu ownership record cho một API

Một record trong service catalog có thể chứa:

```yaml
provider:
  name: inventory-service
  ownerTeam: inventory-platform
  contact: inventory-oncall
api:
  name: Inventory HTTP API
  contractSources:
    openapi:
      path: api/openapi.yaml
      owner: inventory-platform
    springCloudContract:
      path: src/test/resources/contracts
      owner: inventory-platform
  pactParticipants:
    - consumer: order-service
      ownerTeam: order-experience
      contact: order-oncall
    - consumer: shipping-service
      ownerTeam: logistics
      contact: logistics-oncall
distribution:
  stubsRepository: verified-maven-releases
  immutableVersions: true
verification:
  providerCi: inventory-provider-pipeline
  requiredBeforePublish: true
deprecation:
  noticePeriod: governed-by-api-policy
```

Đây là cấu trúc minh họa, không phải schema chuẩn bắt buộc. Tổ chức có thể lưu thông tin tương đương trong Backstage catalog, repository metadata hoặc hệ thống service registry hiện có. Không cần tạo một registry mới nếu đã có nguồn authoritative.

## 36. Checklist thống nhất ownership trước khi đưa API vào production

| Câu hỏi | Điều kiện chấp nhận |
|---|---|
| Provider có owner team rõ? | Có nhóm và contact/on-call |
| Mỗi consumer có owner? | Participant được đăng ký |
| Contract source có owner? | Biết ai sửa và review |
| Source of truth có rõ? | OpenAPI/Pact/SCC có vai trò xác định |
| Consumer Pact do ai quản lý? | Consumer team |
| Provider verification do ai chạy? | Provider team |
| Provider states do ai duy trì? | Provider team |
| Stubs JAR do ai publish? | Provider pipeline sau gate |
| Broker/repository do ai vận hành? | Platform/DevEx |
| Quyền ghi có giới hạn? | Credential theo participant/artifact |
| Version có bất biến? | Commit/build identity |
| Breaking changes có quy trình? | Consumer review và migration plan |
| Deprecation có inventory? | Consumer active và deployment records |
| Gate có evidence? | Test reports và verification results |
| Incident có runbook? | Owner và escalation path rõ |
| Ngoại lệ có kiểm soát? | Approver, scope và expiry |

## 37. Ghi nhớ

Quản trị hợp đồng hiệu quả không có nghĩa mọi nhóm cùng sửa mọi file. Nó yêu cầu **mỗi nguồn hợp đồng và mỗi service boundary có owner chịu trách nhiệm cuối cùng**, trong khi consumer, provider và platform thực hiện các trách nhiệm riêng:

- Consumer team sở hữu nhu cầu interaction, Pact consumer tests, version/branch và publish Pact.
- Provider team sở hữu implementation, provider states, provider verification và provider-owned SCC/OpenAPI artifacts.
- Platform/DevEx sở hữu Broker, artifact repository, credential, CI templates và audit/retention.
- API governance đặt quy ước chung, breaking-change/deprecation policy và xử lý ngoại lệ.
- Consumer/provider cùng review thay đổi có ảnh hưởng đến boundary, nhưng một owner rõ ràng phải ra quyết định cho từng nguồn contract.

Pact Broker lưu Pact versions và verification results; Spring Cloud Contract tạo provider tests và stubs JAR; OpenAPI mô tả API HTTP tổng thể. Các công cụ này tạo các loại bằng chứng khác nhau. Quy trình governance cần liên kết chúng với participant, source commit, artifact version, deployment record và team owner.

Khi quyền sở hữu, quyền publish, versioning, review và deprecation được thống nhất, contract testing trở thành một phần của cách các nhóm phối hợp thay đổi service. Mismatch được chuyển tới đúng owner, breaking change được thương lượng trước release và mỗi quyết định tương thích đều có bằng chứng có thể truy nguyên.
