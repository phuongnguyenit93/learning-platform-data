# Phiên bản hóa schema và bảo toàn tương thích khi mô hình phát triển

Một **Internal Developer Platform (IDP)** là sản phẩm nội bộ được nhiều nhóm developer sử dụng qua portal, project template, CLI, GitOps và CI/CD. Một biểu mẫu tạo database hôm nay có thể được nhúng trong hàng trăm repository; một dịch vụ được tạo từ template năm trước vẫn phải được deploy khi đội platform đã đổi cloud provider, cải tiến bảo mật và thêm service class mới.

Vấn đề xuất hiện khi **mô hình tài nguyên phát triển**: ngày đầu <code>DatabaseClaim</code> có trường <code>size</code>; về sau platform muốn phân biệt <code>minimumStorageGiB</code>, <code>storageClass</code> và <code>costLimit</code>. Nếu tự ý xóa <code>size</code> hoặc đổi nghĩa của nó, các manifest cũ có thể không đọc được, automation gặp lỗi, hoặc nguy hiểm hơn, một yêu cầu “20 GiB chính xác” bị hiểu nhầm thành “tối thiểu 20 GiB”. Việc đổi cấu trúc dữ liệu thành công về mặt cú pháp **không bảo đảm** giữ nguyên hành vi.

Trong chương **Mô hình tài nguyên** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, bài học này trình bày cách thiết kế **schema versioning, compatibility policy, conversion, migration và rollout** để IDP có thể liên tục cải tiến service catalog, template, self-service API, guardrail và provider adapter mà vẫn giữ những hợp đồng developer đã dựa vào. Các endpoint, schema và ví dụ minh họa bên dưới là **thiết kế giả định**, không phải chuẩn bắt buộc của một sản phẩm cụ thể.

> **Nguyên tắc:** Một thay đổi được gọi là tương thích chỉ khi client và tài nguyên trong phạm vi hỗ trợ tiếp tục được đọc, ghi, thực thi và hiểu **đúng ngữ nghĩa đã cam kết**. “JSON vẫn parse được” là điều kiện cần trong một số trường hợp, nhưng không đủ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt phiên bản **schema**, **API**, **platform product contract**, **template**, **resource generation**, **effective policy** và **provider implementation**.
2. Giải thích backward compatibility, forward compatibility, wire compatibility và semantic compatibility từ góc nhìn client/producer/consumer.
3. Phân loại thay đổi field thành thêm an toàn, thêm có điều kiện, thay đổi phá vỡ hợp đồng và thay đổi cần migration.
4. Thiết kế chuỗi **expand → migrate → contract**, kèm conversion giữa hai schema version.
5. Xử lý đúng default, enum, required field, nullable field, unknown field, ID/reference và status/condition.
6. Viết bộ **contract tests**, round-trip tests và các bài kiểm tra trên manifest cũ.
7. Lập kế hoạch rollout nhiều thành phần: registry, API, controller, adapter, portal, CLI, template và CI/CD.
8. Thiết lập deprecation policy, telemetry sử dụng version, rollback, thông báo và mục tiêu cải thiện trải nghiệm developer.

## 2. Tại sao schema thay đổi là vấn đề sản phẩm, không chỉ là vấn đề JSON?

Giả sử developer dùng manifest v1 để xin PostgreSQL staging:

~~~yaml
apiVersion: idp.example/v1
kind: DatabaseClaim
metadata:
  name: booking-data
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine: postgresql
  engineVersion: "16"
  sizeGiB: 20
  tier: standard
~~~

Nền tảng sau này cần thể hiện rõ **dung lượng tối thiểu**, **cách cấp phát thực tế**, **data classification**, **consumer bindings** và **policy**. Một thiết kế mới có thể là:

~~~yaml
apiVersion: idp.example/v2
kind: DatabaseClaim
metadata:
  name: booking-data
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    minimumStorageGiB: 20
  data:
    classification: internal
  consumers:
    - component:org-rental/booking-api
~~~

Hai đoạn nhìn tương tự, nhưng có những câu hỏi:

- <code>sizeGiB</code> v1 có nghĩa *dung lượng được cấp đúng*, *dung lượng yêu cầu* hay *mức tối thiểu*?
- Nếu <code>engineVersion</code> v1 chấp nhận <code>16.2</code>, v2 chỉ giữ major version có làm mất thông tin không?
- <code>tier=standard</code> có cùng **cam kết về backup, network và support** với <code>class=standard</code> không?
- <code>classification=internal</code> được chọn do người dùng khai báo hay do platform tự default? Có thể mặc định như vậy cho mọi dữ liệu cũ không?
- V1 không có <code>consumers</code>. Platform có thể tự suy ra quyền kết nối mà không cấp quyền sai không?
- Một client cũ gửi v1 sau khi server nâng cấp có còn chạy không?
- Một client v1 đọc đối tượng được tạo bằng v2 có thể hiểu hoặc sửa được không?

Chỉ khi trả lời những câu hỏi đó mới có thể quyết định **conversion có an toàn hay cần migration/approval**.

### 2.1. Phạm vi tương thích của một IDP

| Bề mặt | Ví dụ consumer | Rủi ro nếu thay không kiểm soát |
| --- | --- | --- |
| API request | Portal, CLI, script CI | Yêu cầu bị từ chối hoặc bị diễn giải sai |
| API response | SDK, pipeline, dashboard | Client parse lỗi hoặc hiểu sai Ready |
| Resource manifest | GitOps repo, template output | Hàng trăm manifest cũ không reconcile |
| Catalog model | Query owner, dependency graph | Mất tham chiếu hoặc nhầm owner |
| Policy contract | Admission, quota, data residency | Dữ liệu được cấp sai vùng/quyền |
| Controller/adapter | Conversion, reconciliation | Provider resource bị tạo trùng hoặc sửa nhầm |
| Status và error taxonomy | CLI <code>--wait</code>, alert, runbook | Sai retry, cảnh báo hoặc automation |
| Event/data contract | Producer/consumer khác team | Mất dữ liệu, duplicate processing, sai nghiệp vụ |
| Self-service template | Scaffold code/config mới | Template cũ tạo tài nguyên sai schema |

Một quyết định phá vỡ hợp đồng có thể gây ra **sự cố vận hành hoặc dữ liệu**, không chỉ lỗi giao diện. Vì vậy schema governance cần có chủ sở hữu, mức tương thích cam kết, kiểm thử và kế hoạch hỗ trợ.

## 3. Những loại “version” khác nhau cần tách biệt

Từ <code>version</code> thường xuất hiện ở nhiều nơi nhưng mang nghĩa khác nhau.

| Khái niệm | Câu hỏi nó trả lời | Ví dụ | Khi nào tăng? |
| --- | --- | --- | --- |
| **Schema/API version** | Dữ liệu được trình bày theo cấu trúc và semantics nào? | <code>idp.example/v1</code> | Khi hợp đồng public cần version mới |
| **Platform product version** | Service class hoặc catalog product cam kết gì? | <code>database-standard@2026-11</code> | Khi điều khoản sản phẩm thay đổi |
| **Template version** | Scaffold nào đã sinh repo/manifests? | <code>http-service-template@4</code> | Khi template được phát hành |
| **Resource generation** | Đặc tả mong muốn của resource được sửa lần thứ mấy? | <code>generation=7</code> | Khi spec của resource thay |
| **Resource ETag/version** | Bản ghi đang ở revision nào để tránh ghi đè? | <code>ETag="rv-23"</code> | Khi bản ghi được cập nhật theo semantics lưu trữ |
| **Effective/policy revision** | Policy/default/placement mục tiêu nào đang được áp dụng? | <code>policy=db-policy-v3</code> | Khi effective target được đổi |
| **Provider resource version** | Hạ tầng thực tế chạy phiên bản gì? | PostgreSQL 16 | Khi runtime engine/backend đổi |
| **Operation ID** | Lần thay đổi bất đồng bộ nào đang chạy? | <code>op-91f</code> | Mỗi operation mới |

**Không dùng <code>generation</code> thay cho <code>apiVersion</code>.** Generation 9 vẫn có thể là schema v1; schema v2 không có nghĩa resource vừa được cập nhật 2 lần.

Tương tự, nâng version của cloud adapter không buộc developer đổi API version nếu **hợp đồng được duy trì**. Đây là lợi ích chính của việc tách intent khỏi provider implementation.

### 3.1. Version nào nằm trên manifest?

