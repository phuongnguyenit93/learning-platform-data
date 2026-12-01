# Thiết lập quota, giới hạn chi phí và danh mục dịch vụ được phép sử dụng

Trong một tổ chức có nhiều nhóm phát triển, các team cùng sử dụng hạ tầng, dịch vụ nền tảng và ngân sách chung. Một nhóm có thể cần database, object storage, cluster, pipeline runner hoặc môi trường preview; nhóm khác cần queue, registry hay dịch vụ quan sát. Nếu mọi nhóm tự do tạo tài nguyên mà không có giới hạn và quy tắc chung, chi phí có thể tăng ngoài dự kiến, năng lực dùng chung bị chiếm dụng và những dịch vụ chưa đáp ứng tiêu chuẩn bảo mật vẫn được đưa vào sử dụng.

Internal Developer Platform (IDP) cần cung cấp một mô hình quản trị đa nhóm để mỗi team tự phục vụ trong phạm vi được cấp. Mô hình này kết hợp quota, ngân sách, danh mục dịch vụ được phép sử dụng và workflow kiểm tra trước khi provisioning. Người dùng nhìn thấy những lựa chọn phù hợp với tổ chức, biết giới hạn còn lại và hiểu lý do khi một yêu cầu bị từ chối hoặc cần phê duyệt.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, quota kiểm soát mức tài nguyên hoặc mức sử dụng được phân bổ; budget kiểm soát chi phí; service allowlist xác định dịch vụ hoặc cấu hình nào được phép sử dụng. Ba cơ chế bổ sung cho nhau nhưng không thay thế nhau. Bài học này trình bày cách thiết kế chính sách theo cấp tổ chức, business unit, team và service, cách áp dụng policy vào self-service workflow và cách vận hành ngoại lệ có kiểm soát.

## 1. Vì sao cần chính sách đa nhóm?

Khi IDP phục vụ nhiều team, nền tảng phải cân bằng quyền tự chủ của nhóm với giới hạn về chi phí, bảo mật, năng lực và trách nhiệm vận hành.

Nếu không có chính sách thống nhất, thường xuất hiện các vấn đề:

- **Tài nguyên tăng không kiểm soát:** team tạo nhiều database, cluster hoặc môi trường thử nghiệm mà không có hạn mức.
- **Chi phí không rõ owner:** tài nguyên thiếu tag hoặc service ID nên không thể quy chi phí về nhóm chịu trách nhiệm.
- **Dùng dịch vụ không được hỗ trợ:** nhóm tự chọn region, loại database hoặc dịch vụ SaaS chưa được bảo mật và vận hành phê duyệt.
- **Tranh chấp năng lực:** một nhóm tiêu thụ phần lớn worker, IP, storage hoặc quota của provider.
- **Ngoại lệ trở thành mặc định:** yêu cầu vượt quota được xử lý thủ công nhưng không có thời hạn hoặc owner rà soát.
- **Từ chối khó giải thích:** portal chỉ báo “request failed” mà không cho biết quota, budget hay policy nào đã chặn.
- **Không dự báo được chi phí:** nhóm chỉ biết tổng chi phí sau khi hóa đơn đã phát sinh.

Chính sách đa nhóm giúp xác định trước những lựa chọn được phép, mức tiêu thụ được cấp, cách tính chi phí và người có thẩm quyền thay đổi giới hạn. IDP có thể thực thi các quy tắc đó ngay trong portal, API, template và workflow provisioning.

## 2. Phân biệt quota, budget và service allowlist

Ba khái niệm này thường được đặt cạnh nhau nhưng giải quyết các câu hỏi khác nhau.

| Cơ chế | Câu hỏi | Ví dụ |
|---|---|---|
| Quota | Team được sử dụng tối đa bao nhiêu tài nguyên hoặc đơn vị sử dụng? | Tối đa 10 database development hoặc 500 GiB storage |
| Budget | Team được phép phát sinh bao nhiêu chi phí trong một chu kỳ? | Ngân sách cloud tháng là 8.000 đơn vị tiền |
| Service allowlist | Team được phép chọn dịch vụ, loại cấu hình hoặc provider nào? | Chỉ được tạo database từ các engine và version đã được duyệt |

Một team có thể còn quota database nhưng đã chạm budget; khi đó yêu cầu tạo thêm database có thể bị giữ lại hoặc cần approval. Team cũng có thể còn budget và quota nhưng yêu cầu dùng một engine chưa được phép; service allowlist vẫn phải từ chối.

Ngoài ba cơ chế này, hệ thống có thể dùng rate limit và concurrency limit để kiểm soát tốc độ hoặc số tác vụ đang chạy. Rate limit không phải quota tài nguyên; concurrency limit không phải budget. Nên đặt tên và giải thích riêng để người dùng hiểu điều kiện nào đang áp dụng.

## 3. Thiết kế phạm vi chính sách theo cấp bậc

Chính sách thường được phân cấp để tổ chức có thể đặt ranh giới chung và phân bổ quyền tự chủ cho từng đơn vị.

Một mô hình minh họa:

```text
Organization
  ├── Business Unit: Finance
  │     ├── Team: Invoicing
  │     │     ├── Service: invoice-api
  │     │     └── Service: invoice-worker
  │     └── Team: Payments
  └── Business Unit: Product
        ├── Team: Identity
        └── Team: Catalog
```

Mỗi cấp có thể đặt giới hạn:

