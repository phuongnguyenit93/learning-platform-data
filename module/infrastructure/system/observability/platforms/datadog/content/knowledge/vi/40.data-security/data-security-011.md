# Phân biệt sản phẩm bảo mật mở rộng với chính sách bảo vệ telemetry

## 1. Mục tiêu của bài học

Datadog có các khả năng quan sát hiệu năng, phát hiện mối đe dọa, đánh giá cấu hình và xử lý dữ liệu nhạy cảm. Những khả năng này có thể dùng chung dữ liệu hoặc giao diện, nhưng trả lời các câu hỏi khác nhau. Khi triển khai, cần biết vấn đề thuộc lớp nào để chọn công cụ, chủ sở hữu và bằng chứng phù hợp.

Bài thuộc chương **Bảo mật dữ liệu**, tập trung vào hai nhóm quyết định:

- **Năng lực bảo mật cho hệ thống được giám sát**: phát hiện hành vi đáng ngờ, lỗ hổng, cấu hình rủi ro hoặc tấn công vào ứng dụng.
- **Chính sách bảo vệ telemetry**: xác định dữ liệu nào được thu, xử lý ở đâu, ai được xem, giữ bao lâu và phân phối tới đâu.

Hai nhóm có thể phối hợp trong cùng một sự cố. Ví dụ, phát hiện một request đáng ngờ có thể cần logs và traces; các logs và traces đó vẫn phải tuân theo chính sách về secret, thông tin người dùng và quyền truy cập.

Sau bài học, bạn cần:

1. Phân loại một yêu cầu theo mục tiêu bảo mật hoặc bảo vệ telemetry.
2. Nhận diện vai trò của Cloud SIEM, Cloud Security, App and API Protection và các sản phẩm liên quan.
3. Chỉ ra điều chưa được chứng minh khi mới bật một sản phẩm.
4. Lập ma trận trách nhiệm, dữ liệu và kiểm chứng.
5. Đánh giá thay đổi cùng tác động vận hành và chi phí.

Tên hệ thống, sự kiện và số liệu trong bài là **tình huống giả lập**. Tên và phạm vi sản phẩm được đối chiếu với tài liệu Datadog ngày 29/11/2026; khả năng thực tế cần kiểm tra theo site, runtime, plan và cấu hình của organization.

## 2. Hai câu hỏi khác nhau cần hai loại bằng chứng