Một cách thiết kế phổ biến là trường <code>apiVersion</code> cùng <code>kind</code>; chúng giúp xác định schema đọc/ghi. Một số hệ thống chọn version trong URL, media type hoặc header. Không cần áp dụng đồng thời tất cả; hãy chọn quy ước, công bố và sử dụng nhất quán.

### 3.2. Không nhầm phiên bản dữ liệu nghiệp vụ với schema IDP

<code>engine.majorVersion: "16"</code> là phiên bản PostgreSQL do ứng dụng cần, **không** phải phiên bản schema DatabaseClaim. Event contract <code>BookingConfirmed.v2</code> cũng khác với API schema IDP dùng để khai báo topic. Chúng có thể có lịch nâng cấp độc lập nhưng cần được liên kết khi một thay đổi ảnh hưởng consumer.

## 4. Backward, forward, wire và semantic compatibility

Hai từ thường gây nhầm là “backward” và “forward”. Nên luôn nói rõ **bên nào mới, bên nào cũ, đang đọc hay ghi**.

### 4.1. Định nghĩa theo producer/consumer

- **Backward compatibility:** consumer/reader **mới** vẫn đọc được dữ liệu hợp lệ từ producer/writer **cũ**. Ví dụ API v2 vẫn chấp nhận manifest v1 hoặc có conversion được công bố.
- **Forward compatibility:** consumer/reader **cũ** vẫn xử lý được dữ liệu từ producer/writer **mới** trong giới hạn hỗ trợ. Ví dụ CLI cũ bỏ qua field metadata bổ sung mà không crash.
- **Full compatibility:** cả hai chiều đều được bảo đảm trong phạm vi rõ ràng.
- **Wire compatibility:** dữ liệu vẫn có thể truyền/parse theo định dạng giao tiếp, chưa chứng minh semantics đúng.
- **Semantic compatibility:** hành vi thực sự vẫn đúng với những giả định client dựa vào: capacity, ordering, lifecycle, default, quota, authorization, readiness.

Hướng diễn giải có thể được dùng khác nhau trong một số hệ sinh thái; vì vậy trong ADR và tài liệu hãy viết **cụ thể old-writer/new-reader** thay vì chỉ ghi “backward compatible”.

### 4.2. Ma trận tương thích phiên bản

Giả sử có API v1/v2 và client v1/v2:

| Client | Gửi v1 | Gửi v2 | Đọc resource tạo bởi v1 | Đọc resource tạo bởi v2 |
| --- | --- | --- | --- | --- |
| **Client v1** | Phải hoạt động trong cửa sổ hỗ trợ v1 | Không bắt buộc | Có | Chỉ khi response/convert sang v1 không mất nghĩa |
| **Client v2** | Có thể tiếp tục hỗ trợ nếu công bố | Phải hoạt động | Có khi conversion được hỗ trợ | Có |

Không có yêu cầu mọi client cũ phải đọc đầy đủ tài nguyên dùng khả năng chỉ có ở v2. Nếu v1 không thể biểu diễn một feature mới, hệ thống cần **trả lỗi có mã rõ và tránh chuyển đổi mất dữ liệu**, chứ không bịa một representation trông hợp lệ.

### 4.3. Tương thích “theo schema” chưa chắc tương thích vận hành

Ví dụ thay default retention từ 72 giờ xuống 24 giờ vẫn có thể giữ nguyên JSON Schema vì trường retention không bắt buộc. Tuy nhiên consumer phụ thuộc khả năng replay 48 giờ sẽ mất dữ liệu. Đây là **breaking semantic change**, cần thông báo, version product contract và có thể migration dù schema byte-for-byte không đổi.

## 5. Phân loại thay đổi schema theo mức rủi ro

Không thể dùng nguyên tắc “thêm field luôn an toàn”. Kết quả phụ thuộc **required, default, unknown field policy và hành vi client**.

| Thay đổi | Thường có thể tương thích? | Rủi ro/điều kiện |
| --- | --- | --- |
| Thêm field tùy chọn cho response | Có điều kiện | Client cũ có từ chối unknown field không? |
| Thêm field tùy chọn cho request | Có với client cũ | Server phải giữ semantics khi field vắng mặt |
| Thêm field bắt buộc cho request | Thường phá vỡ | Client cũ không gửi được |
| Xóa field đang được dùng | Phá vỡ | Client/manifest cũ không parse hoặc mất dữ liệu |
| Đổi tên field | Phá vỡ nếu không có alias/conversion | Cần chuyển đổi và thời gian hỗ trợ |
| Đổi kiểu string sang object | Phá vỡ | Payload và parser cũ không còn hợp lệ |
| Tăng phạm vi giá trị trả về | Có điều kiện | Client switch enum có xử lý unknown không? |
| Thu hẹp enum/giảm giới hạn | Có thể phá vỡ | Request cũ từng hợp lệ bị từ chối |
| Đổi default khi trường vắng | Có thể phá vỡ semantics | Ảnh hưởng quota, dữ liệu, chi phí |
| Đổi nghĩa trường nhưng giữ tên/kiểu | Rất nguy hiểm | Dễ gây lỗi âm thầm |
| Thêm status condition mới | Có điều kiện | Client có tolerant reader/fallback không? |
| Thêm terminal phase mới | Có thể phá vỡ | Client chờ vô hạn nếu không nhận ra |
| Đổi mã lỗi hoặc retryable | Có thể phá vỡ | CLI/CI tự động retry sai |
| Đổi format ID/ref | Có thể phá vỡ | Mất khả năng phân giải quan hệ |
| Đổi provider backend bên dưới | Có thể không cần đổi schema | Phải giữ nguyên capability và semantics |

### 5.1. Thêm field không tự động an toàn

Giả sử response v2 thêm:

~~~json
{
  "status": "Ready",
  "conditions": [
    { "type": "BackupVerified", "status": "True" }
  ]
}
~~~

Một client JSON dùng strict deserializer với <code>additionalProperties: false</code> hoặc switch exhaustive có thể bị lỗi. Hướng thiết kế client là **tolerant reader ở những phần được phép mở rộng**; phía server cần công bố rõ trường nào có thể thêm, và không thay semantics của những trường cũ.

### 5.2. Xử lý enum mở và enum đóng

Ví dụ <code>phase</code> được client dùng để quyết định có tiếp tục deployment. Nếu server thêm <code>WaitingForCapacity</code>, client cũ phải có quy tắc fallback (ví dụ phase chưa biết là **non-terminal/Unknown**, kiểm tra thêm operation) hoặc API phải giữ phiên bản response cũ. Không nên tự coi phase lạ là <code>Succeeded</code> hay <code>Failed</code> chỉ để tránh lỗi parse.

Với <code>class</code> trong request, có thể dùng enum **đóng** vì platform muốn giới hạn lựa chọn hợp lệ. Với một số condition/reason code trong response, có thể chọn **mở rộng có kiểm soát**. Cả hai cần được tài liệu hóa.

### 5.3. Đổi default là thay đổi hợp đồng

Một manifest cũ thiếu <code>retentionHours</code> có thể từng được hiểu là 72 giờ. Nếu server mới diễn giải thành 24 giờ, manifest không đổi nhưng **hành vi thay đổi**. Nên giữ default theo schema/product version, hoặc tạo migration rõ và có cơ chế phê duyệt khi ảnh hưởng dữ liệu.

## 6. Thiết kế schema v1/v2: ví dụ từ DatabaseClaim

Để thực hành, giả sử API v1 có trường <code>sizeGiB</code>. Tài liệu v1 công bố **“dung lượng tối thiểu được yêu cầu”** (đây là giả định bắt buộc để conversion dưới đây giữ đúng nghĩa).

~~~yaml
apiVersion: idp.example/v1
kind: DatabaseClaim
metadata:
  name: booking-data
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine: postgresql
  engineVersion: "16"
  tier: standard
  sizeGiB: 20
~~~

Schema v2 thêm cấu trúc có khả năng mở rộng:

~~~yaml
apiVersion: idp.example/v2
kind: DatabaseClaim
metadata:
  name: booking-data
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    minimumStorageGiB: 20
  data:
    classification: internal
  access:
    consumerRefs:
      - component:org-rental/booking-api
~~~

**Cảnh báo:** <code>data.classification</code> và <code>consumerRefs</code> không tồn tại trong v1. Không thể tự suy ra những giá trị đó cho mọi resource. Ví dụ v2 này phản ánh **một yêu cầu mới có dữ liệu bổ sung**. Khi chuyển v1 cũ sang v2, converter chỉ có thể điền các giá trị bổ sung nếu có **nguồn tin cậy** (registry owner/data classification, binding inventory) và quy tắc được công bố; nếu không, phải giữ trạng thái cần bổ sung hoặc từ chối chuyển.