| Cấp | Trách nhiệm chính | Ví dụ chính sách |
|---|---|---|
| Organization | Ranh giới tổng thể, provider, tiêu chuẩn bảo mật và ngân sách tổng | Không dùng region chưa được phê duyệt; tổng cloud spend không vượt ngân sách năm |
| Business unit | Phân bổ ngân sách và năng lực cho các team trực thuộc | Finance được phân bổ 30.000 đơn vị tiền mỗi tháng |
| Team | Quản lý mức sử dụng giữa các service của nhóm | Team Invoicing có tối đa 20 database và 2 cluster non-production |
| Service | Kiểm soát tài nguyên theo nhu cầu và mức quan trọng của dịch vụ | `invoice-api` có tối đa 3 database và 2 TiB storage |
| Environment | Phân biệt mức cho development, staging và production | Production cần backup và cấu hình HA; preview có TTL tối đa |

### 3.1. Quy tắc kế thừa

Giới hạn ở cấp con không được vượt ranh giới của cấp cha nếu không có một quyết định phân bổ hoặc ngoại lệ hợp lệ. Nếu tổ chức cấp 100 đơn vị tài nguyên cho business unit, business unit không thể cấp tổng 120 đơn vị cho các team.

Khi có nhiều policy cùng áp dụng, cần xác định quy tắc kết hợp rõ ràng. Một cách phổ biến là mọi giới hạn cứng đều phải đạt; mức hiệu lực là phần còn lại nhỏ nhất trong các phạm vi liên quan. Allowlist cũng cần kết hợp theo nguyên tắc giao nhau: dịch vụ phải được tổ chức cho phép và không bị policy hẹp hơn của team hoặc environment cấm.

### 3.2. Phân bổ khác với giới hạn sử dụng

Quota của team có thể là phần được phân bổ trước (allocation) hoặc giới hạn tối đa được phép tiêu thụ (ceiling). Nếu chỉ đặt ceiling, nhiều team có thể cùng yêu cầu vượt quá capacity thực tế. Nếu phân bổ trước, nền tảng cần theo dõi phần chưa dùng và cơ chế tái phân bổ.

Nên phân biệt:

- `allocated`: mức năng lực hoặc ngân sách được giao cho team.
- `reserved`: phần đã giữ cho yêu cầu đang provisioning.
- `consumed`: phần tài nguyên hoặc chi phí đang sử dụng.
- `available`: phần còn có thể cấp theo policy.
- `ceiling`: mức tối đa không được vượt.

### 3.3. Owner của policy

Mỗi policy cần có owner, mục đích, phạm vi, ngày hiệu lực, version và quy trình thay đổi. Tổ chức sở hữu ranh giới chung; business unit phân bổ ngân sách; team quản lý nhu cầu nội bộ; platform team duy trì cơ chế thực thi và dữ liệu đo lường.

## 4. Thiết lập quota theo loại tài nguyên

Quota có thể đo theo số lượng resource, dung lượng, năng lực, thời gian hoặc đơn vị sử dụng. Nên chọn đơn vị mà hệ thống có thể đo và đối soát đáng tin cậy.

| Loại quota | Đơn vị ví dụ | Cách đo |
|---|---|---|
| Database | Số instance, vCPU, storage GiB | Resource inventory và provider usage |
| Compute | vCPU, memory GiB, replica | Desired/observed workload và cluster metrics |
| Storage | GiB/TiB, số bucket hoặc volume | Capacity được cấp và mức sử dụng thực tế theo policy |
| Network | IP, load balancer, private endpoint | Inventory và provider allocation |
| CI/CD | Runner minutes, concurrent jobs | Pipeline execution metrics |
| Artifact registry | Storage bytes, image/package count | Registry usage và retention inventory |
| Managed services | Số instance, throughput tier hoặc request units | Provider metering |
| Preview environments | Số môi trường đang hoạt động, TTL | Environment inventory và lifecycle controller |

### 4.1. Quota cứng và quota mềm

Quota cứng (hard quota) chặn yêu cầu khi đạt ngưỡng. Quota mềm (soft quota) cho phép tiếp tục trong điều kiện nhất định nhưng phát cảnh báo, yêu cầu owner review hoặc tạo approval.

Ví dụ, team có quota cứng 10 database development. Khi đã có 10 database, yêu cầu thứ 11 bị chặn. Team có budget mềm 8.000 đơn vị tiền; khi dự báo đạt 80%, IDP cảnh báo owner; khi dự báo vượt 100%, yêu cầu mới có thể cần approval hoặc kế hoạch giảm chi phí.

Không nên dùng quota mềm cho ranh giới an toàn bắt buộc như giới hạn provider hoặc yêu cầu bảo mật. Ngược lại, không nên đặt mọi chỉ số thành hard limit nếu việc chặn có thể làm gián đoạn dịch vụ quan trọng mà không có phương án xử lý.

### 4.2. Quota theo môi trường

Development và preview thường có thể có quota nhỏ, TTL ngắn và chính sách cleanup tự động. Staging cần đủ năng lực cho kiểm thử tích hợp. Production có thể cần mức cấp phát ổn định, dự phòng và quy trình thay đổi riêng.

Không nên cộng quota của mọi môi trường thành một số duy nhất nếu mức rủi ro và mục đích khác nhau. Ví dụ, production database không nên tiêu thụ phần quota dành riêng cho preview environment.

### 4.3. Reservation để tránh vượt quota khi đồng thời

Hai yêu cầu có thể cùng đọc thấy còn một slot rồi cùng tạo tài nguyên. Nếu kiểm tra và cập nhật quota không nguyên tử, tổng sử dụng có thể vượt giới hạn.