Datadog tách tài liệu **Reducing Data Related Risks**, về bảo vệ dữ liệu gửi tới Datadog, khỏi khu vực tài liệu sản phẩm cloud và application security. Đây là điểm bắt đầu hữu ích để đọc đúng phạm vi. [Reducing Data Related Risks](https://docs.datadoghq.com/data_security/)

| Câu hỏi | Loại mục tiêu | Bằng chứng phù hợp |
| --- | --- | --- |
| Có hành vi đăng nhập bất thường không? | Phát hiện mối đe dọa | Nguồn sự kiện, rule, signal và điều tra |
| Cloud role có quyền quá rộng không? | Đánh giá cấu hình hoặc danh tính cloud | Finding, cấu hình thực tế và phạm vi tài nguyên |
| Request có bị một cơ chế bảo vệ chặn không? | Ngăn chặn tại ứng dụng hoặc hạ tầng | Chế độ, quyết định xử lý và kết quả request |
| Secret có đi vào log không? | Bảo vệ telemetry | Nội dung trước/sau xử lý và phạm vi thu |
| Ai xem được trace payment? | Phân quyền dữ liệu | Danh tính, policy và kết quả truy vấn |
| Replay có thu nội dung người dùng không? | Thu thập và privacy | Cấu hình SDK cùng ca thử trên giao diện |
| Dữ liệu đã ingest được giữ bao lâu? | Vòng đời dữ liệu | Retention và nơi lưu tương ứng |

Một signal bảo mật không tự trả lời câu hỏi ai có thể đọc log gốc. Một đồ thị không còn chứa secret cũng không chứng minh ứng dụng đã hết lỗ hổng.

```mermaid
flowchart LR
    A["Hệ thống và người dùng"] --> B["Telemetry đã chọn"]
    B --> C["Quan sát hiệu năng"]
    B --> D["Phát hiện và điều tra bảo mật"]
    E["Chính sách thu thập, xử lý và quyền"] --> B
    E --> C
    E --> D
    D --> F["Quyết định phản ứng"]
    F --> G["Xác nhận tác động và kết quả"]
```

Sơ đồ là mô hình phân tích của bài. Một thay đổi ở nhánh bảo mật cần được xem cùng các chính sách dữ liệu áp dụng cho nguồn và đầu ra.

## 3. “Sản phẩm mở rộng” có nghĩa gì trong bài này

Trong bài, cụm “sản phẩm bảo mật mở rộng” dùng để chỉ năng lực phục vụ mục tiêu bảo mật hệ thống ngoài các thao tác observability cơ bản. Đây là cách phân tích phạm vi, không phải tên gói thương mại hay cam kết rằng một tính năng có sẵn trong mọi tài khoản.

Datadog Security hiện liệt kê Cloud SIEM, Code Security, Cloud Security, App and API Protection, AI Guard, Workload Protection và Sensitive Data Scanner. Các sản phẩm có thể chia sẻ ngữ cảnh nhưng có cấu hình và mục đích riêng. [Datadog Security](https://docs.datadoghq.com/security/)

Trước khi dùng một khả năng, ghi rõ:

```text
Mục tiêu cần giải quyết:
Sản phẩm hoặc tính năng dự kiến:
Nguồn dữ liệu cần:
Phạm vi host/service/repository/cloud account:
Điều kiện hỗ trợ:
Chế độ phát hiện hay có hành động xử lý:
Quyền quản trị cần:
Người nhận và xử lý kết quả:
Điều kiện sử dụng và chi phí cần xác nhận:
```

Không suy từ việc một Agent hoặc SDK đã được cài rằng mọi tính năng bảo mật đã hoạt động. Tương tự, có một mục menu chưa chứng minh nguồn dữ liệu, rule, quyền và workflow phản ứng đã được cấu hình đủ.

Phạm vi bài học là nhận diện và phối hợp các lớp. Bài không yêu cầu bật sản phẩm, tạo trial, thêm integration hay thay đổi hệ thống thật.

## 4. Ma trận mục tiêu của các nhóm khả năng

| Nhóm | Câu hỏi chính để bắt đầu | Loại đầu ra thường cần đánh giá |
| --- | --- | --- |
| Cloud SIEM | Có dấu hiệu mối đe dọa trong các nguồn sự kiện không? | Signal, sự kiện liên quan, kết quả điều tra |
| Cloud Security | Có cấu hình, danh tính cloud hoặc lỗ hổng cần ưu tiên không? | Finding và ngữ cảnh tài nguyên |
| App and API Protection | Ứng dụng/API đang đối mặt với hành vi hoặc rủi ro nào? | Attack context, endpoint finding, kết quả bảo vệ khi có cấu hình |
| Code Security | Code, dependency hoặc secret trong vòng đời phát triển có vấn đề gì? | Finding gắn với code/repository/runtime |
| Workload Protection | Có hành vi runtime đáng ngờ trên workload không? | Event, signal, finding và hành động tương ứng |
| Sensitive Data Scanner | Có dữ liệu nhạy cảm trong phạm vi được scan không? | Match, finding và hành động xử lý theo nguồn |
| Chính sách telemetry | Dữ liệu nào được phép thu, xem, lưu và gửi tiếp? | Quy định, cấu hình và kết quả kiểm chứng |

Các dòng là bản đồ câu hỏi. Chúng không có nghĩa các sản phẩm hoạt động tách biệt hoàn toàn; một sự kiện có thể cần nhiều lớp phối hợp. Phần mô tả chi tiết và nguồn chính thức được trình bày trong các mục tiếp theo.

Ví dụ, secret lộ trong repository và secret xuất hiện trong log production là hai nơi cần xem khác nhau. Một finding ở repository giúp phát hiện nguồn rò; log đã ingest cần biện pháp xử lý dữ liệu và credential riêng.

## 5. Cloud SIEM: phát hiện và điều tra từ sự kiện

Cloud SIEM phân tích và tương quan dữ liệu bảo mật từ cloud và hệ thống tại chỗ, tạo security signals để hỗ trợ điều tra và phản ứng. Nó tích hợp với Log Management và có các lựa chọn lưu, truy vấn dữ liệu theo nhu cầu. [Cloud SIEM](https://docs.datadoghq.com/security/cloud_siem/)

Tình huống giả lập:

```json
{
  "event_kind": "authentication_attempt",
  "service": "checkout-api",
  "env": "lab",
  "principal_ref": "USER-LAB-07",
  "result": "failure",
  "reason_code": "INVALID_CREDENTIAL",
  "source_ref": "SOURCE-LAB-A"
}
```

Đây là event tự soạn để phân tích, không phải schema bắt buộc cho Cloud SIEM.

Nhóm bảo mật có thể đặt câu hỏi về chuỗi thất bại, nhiều nguồn hoặc hoạt động tiếp theo. Nhóm telemetry cần đặt các câu hỏi khác:

- Có cần gửi credential gốc không?
- `principal_ref` có thể dùng định danh phù hợp thay cho thông tin cá nhân không?
- Nguồn và timestamp có được parse đúng không?
- Ai được xem event gốc và signal?
- Kết quả có được gửi sang ticket hoặc kênh chung không?
- Retention phục vụ điều tra cần bao lâu?

Một rule phát hiện đăng nhập bất thường có thể vẫn hoạt động với event được thiết kế tốt, nhưng cần kiểm chứng rằng các trường thiết yếu còn được giữ sau xử lý. Ngược lại, redact toàn bộ event có thể làm mất khả năng tương quan.

Có signal là bằng chứng rule và dữ liệu đã tạo ra một phát hiện trong phạm vi đó. Chưa có signal có thể do không có hành vi khớp, nguồn thiếu, rule chưa bật, parsing sai hoặc điều kiện không đạt. Vì thế cần kiểm tra cả coverage và dữ liệu đầu vào trước khi kết luận.

Bật Cloud SIEM không thay thế quyết định thu thập, quyền đọc hoặc xử lý secret trong log. Những quyết định đó phải có cấu hình và bằng chứng riêng.

## 6. Cloud Security: cấu hình cloud khác với quyền bên trong Datadog

Cloud Security cung cấp đánh giá cấu hình, rủi ro danh tính, lỗ hổng và ngữ cảnh bảo mật trên hạ tầng cloud. Tài liệu mô tả các nhóm như Misconfigurations, Identity Risks và Vulnerabilities, với cách thu qua Agent hoặc agentless tùy tính năng. [Cloud Security](https://docs.datadoghq.com/security/cloud_security_management/)

Cần phân biệt hai không gian quyền:

| Không gian | Ví dụ giả lập | Người cần xử lý |
| --- | --- | --- |
| Hệ thống được quan sát | Cloud role của ứng dụng có quyền quá rộng | Chủ cloud account và nhóm bảo mật |
| Datadog | Role của kỹ sư đọc được logs ngoài nhiệm vụ | Chủ quyền truy cập Datadog và chủ dữ liệu |

Một finding về cloud role không tự sửa role Datadog của người xem finding. Một data policy trong Datadog cũng không thu hẹp quyền cloud của ứng dụng.

Ví dụ phân tích:

```text
Finding giả:
Một workload có quyền đọc một nhóm tài nguyên cloud rộng hơn nhiệm vụ.

Câu hỏi bảo mật hệ thống:
- Quyền nào thực sự cần?
- Workload nào đang dùng?
- Thay đổi có ảnh hưởng tác vụ hợp lệ không?

Câu hỏi telemetry:
- Finding chứa thông tin tài nguyên nào?
- Nhóm nào được xem?
- Có dữ liệu nhạy cảm trong metadata hoặc phần giải thích không?
- Ai nhận thông báo và bản sao?
```

Kết quả đánh giá cấu hình cần được đối chiếu với hiện trạng và nhiệm vụ. “Không thấy finding” không đủ chứng minh mọi cloud account đã được scan; cần biết phạm vi tích hợp, các tính năng được bật và thời điểm dữ liệu.

Một điểm posture tốt trong phạm vi rule đang chạy chưa chứng minh toàn bộ chính sách privacy, retention hoặc chia sẻ telemetry đã được đáp ứng. Hãy gắn kết luận với tiêu chí và phạm vi thực sự đã kiểm tra.

## 7. App and API Protection: phát hiện, posture và bảo vệ phải được xác nhận

App and API Protection (AAP) gồm các khả năng liên quan API discovery/posture, phát hiện hành vi tấn công và bảo vệ runtime. Tài liệu mô tả In-App WAF và Exploit Prevention theo điều kiện hỗ trợ. Tên cũ ASM có thể còn xuất hiện trong tài liệu hoặc cấu hình cũ. [App and API Protection](https://docs.datadoghq.com/security/application_security/)

Khi đánh giá một request trong sự cố, tách ba câu hỏi:

| Câu hỏi | Bằng chứng cần |
| --- | --- |
| Có nhận diện hành vi đáng ngờ không? | Signal hoặc sự kiện cùng rule và ngữ cảnh |
| Có hành động ngăn chặn không? | Chế độ, quyết định xử lý và kết quả |
| Dữ liệu request được bảo vệ ra sao? | Phần được thu, scrub, quyền và nơi lưu |

Không suy “đã phát hiện” thành “đã chặn”. Cũng không suy “request bị chặn” thành “mọi nội dung request đã được scrub trong telemetry”.

Ví dụ kế hoạch giả lập:

```text
Ứng dụng: checkout-api trong lab
Mục tiêu: Hiểu khả năng phát hiện trên ca kiểm tra được cho phép
Cần xác nhận:
- Service và runtime có hỗ trợ tính năng đã chọn.
- Chế độ và rule đang áp dụng.
- Dữ liệu chẩn đoán nào được ghi.
- Ai có quyền đọc và thay cấu hình.
- Ảnh hưởng tới request hợp lệ được theo dõi thế nào.
```

Bài không cung cấp payload tấn công và không yêu cầu thử trên hệ thống thật. Mục đích là thiết kế bằng chứng cho một thay đổi được tổ chức cho phép.

AAP có thể dùng ngữ cảnh traces để hỗ trợ điều tra. Việc dữ liệu đi vào workflow bảo mật làm tăng nhu cầu biết đường đi và quyền của dữ liệu, thay vì loại bỏ nhu cầu đó.

## 8. Code Security và Workload Protection nhìn vào các lớp khác nhau

Code Security có các khả năng phân tích code, dependency, runtime code, secret và IaC. Kết quả giúp tìm vấn đề trong repository hoặc dịch vụ đang chạy theo tính năng được dùng. [Code Security](https://docs.datadoghq.com/security/code_security/)

Workload Protection theo dõi hoạt động runtime như file, network và process, tạo event, signal hoặc finding. Các hành động phản ứng phụ thuộc cấu hình enforcement; phát hiện và thực thi là các bước cần xác nhận riêng. [Workload Protection](https://docs.datadoghq.com/security/workload_protection/)

Ví dụ so sánh:

| Quan sát giả lập | Câu hỏi cần xử lý | Chính sách telemetry vẫn cần |
| --- | --- | --- |
| Secret được tìm thấy trong repository | Credential còn hiệu lực không, nguồn lộ được sửa chưa? | Có bản sao trong logs, CI output hoặc snapshot không? |
| Dependency có lỗ hổng | Version, phạm vi sử dụng và cách khắc phục? | Trace hoặc finding chứa dữ liệu nào, ai được xem? |
| Process có hoạt động đáng ngờ | Hoạt động có hợp lệ không, phạm vi tác động? | Command line hoặc ngữ cảnh runtime có secret không? |
| IaC có cấu hình rủi ro | Thay code và triển khai thế nào? | Finding và thông tin tài nguyên được chia sẻ tới đâu? |

Nếu scanner tìm thấy secret trong code, việc sửa repository chưa tự chứng minh các bản log đã thu trước đó không còn secret. Nếu một process bị chặn, dữ liệu chẩn đoán về process đó vẫn có vòng đời riêng.

AI Guard là một ví dụ khác về năng lực bảo vệ hành vi ứng dụng AI trong lúc chạy. Điều khiển hành vi AI không tự định nghĩa toàn bộ quyền, retention hoặc nội dung telemetry của ứng dụng đó. [AI Guard trong Datadog Security](https://docs.datadoghq.com/security/#ai-guard)

Cách phân biệt hữu ích là ghi rõ **đối tượng được bảo vệ**: code, dependency, workload, API, hành vi AI hay dữ liệu gửi vào nền tảng. Một tổ chức có thể cần nhiều đối tượng cùng lúc nhưng phải nghiệm thu từng mục tiêu.

## 9. Chính sách bảo vệ telemetry gồm những quyết định nào

Chính sách là yêu cầu của tổ chức; cấu hình công cụ là một cách thực hiện yêu cầu đó. Mua, bật hoặc cài một sản phẩm chưa thay cho việc xác định yêu cầu.

| Lớp chính sách | Quyết định cần có | Ví dụ giả lập |
| --- | --- | --- |
| Thu thập | Dữ liệu nào thực sự cần cho điều tra? | Giữ reason code, bỏ credential gốc |
| Xử lý | Scrub ở đâu và theo cơ chế nào? | Trước upload cho trường không được phép gửi |
| Danh tính | Người dùng và automation dùng danh tính gì? | SSO cho người, service account cho job |
| Quyền dữ liệu | Ai cần xem loại dữ liệu và phạm vi nào? | Chủ service xem logs được giao |
| Quyền tài nguyên | Ai chỉnh dashboard, rule hoặc pipeline? | Chỉ nhóm phụ trách sửa cấu hình |
| Vòng đời | Giữ bao lâu và xử lý dữ liệu cũ thế nào? | Retention theo mục đích đã xác nhận |
| Phân phối | Kết quả đi tới đâu? | Ticket hạn chế quyền, không kèm payload gốc |
| Chi phí | Thu và scan bao nhiêu dữ liệu là phù hợp? | Phạm vi rõ, có quan sát usage |
| Kiểm chứng | Làm sao biết chính sách có hiệu lực? | Marker giả và tài khoản đại diện |

Datadog cung cấp các biện pháp xử lý dữ liệu theo nguồn như logs, SDK traces, RUM và Agent. Bảo vệ truyền tải, lưu trữ và công cụ giảm dữ liệu là những phần phối hợp trong mô hình trách nhiệm giữa nền tảng và người sử dụng. [Reducing Data Related Risks](https://docs.datadoghq.com/data_security/)

Ví dụ quy định nghiệp vụ tự soạn:

```text
Được thu:
- service, env, version
- error code và trạng thái xử lý
- correlation ID được tổ chức chấp nhận
- thời gian, số lần thử và dependency cần điều tra

Không có nhu cầu thu:
- credential gốc
- toàn bộ request/response chỉ để tiện debug
- nội dung riêng tư không liên quan triệu chứng

Cần quyết định riêng:
- định danh người dùng
- dữ liệu nghiệp vụ chi tiết
- snapshot và replay
- bản sao xuất ra ngoài hệ thống
```

Đây là mẫu để thảo luận, không phải chính sách áp dụng mặc định cho mọi tổ chức. Cần chủ dữ liệu xác nhận giá trị nào thực sự cần và phạm vi nào được phép.

## 10. Sensitive Data Scanner nằm ở giao điểm hai nhóm mục tiêu

Sensitive Data Scanner xuất hiện trong khu vực Security nhưng cũng có thể thực hiện biện pháp bảo vệ telemetry. Vì vậy không phân loại công cụ chỉ bằng vị trí menu.

Tài liệu mô tả SDS có thể phát hiện dữ liệu nhạy cảm trong telemetry, repository và cloud storage; hành động hỗ trợ khác nhau theo nguồn. Trong cloud telemetry scanning, dữ liệu đã tới backend trước khi được xử lý. Với repository hoặc cloud storage, khả năng phát hiện không đồng nghĩa công cụ tự redact dữ liệu nguồn. [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/)

Bảng phân tích tự soạn:

| Mục tiêu | Kết quả cần chứng minh |
| --- | --- |
| Biết có secret trong nguồn | Rule đã phát hiện ca đại diện trong phạm vi scan |
| Không cho giá trị gốc rời môi trường | Cơ chế trước upload đã thực sự xử lý |
| Không lưu giá trị khớp trong telemetry hiển thị | Phạm vi scan, action và dữ liệu sau xử lý |
| Chỉ một nhóm được xem | Data policy và danh tính kiểm tra |
| Credential bị lộ không còn dùng được | Thu hồi tại hệ thống phát hành |
| Xử lý bản sao đã tồn tại | Theo quy trình dữ liệu và nơi lưu |

Hành động Mask của SDS có thể được người có quyền `data_scanner_unmask` xem lại. Scan dạng sampling không cho phép dùng action obfuscate theo tài liệu hiện hành. [SDS telemetry setup](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/telemetry_data/)

Do đó, hồ sơ nên ghi đầy đủ thay vì chỉ ghi “đã bật scanner”:

```text
Nguồn được scan:
Filter và trường được scan:
Rule:
Action khi khớp:
Vị trí xử lý:
Dữ liệu ngoài phạm vi:
Quyền sửa rule và unmask:
Marker giả đã kiểm tra:
Kết quả cần giữ cho điều tra:
```

Cùng một công cụ có thể phục vụ phát hiện và xử lý dữ liệu, nhưng từng cấu hình phải được kiểm chứng đúng mục tiêu. Một finding về secret không tự chứng minh secret đã bị thu hồi hoặc mọi bản sao đã được xóa.

## 11. Phân biệt quyền cấu hình bảo mật với quyền xem dữ liệu

Các sản phẩm Security cũng dùng access control. Datadog phân biệt quyền đối với detection rule, suppression hoặc dynamic severity với quyền trên dữ liệu bảo mật. Data Access Control có các phạm vi như Security Signals, Workload Protection Agent Events và Security Findings theo tình trạng hỗ trợ; một số khả năng còn ở Preview. [Security Access Control](https://docs.datadoghq.com/security/access_control/)

Bốn danh tính có thể xuất hiện trong một workflow:

| Danh tính | Vai trò trong ví dụ | Quyền cần xem riêng |
| --- | --- | --- |
| Người dùng ứng dụng | Gửi request tới checkout | Quyền ứng dụng |
| Cloud identity của workload | Truy cập tài nguyên cloud | IAM của môi trường |
| Người phân tích trong Datadog | Xem signal, trace, log | Role và data/resource policy |
| Automation phản ứng | Gọi API hoặc thay cấu hình | Service account, scope và quyền đích |

Không dùng role Datadog của nhà phân tích để suy ra quyền của automation phản ứng. Một workflow có thể chạy bằng connection hoặc danh tính khác cần được quản lý riêng.

Tương tự, quyền chỉnh detection rule không chứng minh được phép đọc mọi dữ liệu mà rule liên quan. Cần lập ma trận theo thao tác:

```text
Xem finding:
Chỉnh rule:
Tạo suppression:
Đọc log gốc:
Mở trace:
Chạy phản ứng:
Sửa connection:
Gửi kết quả ra ngoài:
```

Với mỗi dòng, chỉ rõ danh tính, phạm vi và người chịu trách nhiệm. Việc nhóm SOC quản lý một sản phẩm không làm mất quyền quyết định dữ liệu của chủ service.

Khi người dùng cần truy cập tạm cho một incident, ghi mục đích, phạm vi và mốc rà soát. Đừng để quyền ứng cứu trở thành quyền rộng không được xem lại sau sự cố.

## 12. Đánh giá bằng chứng theo mục tiêu

Một finding, signal, monitor alert và phép kiểm tra privacy có ý nghĩa khác nhau.

| Loại bằng chứng | Có thể hỗ trợ | Không tự chứng minh |
| --- | --- | --- |
| Security signal | Có dữ liệu khớp logic phát hiện trong phạm vi | Mọi nguồn đã được bảo vệ hoặc mọi hành vi đã bị chặn |
| Finding cấu hình | Có trạng thái cần đánh giá hoặc sửa | Tài nguyên chắc chắn đã bị khai thác |
| Kết quả chặn | Một hành động bảo vệ đã được thực hiện trong ca đó | Không còn đường tấn công khác |
| Log sau redact | Giá trị khớp đã bị xử lý trong record | Dữ liệu chưa từng rời môi trường |
| Data policy test | Danh tính thử bị giới hạn theo ca đã chọn | Mọi danh tính và mọi sản phẩm đều có cùng giới hạn |
| Không có signal | Không quan sát phát hiện trong cửa sổ đó | Không có rủi ro hoặc coverage hoàn chỉnh |
| Dashboard tốt | Số đo theo query đang hiển thị | Toàn bộ chính sách dữ liệu đã đạt |

Trong hồ sơ, ghi:

```text
Phát biểu cần kiểm tra:
Nguồn:
Phạm vi:
Thời gian và timezone:
Cấu hình/rule liên quan:
Quan sát trực tiếp:
Diễn giải:
Giới hạn:
Bước tiếp theo:
```

Ví dụ: “Không thấy login signal trong 15 phút” cần đi cùng thông tin nguồn login events có hoạt động hay không. “Không thấy marker trong log” cần biết event có thực sự được ingest và query đúng cửa sổ không.

Severity hoặc priority giúp triage nhưng không thay cho kiểm chứng nội dung. Nếu hai công cụ có severity khác nhau, hãy đọc định nghĩa và ngữ cảnh thay vì coi chúng là cùng một thang đo.

## 13. Tình huống giả lập: lỗi checkout, hành vi đáng ngờ và secret trong log

Tình huống được dựng cho bài:

```text
Service: checkout-api
Environment: lab
Cửa sổ: 2026-11-26 10:00–10:20 UTC
Triệu chứng: lỗi request tăng sau một thay đổi ứng dụng
```

Sổ quan sát giả lập:

| ID | Quan sát |
| --- | --- |
| E01 | Monitor tỷ lệ lỗi phát cảnh báo ở checkout |
| E02 | Trace mẫu cho thấy nhánh retry lặp nhiều lần |
| E03 | Một security signal ghi nhận chuỗi hoạt động cần điều tra |
| E04 | Log exception có marker secret giả LAB_SECRET_CASE_011 |
| E05 | Một cloud finding cho thấy quyền của workload cần rà soát |
| E06 | Chưa có bằng chứng hành động chặn trong ca này |
| E07 | Một tài khoản không thuộc nhóm phụ trách vẫn xem được log giả |
| E08 | Sau sửa retry, lỗi giảm nhưng E04 và E07 vẫn cần xử lý |

Có ít nhất bốn luồng công việc:

| Luồng | Câu hỏi | Đầu ra |
| --- | --- | --- |
| Độ tin cậy | Vì sao retry gây lỗi? | Cơ chế lỗi, thay đổi ứng dụng, xác nhận phục hồi |
| Điều tra bảo mật | Hoạt động trong E03 có ý nghĩa gì? | Bằng chứng, phạm vi và quyết định phản ứng |
| Bảo vệ telemetry | Vì sao marker vào log và ai xem được? | Sửa nguồn thu, policy và xử lý dữ liệu đã có |
| Cấu hình cloud | Quyền trong E05 có cần thiết không? | Đánh giá IAM và thay đổi được kiểm chứng |

Không dùng E03 để khẳng định hoạt động đó gây E01 khi chưa có chuỗi bằng chứng. Cũng không dùng E08 để đóng phần secret và quyền dữ liệu: lỗi ứng dụng giảm không tự sửa log hoặc quyền người đọc.

Kế hoạch xử lý có thể ghi:

```text
Checkout owner:
- Điều tra nhánh retry từ E02.
- Sửa và xác nhận bằng request giả.

Security responder:
- Đánh giá E03, tìm bằng chứng hỗ trợ và phản bác.
- Xác nhận E06: chưa biết có chặn hay không.

Telemetry owner:
- Bỏ marker khỏi exception log.
- Dùng dữ liệu giả kiểm tra pipeline và quyền.
- Xử lý dữ liệu cũ theo phạm vi xác định.

Cloud owner:
- Đánh giá E05 theo nhiệm vụ workload.
- Chuẩn bị thay đổi quyền với tiêu chí xác nhận tác vụ hợp lệ.
```

Đây là kế hoạch phân tích, không phải các hành động đã được chạy thật.

## 14. Giao trách nhiệm giữa SRE, chủ ứng dụng và nhóm bảo mật

Một sản phẩm không tự xác định ai chịu trách nhiệm xử lý kết quả. Cần thống nhất trước khi đưa nguồn mới vào vận hành.

| Việc | Người chủ trì trong ví dụ | Người phối hợp |
| --- | --- | --- |
| Chọn trường log và span | Chủ ứng dụng | SRE, chủ dữ liệu |
| Quản lý pipeline | Nhóm observability | Chủ ứng dụng và bảo mật |
| Tuning detection | Nhóm bảo mật | Chủ nguồn dữ liệu |
| Sửa code hoặc dependency | Chủ ứng dụng | Nhóm bảo mật |
| Sửa IAM cloud | Chủ cloud account | Bảo mật và chủ workload |
| Cấp quyền Datadog | Quản trị truy cập | Chủ dữ liệu và nhóm nhận quyền |
| Quản lý retention | Chủ dữ liệu và nền tảng | Nhóm điều tra liên quan |
| Chạy phản ứng tự động | Chủ workflow | Chủ hệ thống đích |
| Xử lý secret lộ | Chủ credential cùng nhóm ứng cứu | Chủ telemetry và ứng dụng |

Bảng là mẫu trách nhiệm, cần được thay bằng cơ cấu tổ chức thực tế. Mỗi việc nên có một người hoặc nhóm chịu trách nhiệm chính, không chỉ một danh sách nhiều nhóm cùng được gắn tên.

Một bàn giao tốt cần có câu hỏi, phạm vi, bằng chứng, phần chưa biết và yêu cầu hành động. Ví dụ: “Cần chủ cloud xác nhận quyền X còn phục vụ tác vụ Y không” cụ thể hơn “bảo mật xem giúp finding này”.

Nếu thay data policy làm mất trường dùng cho detection, chủ pipeline và chủ detection cần cùng đánh giá. Nếu rule cần thêm trường nhạy cảm, chủ dữ liệu phải tham gia quyết định thu và quyền, thay vì chỉ tăng logging để có thêm ngữ cảnh.

## 15. Nghiệm thu theo hai trục độc lập

Một thay đổi có thể đạt mục tiêu phát hiện nhưng chưa đạt mục tiêu dữ liệu, hoặc ngược lại. Vì vậy cần hai bộ tiêu chí.

| Trục | Câu hỏi nghiệm thu | Bằng chứng tối thiểu |
| --- | --- | --- |
| Năng lực bảo mật | Ca đại diện được nhận diện và xử lý đúng không? | Source, rule, signal/finding, chế độ và kết quả |
| Bảo vệ telemetry | Dữ liệu thu và quyền có đúng chính sách không? | Marker giả, dữ liệu sau xử lý, danh tính kiểm tra, nơi lưu |

Ma trận thực hành giả lập:

| Ca | Expected về bảo mật | Expected về telemetry | Actual |
| --- | --- | --- | --- |
| S1: event hợp lệ | Không tạo phát hiện ngoài thiết kế | Các trường cần vẫn có | Chưa kiểm tra |
| S2: chuỗi event kiểm tra | Có kết quả theo rule đã chọn | Không cần credential gốc | Chưa kiểm tra |
| T1: marker secret giả trong nguồn | Theo rule scanner hoặc pipeline đã chọn | Marker được xử lý theo mục tiêu | Chưa kiểm tra |
| A1: tài khoản ngoài nhóm | Theo quyền chức năng được giao | Không thấy dữ liệu ngoài phạm vi | Chưa kiểm tra |
| R1: đổi trường phục vụ detection | Rule vẫn hoạt động hoặc khoảng trống được biết | Không thêm dữ liệu dư | Chưa kiểm tra |
| C1: nguồn mất dữ liệu | Có cách phát hiện coverage gap | Không kết luận “an toàn” chỉ từ im lặng | Chưa kiểm tra |

Một signal xuất hiện trong S2 không đủ để đánh dấu T1 hoặc A1 đạt. Một marker bị che trong T1 cũng không chứng minh S2 còn đủ thông tin tương quan.

Mẫu ghi kết quả:

```text
Mục tiêu:
Cấu hình và phiên bản:
Service/nguồn/organization:
Dữ liệu giả đã biết tồn tại:
Expected:
Actual:
Bằng chứng:
Giới hạn:
Người xác nhận:
Việc còn lại:
```

Chỉ ghi actual sau khi quan sát thật trên phạm vi được phép. Với bài học không có tài khoản thực hành, hoàn thành thiết kế kiểm tra và giữ trạng thái chưa xác nhận.

## 16. Đánh giá chi phí và tác động cùng phạm vi dữ liệu

Bật thêm năng lực có thể cần nguồn dữ liệu mới, quyền tích hợp, Agent hoặc SDK phù hợp, rule và quy trình xử lý kết quả. Chi phí không chỉ là một dòng trong giao diện.

Tài liệu Cloud Security lưu ý việc thu thập sự kiện có tác động billing. Trước áp dụng, cần kiểm tra điều kiện và phạm vi sử dụng hiện hành của sản phẩm được chọn. [Cloud Security](https://docs.datadoghq.com/security/cloud_security_management/)

Trong một đề xuất triển khai, tách các yếu tố:

| Yếu tố | Câu hỏi |
| --- | --- |
| Phạm vi tài nguyên | Bao nhiêu host, workload, cloud account, service hoặc repository? |
| Lượng dữ liệu | Nguồn nào tăng volume và có trường không cần không? |
| Scan và xử lý | Có scan đúng nguồn, đúng mức bao phủ không? |
| Retention | Cần giữ dữ liệu nào cho điều tra thường xuyên và dài hạn? |
| Tài nguyên chạy | Agent/SDK/pipeline có ảnh hưởng CPU, memory hoặc latency không? |
| Con người | Ai xử lý finding, signal và false positive? |
| Workflow | Ai duy trì notification, connection và hành động phản ứng? |
| Quyền | Có thêm danh tính hoặc permission nào cần rà soát không? |

Không đề xuất giảm lượng dữ liệu chỉ dựa vào volume. Trước hết xác định trường hoặc nguồn nào cần để giữ khả năng phát hiện. Cũng không tăng retention cho mọi log chỉ vì có một nhu cầu điều tra dài hạn ở một tập nhỏ.

Ví dụ kế hoạch đo lường tự soạn:

```text
Trước thay đổi:
- Volume từng source.
- Chất lượng parsing và độ trễ dữ liệu.
- Signal/finding có người phụ trách.
- Tài nguyên tiêu thụ trên workload đại diện.

Sau thay đổi:
- Volume và usage tăng ở đâu.
- Ca đại diện có được phát hiện không.
- Dữ liệu nhạy cảm có phát sinh thêm không.
- Tác vụ vận hành có còn đáp ứng không.
- Nhóm có xử lý được kết quả không.
```

Không điền số chi phí khi chưa có dữ liệu của organization và điều kiện sử dụng. Mục đích của bảng là làm rõ đầu vào cần kiểm tra, không dự đoán một mức giá chung cho mọi môi trường.

## 17. Triển khai theo mục tiêu nhỏ và giữ khả năng phục hồi

Một kế hoạch nhỏ giúp xác định thay đổi nào tạo ra kết quả. Bắt đầu bằng một nguồn hoặc service đại diện với nhiệm vụ rõ.

Quy trình đề xuất:

1. Viết vấn đề cần giải quyết bằng một câu cụ thể.
2. Chọn sản phẩm hoặc cơ chế đúng lớp.
3. Xác nhận điều kiện hỗ trợ và quyền.
4. Vẽ đường đi dữ liệu cùng nơi tạo kết quả.
5. Chốt chính sách thu, xử lý, quyền và retention.
6. Chuẩn bị dữ liệu giả và hai trục nghiệm thu.
7. Triển khai trong phạm vi đã được giao.
8. Theo dõi volume, tác động và người xử lý kết quả.
9. Ghi giới hạn trước khi mở rộng.
10. Kết thúc các ngoại lệ hoặc thu thập tạm đã hết nhu cầu.

Mẫu yêu cầu:

```yaml
# Mô hình thảo luận do bài học tự soạn, không phải schema Datadog.
proposal:
  question: "Phát hiện chuỗi sự kiện đáng ngờ trên checkout"
  scope:
    environment: lab
    service: checkout-api
    source: authentication_events
  security_acceptance:
    - ca_thu_dai_dien_co_ket_qua_theo_rule
    - co_nguoi_danh_gia_va_xu_ly
  telemetry_acceptance:
    - khong_can_credential_goc
    - quyen_doc_duoc_kiem_tra
    - vong_doi_du_lieu_duoc_ghi
  operations:
    owner: checkout-and-security
    usage_review: required
    stop_condition: "Thu dư dữ liệu hoặc tác động ngoài dự kiến"
```

Một kế hoạch phục hồi cần biết tắt nguồn thu, tắt rule, dừng hành động phản ứng và xử lý dữ liệu đã tạo là những việc khác nhau. Tắt một sản phẩm không tự giải quyết toàn bộ dữ liệu đã ingest hoặc credential từng bị lộ.

Trước mở rộng, cần có người chấp nhận kết quả ở cả hai trục. Nếu một phần chưa đạt, ghi thành giới hạn cụ thể: nguồn nào, nhóm nào, dữ liệu nào và bước nào còn thiếu.

## 18. Những nhầm lẫn thường gặp

| Nhận định | Cách đánh giá phù hợp |
| --- | --- |
| “Đã bật Security nên telemetry đã an toàn” | Kiểm tra từng yêu cầu thu, xử lý, quyền, vòng đời và chia sẻ |
| “Có APM thì AAP chắc chắn đang bảo vệ mọi request” | Xác nhận tính năng, điều kiện hỗ trợ, chế độ và phạm vi |
| “Có signal nghĩa là đã chặn” | Tìm bằng chứng hành động thực thi và kết quả |
| “Cloud IAM finding chính là quyền Datadog” | Đây là hai không gian danh tính khác nhau |
| “Không có finding nghĩa là không có vấn đề” | Kiểm tra coverage, nguồn, rule và độ mới dữ liệu |
| “Sửa code xong thì log chứa secret cũng hết” | Dữ liệu đã thu và credential cần xử lý riêng |
| “Scanner phát hiện được là tự redact mọi nguồn” | Hành động phụ thuộc nguồn và cấu hình |
| “Dữ liệu đã mask thì không ai xem lại được” | Xác định cơ chế và quyền unmask |
| “Giới hạn editor là giới hạn mọi người xem dữ liệu” | Tách resource permission với data permission |
| “Tắt sản phẩm là xóa dữ liệu của sản phẩm” | Kiểm tra vòng đời dữ liệu đã tồn tại |
| “Người trực xử lý mọi finding là đủ” | Cần chủ hệ thống và chủ dữ liệu có nhiệm vụ rõ |
| “Một chỉ số posture tốt là đạt mọi chính sách” | Gắn kết luận với tiêu chí và phạm vi đã đo |

Một cách kiểm tra suy luận là thêm cụm “trong phạm vi nào?” sau mỗi phát biểu. Ví dụ “đã được bảo vệ” phải đi cùng service, môi trường, loại dữ liệu, danh tính và thời gian.

Cũng cần thêm “bằng chứng nào?”. Cấu hình đã bật là bằng chứng về trạng thái cấu hình; kết quả một ca thử là bằng chứng về hành vi ca đó; coverage liên tục cần một cách quan sát riêng.

## 19. Bài thực hành và mẫu bàn giao

### Bài tập A: Phân loại yêu cầu

Với từng yêu cầu dưới đây, chọn lớp cần xử lý và viết bằng chứng nghiệm thu:

1. Tìm hoạt động đăng nhập đáng ngờ trong log.
2. Không gửi access token vào telemetry.
3. Chỉ nhóm payment xem được dữ liệu được giao.
4. Tìm dependency có lỗ hổng trong service.
5. Phát hiện cloud role rộng hơn nhiệm vụ.
6. Kiểm tra request bị một tính năng bảo vệ chặn.
7. Ngăn replay thu nội dung riêng tư của người dùng.
8. Thu hồi credential đã xuất hiện trong log.

Có yêu cầu cần nhiều lớp. Hãy ghi phần nào thuộc sản phẩm bảo mật và phần nào thuộc chính sách dữ liệu, thay vì chọn duy nhất một tên sản phẩm cho mọi việc.

### Bài tập B: Đánh giá một đề xuất chưa đủ

Đề xuất giả lập:

```text
Bật Cloud SIEM và AAP cho checkout.
Sau đó cho toàn nhóm xem dashboard Security.
Như vậy dữ liệu checkout đã được bảo vệ.
```

Hãy bổ sung:

- Mục tiêu phát hiện hoặc bảo vệ cụ thể.
- Nguồn dữ liệu và điều kiện hỗ trợ.
- Chế độ phát hiện hay ngăn chặn.
- Chính sách dữ liệu và quyền của người xem.
- Retention và đường chia sẻ.
- Hai bộ kiểm tra.
- Chủ xử lý kết quả và cách theo dõi usage.

### Bài tập C: Xử lý tình huống E01–E08

Lập bốn hồ sơ ngắn theo các luồng ở mục 13. Mỗi hồ sơ cần một câu hỏi, bằng chứng hỗ trợ, phần chưa biết, người xử lý và điều kiện hoàn tất.

Giải thích vì sao lỗi request giảm chưa đóng được phần log chứa secret hoặc phần quyền dữ liệu.

### Bài tập D: Thiết kế phép kiểm tra có thể thất bại

Chọn một mục tiêu bảo mật và một mục tiêu telemetry. Với mỗi mục tiêu, viết một trường hợp expected đạt và một trường hợp giúp phát hiện cấu hình sai. Dùng dữ liệu giả; không thực hiện tấn công hoặc thao tác trên hệ thống chưa được giao.

### Mẫu bàn giao

```text
VẤN ĐỀ
Hành vi hoặc dữ liệu cần xử lý

MỤC TIÊU BẢO MẬT
Phát hiện / điều tra / đánh giá cấu hình / ngăn chặn

MỤC TIÊU TELEMETRY
Thu gì, xử lý ở đâu, ai xem, giữ bao lâu, gửi tới đâu

PHẠM VI
Organization/site, nguồn, service, env, thời gian

CÔNG CỤ VÀ CẤU HÌNH
Sản phẩm, tính năng, rule, chế độ, quyền liên quan

BẰNG CHỨNG
Quan sát trực tiếp, expected, actual, giới hạn

TRÁCH NHIỆM
Chủ ứng dụng, bảo mật, nền tảng, dữ liệu và workflow

VẬN HÀNH
Usage, tác động, người xử lý, điều kiện dừng

CÒN LẠI
Khoảng trống và người chịu trách nhiệm bước tiếp
```

Người hoàn thành bài phải chỉ ra ít nhất một điều sản phẩm hỗ trợ và một điều vẫn cần chính sách hoặc kiểm chứng riêng. Không dùng tên sản phẩm thay cho mô tả trạng thái thực tế.

## 20. Tài liệu đối chiếu

Các nguồn chính thức giúp kiểm tra phạm vi sản phẩm và cơ chế dữ liệu:

- [Reducing Data Related Risks](https://docs.datadoghq.com/data_security/): bảo vệ dữ liệu gửi tới Datadog.
- [Datadog Security](https://docs.datadoghq.com/security/): bản đồ các nhóm sản phẩm.
- [Cloud SIEM](https://docs.datadoghq.com/security/cloud_siem/): phân tích, tương quan và điều tra sự kiện.
- [Cloud Security](https://docs.datadoghq.com/security/cloud_security_management/): cấu hình, danh tính và lỗ hổng cloud.
- [App and API Protection](https://docs.datadoghq.com/security/application_security/): posture, phát hiện và bảo vệ ứng dụng/API.
- [Code Security](https://docs.datadoghq.com/security/code_security/): code, dependency, secret và IaC.
- [Workload Protection](https://docs.datadoghq.com/security/workload_protection/): hành vi runtime và phản ứng.
- [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/): dữ liệu nhạy cảm và hành động theo nguồn.
- [SDS telemetry setup](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/telemetry_data/): scope, quyền và cấu hình scanner.
- [Security Access Control](https://docs.datadoghq.com/security/access_control/): quyền trên tài nguyên và dữ liệu bảo mật.

Lưu mục tiêu, phạm vi, cấu hình và bằng chứng cho từng lớp. Năng lực bảo mật hệ thống và chính sách bảo vệ telemetry cần được phối hợp, có chủ sở hữu và được kiểm chứng bằng kết quả thực tế.