### 6.1. Bảng ánh xạ có kiểm tra nghĩa

| V1 | V2 | Điều kiện conversion |
| --- | --- | --- |
| <code>engine: postgresql</code> | <code>engine.family: postgresql</code> | Engine family được hỗ trợ |
| <code>engineVersion: "16"</code> | <code>engine.majorVersion: "16"</code> | V1 đã dùng major-only; không áp cho chuỗi <code>16.2</code> nếu chưa có quy tắc |
| <code>tier: standard</code> | <code>class: standard</code> | Cam kết class giống nhau hoặc có mapping version hóa |
| <code>sizeGiB: 20</code> | <code>capacity.minimumStorageGiB: 20</code> | V1 cũng có semantics tối thiểu |
| Thiếu classification | Field v2 hoặc unresolved | Chỉ điền từ nguồn đáng tin hoặc workflow |
| Thiếu consumers | Binding refs v2 hoặc unresolved | Đối soát inventory/ACL; không tự cấp quyền |
| <code>metadata.name</code> | <code>metadata.name</code> | Canonical ID giữ nguyên, kiểm tra scope |

Một converter đúng nghĩa thường cần **đọc context bên ngoài payload** trong giới hạn cho phép, ví dụ biết owner và environment của resource đang tồn tại. Không giả định mọi schema transformation đều là đổi tên field thuần túy.

### 6.2. Trường hợp không thể chuyển an toàn

Giả sử <code>sizeGiB</code> v1 từng có nghĩa **cấp chính xác 20 GiB**. V2 định nghĩa <code>minimumStorageGiB</code> là mức tối thiểu và planner có thể cấp 25 GiB. Không có quy tắc nào bảo đảm v2 vẫn đáp ứng ràng buộc “chính xác 20 GiB”.

Phương án an toàn:

1. Giữ v1 adapter/semantics riêng trong thời gian hỗ trợ.
2. Thiết kế v2 có trường thể hiện chính xác yêu cầu, nếu sản phẩm cần hỗ trợ.
3. Tạo migration workflow để chủ sở hữu xác nhận thay đổi semantics.
4. Từ chối conversion với mã <code>LOSSY_CONVERSION_UNSUPPORTED</code> khi không có phương án tương đương.

**Không dùng converter để tự thay đổi cam kết về dữ liệu và chi phí**.

## 7. Storage version, served version và canonical model

Một kiến trúc có thể **phục vụ nhiều phiên bản API bên ngoài** trong khi **lưu một mô hình canonical bên trong**.

~~~mermaid
flowchart TD
    OLD["Client / manifest v1"] --> API1["API boundary v1"]
    NEW["Client / manifest v2"] --> API2["API boundary v2"]
    API1 --> CONV["Validation + Conversion"]
    API2 --> CONV
    CONV --> CAN["Canonical internal model"]
    CAN --> STORE["Registry / Desired Store"]
    STORE --> CTRL["Policy + Planner + Controller"]
    CTRL --> PROVIDER["Provider adapters"]
    STORE --> READ["Version-aware projection"]
    READ --> API1
    READ --> API2
~~~

Các thuật ngữ:

- **Served version:** phiên bản API/client còn được quyền gửi hoặc đọc.
- **Storage version:** dạng dữ liệu được registry lưu bền vững.
- **Canonical/internal version:** dạng controller và các domain service dùng để xử lý thống nhất.
- **Conversion:** biến đổi representation giữa các dạng mà vẫn giữ semantics được hỗ trợ.
- **Projection:** tạo response phù hợp version client từ internal state.

Served và storage version không bắt buộc giống nhau. Điều này cho phép **nâng backend trước khi dừng client cũ**.

### 7.1. Không để controller hiểu tất cả biến thể cũ vô hạn

Nếu mỗi controller/adapter phải parse v1, v2, v3 với mọi quy tắc riêng, chi phí vận hành tăng nhanh. Một kiến trúc có conversion boundary/canonical model giảm số điểm phải xử lý version. Tuy nhiên canonical cũng cần versioning nội bộ và migration khi data model phát triển.

### 7.2. Conversion khi đọc và khi ghi

- **Write v1:** validate theo v1, resolve alias/default v1, chuyển sang canonical và lưu.
- **Write v2:** validate theo v2, resolve semantics v2, chuyển sang canonical và lưu.
- **Read as v1:** chỉ projection nếu canonical state có thể biểu diễn trung thực trong v1; nếu không, trả lỗi/capability rõ.
- **Read as v2:** projection theo v2, giữ IDs, owner, generation, conditions và quyền đọc.

Không nên trả <code>200 OK</code> với một v1 representation **thiếu dữ liệu quan trọng** mà không cho client biết resource không còn được biểu diễn đầy đủ.

### 7.3. Resource ID không gắn với apiVersion

Một <code>DatabaseClaim</code> giữ canonical ID khi cùng đối tượng được truy cập qua v1 hoặc v2. Không tạo bản sao v2 với ID mới chỉ vì đổi schema, trừ khi có migration thực sự tạo resource logic mới.

## 8. Thiết kế converter giữ được ngữ nghĩa

Converter có hai việc: **kiểm tra điều kiện chuyển đổi** và **biến đổi dữ liệu**. Không nên nhận mọi payload tùy ý rồi dùng default an toàn giả.

### 8.1. Pseudocode từ v1 sang internal

~~~typescript
type V1Claim = {
  apiVersion: "idp.example/v1";
  kind: "DatabaseClaim";
  metadata: { name: string };
  spec: {
    serviceRef: string;
    environmentRef: string;
    engine: string;
    engineVersion: string;
    tier: string;
    sizeGiB: number;
  };
};

type ConversionResult =
  | { ok: true; canonical: CanonicalClaim; warnings: string[] }
  | { ok: false; code: string; fieldPaths: string[]; message: string };

function convertV1ToCanonical(
  input: V1Claim,
  context: VerifiedResourceContext
): ConversionResult {
  if (input.spec.engine !== "postgresql") {
    return {
      ok: false, code: "UNSUPPORTED_ENGINE",
      fieldPaths: ["spec.engine"], message: "Engine chưa có mapping."
    };
  }
  if (!/^[0-9]+$/.test(input.spec.engineVersion)) {
    return {
      ok: false, code: "AMBIGUOUS_VERSION_FORMAT",
      fieldPaths: ["spec.engineVersion"],
      message: "Không thể suy ra major version từ định dạng hiện tại."
    };
  }
  if (!context.sizeGiBMeansMinimum) {
    return {
      ok: false, code: "LOSSY_CONVERSION_UNSUPPORTED",
      fieldPaths: ["spec.sizeGiB"],
      message: "Semantics dung lượng v1 chưa tương đương v2."
    };
  }
  if (!context.classificationVerified) {
    return {
      ok: false, code: "MIGRATION_INPUT_REQUIRED",
      fieldPaths: ["spec.data.classification"],
      message: "Cần xác minh phân loại dữ liệu trước khi migrate."
    };
  }

  return {
    ok: true,
    canonical: {
      id: context.canonicalId,
      serviceRef: input.spec.serviceRef,
      environmentRef: input.spec.environmentRef,
      engine: {
        family: "postgresql",
        majorVersion: input.spec.engineVersion
      },
      serviceClass: mapTierWithPolicy(input.spec.tier, context.policyVersion),
      minimumStorageGiB: input.spec.sizeGiB,
      dataClassification: context.verifiedClassification,
      consumerRefs: context.authorizedConsumerRefs
    },
    warnings: []
  };
}
~~~

Các kiểu <code>CanonicalClaim</code>, <code>VerifiedResourceContext</code> và hàm <code>mapTierWithPolicy</code> ở đây là **pseudocode minh họa**, không phải thư viện có sẵn. Một converter production cần validation đầy đủ, transaction, phân quyền và kiểm soát race.

### 8.2. Những nguyên tắc không được phá

1. Không cấp quyền mới chỉ vì version mới yêu cầu trường <code>consumerRefs</code>.
2. Không đổi data classification xuống mức thấp hơn để conversion thành công.
3. Không thay engine version khi app chưa xác nhận tương thích.
4. Không thay resource identity hoặc ownership chỉ vì đổi representation.
5. Không bỏ mất thông tin v1 nếu sau này còn cần phục hồi hoặc down-convert.
6. Không ghi status Ready từ payload do caller gửi; status thuộc controller.
7. Không chạy migration destructive nếu thiếu backup, owner hoặc rollback/compensation plan.