Workflow nên giữ reservation khi chấp nhận yêu cầu, gắn với request ID và có thời hạn. Khi provisioning thành công, reservation chuyển thành consumed. Khi yêu cầu bị hủy trước khi tạo side effect, reservation được giải phóng. Nếu kết quả API đích chưa rõ, phải kiểm tra resource thực tế trước khi trả quota.

### 4.4. Burst và pool dự phòng

Một số tổ chức có thể giữ capacity dự phòng cho đợt kiểm thử hoặc sự cố. Pool này cần owner, mục đích và điều kiện sử dụng. Không nên để burst allowance trở thành cách vượt quota thường xuyên; cần thời hạn và quy trình hoàn trả hoặc tái phân bổ.

## 5. Giới hạn chi phí và quản lý budget

Budget là mức chi phí được phân bổ trong một chu kỳ. Để sử dụng hiệu quả, IDP cần kết hợp dữ liệu budget với ước tính chi phí trước provisioning và chi phí thực tế sau khi tài nguyên hoạt động.

### 5.1. Phân bổ budget

Ngân sách có thể được phân bổ theo organization, business unit, team, service hoặc environment. Cần xác định chu kỳ (tháng, quý, năm), đơn vị tiền tệ, owner và cách xử lý phần ngân sách chưa sử dụng.

Budget nên phản ánh nhu cầu và mức quan trọng của workload. Production service có thể cần ngân sách vận hành ổn định; môi trường preview có thể chịu giới hạn thấp và tự động hết hạn.

### 5.2. Forecast và actual

- **Actual cost:** chi phí đã được provider ghi nhận.
- **Forecast cost:** dự báo chi phí đến cuối chu kỳ dựa trên tốc độ tiêu thụ và kế hoạch tài nguyên.
- **Committed cost:** chi phí cam kết hoặc reservation theo hợp đồng, nếu có.
- **Unit cost:** chi phí trên một đơn vị dịch vụ, request, tenant hoặc workload.

Dashboard cần phân biệt các số liệu này. Một team chưa vượt actual budget nhưng forecast cho thấy sẽ vượt vào cuối tháng có thể cần điều chỉnh sớm.

### 5.3. Ngưỡng cảnh báo

Có thể đặt các ngưỡng theo tỷ lệ budget, ví dụ:

| Mức | Hành động gợi ý |
|---|---|
| 50% | Hiển thị mức sử dụng và xu hướng cho team owner |
| 75% | Gửi cảnh báo và dự báo cuối kỳ |
| 90% | Yêu cầu owner xem xét tài nguyên và kế hoạch chi tiêu |
| 100% | Áp dụng hard/soft policy đã công bố; yêu cầu approval cho phần vượt nếu được phép |
| Dự báo vượt ngưỡng | Cảnh báo trước khi actual cost chạm ngưỡng |

Các tỷ lệ trên chỉ là ví dụ. Mỗi tổ chức cần chọn ngưỡng phù hợp với độ trễ dữ liệu billing, chu kỳ chi phí và khả năng phản ứng.

### 5.4. Không tự động tắt production chỉ vì chạm budget

Budget policy cần phân biệt tạo mới, mở rộng, vận hành và bảo vệ workload đang chạy. Chặn yêu cầu tạo môi trường preview mới có thể phù hợp; tự động dừng database production hoặc xóa tài nguyên đang phục vụ người dùng có thể gây thiệt hại lớn hơn phần chi phí vượt.

Khi budget bị vượt, policy có thể:

- Chặn provisioning non-production mới.
- Yêu cầu approval cho tăng capacity.
- Giảm hoặc dừng tài nguyên preview đã hết TTL.
- Thông báo owner và FinOps.
- Tạo đề xuất tối ưu hoặc tái phân bổ.
- Giữ nguyên workload production cho tới khi có quyết định vận hành phù hợp.

Mọi hành động tự động ảnh hưởng workload đang chạy cần được đánh giá theo SLO, an toàn dữ liệu và khả năng rollback.

## 6. Phân bổ và quy trách nhiệm chi phí

Budget chỉ hữu ích khi tổ chức biết chi phí phát sinh từ đâu. IDP cần đảm bảo resource được gắn metadata đủ để phân bổ chi phí.

Các thuộc tính thường dùng:

- `owner_team`: nhóm chịu trách nhiệm.
- `service_id`: dịch vụ sử dụng tài nguyên.
- `environment`: development, staging, production hoặc preview.
- `cost_center`: mã trung tâm chi phí.
- `business_unit`: đơn vị quản lý ngân sách.
- `managed_by`: nền tảng hoặc công cụ quản lý.
- `lifecycle`: active, temporary, shared hoặc retired.

### 6.1. Tagging và metadata enforcement

Khi provisioning, IDP nên tự gắn metadata từ service catalog và identity context. Không nên để người dùng tự nhập tùy ý owner hoặc cost center mà không xác minh. Policy có thể từ chối tạo resource thiếu tag bắt buộc.

### 6.2. Showback và chargeback

- **Showback:** hiển thị chi phí cho team để họ hiểu mức tiêu thụ, dù chi phí vẫn được thanh toán tập trung.
- **Chargeback:** phân bổ chi phí vào ngân sách hoặc đơn vị tài chính chịu trách nhiệm.

Showback hữu ích trong giai đoạn đầu để tăng minh bạch. Chargeback đòi hỏi dữ liệu phân bổ đáng tin cậy và quy tắc xử lý shared cost rõ ràng.

### 6.3. Shared cost

