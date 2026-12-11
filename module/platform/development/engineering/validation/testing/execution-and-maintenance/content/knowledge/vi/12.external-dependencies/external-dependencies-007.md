# Lựa chọn dependency thật hay giả lập theo mục tiêu của suite

Khi một test suite cần gọi database, identity provider, payment gateway, message broker hoặc API của hệ thống khác, nhóm phải quyết định nên kết nối dependency thật hay dùng một mô hình giả lập. Lựa chọn này ảnh hưởng tới điều mà suite có thể chứng minh, thời gian phản hồi, mức độ ổn định, chi phí vận hành và khả năng tái lập lỗi. Một suite dùng toàn dependency thật có thể chậm và khó kiểm soát; một suite chỉ dùng mô hình giả lập có thể bỏ sót lỗi tích hợp quan trọng.

Không có quy tắc “luôn dùng thật” hoặc “luôn mock”. Hãy chọn theo **mục tiêu kiểm thử và rủi ro cần giảm**. Nếu cần xác minh cấu hình, giao thức, quyền, transaction hoặc hành vi của provider, cần một phần test với dependency thật hoặc sandbox phù hợp. Nếu cần kiểm tra logic với nhiều kết quả hiếm, timeout hay lỗi có chủ đích, mô hình giả lập thường hiệu quả hơn. Một suite đáng tin cậy kết hợp nhiều mức kiểm tra và nói rõ bằng chứng của mỗi mức.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, quyết định này cần được phản ánh trong cách tổ chức test run: dependency nào được khởi chạy, dependency nào được thay thế, dữ liệu nào được cô lập, điều kiện readiness nào phải đạt và kết quả nào được lưu để phân tích. Mục tiêu là cung cấp feedback đủ nhanh mà vẫn kiểm tra được các rủi ro tích hợp quan trọng.

## 1. Bắt đầu từ câu hỏi mà test cần trả lời

Trước khi chọn dependency, viết rõ test cần chứng minh điều gì. Cùng một tính năng có thể cần nhiều test với lựa chọn khác nhau vì mỗi test trả lời một câu hỏi khác nhau.

Ví dụ với chức năng thanh toán:

- “Khi provider từ chối thanh toán, OrderService có giữ đơn ở trạng thái chưa xác nhận không?” Đây là câu hỏi về logic ứng dụng; stub có thể trả kết quả từ chối một cách xác định.
- “HTTP client có gửi đúng URL, header, chữ ký và payload theo hợp đồng không?” Cần đi qua HTTP stack; mock server hoặc contract test phù hợp.
- “Credential, TLS và request có được provider sandbox chấp nhận không?” Cần kết nối sandbox thật.
- “Khi provider chậm hoặc trả 503, service có retry đúng và tránh tạo giao dịch trùng không?” Mock server hoặc service virtualization giúp điều khiển lỗi; có thể bổ sung một số test fault với dependency thật trong môi trường cô lập.

Đừng chọn công cụ trước rồi mới tìm cách viết test cho công cụ đó. Hãy xác định rủi ro, expected result và bằng chứng cần có trước; lựa chọn dependency là quyết định thiết kế test để thu được bằng chứng đó.

## 2. Phân biệt các lựa chọn khi ra quyết định

Trong bài này, “dependency thật” chỉ thành phần phần mềm thực sự được ứng dụng tích hợp, không nhất thiết là production. “Giả lập” được dùng theo nghĩa rộng cho các mô hình thay thế ở cấp code hoặc dịch vụ.