### 8.3. Round-trip property

Với những đối tượng nằm trong tập có thể biểu diễn ở cả hai phiên bản:

~~~text
v1_input
  -> convert_to_canonical
  -> project_to_v1
  -> v1_output

Mong đợi: normalize(v1_output) tương đương ngữ nghĩa
          với normalize(v1_input), không nhất thiết giống byte.
~~~

Ngoài ra cần kiểm tra:

~~~text
v2_input -> canonical -> v2_output:
  giữ nguyên mọi constraint có ý nghĩa;

v2_input -> canonical -> v1_output:
  nếu v1 thiếu khả năng biểu diễn:
  trả lỗi có giải thích, không silently drop feature.
~~~

Không so chuỗi YAML thuần vì thứ tự key, alias và default có thể khác dù cùng nghĩa.

## 9. Unknown fields, nullable fields và defaulting

Đây là những nguyên nhân phổ biến làm API cũ hỏng khi nâng cấp.

### 9.1. Unknown field

Có hai hướng:

- **Strict input:** từ chối field không biết để phát hiện lỗi gõ sai và tránh mass assignment. Ví dụ client viết <code>backpPolicy</code> không nên bị âm thầm bỏ qua.
- **Tolerant output:** client chấp nhận trường response mới trong những object được công bố mở rộng, nhưng vẫn hiểu và xác minh các trường bắt buộc.

Không buộc request và response có cùng quy tắc unknown field. Có thể dùng DTO riêng cho create/update và read.

### 9.2. Nullable khác omitted

| Payload | Có thể mang nghĩa | Rủi ro khi đổi schema |
| --- | --- | --- |
| Field không có | Dùng default hoặc không yêu cầu | Default mới có thể đổi hành vi |
| <code>field: null</code> | Xóa override, không xác định, hoặc bị cấm | Nếu không định nghĩa, converter đoán sai |
| <code>field: ""</code> | Chuỗi rỗng hợp lệ hoặc lỗi | Một số client dùng empty thay missing |
| <code>field: 0</code> | Số 0 có nghĩa hoặc giá trị không hợp lệ | Không được coi 0 như omitted |

Với dữ liệu có retention/backup, <code>null</code> không nên bị tự hiểu thành “tắt backup” nếu không có hợp đồng rõ ràng.

### 9.3. Bảo toàn default theo version

Giả sử v1 thiếu <code>backup.retentionDays</code> nhưng product class v1 mặc định 7 ngày; v2 mặc định 14 ngày. Khi đọc manifest v1, converter phải giữ semantics của v1 hoặc yêu cầu migration rõ, không áp v2 default rồi nói “compatible”.

Có thể lưu **effective value** hoặc **default source/version** trên resource để kiểm chứng:

~~~yaml
effective:
  backup:
    retentionDays: 7
  provenance:
    - field: backup.retentionDays
      source: platform-default
      productContractVersion: database-standard-v1
~~~

### 9.4. Enum evolution

Nếu v2 thêm class <code>high-throughput</code>, v1 client không nhất thiết hiểu nó. API v1 có thể tiếp tục hiển thị class cũ cho những resource hợp lệ, nhưng không được đổi class của v2 sang <code>standard</code> nếu làm mất cam kết throughput. Một cách xử lý là trả <code>UNREPRESENTABLE_IN_VERSION</code> khi user yêu cầu đọc/sửa resource v2-only qua v1.

## 10. Trạng thái, condition và error code cũng cần versioning

Một API IDP không chỉ có <code>spec</code>. Những client tự động thường phụ thuộc vào status và error semantics để chờ deployment hoặc tự thử lại.

### 10.1. Phân biệt status và operation

- <code>operation.phase=Succeeded</code>: một lần thay đổi đã hoàn thành.
- <code>resource.status.phase=Ready</code>: resource hiện đáp ứng điều kiện sử dụng.
- <code>service.lifecycle=active</code>: service logic chưa bị retired.
- <code>deployment.health=Degraded</code>: workload hiện có vấn đề vận hành.

Khi đổi schema, không được gộp các trường này mà vẫn dùng tên <code>status</code> như cũ. Client có thể chờ tới khi nhận Ready nhưng nếu field mới chỉ phản ánh instance tồn tại, pipeline sẽ tiếp tục quá sớm.

### 10.2. Định nghĩa Ready có thể là breaking change

Ví dụ v1 gọi <code>Ready</code> khi provider tạo database; v2 chỉ gọi Ready khi network và binding đã được xác nhận. Đây có thể là **cải thiện an toàn**, nhưng nó thay đổi thời điểm Ready và có thể làm client cũ timeout. Cần xác định chiến lược tương thích:

1. Giữ response v1 với semantics cũ trong cửa sổ hỗ trợ, kèm cảnh báo/deprecation (chỉ nếu không gây nguy hiểm).
2. Cung cấp condition mới như <code>ConsumerAccessReady</code> và hướng dẫn client nâng cấp.
3. Nếu semantics cũ không an toàn, công bố breaking change cùng migration plan/override thời gian hợp lý.
4. Đo các client hiện còn dùng <code>Ready</code> theo nghĩa cũ để hỗ trợ chuyển.

Không giữ hành vi không an toàn chỉ vì tương thích mãi mãi; nhưng cũng không sửa lặng lẽ khiến automation sai.

### 10.3. Error codes phải ổn định trong phạm vi version

Ví dụ một CLI xử lý <code>QUOTA_EXCEEDED</code> bằng cách đề nghị xin quota, còn <code>PROVIDER_UNAVAILABLE</code> bằng retry/backoff. Nếu v2 dùng <code>RESOURCE_CONSTRAINT</code> cho cả hai, client có thể chọn hành động sai.

Một catalog lỗi nên có:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| <code>code</code> | Máy đọc được, ổn định |
| <code>category</code> | Validation, policy, capacity, dependency, transient, internal |
| <code>retryable</code> | Có thể thử lại theo điều kiện nào |
| <code>fieldErrors</code> | Trường input gây lỗi |
| <code>requestId/operationId</code> | Truy vết trong support |
| <code>nextActions</code> | Đường sửa lỗi hoặc xin phê duyệt |
| <code>introducedIn</code> | Version mà code xuất hiện |
| <code>deprecatedIn</code> | Khi code bị thay thế, nếu có |

Thông điệp con người có thể dịch hoặc thay câu chữ; client không nên parse message để xác định logic.

### 10.4. Các phase mới phải có fallback

Nếu thêm <code>WaitingForApproval</code>, client cũ có thể coi nó là trạng thái **không terminal** và tiếp tục polling, hoặc dùng version-aware mapping. Không để client mặc định mọi phase lạ là thành công. Contract nên nêu rõ terminal set và cách xử lý unknown.

## 11. Stable IDs, owner và dependency graph khi chuyển schema

Versioning của data model không chỉ đổi field. Nó còn tác động các tham chiếu:

- System → Service → Component.
- Service → LogicalResource → ResourceInstance.
- Component/Deployment → ResourceBinding.
- Resource → Team owner và support route.
- Environment → policy, placement và access scope.

### 11.1. Giữ nguyên canonical identity

Một resource có thể được đọc như v1 hay v2 nhưng giữ cùng <code>resourceId</code>. Không tạo ra bản sao “v2 resource” mới nếu đây chỉ là thay representation. Khi backend được thay thế thực sự, <code>ResourceInstance</code> mới có ID mới, còn logical resource ID có thể giữ nếu hợp đồng nhu cầu không đổi.

### 11.2. Đổi ref format có thể phá compatibility

Giả sử v1 dùng <code>team-rentals</code>, v2 dùng <code>team:org-rental/team-rentals</code>. Converter phải phân giải alias theo tenant và xác định duy nhất; nếu có nhiều team cùng tên, không được đoán. Registry có thể giữ alias/deprecation mapping có thời hạn, audit nguồn và canonical ID.

### 11.3. Không gán owner tùy tiện khi schema mới yêu cầu

Nếu v2 yêu cầu <code>ownerTeamRef</code> nhưng v1 chỉ có email cá nhân hoặc thiếu owner, converter không nên tự dùng team platform làm owner của mọi resource. Hãy truy directory/các nguồn đáng tin; nếu chưa chắc, đánh dấu <code>OwnershipReviewRequired</code> và chặn thay đổi nguy hiểm theo policy.

### 11.4. Migration phải giữ binding graph