Một số tài nguyên phục vụ nhiều team: cluster dùng chung, registry, observability backend, network gateway hoặc control plane. Có thể phân bổ theo mức sử dụng đo được, tỷ trọng cố định, số workload hoặc mô hình kết hợp. Phương pháp cần được công bố để team hiểu cách tính.

Không nên phân bổ toàn bộ shared cost cho team có mức sử dụng lớn nhất nếu không có quy tắc được thống nhất. Ngược lại, không phân bổ shared cost khiến tổng chi phí theo team thấp hơn thực tế.

### 6.4. Chi phí dự báo khi yêu cầu provisioning

Trước khi tạo tài nguyên, IDP có thể ước tính chi phí dựa trên loại instance, region, dung lượng, thời gian sống và traffic dự kiến. Hiển thị khoảng ước tính cùng giả định, không giả vờ là hóa đơn chính xác. Với cấu hình đắt hoặc chi phí khó dự báo, yêu cầu owner review hoặc approval.

## 7. Danh mục dịch vụ được phép sử dụng

Service allowlist xác định dịch vụ, provider, engine, version, region hoặc cấu hình nào được phép sử dụng trong phạm vi tổ chức hoặc một nhóm. Allowlist giúp IDP hướng người dùng tới lựa chọn đã được đánh giá về bảo mật, vận hành, hỗ trợ và chi phí.

### 7.1. Phân loại trạng thái dịch vụ

| Trạng thái | Ý nghĩa | Hành vi trong portal/API |
|---|---|---|
| Approved | Được phép sử dụng theo điều kiện đã công bố | Hiển thị và cho phép request nếu policy khác đạt |
| Restricted | Chỉ một số team, environment hoặc use case được phép | Chỉ hiển thị cho đối tượng phù hợp hoặc yêu cầu approval |
| Preview / Experimental | Được thử nghiệm trong phạm vi nhỏ và thời hạn | Có cảnh báo, quota thấp và TTL/owner rõ |
| Deprecated | Không khuyến khích tạo mới; tài nguyên hiện tại có kế hoạch chuyển đổi | Cảnh báo và hướng dẫn migration |
| Blocked / Retired | Không được tạo mới hoặc không còn được hỗ trợ | Ẩn khỏi lựa chọn tạo mới hoặc từ chối API; xử lý tài nguyên hiện hữu theo kế hoạch |

Không nên chỉ xóa dịch vụ khỏi portal khi chuyển sang Deprecated hoặc Blocked. Các workload hiện hữu có thể vẫn phụ thuộc vào nó. Cần có trạng thái lifecycle, owner, ngày hiệu lực và kế hoạch chuyển đổi.

### 7.2. Tiêu chí đưa dịch vụ vào allowlist

Một dịch vụ hoặc cấu hình có thể cần đánh giá:

- Bảo mật, mã hóa, identity integration và khả năng audit.
- Region và yêu cầu lưu trữ dữ liệu.
- Backup, restore, HA và disaster recovery.
- SLO, hỗ trợ, escalation và runbook.
- Quota, capacity và giới hạn provider.
- Chi phí dự kiến và cách phân bổ.
- Tích hợp với service catalog, monitoring và policy engine.
- Khả năng export dữ liệu hoặc chuyển sang nhà cung cấp khác.
- Owner vận hành và vòng đời hỗ trợ.

### 7.3. Allowlist theo team và environment

Tổ chức có thể phê duyệt một số dịch vụ chung, nhưng giới hạn một số engine hoặc region theo team. Ví dụ, team thử nghiệm có thể dùng managed database preview trong region được phép; production chỉ được dùng engine/version có backup, encryption và support tier đã được xác minh.

Allowlist nên kết hợp theo phạm vi: dịch vụ phải được organization cho phép, business unit không cấm, team có quyền sử dụng và environment đáp ứng điều kiện. Một policy con có thể thu hẹp lựa chọn, nhưng không được tự mở một dịch vụ bị organization chặn.

### 7.4. Danh mục không chỉ là danh sách tên

Một service catalog hữu ích cần metadata để người dùng lựa chọn đúng:

- Tên dịch vụ và mô tả use case.
- Trạng thái approved/restricted/deprecated.
- Owner và nhóm hỗ trợ.
- Environment và region được hỗ trợ.
- Tier, SLO hoặc mức độ quan trọng.
- Mẫu cấu hình và quota mặc định.
- Ước tính chi phí hoặc đơn vị tính.
- Điều kiện truy cập, phê duyệt và dữ liệu được phép.
- Dependency và tích hợp cần thiết.
- Hướng dẫn onboarding, runbook và migration.

## 8. Kết hợp quota, budget và allowlist trong admission policy

Khi người dùng gửi yêu cầu self-service, IDP nên đánh giá tất cả điều kiện liên quan trước khi provisioning.

```mermaid
flowchart TD
    A[Nhận yêu cầu self-service] --> B[Xác thực requester và service owner]
    B --> C[Kiểm tra service có trong allowlist?]
    C -->|Không| X[Từ chối và nêu policy]
    C -->|Có| D[Kiểm tra environment, region và cấu hình]
    D --> E[Kiểm tra quota cấp tổ chức, BU, team, service]
    E --> F[Ước tính chi phí và kiểm tra budget]
    F --> G{Có cần approval hoặc exception?}
    G -->|Có| H[Owner/FinOps/Security review]
    H -->|Từ chối| X
    H -->|Chấp thuận| I[Revalidate và reserve quota/budget]
    G -->|Không| I
    I --> J[Provision theo golden path]
    J --> K[Ghi inventory, cost metadata và audit]
    K --> L[Theo dõi usage và budget]
```