| Lựa chọn | Đặc điểm | Bằng chứng chính |
|---|---|---|
| Dependency thật | Ứng dụng kết nối tới database, broker, provider hoặc service thực trong môi trường test | Tích hợp với implementation và cấu hình thực tế của dependency đó |
| Provider sandbox | Endpoint do nhà cung cấp vận hành với credential và dữ liệu thử nghiệm | Flow, auth, protocol và hành vi trong sandbox của nhà cung cấp |
| Test double trong code | Stub, fake hoặc mock được inject vào component | Logic của component khi collaborator trả các kết quả đã xác định |
| Mock server/service virtualization | Service riêng mô phỏng giao thức và hành vi dependency qua mạng | HTTP/gRPC/message client, serialization, error mapping, timeout và state transition ở ranh giới |
| Contract test | Xác minh consumer/provider tuân thủ hợp đồng đã thống nhất | Tính tương thích theo contract và phiên bản được kiểm tra |

Provider sandbox là dịch vụ thật ở môi trường thử nghiệm; mock server là mô hình do nhóm kiểm soát. Test double thường thay thế lời gọi ở cấp interface trong process. Contract test là cách xác minh hợp đồng và có thể dùng mock server được sinh từ contract, nhưng bản thân contract test không đồng nghĩa với việc mọi dependency thật đã được chạy.

## 3. Các tiêu chí cần cân nhắc

Không chỉ so sánh tốc độ. Lựa chọn tốt phải phù hợp với câu hỏi kiểm thử, độ rủi ro và điều kiện vận hành của suite.

| Tiêu chí | Khi dependency thật có lợi thế | Khi giả lập có lợi thế |
|---|---|---|
| Fidelity (độ sát thực tế) | Cần xác minh hành vi implementation, cấu hình hoặc giao thức thực | Chỉ cần một phần hành vi cụ thể được mô hình hóa rõ |
| Khả năng điều khiển | Dependency có API test để tạo trạng thái cần thiết | Cần tạo lỗi hiếm, dữ liệu biên hoặc chuỗi trạng thái chính xác |
| Tính xác định | Service ổn định, dữ liệu cô lập và môi trường được kiểm soát | Kết quả phải lặp lại với cùng input và scenario |
| Thời gian phản hồi | Có thể chấp nhận thời gian khởi tạo/kết nối | Cần chạy nhiều case nhanh trong feedback loop |
| Khả năng sẵn sàng | Có sandbox hoặc instance test đáng tin cậy | Provider không có sandbox hoặc thường xuyên gián đoạn |
| Side effect | Có cơ chế giao dịch giả lập, tenant hoặc dữ liệu an toàn | Không muốn tạo giao dịch, gửi email hoặc tác động dịch vụ ngoài |
| Chi phí/quota | Số lượng test thật nhỏ và quota đủ | Nhiều scenario hoặc test lặp sẽ vượt quota/chi phí |
| Chẩn đoán | Cần log/trace từ dependency thật | Cần scenario có tên, response và lỗi được kiểm soát |
| Bảo trì | API và môi trường ổn định, owner rõ | Mô hình có thể version hóa và cập nhật cùng contract |
| Bề mặt kiểm thử | Cần kiểm tra DNS, TLS, auth, connection, transaction | Cần cô lập logic hoặc kiểm tra xử lý response ở ranh giới |

Một dependency thật không tự động có fidelity cao cho mọi tình huống. Sandbox có thể khác production, database container có thể khác cấu hình production, và dịch vụ nội bộ test có thể chạy phiên bản cũ. Tương tự, mô hình giả lập chỉ hữu ích khi phần được mô phỏng đúng với contract và mục tiêu của test.

## 4. Chọn dependency theo tầng kiểm thử

Các tầng test thường cần bằng chứng khác nhau. Một cách tổ chức thực tế là đặt test double ở nơi cần tốc độ và điều khiển, sau đó tăng mức tích hợp ở những điểm có rủi ro cao.