Nếu v2 đổi trường <code>consumer</code> thành danh sách <code>consumerRefs</code>, chuyển đổi phải giữ **tất cả** consumer và các action được cấp. Không nên tự cấp quyền <code>write</code> khi trước đây chỉ có <code>read</code>. Việc tách quyền cần kiểm tra actual provider ACL và policy; schema mới chỉ là representation.

## 12. Chiến lược expand → migrate → contract

Đây là một cách triển khai thay đổi an toàn qua nhiều client và controller.

~~~mermaid
flowchart LR
    EXP["Expand: thêm schema và conversion, giữ v1"] --> OBS["Observe: đo usage + tests"]
    OBS --> MIG["Migrate: client, manifest, storage"]
    MIG --> VERIFY["Verify: contract + runtime checks"]
    VERIFY --> DEP["Deprecate v1 với thông báo"]
    DEP --> CONTRACT["Contract: ngừng phục vụ v1 có kiểm soát"]
~~~

### 12.1. Expand: thêm khả năng trước khi yêu cầu client đổi

- Registry/API chấp nhận v1 và v2 trong phạm vi cam kết.
- Bổ sung validation, conversion và canonical model.
- Controller/adapter hiểu representation canonical, không phải client version.
- Portal/CLI mới có thể gửi v2, nhưng client cũ vẫn hoạt động.
- Telemetry ghi version được request và conversion warnings.

**Không** ngừng v1 ngay khi vừa ship endpoint v2.

### 12.2. Migrate: chuyển dữ liệu và người dùng

- Chuyển template và SDK mới sang v2.
- Quét manifest cũ được platform quản lý hoặc các consumer tự nguyện nâng cấp.
- Nếu migration tự động an toàn, dùng dry-run, preview/diff và ghi lại bản gốc theo retention.
- Nếu semantics không tương đương, tạo workflow yêu cầu owner xác nhận.
- Kiểm tra identity, refs, classifications, bindings và policies sau chuyển.
- Phân loại những manifest không thể tự động chuyển để hỗ trợ theo nhóm.

### 12.3. Verify: so hợp đồng và hành vi

Không chỉ kiểm tra mọi file parse được. Cần xác minh:

- V1 và V2 resolution đưa ra class/capability tương đương khi cùng ý định.
- Không tạo database/broker duplicate.
- Owner, tenant, environment và binding không đổi ngoài các thay đổi được phê duyệt.
- Effective policy, data residency, backup và readiness vẫn đúng.
- Rollback/compensation hoạt động với thay đổi cho phép quay lại.

### 12.4. Contract: ngừng v1 theo cam kết

Chỉ khi số client còn dùng v1 đã được xử lý, deadline deprecation đã được thông báo và khả năng phục hồi được kiểm tra, mới ngừng v1. Nếu còn consumer quan trọng chưa nâng cấp, quyết định có thể là **gia hạn hỗ trợ có thời hạn** hoặc tạo compatibility gateway giới hạn; đừng xóa API một cách bất ngờ.

### 12.5. Ví dụ rollout nhiều bước

| Giai đoạn | API v1 | API v2 | Storage | Client và template |
| --- | --- | --- | --- | --- |
| A — hiện trạng | Phục vụ | Chưa | Canonical v1 | Chỉ v1 |
| B — expand | Phục vụ | Phục vụ | Canonical có converter | v1 và v2 |
| C — migrate | Phục vụ, cảnh báo deprecation | Phục vụ | Chuyển dần sang canonical mới | Template mới v2, CI cũ còn v1 |
| D — verify | Chỉ các client còn hỗ trợ | Phục vụ | Đã xác nhận migration | Đo version usage, sửa trường hợp lỗi |
| E — contract | Ngừng theo thông báo | Phục vụ | Dữ liệu mới | Chỉ v2 hoặc gateway đã công bố |

Những giai đoạn này là kế hoạch tham khảo. Kiến trúc thật phải xác định điểm rollback của storage migration và khả năng downgrade.

## 13. Lập kế hoạch migration dữ liệu bền vững

Nếu IDP có registry chứa hàng nghìn resource declarations, migration cần an toàn trước mất điện, retry và thay đổi đồng thời.

### 13.1. Nguyên tắc vận hành

1. **Inventory:** đếm object theo kind/version, owner, environment, criticality.
2. **Classify:** trường hợp converter lossless, trường hợp cần context và trường hợp cần approval.
3. **Dry-run:** không ghi, xuất báo cáo các field khác biệt và blockers.
4. **Backup/snapshot:** theo yêu cầu phục hồi; biết cách khôi phục trước write.
5. **Batch:** giới hạn kích thước batch, phân nhóm theo tenant/service để giảm blast radius.
6. **Optimistic concurrency:** không ghi đè object đã được developer sửa trong lúc migration.
7. **Idempotency:** retry cùng object/version không tạo bản sao hoặc thay nhiều lần.
8. **Audit:** ghi ID, sourceVersion, targetVersion, conversion policy và kết quả.
9. **Post-migration validation:** đọc lại canonical/projection và kiểm tra effective/observed.
10. **Rollback hoặc forward-fix:** kế hoạch phục hồi theo tính chất thay đổi, không mặc định mọi migration reversible.

### 13.2. Ví dụ một migration job record

~~~yaml
apiVersion: idp.example/v1
kind: SchemaMigrationJob
metadata:
  id: schema-migration-databaseclaim-001
spec:
  kind: DatabaseClaim
  sourceVersion: idp.example/v1
  targetVersion: idp.example/v2
  mode: dry-run
  scope:
    environmentClasses:
      - non-production
  validation:
    requireLosslessConversion: true
    verifyReferences: true
    compareEffectiveContracts: true
status:
  phase: Completed
  scanned: 120
  convertible: 105
  needsOwnerReview: 12
  rejected: 3
  reportRef: report:schema-migration-001
~~~

Những con số **chỉ là dữ liệu giả định**. Job status là observed-only, không cho client tự đặt <code>Completed</code> trong create request. Trước khi chạy thực, cần xác định xem migration chỉ đổi metadata hay có hành động provider; không gom hai việc mà không có biện pháp kiểm soát riêng.

### 13.3. Migration dữ liệu và migration hạ tầng khác nhau

Một schema migration có thể chỉ đổi shape của metadata mà không đụng database instance. Ngược lại, đổi class hoặc engine semantics có thể cần **migrating actual resource**: backup, restore, replication, cutover, validation và cleanup. Cần phân biệt để developer không nghĩ “migrate schema” sẽ tự động nâng engine hay chuyển cloud provider.

## 14. Rollback và khả năng chuyển ngược

Khi thay đổi schema rollout gặp sự cố, rollback phiên bản API có thể đơn giản hơn rollback dữ liệu storage đã chuyển.

### 14.1. Câu hỏi bắt buộc trước rollout

- Có thể phục vụ lại API v1 khi storage đã canonical v2 không?
- V1 converter có đủ khả năng đọc các object đã dùng tính năng chỉ có ở v2?
- Có snapshot/backup registry và cách kiểm tra khôi phục?
- Nếu controller v2 đã áp dụng policy mới xuống provider, rollback API có làm runtime đổi ngược ngoài ý muốn?
- Có thể tắt feature v2 mới mà không xóa dữ liệu người dùng?
- Những operation đang chạy khi rollback sẽ tiếp tục hay tạm dừng như thế nào?

### 14.2. “Rollback” không luôn có nghĩa tự động downgrade

Nếu v2 cho phép một loại resource mới mà v1 không biểu diễn được, ép downgrade sẽ mất dữ liệu. Có thể cần **roll forward** sau khi sửa lỗi, hoặc tạm chặn các thao tác mới trong khi giữ canonical storage. Trước khi triển khai, nên định nghĩa **rollback envelope**: thành phần nào có thể quay lại và trong điều kiện nào.

### 14.3. Ưu tiên feature gates cho khả năng mới

Một tính năng v2 như shared database access có thể được bật theo tenant hoặc environment, có telemetry và kill switch ở policy/admission. Khi lỗi, nền tảng có thể ngăn tạo thêm resource loại đó mà không phải xóa schema mới hoặc phá các resource đã có.

## 15. Kiểm thử compatibility: từ JSON Schema đến behavior

Một bộ test tốt gồm nhiều tầng khác nhau.