Quy trình này giúp giải thích rõ yêu cầu bị chặn ở đâu. Không nên chỉ trả lỗi tổng quát “policy denied” nếu có thể cung cấp reason code an toàn như `SERVICE_NOT_ALLOWED`, `QUOTA_EXCEEDED`, `BUDGET_REVIEW_REQUIRED` hoặc `REGION_NOT_APPROVED`.

### 8.1. Thứ tự kiểm tra

Có thể kiểm tra danh tính và allowlist trước vì chúng có thể từ chối sớm. Sau đó kiểm tra quota, budget, reservation và approval. Thứ tự thực tế phụ thuộc chi phí kiểm tra và kiến trúc, nhưng không được tạo side effect trước khi các điều kiện bắt buộc đạt.

### 8.2. Policy decision có thể giải thích

Kết quả đánh giá nên ghi:

- Policy version đã áp dụng.
- Các điều kiện đạt và không đạt.
- Phạm vi policy gây từ chối hoặc yêu cầu phê duyệt.
- Số quota còn lại hoặc mức budget liên quan nếu người dùng được phép xem.
- Hành động tiếp theo có thể thực hiện.

Không tiết lộ chi tiết nội bộ nhạy cảm của policy hoặc ngân sách của team khác. Người dùng chỉ cần thông tin đủ để điều chỉnh yêu cầu hoặc liên hệ đúng owner.

## 9. Ví dụ policy đa nhóm

Một policy minh họa có thể mô tả quota, budget và allowlist theo team:

```yaml
organization:
  allowed_regions:
    - region-a
    - region-b
  blocked_services:
    - unmanaged-database
  budget_currency: USD

business_units:
  finance:
    monthly_budget: 30000
    teams:
      invoicing:
        monthly_budget: 8000
        quotas:
          databases: 10
          storage_gib: 2000
          preview_environments: 8
        allowed_services:
          - managed-postgresql
          - object-storage
          - message-queue
        environments:
          production:
            require_approval_for_budget_overage: true
          nonproduction:
            preview_ttl_hours_max: 72
```

Đây là cấu trúc minh họa, không phải schema bắt buộc. Policy thực tế cần hỗ trợ kế thừa, versioning, owner, ngày hiệu lực và validation. Cần định nghĩa rõ budget là hard hay soft, quota là allocated hay ceiling và cách tính shared cost.

### 9.1. Không để client quyết định policy scope

Client có thể gửi `team_id` hoặc `environment`, nhưng server phải xác minh với identity provider và service catalog. Không để người dùng đổi `team_id` trong request body để sử dụng quota hoặc budget của team khác.

### 9.2. Policy version và hiệu lực

Mỗi quyết định cần gắn với policy version. Khi policy thay đổi, workflow đang chờ có thể cần revalidate trước khi thực thi. Cần quy định thay đổi áp dụng ngay, áp dụng cho yêu cầu mới hay có giai đoạn chuyển tiếp.

## 10. Workflow provisioning và đối soát quota

Quota và budget phải được cập nhật nhất quán khi workflow thành công, thất bại hoặc bị hủy.

1. Nhận request và xác thực requester.
2. Xác định service, owner, environment và resource từ nguồn có thẩm quyền.
3. Kiểm tra allowlist, region, configuration và policy bảo mật.
4. Kiểm tra quota, budget actual/forecast và cost estimate.
5. Yêu cầu approval hoặc exception nếu cần.
6. Tạo reservation cho quota và phần budget được quản lý trước.
7. Provision tài nguyên qua execution identity có scope phù hợp.
8. Xác minh resource ID, tags, owner và cấu hình thực tế.
9. Chuyển reservation thành consumed và ghi cost metadata.
10. Theo dõi usage, billing và lifecycle; giải phóng quota khi resource được thu hồi.

### 10.1. Yêu cầu thất bại

Nếu provisioning thất bại trước khi tạo tài nguyên, reservation có thể được giải phóng sau khi xác minh. Nếu provider timeout và trạng thái resource chưa rõ, không được giải phóng quota ngay vì tài nguyên có thể đã được tạo.

### 10.2. Hủy yêu cầu

Nếu người dùng hủy khi workflow đang chạy, hệ thống cần xác định side effect đã xảy ra. Reservation chỉ được giải phóng sau khi resource đã được thu hồi hoặc chuyển sang trạng thái được quản lý. Nếu tài nguyên vẫn tồn tại, quota và cost attribution phải tiếp tục phản ánh nó.

### 10.3. Đối soát với provider

Dữ liệu inventory và billing có thể đến trễ hoặc sai lệch. Cần job reconciliation định kỳ để so sánh resource đã đăng ký với resource thực tế và cost record. Chênh lệch cần có owner, trạng thái xử lý và audit.

## 11. Fairness và phân bổ năng lực dùng chung

Quota theo team không bảo đảm công bằng nếu capacity tổng không đủ. IDP cần có cách phân phối năng lực dùng chung và ngăn một team tiêu thụ phần lớn tài nguyên.

Các cơ chế có thể dùng:

- **Per-team ceiling:** giới hạn tối đa mỗi team có thể sử dụng.
- **Reserved allocation:** giữ một phần capacity cho workload quan trọng hoặc nhóm có cam kết.
- **Shared pool:** phần năng lực còn lại được các team sử dụng theo policy.
- **Weighted allocation:** phân bổ theo trọng số được thống nhất.
- **Priority classes:** phân biệt tác vụ production, provisioning thông thường và preview.
- **Aging:** tăng ưu tiên của yêu cầu chờ lâu để tránh starvation.