| Tầng | Dependency thường chọn | Câu hỏi được trả lời |
|---|---|---|
| Unit | Stub, fake, mock | Logic của method/service phản ứng đúng với kết quả collaborator không? |
| Component/service | Fake, mock server hoặc một số dependency thật nhẹ | Component có phối hợp đúng với adapter và các phần phụ thuộc được chọn không? |
| Contract | Contract artifact, provider verifier, mock được sinh từ contract | Consumer và provider có tương thích với schema/interaction đã thỏa thuận không? |
| Integration | Database/broker thật trong môi trường test, provider sandbox, service thật nội bộ | Kết nối, serialization, transaction, auth và hành vi tích hợp có hoạt động không? |
| End-to-end | Các dependency quan trọng thật hoặc sandbox | Luồng nghiệp vụ qua nhiều service có hoạt động trong môi trường gần thực tế không? |
| Resilience/fault | Mock server, service virtualization, fault injection có kiểm soát | Hệ thống xử lý timeout, retry, lỗi và phục hồi như thế nào? |

Không cần mỗi tầng đều gọi mọi dependency. Unit test cho quy tắc tính phí không cần khởi động payment provider. Một integration test cho database không cần gọi dịch vụ email nếu email không thuộc câu hỏi kiểm thử. Hạn chế dependency không liên quan giúp test dễ hiểu, nhanh và ít bị ảnh hưởng bởi sự cố ngoài phạm vi.

## 5. Ma trận quyết định theo mục tiêu suite

Bảng sau có thể dùng làm điểm khởi đầu khi thiết kế suite. “Thật” ở đây bao gồm dependency test instance hoặc sandbox; lựa chọn cuối cùng cần xét rủi ro của hệ thống cụ thể.

| Mục tiêu suite | Lựa chọn ưu tiên | Bổ sung nên cân nhắc | Lý do |
|---|---|---|---|
| Feedback nhanh cho developer | Test double | Một số component test với service giả lập | Chạy nhanh, ổn định, bao phủ nhiều nhánh logic |
| Xác minh HTTP client và adapter | Mock server theo contract | Một số sandbox smoke test | Đi qua HTTP stack và kiểm tra request/response thật ở phía client |
| Xác minh database access | Database engine thật trong container/test instance | Fake repository cho unit test | Kiểm tra SQL, constraint, transaction và mapping |
| Xác minh tích hợp nhà cung cấp | Provider sandbox | Contract test và mock server cho lỗi hiếm | Sandbox xác minh flow thật; mô hình giả lập cho phép kiểm tra lỗi có chủ đích |
| Regression trước release | Kết hợp mock/real theo rủi ro | E2E trên môi trường gần production | Giữ feedback đủ nhanh nhưng vẫn xác minh các luồng quan trọng |
| Kiểm tra lỗi mạng và retry | Mock server/service virtualization | Fault test với dependency thật trong môi trường cô lập | Điều khiển thời điểm, số lần và loại lỗi |
| Kiểm thử migration | Database thật với schema/version trước đó | Snapshot hoặc fixture dữ liệu có version | Fake thường không tái hiện đúng migration và hành vi engine |
| Kiểm tra tích hợp nhiều hệ thống | Dependency thật/sandbox ở các ranh giới quan trọng | Virtualization cho hệ thống khó truy cập | Xác minh các giao thức thực tế mà vẫn kiểm soát được các hệ thống không sẵn có |

Ma trận không phải luật cứng. Nếu một dependency có rủi ro bảo mật hoặc side effect cao, cần giảm phạm vi gọi thật và chọn sandbox/mock. Nếu test đang xác minh đúng hành vi của database engine hoặc broker, giả lập ở cấp code sẽ không cung cấp bằng chứng tương đương.

## 6. Đánh giá rủi ro khi quyết định

Một cách hữu ích là lập danh sách rủi ro mà suite phải phát hiện, rồi xác định loại test có khả năng cung cấp bằng chứng tốt nhất.

Ví dụ với một payment provider:

| Rủi ro | Bằng chứng cần | Lựa chọn phù hợp |
|---|---|---|
| Service tính sai số tiền gửi sang gateway | Payload và amount theo quy tắc nghiệp vụ | Unit test với mock/stub; HTTP client test với mock server |
| Sai path/header/serialization | Request thực tế qua client | Mock server hoặc contract test |
| Credential/issuer/TLS sai | Kết nối và xác thực tại endpoint provider | Integration test với sandbox |
| Provider từ chối giao dịch | Logic xử lý decline và trạng thái đơn | Stub/mock server; sandbox cho một số case được hỗ trợ |
| Provider trả 429/503 hoặc timeout | Retry, backoff, idempotency và trạng thái cuối | Service virtualization/mock server; fault test có kiểm soát |
| Provider thay đổi schema mà consumer không tương thích | Contract compatibility | Consumer/provider contract verification và sandbox regression |
| Callback đến trễ hoặc trùng | Idempotency và xử lý event | Virtualization stateful; một số integration test trên sandbox nếu hỗ trợ |

Rủi ro càng nghiêm trọng và càng phụ thuộc implementation bên ngoài thì càng cần bằng chứng từ dependency thật hoặc provider sandbox. Những tình huống khó tái hiện có thể được kiểm tra bằng mô hình giả lập, nhưng cần ghi rõ giả định và kiểm tra chéo với contract hoặc hệ thống thật khi có thể.

## 7. Khi nào nên ưu tiên dependency thật?

Chọn dependency thật hoặc sandbox khi câu hỏi kiểm thử phụ thuộc vào hành vi thực của nó. Các trường hợp điển hình:

- **Database behavior:** SQL dialect, constraint, transaction isolation, locking, migration, index hoặc query semantics.
- **Protocol compatibility:** TLS, certificate, OAuth flow, HTTP header, gRPC metadata, serialization và version negotiation.
- **Identity integration:** issuer, audience, key discovery, token signature, refresh flow và mapping role.
- **Messaging behavior:** broker acknowledgement, delivery guarantee, partition, ordering, redelivery và consumer group.
- **Provider contract trong thực tế:** request được sandbox chấp nhận, callback được xác minh, mã giao dịch và trạng thái provider được xử lý.
- **Luồng end-to-end trọng yếu:** nhiều service thực sự phối hợp với nhau qua các ranh giới quan trọng.

Trước khi dùng dependency thật, xác minh có môi trường an toàn, tài khoản thử nghiệm, dữ liệu riêng, quota, timeout, cleanup và owner hỗ trợ. Nếu dependency chỉ có production endpoint, không tự động chuyển test ghi dữ liệu sang production. Cần có quy trình riêng cho smoke/read-only hoặc hoạt động tổng hợp an toàn nếu tổ chức cho phép.

## 8. Khi nào nên ưu tiên giả lập?

Giả lập phù hợp khi mục tiêu là kiểm soát một nhánh hành vi hoặc tạo tình huống khó điều khiển với dependency thật:

- Cần kiểm tra nhiều mã lỗi, response sai schema hoặc dữ liệu biên.
- Cần mô phỏng timeout, connection reset, retry-after, rate limit hoặc response đến trễ.
- Dependency có chi phí, quota hoặc thời gian khởi tạo cao.
- Provider sandbox không hỗ trợ trạng thái hiếm như decline, duplicate callback hoặc partial failure.
- Test cần chạy offline hoặc trong môi trường developer không có quyền truy cập provider.
- Cần cô lập một component để xác định lỗi thuộc logic của nó hay thuộc hệ thống bên ngoài.
- Test cần chạy lặp lại với kết quả xác định để điều tra regression.

Chọn đúng mức giả lập. Nếu chỉ cần kiểm tra một nhánh trong service, stub có thể đủ. Nếu cần kiểm tra HTTP client, hãy dùng mock server để request đi qua network stack. Nếu cần state transition nhiều bước, dùng service virtualization. Không dựng một hệ thống mô phỏng phức tạp khi một test double đơn giản đã trả lời được câu hỏi.

## 9. Không dùng giả lập để thay thế bằng chứng không thể mô phỏng

Một số đặc tính cần được kiểm tra trên implementation thật:

- Query plan, transaction isolation và locking của database.
- Broker delivery semantics, partitioning và redelivery thực tế.
- TLS handshake, certificate chain và trust store của endpoint thật.
- DNS, proxy, routing, firewall, ingress và service mesh.
- Authentication/authorization flow do provider vận hành.
- Giới hạn quota, rate limit, timeout và response behavior thật của nhà cung cấp.
- Tương tác end-to-end giữa các phiên bản service đang triển khai.

Mock có thể mô phỏng response tương tự nhưng không chứng minh các cơ chế bên dưới hoạt động. Ví dụ, stub trả `403` có thể xác minh UI hiển thị thông báo khi nhận 403; nó không xác minh identity provider thực sự cấp token với scope đúng hoặc API gateway áp dụng policy đúng.

## 10. Không dùng dependency thật cho mọi trường hợp

Gọi dependency thật cho toàn bộ test có thể tạo ra một suite khó vận hành:

- Mỗi test phụ thuộc vào trạng thái mạng, dịch vụ và dữ liệu ngoài.
- Các lỗi hiếm khó tái hiện hoặc không thể tạo lặp lại theo yêu cầu.
- Quota, chi phí và giới hạn rate có thể bị tiêu thụ nhanh.
- Test song song tranh chấp tenant, account, queue, transaction hoặc tài nguyên.
- Một sự cố của provider có thể làm hàng loạt test fail dù code không đổi.
- Debug khó vì lỗi có thể nằm ở nhiều hệ thống và log không cùng quyền truy cập.
- Cleanup và reset trạng thái trở nên phức tạp.

Hãy giữ test thật ở nơi nó mang lại bằng chứng có giá trị. Phần còn lại có thể kiểm tra bằng test double hoặc dịch vụ giả lập, miễn là giới hạn của bằng chứng được ghi rõ.

## 11. Kết hợp real và simulated trong cùng một suite

Một suite có thể dùng nhiều loại dependency cho cùng một tính năng. Ví dụ với dịch vụ đặt hàng:

```text
OrderService unit suite
  PaymentGateway -> stub/mock
  InventoryRepository -> fake

Payment adapter suite
  Payment HTTP client -> mock server theo contract

Order integration suite
  PostgreSQL -> database thật trong container
  Message broker -> broker thật trong container
  Payment provider -> mock server cho các response có kiểm soát

Provider integration smoke suite
  Payment provider -> sandbox thật
  Identity provider -> tenant sandbox

End-to-end release suite
  Các service trọng yếu -> deployment test gần production
  Provider ngoài -> sandbox hoặc integration endpoint được phê duyệt
```

Các suite nên được đặt tên và báo cáo theo mức tích hợp. Không gộp tất cả kết quả thành một nhãn “integration passed” nếu một phần chỉ dùng stub. Mỗi test result cần thể hiện dependency implementation hoặc profile được dùng, ít nhất ở metadata của run.

## 12. Phân bổ test theo feedback loop

Tần suất chạy nên phản ánh thời gian, chi phí và giá trị của bằng chứng:

| Thời điểm | Nhóm test phù hợp | Dependency thường dùng |
|---|---|---|
| Mỗi lần sửa code/local | Unit và component test nhanh | Test double, fake, mock server cục bộ |
| Mỗi pull request | Unit, contract, integration chọn lọc | Database/broker container, mock server, contract verification |
| Main branch/nightly | Regression rộng hơn và sandbox smoke | Dependency test thật được cô lập, sandbox provider, service virtualization |
| Trước release | E2E, provider integration và resilience có mục tiêu | Dependency thật/sandbox tại ranh giới quan trọng, giả lập cho lỗi hiếm |
| Theo lịch hoặc sau thay đổi provider | Compatibility, contract và integration regression | Sandbox/provider thật và contract artifact mới nhất |