| Tầng kiểm thử | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Schema validation** | Đúng type/required/enum | V1 manifest cũ vẫn hợp lệ trong cửa sổ hỗ trợ |
| **Golden fixtures** | Đọc bộ manifest thực đại diện | DatabaseClaim staging/prod đã được chuẩn hóa |
| **Conversion tests** | Mapping đúng và không mất nghĩa | sizeGiB minimum ↔ capacity.minimumStorageGiB |
| **Round-trip tests** | V1 → canonical → V1 giữ semantics | Không mất ID, owner, constraints |
| **Negative tests** | Từ chối chuyển đổi không an toàn | V1 exact size không thể thành v2 minimum |
| **Contract tests** | API response/HTTP/error/status ổn định | 202/operation/Ready theo phiên bản |
| **Consumer-driven tests** | SDK/CLI/template cũ không hỏng | CLI v1 chờ operation được hỗ trợ |
| **Policy tests** | Quyền và data residency không đổi bất ngờ | Cross-tenant binding vẫn bị từ chối |
| **Controller integration** | Desired/effective/observed hội tụ đúng | Không tạo duplicate khi upgrade schema |
| **Provider conformance** | Backend đáp ứng class đã công bố | Backup, engine, access theo class |
| **Canary/shadow read** | Quan sát lỗi thực với phạm vi nhỏ | So projection v1/v2 trên resource thử nghiệm |

### 15.1. Các property đáng kiểm tra

- **ID preservation:** chuyển representation không đổi canonical resource ID.
- **Owner preservation:** giữ đúng accountable owner/team.
- **Scope preservation:** tenant, environment, region/data residency không bị nới.
- **Permission preservation:** chuyển binding không làm tăng quyền bất ngờ.
- **Semantic equality:** behavior được bảo đảm tương đương cho trường chuyển được.
- **Idempotency:** migrate lại object không tạo thêm instance hoặc duplicate binding.
- **No silent truncation:** không lặng lẽ loại field mang ý nghĩa mà v1 không thể biểu diễn.
- **Error stability:** mã lỗi, tính retry và terminal conditions không đổi ngoài hợp đồng.
- **Round-trip stability:** v1 → canonical → v1 giữ ngữ nghĩa trong tập có thể chuyển.
- **Revision isolation:** observation của generation cũ không bị gắn nhầm vào generation mới.

### 15.2. Ví dụ test bảng chuyển đổi

~~~typescript
// Pseudocode test, không phải một framework cụ thể
const cases = [
  {
    name: "minimum capacity preserved",
    v1: { engineVersion: "16", sizeGiB: 20, tier: "standard" },
    expectedV2: {
      engine: { majorVersion: "16" },
      capacity: { minimumStorageGiB: 20 },
      class: "standard"
    }
  },
  {
    name: "unsupported patch version rejected",
    v1: { engineVersion: "16.2", sizeGiB: 20, tier: "standard" },
    expectedError: "AMBIGUOUS_VERSION_FORMAT"
  }
];

for (const item of cases) {
  const result = convertFixture(item.v1, verifiedContext);
  assertMeaningfulFieldsOrError(result, item);
}
~~~

Đây chỉ là mẫu test logic; muốn dùng thực tế cần định nghĩa fixture đầy đủ và những hàm hỗ trợ. Quan trọng là test **đầu ra theo semantics**, không chỉ so snapshot JSON mà không hiểu class.

### 15.3. Thử trên manifest hiện có nhưng không sửa tùy tiện

Trước khi công bố v2, nền tảng có thể thống kê các phiên bản manifest đang được dùng và chạy **read-only/dry-run conversion**. Những manifest quan trọng phải được đối chiếu với owner và trạng thái hạ tầng. Không tự sửa repository của consumer ngoài quyền hoặc không thông báo khi chuyển đổi mang rủi ro.

## 16. Tích hợp versioning với service catalog và template

### 16.1. Service catalog

Catalog cần theo dõi:

- Canonical ID, kind, owner, lifecycle và các refs.
- Schema version được yêu cầu và canonical storage version.
- Condition liên quan compatibility/migration.
- Các resource cần owner review khi v2 yêu cầu metadata mới.
- Dependency graph trước/sau khi schema thay đổi.

Nếu v2 chuyển từ một <code>owner</code> string sang <code>ownerTeamRef</code>, phải giữ được khả năng truy vấn ownership cho các client đang dùng v1. Không để catalog đột nhiên mất owner trên dashboard chỉ vì một field đã đổi tên.

### 16.2. Template

Template sinh manifest nên **pin version cụ thể của schema** hoặc có range tương thích được chứng minh. Ví dụ template v4 sinh <code>idp.example/v2</code>; repo đã sinh từ template v2 vẫn có manifest v1. Cập nhật template **không tự chuyển đổi** mọi repo cũ.

Cần cung cấp:

- Migration guide hoặc codemod cho manifest.
- Changelog ghi breaking changes.
- Schema-aware validation trong CI.
- Tài liệu hạn hỗ trợ các template/schema cũ.
- Đường nâng cấp riêng cho trường hợp cần người chịu trách nhiệm dữ liệu xác nhận.

### 16.3. Portal/CLI/SDK

Portal có thể hỗ trợ v1 và v2 ở giai đoạn chuyển, nhưng tránh cho form v2 tạo dữ liệu không thể chỉnh qua UI v1 mà không cảnh báo. CLI nên đưa ra lỗi rõ khi gặp resource chỉ biểu diễn được ở v2; không cố bỏ qua các field quan trọng rồi update.

SDK nên có model theo version hoặc adapter rõ ràng. Client không nên phụ thuộc vào error message tiếng Việt hay thứ tự JSON key.

## 17. Phiên bản hóa policy và service class

Ngay cả khi schema không đổi, **policy** hoặc cam kết của class có thể thay. Đây là một chiều versioning song song.

Ví dụ <code>DatabaseClaim class=standard</code> có thể trải qua:

| Product contract version | Backup expectation | Network baseline | Tác động |
| --- | --- | --- | --- |
| Standard v1 | Backup theo policy v1 | Private profile v1 | Resource đã được cấp trước đây |
| Standard v2 | Backup profile tăng yêu cầu | Private profile v2 | Có thể cần migration/reconcile |
| Standard v3 | Điều kiện khôi phục bổ sung | Quyền tối thiểu nâng cao | Phải kiểm chứng khả năng backend |

Đây là phiên bản **minh họa**, không tự gán SLA hoặc retention cụ thể khi chưa có quyết định sản phẩm.

### 17.1. Pin hay continuously managed?

Có thể chọn:

- **Pinned class revision:** resource giữ version contract đã tạo.
- **Continuously managed:** controller đưa resource tới policy mới theo rollout.
- **Approval-gated:** thay đổi có ảnh hưởng dữ liệu/chi phí/downtime cần owner phê duyệt.

Trong cả ba, cần lưu **effective/policy revision** và quan sát backend có đạt revision mới hay chưa. Nếu desired generation không đổi nhưng policy thay, chỉ so <code>observedGeneration</code> là chưa đủ.

### 17.2. Không đánh tráo provider capability thành service contract

Provider A và B đều có “automated backup” không có nghĩa khả năng restore giống nhau. Khi đổi adapter hoặc backend, phải chạy conformance tests theo **product contract đã công bố**, không chỉ kiểm tra schema có cùng trường.

## 18. Quản lý lifecycle của các version

Đừng coi versioning là thao tác đặt tên <code>v2</code>. Nó là một **chu trình sản phẩm** có ngày công bố, thời gian hỗ trợ và người chịu trách nhiệm.

### 18.1. Trạng thái phiên bản

Có thể dùng:

- **Preview:** thử nghiệm, giới hạn tenant/class, không hứa ổn định đầy đủ.
- **Supported:** được tài liệu hóa, có test và support route.
- **Deprecated:** vẫn hoạt động trong cửa sổ chuyển đổi nhưng không khuyến khích dùng mới.
- **Retired:** không còn phục vụ; có archive/migration path phù hợp.

“Deprecated” không đồng nghĩa “đã ngừng chạy”. Nếu vẫn phục vụ v1, phải tiếp tục kiểm thử những hành vi được cam kết hoặc công bố chính xác giới hạn còn lại.

### 18.2. Chính sách công bố

Mỗi breaking change nên có:

1. **Lý do thay đổi** và lợi ích sản phẩm.
2. **Đối tượng ảnh hưởng:** những kind, field, client, template, SDK, tenant nào.
3. **So sánh v1/v2:** cấu trúc, default, enum, status, error, semantics.
4. **Migration guide/codemod** với ví dụ trước/sau.
5. **Kế hoạch hỗ trợ:** thời hạn, các mốc cảnh báo, người liên hệ.
6. **Cơ chế phát hiện client chưa nâng cấp** và đường xin hỗ trợ.
7. **Kế hoạch rollback/forward-fix** và rủi ro không thể downgrade.
8. **Runbook** cho trường hợp converter lỗi hoặc tài nguyên chưa hội tụ.