Fairness cần tính tới mức tiêu thụ thực tế, không chỉ số lượng job. Một job tạo cluster lớn có chi phí khác job tạo repository. Có thể dùng resource units hoặc cost estimate để so sánh, nhưng cần giữ mô hình đủ đơn giản để team hiểu và vận hành.

## 12. Ngoại lệ và quy trình vượt quota/budget

Ngoại lệ cần thiết khi có sự kiện kinh doanh, incident hoặc workload mới chưa được phản ánh trong quota hiện tại. Tuy nhiên, ngoại lệ không nên trở thành cách mặc định để vượt mọi giới hạn.

Một yêu cầu exception cần có:

- Team và service owner.
- Quota/budget/policy muốn vượt.
- Mức vượt và thời hạn cần thiết.
- Lý do, tác động nếu không được chấp thuận.
- Ước tính chi phí và nguồn ngân sách.
- Rủi ro bảo mật/vận hành và phương án giảm thiểu.
- Người phê duyệt có thẩm quyền.
- Ngày hết hạn và điều kiện thu hồi.

### 12.1. Ngoại lệ có thời hạn

Exception nên có `expires_at`, owner và policy version. Khi hết hạn, giới hạn gốc được áp dụng lại. Nếu tài nguyên vẫn vượt quota, hệ thống cần cảnh báo và workflow giảm mức sử dụng hoặc xin gia hạn trước thời điểm hết hạn.

### 12.2. Separation of duties

Người yêu cầu vượt budget không nên tự phê duyệt ngoại lệ nếu policy yêu cầu kiểm soát độc lập. Finance có thể phê duyệt ngân sách; security hoặc platform owner có thể phê duyệt dịch vụ/rủi ro kỹ thuật; resource owner xác nhận tác động lên workload.

### 12.3. Không biến exception thành cấu hình vĩnh viễn

Nếu một ngoại lệ được gia hạn nhiều lần, cần xem xét cập nhật allocation hoặc service catalog chính thức. Policy tạm kéo dài vô thời hạn sẽ làm mất tính dự đoán và khó kiểm toán.

## 13. Cost guardrails và tối ưu sử dụng

Ngoài budget, IDP có thể cung cấp các guardrail giúp ngăn chi phí không cần thiết ngay từ lúc tạo tài nguyên.

- Đặt size mặc định phù hợp với workload.
- Giới hạn loại instance hoặc tier có chi phí cao.
- Gắn TTL cho preview và development environment.
- Dừng hoặc scale down tài nguyên non-production ngoài giờ theo policy.
- Cảnh báo volume, snapshot, IP hoặc load balancer không còn consumer.
- Áp dụng retention cho artifact, log và backup theo nhu cầu.
- Yêu cầu cost estimate cho thay đổi có tác động lớn.
- Theo dõi cost per service hoặc cost per workload unit.
- Đề xuất right-sizing dựa trên usage thực tế.

Guardrail cần tránh phá vỡ SLO hoặc yêu cầu retention. Ví dụ, không tự xóa snapshot production chỉ vì tuổi vượt một ngưỡng chung nếu snapshot đó là bản backup bắt buộc. Mỗi loại tài nguyên cần lifecycle policy riêng.

## 14. Service catalog như giao diện chính sách

Service catalog không chỉ liệt kê dịch vụ mà còn giúp người dùng hiểu lựa chọn nào phù hợp và điều kiện sử dụng.

Một card dịch vụ có thể hiển thị:

- Trạng thái approved/restricted/deprecated.
- Use case và môi trường hỗ trợ.
- Owner và kênh hỗ trợ.
- Tier hoặc cấu hình được phép.
- Quota mặc định và giới hạn theo team.
- Ước tính chi phí hoặc cách tính.
- Điều kiện bảo mật, backup, retention và approval.
- Tài liệu onboarding và runbook.

### 14.1. Hiển thị lựa chọn không phù hợp

Có thể ẩn dịch vụ bị chặn khỏi danh sách tạo mới nếu điều đó làm trải nghiệm rõ hơn. Với dịch vụ Deprecated hoặc Restricted, nên hiển thị trạng thái và lý do cho người có liên quan để hỗ trợ migration hoặc xin quyền. Dù UI ẩn lựa chọn, API vẫn phải kiểm tra allowlist vì client có thể gọi trực tiếp.

### 14.2. Catalog theo team

Catalog có thể lọc dịch vụ theo team, environment và quyền của người dùng. Tuy nhiên, danh sách hiển thị phải phản ánh policy server-side; không coi filter ở giao diện là kiểm soát truy cập.

### 14.3. Dịch vụ thay thế

Khi một service bị Deprecated hoặc Blocked, catalog nên chỉ ra lựa chọn thay thế, thời hạn hỗ trợ, bước migration và owner hỗ trợ. Điều này giúp nhóm chuyển đổi có kế hoạch thay vì chỉ nhận một lỗi từ chối.

## 15. Dashboard và báo cáo cho team owner

Mỗi team nên có trang theo dõi quota và budget của mình. Dashboard có thể hiển thị:

- Quota allocated, reserved, consumed và available.
- Budget actual, forecast và committed cost.
- Chi phí theo service, environment và loại resource.
- Danh sách tài nguyên vượt TTL hoặc không có owner hợp lệ.
- Dịch vụ đang dùng và trạng thái allowlist.
- Yêu cầu bị từ chối, chờ approval hoặc đang dùng exception.
- Xu hướng sử dụng theo ngày/tuần/tháng.
- Dự báo thời điểm chạm quota hoặc budget.