Đây là gợi ý tổ chức, không phải lịch bắt buộc. Một dự án có thể chạy integration test nhanh trên mọi pull request nếu hạ tầng ổn định; dự án khác có thể cần chạy sandbox test theo lịch vì quota hạn chế. Hãy tối ưu tổng thời gian feedback mà vẫn giữ bằng chứng cho rủi ro release.

## 13. Đánh giá độ trung thực và bảo trì mô hình giả lập

Giả lập chỉ có giá trị khi mô hình phản ánh đúng phần hợp đồng mà test dựa vào. Khi contract thay đổi, mock server hoặc fake có thể trở nên lỗi thời và tiếp tục làm test pass sai.

Đánh giá mô hình theo các khía cạnh:

1. **Schema:** field bắt buộc/tùy chọn, kiểu dữ liệu, format, encoding và validation có khớp contract không?
2. **Protocol:** method, path, status code, header, metadata và content type có chính xác không?
3. **State:** trạng thái trước/sau, idempotency, ordering và callback có được mô hình hóa không?
4. **Error behavior:** timeout, retry, 4xx/5xx, rate limit và lỗi xác thực có đúng phạm vi không?
5. **Version:** mapping hoặc fake đang mô phỏng version contract nào?
6. **Verification:** có contract test hoặc integration test đối chiếu với implementation thật không?
7. **Ownership:** ai cập nhật mô hình khi provider thay đổi và ai phê duyệt thay đổi?

Gắn version cho mock scenario hoặc contract artifact. Nếu mock server được dùng bởi nhiều module, cập nhật contract cần có review của consumer/provider owner. Không thay đổi response mapping dùng chung giữa một run đang thực thi; tạo version mới hoặc namespace mới để kết quả có thể tái lập.

## 14. Kiểm soát trạng thái và side effect

Dependency thật và mô hình giả lập đều có trạng thái. Một test có thể làm thay đổi trạng thái khiến test sau quan sát kết quả khác.

- Dùng tenant, database/schema, queue/topic hoặc bucket riêng theo run/worker nếu test ghi dữ liệu.
- Với sandbox provider, dùng reference hoặc idempotency key riêng cho mỗi test attempt.
- Reset mapping và state của mock server trước mỗi scenario hoặc tạo instance riêng.
- Đặt timeout hữu hạn và giới hạn retry; tránh giữ worker vô thời hạn khi dependency không phản hồi.
- Ghi lại correlation ID để liên kết request, response, event và record.
- Cleanup tài nguyên do test tạo, kể cả khi assertion fail hoặc pipeline bị hủy.
- Không gửi email, SMS, giao dịch hoặc webhook ra hệ thống thật ngoài phạm vi được cho phép.
- Không đưa credential, token, cookie hoặc dữ liệu cá nhân thật vào fixture, mapping và report.

Nếu không thể cleanup một tài nguyên sandbox, ghi rõ owner, trạng thái và thời hạn thu hồi; không giả định sandbox tự xóa mọi dữ liệu sau mỗi lần chạy.

## 15. Readiness và fallback khi dependency không sẵn sàng

Khi test cần dependency thật, runner phải xác minh endpoint, credential, health/readiness và quota trước khi phát request. Nếu dependency không sẵn sàng, phân loại đúng là setup failure hoặc blocked theo quy ước; không tự động đổi sang mock rồi báo test tích hợp thật đã pass.

Một số nguyên tắc:

1. Kiểm tra profile môi trường và hostname allowlist trước khi kết nối.
2. Chờ readiness bằng polling có timeout hữu hạn.
3. Kiểm tra build/version hoặc provider environment nếu có endpoint hỗ trợ.
4. Xác minh credential và quyền truy cập mà không log secret.
5. Kiểm tra quota/rate limit và tài nguyên test cần cấp.
6. Khi dependency lỗi, lưu log/response đã làm sạch và đánh dấu phạm vi test bị chặn.
7. Chạy test double độc lập nếu chúng không phụ thuộc vào dependency đang lỗi, nhưng báo cáo riêng kết quả.

