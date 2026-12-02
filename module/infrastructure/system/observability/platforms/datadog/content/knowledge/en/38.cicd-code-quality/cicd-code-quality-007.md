# Liên kết commit, deployment và hồi quy trong production

Khi lỗi hoặc độ trễ tăng sau một lần phát hành, nhóm thường hỏi “commit nào gây ra vấn đề?”. Để trả lời có căn cứ, trước hết cần biết artifact nào thực sự được đưa vào production, phiên bản nào đang nhận traffic và tín hiệu suy giảm thuộc tập request nào. Một đường thẳng đứng đánh dấu deployment trên biểu đồ chỉ là điểm bắt đầu điều tra.

Bài học thuộc chương **CI/CD và chất lượng mã**, hướng dẫn nối dữ liệu giao phần mềm với metrics, logs, APM traces và thông tin thay đổi trong Datadog. Trọng tâm là truy vết từ commit tới hành vi production và đánh giá một hồi quy có giới hạn bằng chứng rõ. Tất cả repository, commit, version, deployment và số liệu minh họa đều tự dựng cho lab; bài không deploy, rollback, upload metadata hoặc sửa hệ thống thật.

## 1. Chuỗi liên kết cần được kiểm chứng từng bước

```mermaid
flowchart LR
    C["Repository + commit"] --> B["Build / test execution"]
    B --> A["Artifact có định danh"]
    A --> D["Deployment vào môi trường"]
    D --> V["Version thực sự phục vụ"]
    V --> T["Metrics / logs / traces"]
    T --> I["Phát hiện và điều tra hồi quy"]
```

Sơ đồ mô tả hồ sơ bằng chứng cần có, không khẳng định mọi mũi tên tự được tạo chỉ bằng một integration.

| Mối liên hệ | Câu hỏi phải trả lời |
|---|---|
| Commit → build | Build đã checkout revision nào, theo trigger nào? |
| Build → artifact | Artifact nào được tạo, có thể nhận diện lại không? |
| Artifact → deployment | Lần triển khai dùng artifact đó hay build lại một bản khác? |
| Deployment → version chạy | Instance nào đã đổi, lúc nào và còn phiên bản cũ không? |
| Version → telemetry | Dữ liệu thực tế có tag và phạm vi đúng không? |
| Telemetry → nguyên nhân | Có cơ chế và so sánh hỗ trợ, hay mới là tương quan thời gian? |

Một pipeline success chỉ chứng minh các điều kiện CI được thực hiện theo cấu hình và kết quả đã ghi. Nó không tự chứng minh artifact đó đang phục vụ production hoặc không có hồi quy.

Ngược lại, một error xuất hiện ở production không tự nói commit gần nhất là nguyên nhân. Cấu hình, dữ liệu, feature flag, traffic và dependency có thể đổi độc lập với mã.

## 2. Phân biệt commit, version, artifact và deployment

| Khái niệm | Định danh minh họa | Ý nghĩa |
|---|---|---|
| Commit | `COMMIT-LAB-B` | Revision mã trong một repository cụ thể |
| Artifact | `ARTIFACT-LAB-202` | Kết quả build cụ thể, như image hoặc gói |
| Version | `release-lab-b` | Nhãn dùng để phân biệt bản ứng dụng đang chạy |
| Deployment | `DEPLOY-LAB-08` | Một lần áp dụng artifact/cấu hình vào phạm vi cụ thể |
| Environment | `prod` | Môi trường mà hành vi đang được quan sát |
| Rollout scope | `region:lab-a`, nhóm canary | Tập instance hoặc traffic chịu thay đổi |

Những giá trị có chữ LAB là ký hiệu giảng dạy, không phải SHA, digest hoặc resource thật.

Một commit có thể được build nhiều lần với dependency hoặc build configuration khác nhau, tạo artifact khác. Một artifact có thể được triển khai ở staging rồi production. Một version có thể được redeploy hoặc rollback tới ở nhiều thời điểm.

Do đó, không dùng một trường duy nhất thay cho toàn bộ chuỗi. Nếu chọn commit SHA làm version, vẫn cần deployment ID, environment và thời gian để phân biệt các lần áp dụng.

Với artifact dạng image, hồ sơ có thể giữ digest bất biến theo cơ chế registry của tổ chức. Một tag di động như `latest` không đủ giúp phân biệt nhiều nội dung nếu nó được tái dùng. Đây là nguyên tắc truy vết của bài học, không phải yêu cầu mọi Datadog deployment phải có một field digest native.

## 3. Xây một release ledger nhỏ

Một bản ghi tự dựng:

```text
Repository: checkout-lab
Revision dùng để build: COMMIT-LAB-B
CI execution: RUN-LAB-302
Artifact: ARTIFACT-LAB-202
Version ứng dụng: release-lab-b

Deployment: DEPLOY-LAB-08
Service: checkout-lab
Environment: prod
Region / nhóm rollout: lab-a / canary
Thời điểm bắt đầu và kết thúc công cụ deploy:
Traffic bắt đầu tới version:
Cấu hình / feature flag liên quan:
Kết quả xác minh runtime và telemetry:
```

Đây là hồ sơ mô tả, không phải payload API hay file cấu hình đã tạo.

Các giá trị cần đến từ nguồn có trách nhiệm:

- Build xác nhận revision và artifact đầu ra.
- Deployment xác nhận artifact/cấu hình đầu vào và phạm vi áp dụng.
- Runtime xác nhận version thực sự hiện diện.
- Telemetry xác nhận service/environment/version được báo đúng.
- Người điều tra liên kết tín hiệu với tác động.

Không lấy `HEAD` của máy điều tra ở thời điểm incident để suy ra revision đã build hôm trước. Cũng không lấy commit của repository chứa script triển khai làm commit ứng dụng nếu chúng khác nhau.

Với PR, merge, squash hoặc cherry-pick, định danh revision thực được build có thể khác revision người đọc đang nhớ. Ghi revision của artifact và ánh xạ về PR/nhánh bằng bằng chứng thay vì đoán.

## 4. Unified Service Tagging nối ngữ cảnh runtime

Datadog Unified Service Tagging dùng ba reserved tags `env`, `service`, `version` để nối ngữ cảnh giữa các tín hiệu. Version cần phân biệt các bản mã ứng dụng khác nhau. [Tài liệu Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

Ví dụ biến môi trường ở ứng dụng dùng Datadog tracer, với điều kiện tương thích đã được kiểm tra:

```text
DD_ENV=prod
DD_SERVICE=checkout-lab
DD_VERSION=release-lab-b
```

Các dòng là minh họa giá trị, không phải lệnh deploy. Cách cấu hình đầy đủ phụ thuộc host, container, Kubernetes hoặc serverless; không mặc định đặt ba biến ở một nơi sẽ tự gắn đúng mọi log và metric.

Nếu dùng Kubernetes, cần đối chiếu nhãn workload/pod và cấu hình ứng dụng. Nếu logs báo một service còn traces báo service khác, việc tìm theo tên có thể chia tách điều tra.

Không đổi service name theo từng release để biểu đạt version; giữ ý nghĩa service ổn định và dùng version cho bản phát hành. Cũng tránh để nhiều nội dung mã khác nhau dùng cùng một version vì sẽ làm cohort so sánh lẫn nhau.

Version là ngữ cảnh của thành phần phát tín hiệu. Trong distributed trace, nhiều service có thể chạy version khác nhau; một version ở checkout không có nghĩa toàn bộ dependency trong request đều cùng release.

## 5. Gắn Git metadata của artifact vào APM

Source Code Integration có thể liên kết APM service đang chạy với repository và commit. Datadog hướng dẫn đưa Git metadata vào artifact/runtime để SDK gắn `git.commit.sha` và `git.repository_url` vào telemetry. [Tài liệu Service Mapping](https://docs.datadoghq.com/source_code/service-mapping/)

Ví dụ giá trị tham chiếu cho cách dùng `DD_GIT_*` được hỗ trợ:

```text
DD_GIT_COMMIT_SHA=<SHA_DAY_DU_CUA_ARTIFACT>
DD_GIT_REPOSITORY_URL=<URL_REPOSITORY_UNG_DUNG>
```

Lấy SHA tại thời điểm build, truyền giá trị tương ứng với artifact vào runtime. Đừng lấy revision của checkout trong job deploy nếu job chỉ tải artifact từ một build khác. [Tài liệu Git metadata qua environment variables](https://docs.datadoghq.com/source_code/service-mapping/other/)

Các ngôn ngữ có cách embed riêng. Ví dụ Java/Spring Boot có hướng dẫn đưa Git information vào JAR; yêu cầu thư viện và môi trường build cần được kiểm tra theo tài liệu hiện hành. [Tài liệu Java build artifacts](https://docs.datadoghq.com/source_code/service-mapping/java/)

Nếu ứng dụng dùng OpenTelemetry SDK, Datadog hướng dẫn đặt resource attributes `vcs.repository.url.full` và `vcs.ref.head.revision`. Không giả định biến của Datadog SDK tự được mọi OpenTelemetry SDK đọc. [Tài liệu Git information với OpenTelemetry SDKs](https://docs.datadoghq.com/source_code/service-mapping/opentelemetry/)

Một cấu hình metadata đúng giúp tìm code, nhưng giá trị metadata vẫn là một lời khẳng định cần kiểm tra. Nếu pipeline gắn SHA sai, một code link mở được vẫn có thể dẫn tới revision không phải artifact đang chạy.

## 6. Đồng bộ repository và xác minh code link

Nhiều khả năng liên quan source code cần SCM provider integration cùng Git information phù hợp. Datadog cung cấp hướng dẫn cho các provider và đường upload metadata cho trường hợp tương ứng. [Tài liệu Source Code Management Providers](https://docs.datadoghq.com/source_code/source-code-management/)

Một checklist thiết lập lab nên kiểm tra:

1. Repository ứng dụng đúng và integration có phạm vi/quyền cần thiết.
2. Artifact có Git metadata của revision đã build.
3. Runtime telemetry hiển thị repository, commit và version đúng.
4. Code link mở đúng file/revision cho một event đã biết.
5. Đường dẫn và symbols/source maps được chuẩn bị nếu sản phẩm/ngôn ngữ yêu cầu.

Code snippets/context links giúp đi từ stack frame hoặc dữ liệu Datadog tới code tương ứng; điều kiện sử dụng khác nhau theo sản phẩm. [Tài liệu Code Snippets and Context Links](https://docs.datadoghq.com/source_code/snippets-and-links/)

Không suy ra chỉ thêm repository URL vào Catalog là mọi stack trace đã resolve được source. Repository metadata, artifact tagging và source context là các phần liên quan nhưng cần xác minh riêng.

Repository URL không nên chứa credential. Khi đồng bộ hoặc chia sẻ dữ liệu, giữ quyền xem code, telemetry và tài liệu theo chính sách tổ chức; một người xem dashboard chưa chắc có quyền xem repository.

## 7. Giữ riêng các mốc triển khai và quan sát

Trong một rollout, có nhiều mốc:

| Mốc | Ý nghĩa |
|---|---|
| Build hoàn tất | Artifact đã sẵn sàng theo kết quả CI |
| Deploy bắt đầu | Công cụ bắt đầu áp dụng thay đổi |
| Instance sẵn sàng | Một phần runtime đạt điều kiện readiness |
| Traffic bắt đầu | Version mới thực sự nhận request |
| First telemetry seen | Nguồn quan sát nhận dữ liệu đầu tiên của version |
| Rollout kết thúc | Công cụ hoàn tất phạm vi theo định nghĩa |
| Impact bắt đầu/kết thúc | Tác động nghiệp vụ được xác minh |

Một bản mới có thể được deploy trước nhưng chưa có traffic; first trace có thể muộn vì ít request hoặc pipeline thu thập. Không dùng first trace thay cho deploy start nếu chưa có định nghĩa cho phép.

Datadog Deployment Tracking hiển thị thời điểm traces của version được thấy đầu/cuối. Đó là mốc quan sát, cần đối chiếu với nguồn deploy khi dựng timeline. [Tài liệu Versions deployed](https://docs.datadoghq.com/tracing/services/deployment_tracking/#versions-deployed)

Ví dụ tự dựng:

```text
09:00 +07:00 — Deploy bắt đầu.
09:02 — Instance mới sẵn sàng.
09:05 — Bắt đầu canary traffic.
09:06 — Thấy trace đầu tiên của release-lab-b.
09:12 — Công cụ hoàn tất bước rollout đã chọn.
```

Không viết “lỗi bắt đầu 09:06 do deploy lúc 09:06” chỉ vì biểu đồ đầu tiên có dữ liệu ở đó. Ghi ngày, timezone, độ chính xác nguồn và cửa sổ quan sát đủ để người đọc hiểu thứ tự.
## 8. So sánh version trên APM Service

Với `version` được báo đúng, APM Service có thể xem requests/errors theo version và mở trang so sánh hai version. Trang này hỗ trợ so sánh error types và endpoint về requests, latency, errors. [Tài liệu Deployment comparison](https://docs.datadoghq.com/tracing/services/deployment_tracking/#deployment-comparison)

Trình tự đọc trong môi trường đã có dữ liệu:

1. Chọn đúng service và environment.
2. Chọn khoảng thời gian có version cần xem.
3. Xác nhận version nào đang nhận traffic, ở phạm vi nào.
4. Mở so sánh version và kiểm tra baseline được chọn.
5. Đi sâu endpoint quan trọng, số request, error rate và latency.
6. Mở traces/logs liên quan để kiểm tra cơ chế.
7. Đối chiếu release ledger để đi về artifact và commit.

Tên, bố trí UI và dữ liệu khả dụng có thể khác theo cấu hình. Không cần tạo monitor hoặc chạy deployment để thực hiện bài tập đọc.

Query APM minh họa, khi các tag tồn tại:

```text
service:checkout-lab env:prod version:release-lab-b
```

Nếu thêm region hoặc resource, dùng field/tag thực tế ở event đã biết thay vì đoán. Logs Explorer và APM không nhất thiết dùng cùng đường dẫn cho mọi thuộc tính.

Một distributed trace có nhiều service cần được đọc theo span liên quan. Khi kiểm tra checkout version B, không tự lọc mọi dependency cũng phải có version B; mỗi service có release riêng.

## 9. Đừng để canary bị che trong số tổng

Dữ liệu lab cùng cửa sổ, cùng endpoint và phạm vi đã chọn:

| Version | Request đã ghi nhận | Error | Error rate |
|---|---:|---:|---:|
| `release-lab-a` | 4.500 | 45 | 1% |
| `release-lab-b` | 200 | 20 | 10% |
| Tổng | 4.700 | 65 | khoảng 1,38% |

Error rate toàn tập khoảng 1,38% có thể trông không lớn trong khi version canary có 10% lỗi trong mẫu quan sát. Ngược lại, số error tuyệt đối 45 ở bản A lớn hơn 20 ở B không có nghĩa A kém hơn.

Mỗi tỷ lệ cần tử và mẫu cùng tập:

```text
Error rate B = error của B / request của B
            = 20 / 200 = 10%
```

Không lấy errors của B chia tổng requests cả A và B để gọi đó là error rate của B.

Cần kiểm tra tính tương đồng:

- Canary có nhận cùng loại endpoint, tenant và traffic không?
- Region, hạ tầng, feature flag hoặc cấu hình có khác không?
- Có warm-up hoặc cache lạnh ở tập mới không?
- Cách đo error có nhất quán, có loại request nào bị bỏ sót không?
- Số mẫu và cửa sổ đủ để trả lời câu hỏi chưa?

Một canary nhận toàn request khó có thể có tỷ lệ tổng cao hơn dù cùng mã. Một canary ít traffic có thể chưa gặp lỗi hiếm. So sánh version là bằng chứng quan sát, không tự là phép thử ngẫu nhiên.

Nếu 0 error trên 3 request, chỉ ghi kết quả quan sát đó. Không biến thành “không có rủi ro” hoặc xác nhận mọi luồng nghiệp vụ đều tốt.

## 10. Định nghĩa hồi quy theo chức năng và tín hiệu

Trong bài này, hồi quy production là sự suy giảm so với hành vi kỳ vọng hoặc baseline phù hợp sau một thay đổi cần điều tra. Nó có thể biểu hiện qua lỗi mới, error rate tăng, latency tăng, tiêu tốn tài nguyên hoặc sai kết quả nghiệp vụ.

Một contract tự dựng:

```text
Chức năng: tạo và xác nhận đơn hàng.
Phạm vi: checkout-lab, prod, region lab-a, endpoint đã xác định.
Baseline: cohort version A trong điều kiện so sánh đã ghi.
Tín hiệu: requests, error rate, latency và kết quả nghiệp vụ.
Cửa sổ: đủ quan sát cả rollout và phản hồi sau thay đổi.
Giới hạn: sampling/coverage, nhóm người dùng chưa kiểm tra.
```

Contract không đặt một ngưỡng chung áp dụng cho mọi hệ thống. Mức thay đổi đáng quan tâm cần theo tác động và chính sách của nhóm.

Khi đọc latency:

- So sánh cùng endpoint và loại request trước khi nhìn toàn service.
- Xem distribution/percentile với số mẫu và khoảng thời gian.
- Không cộng p95 của dependency để tạo p95 của toàn request.
- Không coi mean giảm là mọi người dùng nhanh hơn.
- Kiểm tra request lỗi nhanh có làm latency tổng trông tốt hơn không.

Nếu backend trả lỗi sớm thay vì chờ lâu, latency có thể giảm trong khi trải nghiệm xấu hơn. Nếu chỉ nhìn request thành công, cũng cần ghi bộ lọc đó để tránh bỏ phần tác động.

Không cộng số request từ các service trong cùng distributed trace thành số thao tác người dùng. Để đánh giá đơn hàng hoặc giao dịch, dùng nguồn nghiệp vụ phù hợp và cách đếm đã thống nhất.

## 11. Đi từ tín hiệu hồi quy tới code bằng bằng chứng

Một đường điều tra có thể bắt đầu từ error rate của version, rồi tới trace, log, source context và danh sách thay đổi.

Ví dụ tự dựng:

```text
Quan sát:
Version B có nhiều timeout trên endpoint tạo đơn trong scope lab.

Trace:
Một nhóm request dành nhiều thời gian chờ connection.

Log:
Có giá trị cấu hình hiệu lực và thông báo chờ phù hợp.

Source / thay đổi:
Artifact B gắn COMMIT-LAB-B; diff cần xem xét có thay đổi đường cấu hình liên quan.

Giả thuyết:
Thay đổi cấu hình/logic có thể làm tăng chờ trong điều kiện tải đã thấy.
```

Mỗi dòng cần nguồn và giới hạn. Diff chứa một dòng có vẻ liên quan chưa chứng minh dòng đó gây mọi timeout. Một span dependency dài cũng chưa chứng minh thời gian thực thi ở dependency là phần chậm.

Các câu hỏi giúp kiểm tra:

1. Metadata commit có đúng artifact đang nhận request không?
2. Thay đổi nghi ngờ có thực sự được áp dụng ở tập lỗi không?
3. Cơ chế dự đoán có hiện diện trong trace/log/metric không?
4. Cohort không chịu thay đổi có hành vi gì?
5. Có nguyên nhân chung như tải hoặc dependency khác không?
6. Cần thêm nguồn nào để bác bỏ hoặc củng cố giả thuyết?

Ghi rõ phần quan sát, phần suy luận và phần chưa biết. Không để một code link tự động biến tương quan thành quan hệ nhân quả.

Khi một release chứa nhiều commit, đừng chỉ xem head commit. Cần hiểu tập thay đổi từ version trước tới version đang chạy, gồm dependency, build configuration và mã có liên quan.

## 12. Cấu hình, feature flag và dữ liệu có thể đổi mà version không đổi

Version thường nhận diện mã ứng dụng, nhưng hành vi còn phụ thuộc nhiều điều kiện khác.

Ví dụ lab:

| Mã chạy | Thay đổi khác | Điều cần ghi |
|---|---|---|
| A không đổi | Flag bật một nhánh chức năng | Đối tượng nhận flag và thời điểm có hiệu lực |
| B mới | Cấu hình pool khác giữa hai region | Giá trị runtime và nguồn cấu hình |
| C không đổi | Dependency bên ngoài suy giảm | Mốc, phạm vi và request liên quan |
| D không đổi | Dữ liệu đầu vào có phân bố mới | Loại workload và bằng chứng được phép dùng |
| Cùng commit | Dependency/build image khác | Artifact cụ thể và môi trường build |

Không tự tạo một version mới cho mọi thay đổi config nếu tổ chức có quy ước khác. Cần một cách ghi nhận thay đổi phù hợp và liên kết với runtime để điều tra; không gắn tất cả ngữ cảnh vào một chuỗi version khó quản lý.

Với feature flag, “đã deploy code” và “người dùng bắt đầu đi qua nhánh mới” là hai mốc khác. Cần giữ mức rollout của flag để tránh quy sai thời điểm bắt đầu tác động.

Với migration, dữ liệu hoặc thay đổi schema, rollback mã có thể không đảo được toàn bộ trạng thái. Hồ sơ cần thể hiện side effect và khả năng tương thích trước khi quyết định giảm thiểu.

Nếu version không thay mà lỗi tăng, vẫn cần điều tra. Không có một deployment mới được quan sát không chứng minh hệ thống không có thay đổi.

## 13. Hiểu đúng tín hiệu lỗi mới và regression trong Error Tracking

Deployment Tracking so sánh error types đã quan sát; một loại không thấy ở version trước không tự chứng minh version sau đã giới thiệu nó. Lỗi hiếm có thể chưa xuất hiện trong mẫu trước. [Tài liệu Error comparison](https://docs.datadoghq.com/tracing/services/deployment_tracking/#error-comparison)

Trong Error Tracking, Regression Detection có nghĩa cụ thể: issue đã Resolved xuất hiện lại ở version mới theo điều kiện tài liệu; nếu không có version, lỗi xuất hiện lại sau khi resolved cũng có thể được gắn Regression. Issue chuyển về For Review. [Tài liệu Regression Detection](https://docs.datadoghq.com/error_tracking/regression_detection/)

Vì vậy cần phân biệt:

| Cụm từ | Ý nghĩa trong điều tra |
|---|---|
| Error type mới quan sát | Chưa thấy trong baseline đã chọn |
| Error Tracking Regression | Issue đáp ứng cơ chế trạng thái/version của sản phẩm |
| Hồi quy hiệu năng | Latency hoặc tài nguyên suy giảm theo định nghĩa phân tích |
| Hồi quy nghiệp vụ | Kết quả chức năng xấu đi theo bằng chứng nghiệp vụ |
| Commit gây nguyên nhân | Kết luận cần cơ chế và dữ liệu hỗ trợ |

Một nhãn Regression không tự trả lời commit cụ thể nào trong release gây lỗi. Một latency tăng cũng không cần có exception được Error Tracking nhóm lại mới đáng điều tra.

Khi xác nhận fix, kiểm tra version, traffic và cửa sổ sau sửa. “Không thấy lại error” có thể do luồng đó chưa được gọi hoặc dữ liệu chưa tới, không nhất thiết lỗi đã hết.

Giữ identity của issue, trạng thái và version liên quan trong hồ sơ để nhóm không mở nhiều ticket cho cùng lịch sử mà mất ngữ cảnh.

## 14. Watchdog giúp phát hiện deployment cần chú ý

Automatic Faulty Deployment Detection của Watchdog so sánh version mới với version trước để tìm loại lỗi mới hoặc mức error rate tăng. Kết quả có thể xuất hiện ở APM Service/resource và dưới dạng event. [Tài liệu Automatic Faulty Deployment Detection](https://docs.datadoghq.com/watchdog/faulty_deployment_detection/)

Đây là tín hiệu hỗ trợ ưu tiên điều tra, cần đọc cùng impact, scope và bằng chứng runtime. Không coi một banner là mệnh lệnh tự rollback nếu chưa có chính sách và quyền tương ứng.

Tài liệu nêu một số lý do deployment có lỗi nhưng không bị gắn cờ: baseline gần đây chưa đủ, lỗi không mới, ít/tạm thời hoặc error rate không tăng đáng kể so với trước. Không có cờ không tự chứng minh release an toàn. [Tài liệu giới hạn gắn cờ faulty deployment](https://docs.datadoghq.com/watchdog/faulty_deployment_detection/#why-did-a-new-deployment-not-get-flagged-as-faulty-despite-having-errors)

Có thể theo dõi event bằng monitor với điều kiện được cấu hình, chẳng hạn tìm `tags:deployment_analysis`. Bài chỉ nêu đường dùng; không tạo monitor hoặc gửi notification.

Một lỗi chức năng không tạo error telemetry, một latency regression hoặc một thay đổi dữ liệu âm thầm có thể cần tín hiệu khác. Chọn phép kiểm tra theo chức năng quan trọng, không chỉ dựa vào khả năng tự phát hiện exception.

Tự động phát hiện giúp giảm thời gian tìm manh mối; việc xác minh chuỗi commit–artifact–runtime và nguyên nhân vẫn cần dữ liệu đúng.
## 15. Phân biệt APM Deployment Tracking, CD Visibility và DORA

Các khả năng liên quan deployment trả lời những câu hỏi khác nhau:

| Khả năng | Câu hỏi chính |
|---|---|
| APM Deployment Tracking | Version nào có hoạt động và hành vi gì trong telemetry service? |
| CD Visibility | Một deployment được thực thi thế nào, đưa thay đổi nào vào môi trường? |
| DORA Metrics | Hiệu quả giao phần mềm theo các event và quy tắc đo được cấu hình ra sao? |
| CI Visibility | Pipeline/job nào build, test hoặc thực hiện công việc liên quan? |
| Source Code Integration | Dữ liệu có thể liên kết tới repository/commit/file nào? |

Không gửi cùng một mẩu JSON vào mọi sản phẩm rồi kỳ vọng tạo đủ cả năm loại liên kết. Mỗi nguồn có schema, thiết lập và phạm vi riêng.

Tài liệu hiện hành ghi CD Visibility ở Preview, chỉ cho tổ chức đã tham gia. Code Changes Detection của CD cần service/environment, repository và commit; với nhiều service trong repository, cần định nghĩa source paths phù hợp để xác định thay đổi liên quan. [Tài liệu Code Changes Detection](https://docs.datadoghq.com/continuous_delivery/features/code_changes_detection/)

Tập code changes được phát hiện hỗ trợ khoanh vùng, không phải kết luận mọi commit trong danh sách đã gây tác động. Kiểm tra deployment trước nào đang được dùng làm mốc, phạm vi service và lịch sử Git liên quan.

DORA có thể lấy deployment từ APM Deployment Tracking hoặc API/CLI khi được chọn và cấu hình. Git metadata cùng đồng bộ repository cần thiết cho các phép nối và change lead time tương ứng. [Tài liệu DORA deployment data sources](https://docs.datadoghq.com/delivery_performance/dora_metrics/setup/)

Một event nói deploy hoàn tất không tự là bằng chứng ứng dụng không có lỗi. Một version mới xuất hiện ở APM cũng không tự cung cấp chính xác tất cả thời gian của công cụ deploy.

Trong mô hình lab, chọn nguồn chính cho từng câu hỏi và lưu liên hệ giữa chúng. Nếu tổ chức đã có cách quản lý deployment event, tránh tạo thêm một nguồn trùng lặp mà chưa thống nhất định nghĩa và đơn vị đếm.

## 16. Giảm thiểu theo tác động và xác minh riêng với kết luận nguyên nhân

Khi một hồi quy đang gây tác động, nhóm có thể cần giảm phạm vi rollout, dừng mở rộng, đổi cấu hình, tắt flag hoặc rollback theo quy trình. Quyết định cần dựa trên rủi ro và quyền hiện có; bài không chạy các thao tác đó.

Một hồ sơ quyết định tự dựng:

```text
Tác động đã xác nhận:
Version B có error rate tăng trên endpoint tạo đơn ở scope lab.

Phần chưa biết:
Cơ chế chính xác; khả năng ảnh hưởng ngoài cohort đã kiểm tra.

Lựa chọn giảm thiểu:
Các phương án được người có trách nhiệm đánh giá theo runbook.

Điều cần kiểm tra:
Khả năng quay lại artifact/cấu hình cũ, tương thích dữ liệu,
các side effect đã xảy ra, dependency và phần cần đối chiếu.

Bằng chứng sau hành động:
Version/traffic thực tế, errors/latency, kiểm tra chức năng và trạng thái nghiệp vụ.
```

Không coi rollback mã là đảo ngược được migration, dữ liệu hoặc tác dụng phụ bên ngoài. Nếu artifact cũ không tương thích trạng thái mới, phương án phải được đánh giá trước khi hành động.

Sau giảm thiểu, xác minh từng phần:

1. Lệnh hoặc công cụ báo kết quả gì?
2. Runtime thực sự đang chạy version nào ở phạm vi nào?
3. Traffic có còn đi vào cohort lỗi không?
4. Tín hiệu kỹ thuật đã cải thiện trong cửa sổ phù hợp chưa?
5. Tác động nghiệp vụ và công việc đối chiếu đã kết thúc chưa?

Rollback cùng lúc với giảm traffic và tăng tài nguyên có thể giúp khôi phục nhưng khó tách hiệu quả từng việc. Ghi “cải thiện sau nhóm biện pháp” nếu bằng chứng chỉ hỗ trợ mức đó.

Nguyên nhân cần được tiếp tục phân tích sau khi ổn định. Không tái tạo lỗi trên production chỉ để làm bằng chứng mạnh hơn cho một bản postmortem.

Một release bị nghi ngờ có thể chỉ là một yếu tố trong chuỗi: config mới, tải cao và retry cùng tương tác. Hành động cải thiện nên gắn với các yếu tố được xác minh, không chỉ đổi quy trình phê duyệt commit.

## 17. Bài thực hành: lần theo một canary có lỗi

Bài thực hành có thể làm hoàn toàn bằng bảng và bản nháp. Các mốc dùng ngày 2026-11-29, timezone +07:00.

### 17.1. Hồ sơ build và rollout

```text
Repository: checkout-lab
Version A: release-lab-a, artifact ARTIFACT-LAB-201, commit COMMIT-LAB-A
Version B: release-lab-b, artifact ARTIFACT-LAB-202, commit COMMIT-LAB-B

08:40 — CI build/test ARTIFACT-LAB-202 hoàn tất theo cấu hình lab.
09:00 — DEPLOY-LAB-08 bắt đầu ở prod, region lab-a.
09:02 — Tập instance mới đạt readiness.
09:05 — Canary bắt đầu nhận traffic.
09:06 — Quan sát trace đầu tiên của version B.
```

Nhiệm vụ đầu: giải thích mỗi nguồn chứng minh được điều gì. Đặc biệt, CI success 08:40 không chứng minh B đã phục vụ trước 09:05; trace đầu 09:06 cũng không chứng minh deploy bắt đầu lúc đó.

Kiểm tra ba nối quan trọng: commit của artifact, artifact của deployment và version trong telemetry. Nếu một nối chưa có bằng chứng, ghi thiếu thay vì tự suy từ tên.

### 17.2. Đọc số liệu production theo cohort

Cửa sổ 09:05–09:10, cùng endpoint và bộ lọc đã xác định:

```text
A: 4.500 request, 45 error.
B: 200 request, 20 error.
Cả hai: 4.700 request, 65 error.
```

Tính 1%, 10% và khoảng 1,38% như phần trước. Giải thích vì sao tổng toàn service có thể che vấn đề ở canary.

Dữ kiện bổ sung:

```text
B chủ yếu nhận một nhóm người dùng được chọn.
Tập đó có tỷ lệ đường đi thanh toán cao hơn A.
Chưa có số người dùng duy nhất hoặc trạng thái giao dịch đầy đủ.
```

Không kết luận version B làm mọi người dùng lỗi 10%. Đề xuất so sánh cùng đường đi và nhóm phù hợp; giữ rõ request khác người dùng/giao dịch.

### 17.3. Kiểm tra source context

Một trace của B có:

```text
service: checkout-lab
env: prod
version: release-lab-b
Git metadata: COMMIT-LAB-B trong repository checkout-lab
Triệu chứng: thời gian chờ connection cao ở đường đi đang điều tra
```

Giả sử code link mở tới đúng revision theo hồ sơ build. Người học cần nêu điều đó giúp khoanh vùng mã nhưng chưa chứng minh một dòng cụ thể gây lỗi.

Nếu Git metadata lại chỉ `COMMIT-LAB-A`, tạm thời coi chuỗi định danh có mâu thuẫn. Kiểm tra cách embed/inject metadata, artifact và job deploy trước khi dùng link để kết luận.

Không sửa tag chỉ để làm nó giống release ledger nếu chưa biết nguồn nào sai. Mục tiêu là xác định artifact thật và cơ chế báo dữ liệu.

### 17.4. Đưa config và flag vào giả thuyết

Thông tin thêm:

```text
Canary B có một giá trị pool khác.
Một feature flag cũng đang bật cho một phần cohort.
Chưa xác minh phần nào quyết định thời gian chờ.
```

Viết ít nhất hai giả thuyết:

- Giá trị pool góp phần tăng chờ trong điều kiện tải liên quan.
- Đường đi do flag thay đổi làm workload khác hoặc gọi dependency khác.

Với mỗi giả thuyết, chỉ ra dữ liệu có thể củng cố và dữ liệu có thể làm nó yếu đi. Không chọn B là nguyên nhân chỉ vì cả hai thay đổi đều xảy ra gần deployment.

### 17.5. Xác minh sau giảm thiểu mô phỏng

Giả sử nhóm được phép giảm canary traffic và áp dụng phương án giảm thiểu đã đánh giá. Sau đó cần đọc:

```text
Phân bố version/traffic:
Các instance nào còn B và có còn request tới đó không?

Tín hiệu:
Errors, latency, các endpoint và cửa sổ sau hành động.

Nghiệp vụ:
Giao dịch bị timeout trước đó có cần đối chiếu không?

Bằng chứng:
Mốc và kết quả của mỗi nguồn; giới hạn chưa bao phủ.
```

Nếu B không còn nhận request và không có error mới, chưa thể kết luận code B đã được sửa. Có thể mới chỉ loại traffic khỏi đường lỗi.

Nếu lỗi giảm sau nhiều biện pháp, ghi giới hạn của kết luận. Bản bàn giao cần phân biệt kết quả khôi phục, giả thuyết nguyên nhân và việc cải thiện tiếp theo.

### 17.6. Sản phẩm bài thực hành

Soạn một hồ sơ gồm release ledger, timeline, bảng so sánh cohort, một trace/source link mẫu, giả thuyết và điều kiện xác minh phục hồi. Mọi định danh vẫn là dữ liệu lab.

Người đọc mới phải biết revision nào gắn với artifact, deployment nào đưa nó tới scope nào, bằng chứng nào cho thấy suy giảm và phần kết luận nào còn chưa đủ dữ liệu.

## 18. Điều tra khi chuỗi liên kết bị đứt

| Hiện tượng | Hướng kiểm tra |
|---|---|
| Không thấy version mới trong APM | Có traffic và trace không, tag thực tế, service/env, cửa sổ, pipeline thu thập |
| Version có nhưng không có Git context | Artifact/runtime có metadata đúng, SDK và thiết lập có hỗ trợ không |
| Code link mở sai revision | SHA nguồn, repository ứng dụng, build/deploy checkout và cách inject |
| Nhiều artifact cùng một version | Quy ước version và việc tái dùng nhãn |
| Deployment báo xong nhưng runtime còn bản cũ | Phạm vi rollout, instance chưa đổi, traffic và trạng thái nguồn |
| Lỗi không giảm sau rollback | Runtime/traffic thực, config/flag, dữ liệu hoặc dependency còn ảnh hưởng |
| Không thấy error type cũ ở bản mới | Traffic, sampling, cửa sổ và khả năng lỗi hiếm |
| Tỷ lệ tổng khác tỷ lệ cohort | Mẫu số, endpoint, workload và phân bố traffic |
| CD không hiển thị code changes | Nguồn event, service/env/Git info, sync và source paths |
| Watchdog không gắn cờ dù có lỗi | Phạm vi tính năng, baseline và bằng chứng khác cần xem |
| Request lỗi không có trace mẫu | Coverage/retention/sampling; dùng nguồn phù hợp thay thế |

Bảng là hướng điều tra, không bảo đảm mỗi hiện tượng chỉ có một nguyên nhân hoặc mọi nguồn đều khả dụng.

Một kiểm tra pilot nên dùng release đã biết, artifact đã biết và một runtime event cụ thể. Từ đó xác nhận tới repository/commit rồi đi ngược lại từ deployment ledger.

Giữ rõ phạm vi quyền: metadata hợp lệ không đồng nghĩa mọi người đều được đọc source hoặc logs. Nếu người điều tra thiếu quyền, ghi đầu mối cung cấp bằng chứng theo quy trình, không sao chép dữ liệu nhạy cảm vào một nơi mở rộng hơn.

Telemetry theo version có thể tăng số nhóm dữ liệu; đừng thêm request ID, tenant ID hoặc nhiều chiều thay đổi liên tục thành metric tags chỉ để tạo liên kết. Chọn logs/traces hoặc nơi lưu phù hợp với nhu cầu và giới hạn chi phí.

Một release không có dữ liệu đầy đủ nên được báo là “chưa xác minh đủ”, không tự coi là khỏe. Cải thiện khả năng quan sát là một phần công việc giao phần mềm, cần owner và điều kiện chấp nhận cụ thể.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu phù hợp |
|---|---|
| Commit mới nhất trong repository là mã production | Truy ngược artifact/runtime tới revision thực |
| CI pass là deploy thành công và production khỏe | Xác minh deployment và tín hiệu runtime riêng |
| Version bằng deployment ID trong mọi hệ thống | Giữ riêng identity mã và lần áp dụng |
| Nhãn `latest` đủ cho so sánh nhiều nội dung | Dùng định danh có thể truy vết artifact cụ thể |
| First trace là thời điểm deploy bắt đầu | Phân biệt mốc quan sát với mốc công cụ triển khai |
| Tổng errors lớn hơn nghĩa version kém hơn | So error rate trên mẫu số và cohort phù hợp |
| Canary có ít lỗi tuyệt đối nên không đáng chú ý | Đọc tỷ lệ, traffic và hậu quả |
| Một type lỗi mới quan sát chứng minh do version mới | Kiểm tra baseline, lỗi hiếm, scope và cơ chế |
| Mọi hồi quy đều là nhãn Regression của Error Tracking | Phân biệt semantics sản phẩm với hồi quy hiệu năng/nghiệp vụ |
| Code link hoạt động chứng minh metadata đúng | Đối chiếu với artifact và revision build |
| Watchdog không báo nghĩa release không có vấn đề | Kiểm tra tín hiệu và phạm vi không được cơ chế đó xác nhận |
| Rollback xong hết lỗi chứng minh một nguyên nhân duy nhất | Ghi các thay đổi cùng lúc và phần còn chưa tách được |
| Version không đổi nghĩa không có thay đổi | Xem config, flag, dependency, dữ liệu và hạ tầng |
| Một tag version áp dụng cho mọi service trong trace | Đọc ngữ cảnh từng service/span |
| Không còn traffic tới B nghĩa B đã được sửa | Phân biệt giảm tác động với sửa code và xác minh fix |

Khi số liệu hoặc identity mâu thuẫn, kiểm tra nguồn trước khi tăng độ chắc chắn của câu kết luận. Một chuỗi link đầy đủ về mặt giao diện vẫn cần đúng ý nghĩa.

## 20. Mẫu bàn giao và tiêu chí hoàn thành

Mẫu tự dựng để điền:

```text
Service / environment / region / chức năng:
Repository:
Commit thực của artifact:
CI execution và kết quả:
Artifact và định danh có thể truy vết:
Version runtime:
Deployment ID / nguồn / phạm vi:

Deploy start / finish:
Readiness / traffic start:
First/last telemetry seen:
Impact start / end:
Ngày, timezone và độ chính xác:

Tags runtime đã xác minh:
Git metadata và code context đã xác minh:
Cấu hình / flag / dependency / dữ liệu đổi cùng kỳ:

Baseline và cohort so sánh:
Requests / errors / đơn vị / mẫu số:
Latency và scope:
Bằng chứng traces / logs / metrics / nghiệp vụ:
Nhận định quan sát:
Giả thuyết, bằng chứng ủng hộ/phản bác:
Giới hạn và phần chưa biết:

Quyết định giảm thiểu theo quy trình:
Kết quả runtime / traffic sau hành động:
Bằng chứng phục hồi chức năng:
Công việc đối chiếu còn lại:
Action cải thiện, owner và điều kiện xác minh:
```

Người học hoàn thành bài khi có thể nối commit, artifact, deployment và version production bằng bằng chứng, rồi so sánh hành vi đúng scope. Với canary lab, cần giải thích mẫu số, giới hạn cohort, sự khác nhau giữa mốc deploy và quan sát, đồng thời tránh coi một nhãn lỗi hoặc thời điểm gần nhau là kết luận nhân quả.

Một chuỗi truy vết tốt giúp nhóm tìm đúng thay đổi để điều tra và xác minh giảm thiểu nhanh hơn. Giữ định danh nhất quán, mốc thời gian rõ và kết luận đúng mức bằng chứng để dữ liệu production hỗ trợ quyết định giao phần mềm.