Thông tin của team khác cần được bảo vệ. Business unit owner có thể xem tổng hợp trong phạm vi quản lý; team chỉ xem chi tiết team mình trừ khi có quyền khác được cấp.

## 16. Vận hành và thay đổi chính sách

Policy cần được quản lý như một tài sản có vòng đời. Thay đổi quota, budget hoặc allowlist có thể ảnh hưởng tới nhiều team và workflow đang chạy.

Quy trình thay đổi nên gồm:

1. Đề xuất thay đổi và nêu lý do.
2. Xác định phạm vi team/service/environment bị ảnh hưởng.
3. Đánh giá capacity, chi phí, bảo mật và tác động tới request đang chờ.
4. Review bởi policy owner và các bên liên quan.
5. Kiểm thử policy với trường hợp allow/deny đại diện.
6. Phát hành version mới và ghi ngày hiệu lực.
7. Thông báo team bị ảnh hưởng và cung cấp migration/exception path.
8. Theo dõi denial rate, quota usage, budget và lỗi sau thay đổi.

### 16.1. Policy as code

Lưu policy trong version control giúp review diff, kiểm tra cú pháp, chạy test và truy lại quyết định theo version. Không nên sửa trực tiếp policy production mà không có audit hoặc quy trình review.

### 16.2. Kiểm thử policy

Test nên bao gồm:

- Team nằm trong allowlist và còn quota.
- Team không có quyền dùng dịch vụ.
- Quota cấp team còn nhưng quota business unit đã hết.
- Budget actual chưa vượt nhưng forecast đã vượt.
- Request cần approval do environment hoặc tier.
- Exception đã hết hạn.
- Hai request đồng thời cùng tranh slot cuối.
- Policy đổi khi workflow đang chờ.

### 16.3. Tương thích khi policy thay đổi

Workflow đang chờ có thể đã được đánh giá theo policy cũ. Cần quy định khi nào phải revalidate. Với thay đổi bảo mật hoặc dịch vụ bị block, có thể cần dừng ngay; với thay đổi budget theo chu kỳ, có thể áp dụng từ request mới hoặc theo thời điểm đã công bố.

## 17. Ví dụ: team Invoicing tạo môi trường staging

Giả sử `team-invoicing` muốn tạo môi trường staging mới cho `invoice-api`. Team được phân bổ 8.000 đơn vị tiền mỗi tháng, tối đa 10 database và 2.000 GiB storage. Danh mục cho phép managed PostgreSQL, object storage và message queue ở region đã phê duyệt.

**Bước 1 — Chọn dịch vụ.** Developer chọn template staging từ catalog. Portal chỉ hiển thị các dịch vụ và cấu hình được phép với team và environment.

**Bước 2 — Kiểm tra quota.** IDP tính số database đang active, reservation đang mở và dung lượng storage đã phân bổ. Nếu còn quota, hệ thống tiếp tục.

**Bước 3 — Ước tính chi phí.** Template ước tính chi phí database, storage, queue và compute. Budget dashboard cho biết actual, forecast và phần còn lại.

**Bước 4 — Đánh giá policy.** Region và engine nằm trong allowlist; cấu hình encryption và backup đạt yêu cầu; TTL staging không vượt mức tối đa. Nếu forecast vượt budget, yêu cầu chuyển sang review.

**Bước 5 — Reservation và provisioning.** Workflow giữ quota, tạo tài nguyên bằng execution identity được giới hạn và gắn owner, service ID, environment, cost center.

**Bước 6 — Đối soát.** Sau khi provider xác nhận tài nguyên, reservation chuyển thành consumed. Cost metadata được đồng bộ và catalog cập nhật trạng thái.

**Bước 7 — Theo dõi và thu hồi.** Dashboard cảnh báo khi forecast tăng hoặc TTL gần hết. Khi staging không còn cần, workflow decommission xác minh consumer, thu hồi tài nguyên và giải phóng quota.

Nếu team hết quota database nhưng còn budget, yêu cầu vẫn bị chặn bởi quota. Nếu team còn quota nhưng chọn một database engine chưa được allowlist, yêu cầu bị chặn bởi service policy. Nếu cả hai đạt nhưng forecast vượt budget mềm, yêu cầu có thể cần owner/FinOps approval. Mỗi quyết định có reason code và policy version riêng.

## 18. Chỉ số vận hành chính sách đa nhóm

Các chỉ số cần giúp platform team, FinOps và team owner hiểu mức sử dụng, hiệu quả phân bổ và chất lượng policy.

| Chỉ số | Ý nghĩa |
|---|---|
| Quota utilization | Tỷ lệ quota consumed so với allocated/ceiling |
| Reservation age | Thời gian reservation còn mở trước khi chuyển consumed hoặc release |
| Quota denial rate | Tỷ lệ yêu cầu bị từ chối do hết quota |
| Budget actual vs forecast | So sánh chi phí đã phát sinh và dự báo cuối kỳ |
| Budget overage count | Số team/service vượt budget hoặc cần exception |
| Cost allocation coverage | Tỷ lệ chi phí được gắn owner/team/service hợp lệ |
| Unallocated shared cost | Chi phí dùng chung chưa được phân bổ |
| Allowlist denial rate | Số yêu cầu dùng dịch vụ/cấu hình không được phép |
| Exception count and age | Số ngoại lệ đang hiệu lực và thời gian tồn tại |
| Expired exception count | Số ngoại lệ đã hết hạn nhưng chưa được xử lý |
| Orphaned resource cost | Chi phí từ tài nguyên không có owner hoặc service hợp lệ |
| Policy decision latency | Thời gian đánh giá policy trước provisioning |
| Policy change failure rate | Tỷ lệ policy release gây lỗi hoặc từ chối ngoài dự kiến |