Fallback sang mô hình giả lập có thể hữu ích để developer tiếp tục kiểm tra logic, nhưng không thay thế kết quả của suite tích hợp. Ghi rõ run nào chạy với dependency thật và run nào chạy với simulated dependency để người đọc không đánh giá nhầm độ bao phủ.

## 16. Chi phí và hiệu quả vận hành

So sánh tổng chi phí thay vì chỉ thời gian của một test:

- Thời gian khởi động dependency và chuẩn bị dữ liệu.
- Thời gian thực thi test và thời gian chờ provider.
- Chi phí sandbox, request quota, compute và storage.
- Công sức bảo trì mock mapping, contract và test double.
- Thời gian điều tra false positive và lỗi môi trường.
- Chi phí cleanup, reset và xử lý tài nguyên còn sót.

Một mock server có thể làm test chạy nhanh hơn nhưng cần thời gian bảo trì contract. Một sandbox test có thể chậm hơn nhưng phát hiện lỗi auth hoặc schema mà mock không thể phát hiện. Quyết định tốt là lựa chọn có tổng chi phí phù hợp với giá trị rủi ro được phát hiện, không chỉ chọn phương án có thời gian chạy ngắn nhất.

## 17. Mẫu ghi nhận quyết định dependency

Để quyết định không bị mất khi người viết test hoặc owner thay đổi, ghi lại lý do chọn dependency trong test plan hoặc tài liệu suite.

```yaml
suite: "payment-adapter-regression"
test_goal: "Verify payment request contract and error mapping"
dependency:
  name: "payment-provider"
  mode: "mock-server"
  contract_version: "payments-v2.4"
  scenario_set: "payment-errors-2026-12"
reason:
  - "Need deterministic 429, 503 and timeout scenarios"
  - "Provider sandbox does not expose all required error cases"
real_dependency_coverage:
  suite: "payment-sandbox-smoke"
  frequency: "nightly-and-before-release"
limitations:
  - "Does not verify provider TLS or live authentication"
owner: "payments-platform-team"
```

Đây là ví dụ minh họa. Không ghi secret, token hoặc endpoint chứa thông tin nhạy cảm. Tên suite, contract version, scenario set, owner và tần suất cần phản ánh cấu hình thật của dự án. Khi quyết định thay đổi, cập nhật lý do, phạm vi bằng chứng và test liên quan.

## 18. Ví dụ xuyên suốt: lựa chọn cho suite đặt hàng

Giả sử suite đặt hàng phụ thuộc PostgreSQL, Redis, inventory service, payment provider và email service. Mục tiêu là chạy nhanh trên pull request, phát hiện lỗi tích hợp trước release và có khả năng tái hiện các lỗi hiếm.

1. **Quy tắc nghiệp vụ của OrderService:** dùng stub cho payment và inventory để kiểm tra accepted, rejected, out-of-stock và timeout; các case chạy nhanh trên mỗi pull request.
2. **Repository:** dùng PostgreSQL thật trong container để xác minh query, unique constraint, transaction và migration.
3. **Cache và broker:** dùng Redis/broker thật nếu test đang xác minh semantics của chúng; dùng fake khi chỉ cần kiểm tra service phản ứng với một giá trị cache hoặc event đã biết.
4. **Inventory API:** dùng mock server theo contract cho response biên và lỗi; contract verification chạy khi schema thay đổi.
5. **Payment provider:** dùng mock server cho 4xx/5xx, timeout, callback trễ và duplicate; chạy sandbox smoke để xác minh auth, endpoint và request thật.
6. **Email:** dùng email sink hoặc mock server để kiểm tra nội dung và trigger mà không gửi thư tới người nhận thật; chỉ test provider integration riêng nếu có yêu cầu.
7. **End-to-end:** chạy một số luồng quan trọng trên môi trường test tích hợp, dùng dependency thật/sandbox ở các ranh giới đã chọn.
8. **Báo cáo:** lưu test goal, dependency mode, contract/scenario version, build, run ID và giới hạn bằng chứng.