Không tự đưa ra thời hạn EOL chung cho mọi product. Chính sách support phải căn cứ dữ liệu usage, criticality, năng lực vận hành và quyết định tổ chức.

### 18.3. Thông báo đúng chủ thể

Với shared logical resource, thay đổi schema có thể ảnh hưởng producer, consumer và operator. Từ catalog graph, tìm các team đang dùng topic/queue, chủ sở hữu event contract và support route để gửi thông báo. Chỉ liên hệ owner của broker có thể bỏ sót những consumer nghiệp vụ.

## 19. Telemetry: biết khi nào có thể retire một version

Để không phán đoán rằng “không ai dùng v1 nữa”, cần đo thực tế:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Requests theo apiVersion, client identity và endpoint | Client nào còn gửi v1 |
| Resource counts theo stored/served version | Còn dữ liệu nào phải migrate |
| Conversion success/failure theo reason | Những field nào gây vướng |
| Unknown/unsupported field errors | Client nào cần hướng dẫn |
| Version-specific operation failure | Hỏng do version hay provider |
| Contract test coverage | Loại resource/consumer nào đã thử |
| Status/Ready semantic errors | Client có hiểu sai readiness không |
| Migration dry-run blockers | Số object cần chủ sở hữu quyết định |
| Deprecated version usage trend | Tiến độ chuyển đổi |
| Support tickets theo migration | Ma sát của developer |

Telemetry nên dùng **team/service identity** khi phù hợp, không tự thu thập secret hoặc dữ liệu nhạy cảm. Log raw request trong quá trình migration có thể chứa credential/payload cần bảo vệ. Cần áp dụng retention, sampling và permission phù hợp.

### 19.1. Đừng dùng tổng số request làm tiêu chí duy nhất

Một client v1 chỉ deploy production mỗi quý có thể không xuất hiện trong tuần quan sát nhưng vẫn quan trọng. Kết hợp request telemetry với **repo/manifest inventory**, owner review và lịch release của các service critical trước khi retire v1.

### 19.2. Đo trải nghiệm thay vì chỉ tỉ lệ conversion

Nếu 99% manifest tự động chuyển nhưng 1% còn lại gồm toàn resource production critical, vẫn chưa thể coi rollout thành công. Theo dõi time to migrate, tỷ lệ cần hỗ trợ thủ công, false policy rejection, số lần deploy bị chặn, thời gian tìm lỗi và mức hài lòng của developer.

## 20. Quyết định kiến trúc: khi nào cần v2 thay vì chỉ thêm field?

Không phải mọi thay đổi đều cần tăng major version. Một tiêu chí quyết định:

~~~mermaid
flowchart TD
    CHANGE["Đề xuất sửa data model"] --> SEM{"Thay đổi semantics / bỏ field cũ?"}
    SEM -->|"Có"| VERSION["Version mới hoặc migration explicit"]
    SEM -->|"Không"| STRICT{"Client hiện có chịu được thay đổi?"}
    STRICT -->|"Không/Chưa rõ"| TEST["Kiểm thử client và mở rộng có kiểm soát"]
    TEST --> DECIDE{"Có thể hỗ trợ tương thích?"}
    DECIDE -->|"Không"| VERSION
    DECIDE -->|"Có"| ADD["Additive change trong version hiện hành"]
    STRICT -->|"Có"| ADD
    ADD --> CONFORM["Schema + contract + policy tests"]
    VERSION --> CONFORM
    CONFORM --> ROLL["Expand → Migrate → Verify → Contract"]
~~~

Nếu thay đổi chỉ bổ sung trường response optional và client contract cho phép, có thể giữ v1. Nếu đổi <code>sizeGiB</code> từ “exact” sang “minimum” hoặc làm <code>Ready</code> mang nghĩa khác, phải xử lý như breaking change dù không đổi JSON shape.

### 20.1. Checklist review một pull request schema

- Đã xác định consumer/producer và mức hỗ trợ chưa?
- Field mới thuộc user spec, platform effective hay controller status?
- Required/optional/null/default đã được mô tả chưa?
- Có ảnh hưởng engine, region, IAM, retention, quota hoặc chi phí không?
- V1 manifest cũ có còn parse và hội tụ đúng không?
- V2 resource mới có down-convert được không? Nếu không, lỗi nào trả?
- Canonical ID, owner, refs và bindings có được giữ không?
- Có thay semantics của phase, Ready, error hoặc retryable không?
- Có conversion/round-trip tests và golden fixtures không?
- Có phương án rollout, rollback, telemetry, communication và support không?
- Có loại backend nào chưa đáp ứng service contract mới không?
- Có cần approval từ security/data governance hoặc team sở hữu dữ liệu không?

## 21. Sai lầm phổ biến và cách sửa

| Sai lầm | Hệ quả | Hướng cải thiện |
| --- | --- | --- |
| Coi đổi field là refactor nội bộ | CI/manifest cũ hỏng | Quản lý public schema như hợp đồng sản phẩm |
| Giữ tên field nhưng đổi nghĩa | Sai hành vi âm thầm, mất dữ liệu | Semantic versioning hoặc migration explicit |
| Thêm required field không có default/migration | Client cũ bị từ chối | Expand trước và giữ tương thích |
| Đổi default ngầm | Resource cùng manifest nhưng khác behavior | Pin default/version và công bố |
| Luôn bỏ unknown fields | Lỗi gõ sai, mất ràng buộc | Strict request và error field-aware |
| Luôn từ chối unknown response fields ở client | Client cũ chết khi thêm metadata | Tolerant reader có giới hạn |
| Tự down-convert mọi v2 resource sang v1 | Mất feature/dữ liệu quan trọng | Từ chối projection lossy |
| Dùng provider ID làm resource ID | Đổi backend mất tham chiếu | Canonical identity ổn định |
| Tự gán owner khi đổi schema | Governance sai, quyền bị nới | Verify references hoặc owner review |
| Lẫn schema version và generation | Status cho revision cũ bị hiểu nhầm | Trường riêng, semantics rõ |
| Không version hóa policy/class | Hành vi thay nhưng không truy vết | Effective revision và policyVersion |
| Chỉ test JSON Schema | Mất semantic compatibility | Contract/behavior/conformance tests |
| Migrate registry và production resource đồng thời | Blast radius khó kiểm soát | Tách metadata migration và infrastructure change |
| Không có dry-run hoặc checkpoint | Khó phục hồi khi lỗi | Batch, idempotency, audit, rollback envelope |
| Bỏ v1 ngay khi có v2 | Template/CLI cũ hỏng | Expand/migrate/contract với telemetry |
| Dựa vào một tuần không có request v1 | Bỏ sót job theo tháng/quý | Kết hợp inventory và owner review |
| Client parse error message | Localization đổi làm automation sai | Code ổn định và version-aware |
| Không kiểm tra shared consumer graph | Sửa event/topic làm service khác hỏng | Truy dependency và thông báo consumer |

## 22. Bài thực hành: nâng DatabaseClaim từ v1 sang v2

**Bối cảnh:** tổ chức có 150 manifest DatabaseClaim v1 trong nhiều repository. V1 dùng <code>sizeGiB</code>, <code>tier</code> và <code>engineVersion</code>; hiện tại nhóm platform muốn chuyển sang schema v2 với <code>capacity.minimumStorageGiB</code>, <code>class</code>, <code>engine.majorVersion</code> và thêm classification/consumerRefs. Một số database production đã có dữ liệu confidential. Template mới sẽ tạo v2, trong khi một CLI cũ vẫn gọi v1.

### 22.1. Nhiệm vụ A — Phân loại thay đổi

1. Với mỗi cặp field v1/v2, xác định đổi tên, đổi type, đổi semantics hay thêm field.
2. Giả sử v1 <code>sizeGiB</code> là minimum. Viết mapping sang v2 và property test.
3. Giả sử một số client cũ dùng <code>engineVersion: "16.2"</code>. Tại sao không được tự lấy <code>16</code> mà bỏ thông tin?
4. Vì sao không được default mọi resource không có classification thành <code>internal</code>?
5. Đề xuất cách chuyển danh sách consumer khi v1 chỉ có endpoint/ACL ở provider.
6. Xác định trường hợp nào converter phải báo <code>MIGRATION_INPUT_REQUIRED</code> hoặc <code>LOSSY_CONVERSION_UNSUPPORTED</code>.