Phân tích theo business unit, team, service, environment và loại resource. Một team có quota utilization thấp nhưng budget forecast cao có thể đang dùng tài nguyên đắt. Một allowlist denial rate tăng đột biến có thể do catalog thiếu dịch vụ cần thiết hoặc policy vừa thay đổi mà chưa truyền thông rõ.

Không nên tối ưu quota utilization lên 100% như một mục tiêu. Capacity dự phòng có thể cần thiết cho burst, incident và tăng trưởng. Tương tự, chi phí thấp không phải lúc nào cũng tốt nếu làm giảm SLO hoặc tăng toil vận hành.

## 19. Những sai lầm thường gặp

**Nhầm quota với budget.** Còn ngân sách không có nghĩa còn quyền tạo tài nguyên; còn quota không bảo đảm chi phí nằm trong budget. Hãy kiểm tra riêng từng cơ chế.

**Chỉ đặt quota toàn tổ chức.** Một team có thể chiếm hết năng lực dùng chung. Hãy phân bổ theo business unit/team và đặt ceiling phù hợp.

**Không có reservation.** Hai yêu cầu đồng thời có thể vượt quota. Hãy giữ reservation nhất quán trước side effect.

**Không gắn owner và cost metadata.** Chi phí không thể quy trách nhiệm. Hãy lấy owner/service ID từ catalog và enforce tag khi provisioning.

**Chỉ theo dõi actual cost.** Khi hóa đơn phản ánh chi phí, cơ hội điều chỉnh có thể đã qua. Hãy theo dõi forecast và cảnh báo sớm.

**Tự động tắt production khi vượt budget.** Có thể gây gián đoạn nghiêm trọng. Hãy phân biệt chặn tạo mới với hành động trên workload đang chạy.

**Allowlist chỉ tồn tại trên portal.** API có thể bị gọi trực tiếp. Hãy thực thi policy ở server-side và hệ thống đích khi cần.

**Xóa dịch vụ deprecated khỏi catalog mà không có migration path.** Team không biết chuyển đi đâu. Hãy công bố lựa chọn thay thế, owner và thời hạn.

**Ngoại lệ không có expiry.** Giới hạn tạm trở thành vĩnh viễn. Hãy gắn owner, lý do, thời hạn và review.

**Không đối soát resource và billing.** Inventory có thể khác provider và chi phí có thể thiếu owner. Hãy reconciliation định kỳ.

## 20. Danh sách kiểm tra thiết kế

- [ ] Phân biệt rõ quota, budget, service allowlist, rate limit và concurrency limit.
- [ ] Chính sách có phạm vi organization, business unit, team, service và environment.
- [ ] Quy tắc kế thừa và kết hợp policy được định nghĩa.
- [ ] Phân biệt allocated, reserved, consumed, available và ceiling.
- [ ] Quota có đơn vị đo và nguồn dữ liệu rõ.
- [ ] Reservation tránh vượt quota khi có request đồng thời.
- [ ] Budget có chu kỳ, currency, owner, actual và forecast.
- [ ] Ngưỡng cảnh báo và hành động khi vượt budget được công bố.
- [ ] Production không bị tự động dừng chỉ vì một ngưỡng budget chung.
- [ ] Resource được gắn owner, service ID, environment và cost center.
- [ ] Shared cost có phương pháp phân bổ minh bạch.
- [ ] Service allowlist có trạng thái, owner, tiêu chí và lifecycle.
- [ ] Catalog hiển thị quota, chi phí, điều kiện, approval và lựa chọn thay thế.
- [ ] API kiểm tra allowlist và quota ở server-side.
- [ ] Exception có lý do, approver, owner, expiry và review.
- [ ] Workflow revalidate policy khi điều kiện thay đổi.
- [ ] Inventory và billing được đối soát với provider.
- [ ] Dashboard thể hiện quota, budget, forecast, exception và tài nguyên mồ côi.
- [ ] Policy as code có version, review và test allow/deny.

## 21. Bài tập áp dụng

Thiết kế chính sách cho hai team cùng dùng một IDP: `team-invoicing` và `team-catalog`. Phân bổ ngân sách theo tháng, quota database/storage/preview environment và danh mục dịch vụ được phép. Xác định giới hạn cấp organization, business unit, team và service; giải thích cách tính phần quota còn lại khi có reservation.

Sau đó mô phỏng bốn yêu cầu: một yêu cầu hết quota nhưng còn budget; một yêu cầu còn quota nhưng dùng service chưa được allowlist; một yêu cầu có forecast vượt budget; và một yêu cầu cần exception production. Xác định kết quả policy, reason code, approver, audit evidence và hành động tiếp theo. Cuối cùng, thiết kế dashboard để team owner biết actual cost, forecast, quota utilization và ngoại lệ sắp hết hạn.

## Kết luận

Chính sách đa nhóm giúp IDP duy trì quyền tự phục vụ trong ranh giới tài nguyên, chi phí và dịch vụ đã được tổ chức chấp thuận. Quota phân bổ mức sử dụng; budget kiểm soát chi phí; service allowlist giới hạn lựa chọn được hỗ trợ. Khi các chính sách được phân cấp rõ, có owner, reservation, cost attribution, exception có thời hạn và được thực thi trong admission workflow, mỗi team có thể chủ động xây dựng dịch vụ mà vẫn giữ được minh bạch chi phí, công bằng sử dụng và tiêu chuẩn vận hành chung.