Với cách tổ chức này, pull request nhận feedback nhanh từ unit/component/contract test. Nightly và pre-release cung cấp thêm bằng chứng từ sandbox và môi trường tích hợp. Khi sandbox không sẵn sàng, kết quả integration bị đánh dấu blocked; unit test với stub vẫn có thể chạy nhưng không được tính thay cho integration coverage.

## 19. Những anti-pattern cần tránh

- **Chọn dependency theo thói quen:** dùng mock hoặc service thật mà không nêu rõ câu hỏi kiểm thử cần trả lời.
- **Dùng một loại dependency cho mọi tầng:** unit test quá nặng hoặc integration test thiếu bằng chứng thực tế.
- **Chỉ dùng mock nhưng gọi kết quả là end-to-end:** phạm vi bằng chứng bị phóng đại.
- **Chỉ dùng dependency thật:** test khó tái lập, tốn quota và phụ thuộc sự cố ngoài phạm vi.
- **Dùng fake cho hành vi engine-specific:** fake repository không xác minh transaction hoặc SQL thực.
- **Dùng sandbox để tạo lỗi hiếm không được hỗ trợ:** test phụ thuộc vào khả năng mà sandbox không cung cấp.
- **Mock không theo contract:** test pass với schema cũ nhưng consumer/provider đã thay đổi.
- **Fallback im lặng từ real sang mock:** report làm người đọc tưởng test tích hợp thật đã chạy.
- **Chia sẻ state giữa test:** mapping, payment reference hoặc queue của test trước ảnh hưởng test sau.
- **Không ghi rõ giới hạn:** người review không biết phần nào chưa được kiểm chứng.
- **Không chạy lại test thật sau thay đổi dependency:** mô hình giả lập có thể lệch dần khỏi implementation.

## 20. Checklist ra quyết định cho test suite

**Mục tiêu và rủi ro**

- [ ] Mỗi nhóm test nêu rõ câu hỏi và rủi ro cần giảm.
- [ ] Xác định đặc tính nào phải kiểm tra trên implementation thật.
- [ ] Xác định tình huống nào cần được điều khiển bằng giả lập.
- [ ] Expected result và nguồn contract/spec đã rõ.

**Lựa chọn dependency**

- [ ] Chọn test double cho logic cần phản hồi nhanh và kết quả xác định.
- [ ] Chọn mock server/service virtualization khi cần kiểm tra ranh giới giao thức hoặc lỗi hiếm.
- [ ] Chọn database/broker/service thật khi cần xác minh hành vi implementation.
- [ ] Chọn sandbox khi cần kiểm tra tích hợp provider qua endpoint thử nghiệm.
- [ ] Ghi rõ giới hạn bằng chứng của từng lựa chọn.

**Vận hành suite**

- [ ] Dependency thật có readiness, credential, quota và namespace an toàn.
- [ ] Mô hình giả lập được version hóa và đối chiếu contract.
- [ ] State, dữ liệu và tài nguyên được cô lập theo run/worker.
- [ ] Timeout, retry, cleanup và fallback được định nghĩa.
- [ ] Không fallback im lặng hoặc gọi nhầm production.
- [ ] Report ghi dependency mode, version, scenario và run metadata.
- [ ] Có test tích hợp thật ở tần suất phù hợp với rủi ro release.

Lựa chọn dependency thật hay giả lập phải xuất phát từ mục tiêu của từng nhóm test. Dùng dependency thật để xác minh các đặc tính chỉ implementation thực mới chứng minh được; dùng test double và dịch vụ giả lập để kiểm tra logic, giao thức và tình huống khó tái hiện trong điều kiện kiểm soát. Kết hợp chúng theo tầng, version hóa contract, cô lập state và ghi rõ giới hạn bằng chứng giúp suite vừa có feedback nhanh vừa phát hiện được rủi ro tích hợp quan trọng trong CI/CD.