### 22.2. Nhiệm vụ B — Thiết kế API và conversion

1. Vẽ luồng **v1/v2 API → converter → canonical store → controller/adapter**.
2. Viết response cho một manifest v1 không thể chuyển vì classification chưa được xác minh.
3. Đề xuất cách giữ canonical ID và owner khi đọc bằng v1 hoặc v2.
4. Thiết kế cách xử lý khi client v1 muốn sửa resource dùng feature chỉ có ở v2.
5. Định nghĩa cách giữ default backup v1 và cách policy v2 được áp dụng cho resource mới.
6. Nêu cách giữ condition <code>Ready</code> đáng tin khi effective policy thay đổi độc lập với desired generation.

### 22.3. Nhiệm vụ C — Rollout và kiểm thử

1. Lập kế hoạch expand/migrate/verify/contract cho các client, template và registry.
2. Thiết kế dry-run báo số resource lossless, cần owner review và unconvertible.
3. Viết tối thiểu 8 test gồm round-trip, negative conversion, security, binding, lifecycle và status.
4. Xác định checkpoint/backup và giới hạn batch cho production.
5. Đề xuất đường rollback nếu canonical v2 đã có feature không thể down-convert.
6. Chọn 4 metric để quyết định có thể retire v1 hay chưa.

### 22.4. Một hướng giải tham khảo

**Mapping:** <code>sizeGiB</code> → <code>capacity.minimumStorageGiB</code> khi semantics minimum được xác nhận; <code>tier</code> → <code>class</code> khi product contract tương đương; <code>engineVersion</code> → <code>engine.majorVersion</code> chỉ với format major-only. Những phiên bản đầy đủ như <code>16.2</code> cần chính sách rõ, không cắt bỏ tùy ý.

**Classification và consumer:** đọc từ nguồn đã được kiểm chứng; nếu thiếu phải xin xác nhận hoặc lưu trạng thái chưa hoàn tất, không tự tạo binding. Nếu cần phê duyệt trước khi migration, không đánh dấu Ready/migrated khi chưa có chứng cứ.

**Architecture:** API v1/v2 cùng hướng về canonical model; response version-aware và có lỗi khi v1 không biểu diễn được v2. ID logic, owner, environment và policy boundary được bảo toàn.

**Rollout:** triển khai converter/registry trước, mở v2 có feature gate, canary/dry-run với non-production, nâng template/CLI, migration theo nhóm với checkpoint, kiểm tra tài nguyên production, đo usage v1 và công bố deprecation. Ngừng v1 chỉ sau xác nhận đủ client quan trọng đã chuyển.

**Tests:** round-trip, old fixture, default preservation, refusal of lossy conversion, permission/tenant isolation, canonical ID stability, binding access parity, provider no-duplicate, Ready conditions và stale generation.

**Metrics:** requests v1 theo client, số manifest còn v1 theo owner, conversion blockers theo reason, số ticket hoặc deployment failure liên quan migration.

## 23. Câu hỏi tự kiểm tra

**Câu 1.** <code>apiVersion=v2</code> có nghĩa resource đang ở <code>generation=2</code>?  
**Đáp án:** Không. Schema version và desired generation độc lập.

**Câu 2.** Thêm field optional luôn backward compatible?  
**Đáp án:** Không chắc. Client có thể strict, default mới có thể đổi semantics và các công cụ cũ có thể không bỏ qua field.

**Câu 3.** Đổi <code>sizeGiB</code> thành <code>minimumStorageGiB</code> có phải chỉ đổi tên?  
**Đáp án:** Chỉ khi semantics v1 cũng là minimum; nếu v1 yêu cầu dung lượng chính xác thì đây là thay đổi nghĩa.

**Câu 4.** Converter có được hạ classification để dễ migrate?  
**Đáp án:** Không. Cần nguồn tin cậy và chính sách dữ liệu.

**Câu 5.** Client v1 có bắt buộc sửa được resource v2 dùng feature v1 không biểu diễn được?  
**Đáp án:** Không. Cần báo lỗi rõ hoặc workflow nâng cấp; không silently drop feature.

**Câu 6.** Đổi backend cloud cần luôn tăng major API version?  
**Đáp án:** Không, nếu developer-facing contract không đổi và adapter đáp ứng đầy đủ.

**Câu 7.** Vì sao cần round-trip test?  
**Đáp án:** Kiểm tra conversion đi rồi về giữ ngữ nghĩa và dữ liệu trong tập hỗ trợ.

**Câu 8.** Thay default retention mà JSON Schema giữ nguyên có thể phá compatibility không?  
**Đáp án:** Có. Hành vi retention ảnh hưởng consumer và dữ liệu.

**Câu 9.** API trả HTTP 202 sau migration request; đã có thể xóa storage v1 chưa?  
**Đáp án:** Chưa. Phải kiểm tra operation hoàn tất và post-migration validation.

**Câu 10.** Chỉ cần đo request v1 trong 7 ngày là đủ quyết định EOL?  
**Đáp án:** Không. Cần inventory, job định kỳ và owner review.

**Câu 11.** Một resource đổi representation từ v1 sang v2 có nên đổi canonical ID?  
**Đáp án:** Không nếu vẫn là cùng resource logic; migration instance thực là trường hợp khác.

**Câu 12.** Có nên dùng error message làm điều kiện retry trong SDK?  
**Đáp án:** Không. Dùng error code/retry semantics được công bố.

**Câu 13.** Nếu status <code>Ready</code> đổi nghĩa thì sao?  
**Đáp án:** Có thể là breaking semantic change, cần versioning/migration/tests.

**Câu 14.** Schema migration có phải luôn nâng database engine?  
**Đáp án:** Không. Migration representation của metadata khác thay đổi infrastructure.

**Câu 15.** Vì sao API không nên vội xóa v1 khi v2 đã được phát hành?  
**Đáp án:** Còn nhiều client/template/CI phụ thuộc v1; cần expand–migrate–verify–contract.

## 24. Checklist hoàn tất thay đổi schema

Một thay đổi schema có thể coi là sẵn sàng để rollout khi:

- [ ] Product/API owner xác nhận phạm vi, consumer và loại thay đổi.
- [ ] Schema v1/v2 và semantics field được tài liệu hóa.
- [ ] Default, enum, unknown/null/required handling được định nghĩa.
- [ ] Converter bảo toàn canonical ID, scope, owner và quyền.
- [ ] Trường hợp lossless/needs-review/unrepresentable được phân loại.
- [ ] API response, status, phase, error code vẫn tương thích theo contract.
- [ ] Policy/default/service-class revision được kiểm soát.
- [ ] Có golden fixtures, conversion tests, round-trip, negative và conformance tests.
- [ ] Có dry-run, backup/checkpoint, concurrency/idempotency và audit.
- [ ] Có canary, feature gate, rollback/forward-fix plan.
- [ ] Portal, CLI, SDK, template và CI validation được hướng dẫn nâng cấp.
- [ ] Có usage telemetry, danh sách owner cần xử lý và lịch deprecation.
- [ ] Có support route/runbook cho trường hợp lỗi migration.
- [ ] Không khẳng định hoàn thành trước khi readback/observation và tests đạt.

## 25. Ghi nhớ

**Phiên bản hóa schema là quản trị hợp đồng của sản phẩm nền tảng.** Mục tiêu không phải giữ mọi trường cũ mãi mãi, cũng không phải tạo <code>v2</code> mỗi khi thêm một property. Mục tiêu là giúp developer, template, automation và controller **tiếp tục hiểu đúng cùng một tài nguyên**, trong khi platform có thể mở rộng năng lực, chính sách và provider implementation.

Một chiến lược bền vững tách rõ **apiVersion**, **product policy revision**, **resource generation**, **canonical identity** và **observed state**; dùng conversion có kiểm tra ngữ nghĩa; triển khai theo **expand → migrate → verify → contract**; và kiểm thử cả cú pháp lẫn hành vi, quyền, binding và readiness.

Khi service catalog giữ được ID/quan hệ, template có đường nâng cấp, self-service API bảo toàn contract và guardrail không bị nới âm thầm, IDP có thể phát triển mà không đẩy chi phí thay đổi lên từng nhóm developer. Khả năng tiến hóa có kiểm soát ấy là một điều kiện quan trọng để vận hành **Internal Developer Platform như một sản phẩm nội bộ đáng tin cậy**.
