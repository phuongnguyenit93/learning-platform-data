# Phân biệt kết quả tương thích, không tương thích và chưa đủ bằng chứng

Một pipeline Java/Spring chạy `pact-broker can-i-deploy` và trả về kết quả không cho phép triển khai. Nhóm phát triển nhìn thấy tín hiệu đỏ rồi kết luận ngay: “Consumer đã đổi contract, provider không còn tương thích”. Nhưng kết luận đó có thể sai. Có ít nhất ba khả năng rất khác nhau:

1. Provider đã được xác minh với **đúng nội dung hợp đồng** và **đúng phiên bản**; tất cả interactions cần thiết đều đạt: **có bằng chứng tương thích**.
2. Provider đã được xác minh với đúng hợp đồng và có **mismatch thực sự**: **có bằng chứng không tương thích**.
3. Chưa có kết quả xác minh phù hợp, chưa biết phiên bản nào đang triển khai hoặc pipeline không cung cấp đủ dữ liệu: **chưa đủ bằng chứng để kết luận**.

Cả trường hợp 2 và 3 đều có thể làm một deployment gate dừng lại, nhưng **hành động tiếp theo không giống nhau**. Trường hợp 2 đòi sửa tương tác hoặc phối hợp version; trường hợp 3 đòi bổ sung verification, metadata hoặc kiểm tra hạ tầng. Chỉnh code ứng dụng để “chữa” trường hợp 3 có thể gây lỗi mới mà không giải quyết nguyên nhân ban đầu.

Bài thuộc chương **Triển khai tương thích** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Ngữ cảnh thực hành là consumer-driven contract testing bằng Pact JVM trên Java/Spring, xuất bản Pact lên Pact Broker, xác minh provider, quản lý version/branch/environment, đối chiếu với Spring Cloud Contract và kết nối kết quả với CI/CD.

**Mục tiêu sau bài:** đọc được bằng chứng compatibility theo từng cặp consumer/provider version; phân biệt **FAIL đã được xác minh** với **UNKNOWN do thiếu dữ liệu**; quyết định chính xác khi nào được triển khai, khi nào phải sửa sản phẩm và khi nào phải bổ sung pipeline evidence.

## 1. Ba trạng thái là ba kết luận về bằng chứng

Trước tiên cần phân biệt **kết luận kỹ thuật về tương thích** với **quyết định điều phối triển khai**.

| Kết luận | Có bằng chứng gì? | Có nên tự động triển khai? | Bước tiếp theo |
|---|---|---|---|
| **Tương thích** | Verification thành công cho những hợp đồng và version có liên quan | Có thể qua **compatibility gate**; vẫn phải đạt các gate khác | Triển khai đúng artifact/version, ghi deployment |
| **Không tương thích** | Verification đã thực thi và xác nhận mismatch của contract liên quan | **Không** | Phân tích mismatch, sửa provider/consumer hoặc điều phối rollout |
| **Chưa đủ bằng chứng** | Thiếu verification result, sai version, thiếu deployment record hoặc chưa thể đánh giá | **Không** theo chính sách fail-closed | Hoàn thiện evidence; không tự đổi contract |

Ba nhãn trên là **mô hình tư duy để đọc kết quả**, không phải cam kết rằng mọi phiên bản Pact Broker CLI đều in chính xác ba từ `COMPATIBLE`, `INCOMPATIBLE`, `UNKNOWN`. Công cụ có thể hiển thị câu trả lời “yes/no”, lỗi truy vấn hoặc lý do thiếu kết quả tùy phiên bản, API và cách cấu hình. Khi phân tích, luôn đọc **chi tiết verification và matrix** thay vì suy đoán từ một mã exit status.

### 1.1. “Không được deploy” không đồng nghĩa “không tương thích”

Một lệnh gate trả kết quả không thuận lợi có thể do:

- Pact B thực sự fail khi provider P2 xử lý request.
- Pact B chưa bao giờ được verify bởi P2.
- Provider đã verify nhưng quên publish result về Broker.
- Job publish result ghi dưới nhầm provider version P1.
- Broker chưa biết consumer/provider version nào đang chạy ở production.
- CLI không kết nối được Broker hoặc token không đủ quyền.
- Provider CI chọn pact của `main` nhưng bỏ sót pact của consumer đang deployed.

Các tình huống này dẫn đến **những cách khắc phục khác nhau**. Không nên gộp tất cả thành “breaking change”.

## 2. Đơn vị cần đánh giá là quan hệ giữa các phiên bản

Một tính năng không “tương thích” theo nghĩa tuyệt đối. Tương thích phải gắn với:

- **Consumer application version**: bản consumer nào đang yêu cầu giao tiếp.
- **Pact content**: interactions, request/response, metadata và matching rules mà bản consumer đó khai báo.
- **Provider application version**: bản provider nào được kiểm thử.
- **Verification result**: bằng chứng provider version đó đáp ứng pact có liên quan.
- **Target environment**: những application versions nào sẽ cùng tồn tại sau deployment.

Ví dụ minh họa:

```text
Consumer: checkout-service
Consumer app version: c200
Pact content: B
Provider: pricing-service
Provider app version: p310
Verification for B against p310: ?
Target environment: production
```

Không thể trả lời “c200 deploy được không?” nếu không biết **pricing version ở production** hoặc thiếu verification evidence đối với cặp version cần thiết.

### 2.1. Một pact có thể gắn với nhiều consumer versions

`checkout@c199` và `checkout@c200` có thể tạo cùng pact content A, mặc dù c200 có code UI/logging mới. Việc hai bản consumer giống nhu cầu giao tiếp không cho phép tự thay thế **consumer application version** bằng một chuỗi tùy ý. Vẫn cần ghi nhận c200 dùng pact nào, đã build/deploy phiên bản nào.

### 2.2. Một provider version không có một “pass toàn cục”

`pricing@p310` có thể pass pact của `checkout@c200` nhưng fail pact của `invoicing@i80`. Nếu cả checkout và invoicing cùng đang chạy ở production, **không thể kết luận p310 deploy an toàn chỉ vì một consumer pass**.

Mức kết luận cần bao phủ **tập quan hệ thực sự liên quan tới môi trường mục tiêu**.

## 3. Pact Broker thu thập bằng chứng như thế nào?

Luồng căn bản:

```mermaid
flowchart LR
    C[Consumer Pact tests] -->|Publish pact + consumer version| B[Pact Broker]
    B -->|Select relevant pact versions| P[Provider verification]
    P -->|Publish result + provider version| B
    B -->|Compatibility matrix| G[can-i-deploy gate]
    D[Recorded deployments / releases] --> B
    G --> R{Proceed to target environment?}
```

**Bước consumer:** `checkout-service` chạy Pact tests với client adapter thật, sinh pact và publish bằng version của chính build consumer.

**Bước provider:** `pricing-service` lấy các pact liên quan (qua selectors), khởi động provider với test state xác định, gọi HTTP target thật và publish kết quả với **version của chính build provider**.

**Bước deployment:** pipeline hỏi Broker liệu application version dự định triển khai có tương thích với các application versions liên quan **đang hoặc sẽ có mặt** trong target environment không. Muốn trả lời, Broker cần đủ verification và deployment/release metadata phù hợp workflow.

Không có bước nào được thay bằng cách ghi một dòng “Pact passed” vào log CI rồi mong Broker tự biết.

### 3.1. Pact content khác application version

Bảng ví dụ:

| Consumer version | Pact content | Provider version | Verification |
|---|---|---|---|
| `checkout@c199` | A | `pricing@p309` | PASS |
| `checkout@c200` | A | `pricing@p309` | PASS theo evidence/association hợp lệ |
| `checkout@c201` | B | `pricing@p309` | FAIL |
| `checkout@c201` | B | `pricing@p310` | Chưa có kết quả |
| `checkout@c201` | B | `pricing@p311` | PASS |

Các dòng chỉ minh họa quan hệ; không tự suy việc Broker đã tái sử dụng result như thế nào. Điều quan trọng là **cặp c201/p310 hiện UNKNOWN**, dù p310 có thể đã pass A hoặc chưa có test nào.

## 4. Kết quả TƯƠNG THÍCH: khi nào bằng chứng đủ?

Một kết luận “tương thích” có cơ sở khi:

1. Consumer version được định danh và liên kết đúng pact content đã được sinh từ consumer tests.
2. Provider version được định danh đúng artifact/build đã đưa vào verification.
3. Provider thực sự verify **những interaction liên quan** bằng Pact verifier phù hợp.
4. Kết quả **PASS** được ghi nhận và truy vết trong Broker hoặc workflow compatibility tương đương được hỗ trợ.
5. Tập pact được chọn bao phủ các consumer versions phải hỗ trợ trong target environment.
6. Deployment metadata đủ để xác định đối tác sẽ cùng chạy với candidate version.

Ví dụ:

```text
checkout@c201 needs Pact B
production currently runs pricing@p311
pricing@p311 verified Pact B: PASS
Broker knows deployed pricing@p311 in production
can-i-deploy checkout@c201 to production: compatible
```

Kết luận được giới hạn: **cặp ứng dụng thỏa các interactions mà pact B mô tả**, trên cơ sở evidence đã ghi nhận. Không được diễn dịch thành:

- Toàn bộ nghiệp vụ checkout/pricing đều không còn bug.
- Broker Kafka, Redis hay database production chắc chắn hoạt động.
- Performance, availability, security hoặc data migration đã được bảo đảm.
- Mọi API endpoint không nằm trong pact đều tương thích.
- Mọi consumer không có pact đều đã được xét.

**Contract compatible là điều kiện quan trọng, nhưng không phải phép chứng minh toàn hệ thống đúng tuyệt đối.**

### 4.1. Có cần chạy provider verification mỗi lần consumer có version mới?

Nếu `c202` dùng **cùng pact B** với `c201`, một số workflow Broker có thể nhận diện content giống nhau để tránh verification thừa hoặc liên kết evidence tương đương. Tuy nhiên, đừng tự gắn PASS cho một version chỉ bằng suy luận “cùng commit thì chắc giống”. Hãy dựa vào kết quả mà Broker và CLI thực sự báo cho cặp version mục tiêu.

Ngược lại, **provider build mới** phải có căn cứ compatibility riêng: một bug serialization trong `pricing@p312` có thể phá pact B dù `p311` từng pass.

## 5. Kết quả KHÔNG TƯƠNG THÍCH: verification đã cho thấy mismatch

Khi provider verifier chạy đúng pact và nhận response thực **không đáp ứng** matching rules, ta có bằng chứng về sự không tương thích **đối với interaction đó**.

Ví dụ consumer kỳ vọng:

```http
POST /v1/quotes
Content-Type: application/json

{"sku":"SKU-42","quantity":2}
```

Và kỳ vọng response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "quoteId": "Q-100",
  "currency": "VND"
}
```

Provider mới trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "Q-100",
  "currency": "USD"
}
```

Nếu pact yêu cầu chính xác `status=201`, field `quoteId` và `currency="VND"`, provider response có ba mismatch: sai status, thiếu field và sai giá trị currency. **Đây là lỗi contract cụ thể**, không phải “không có dữ liệu để đánh giá”.

### 5.1. Mismatch cần chẩn đoán trước khi kết luận nguyên nhân

Một verification failure có thể được tạo ra bởi:

- Provider thật đổi behavior không tương thích.
- Consumer pact kỳ vọng sai so với nhu cầu thực.
- Provider state setup sai khiến response đi nhánh khác.
- Authentication, tenant, clock hoặc fixture không được chuẩn bị đúng.
- Test target trỏ nhầm port/service.
- Schema/serializer test config khác production.

**Phân loại theo tính chất kết quả:** verifier ghi nhận fail là một kết quả không đạt. **Phân tích nguyên nhân:** phải tìm xem đó là breaking change thật hay test harness sai. Không nên thay expected pact một cách vô căn cứ để chuyển FAIL thành PASS.

### 5.2. Cách khắc phục khi xác nhận breaking change thật

Nếu consumer cũ đang cần `quoteId`, provider không thể đơn giản xóa field rồi triển khai ngay. Các lựa chọn:

1. **Giữ backward compatibility:** tiếp tục trả `quoteId` trong giai đoạn chuyển tiếp.
2. **Phát hành API version mới:** thêm `/v2/quotes` nhưng giữ `/v1/quotes` cho consumer cũ.
3. **Điều phối consumer rollout:** nâng consumer để đọc schema mới, verify các pact liên quan, rồi mới bỏ behavior cũ.
4. **Thương lượng contract:** nếu consumer thực sự không còn cần field, sửa consumer code/test và publish pact mới với version mới.
5. **Đặt compatibility gate:** không cho provider version gây fail đi vào environment có consumer cũ chưa được nâng.

Không thể biến một mismatch thành “tương thích” chỉ bằng cách đặt `pending=true`, bỏ test fail hoặc cho CI exit code 0.

## 6. Kết quả CHƯA ĐỦ BẰNG CHỨNG: chưa thể đánh giá không phải là PASS hay FAIL

Trạng thái thiếu bằng chứng xuất hiện khi **không có kết quả xác minh áp dụng được cho quyết định hiện tại**.

Ví dụ:

```text
checkout@c201 uses Pact B
production runs pricing@p310
pricing@p310 has verified Pact A: PASS
pricing@p310 has never verified Pact B
```

Không thể kết luận pricing@p310 không đáp ứng B. Có thể nó đã hỗ trợ field mới từ lâu. Nhưng cũng không thể cho rằng nó sẽ đáp ứng B. **Kết luận đúng là chưa biết** cho cặp này; chạy provider verification với B sẽ giải quyết.

### 6.1. Các nguồn thiếu evidence phổ biến

| Triệu chứng | Dữ liệu thiếu hoặc sai | Bước khắc phục phù hợp |
|---|---|---|
| Pact mới publish nhưng provider chưa chạy | Verification result cho nội dung mới | Chạy provider verification |
| Provider test local PASS, Broker không thấy | Result chưa publish | Bật publishResults, kiểm tra token/version |
| Provider result ghi dưới version khác | Mapping build/version sai | Sửa metadata pipeline, verify/publish đúng version |
| Consumer publish với `version=main` nhiều lần | Application version không bất biến | Dùng commit/build identity chính xác |
| Target environment không có deployment records | Chưa biết đối tác đang chạy | Ghi nhận deployment/release đúng version |
| Provider chọn sai pact selector | Bỏ qua pact deployed hoặc matching branch | Sửa selector policy |
| Broker CLI không xác thực được | Không thể truy vấn compatibility | Khôi phục connectivity/auth, không suy compatibility |
| Verification timeout khi DB test chưa sẵn | Test chưa hoàn tất một cách đáng tin | Sửa infrastructure và rerun |
| Provider chỉ verify consumer mới nhất | Thiếu consumer cũ còn ở production | Chọn pact deployed/released phù hợp |
| Pact build có example ngẫu nhiên | Contract content thay đổi không xác định | Ổn định test data và publish lại đúng identity |

Cần tránh tuyên bố rằng **mọi lỗi tool đều xuất hiện như “unknown” trong Broker**. Một lỗi mạng có thể khiến CLI thất bại ngay trước khi trả trạng thái compatibility. Về quyết định của đội, vẫn là **chưa đủ bằng chứng để triển khai**, không phải một verification mismatch.

### 6.2. Mẫu tư duy khi chưa có result

```text
Không thấy PASS/FAIL cho đúng cặp version và pact
                |
                v
Có thể xác định các version đang/chuẩn bị chạy không?
    +-----------+------------+
    |                        |
   Không                     Có
    |                        |
Sửa deployment          Provider đã verify pact đó?
metadata                   +----------+----------+
                           |                     |
                         Chưa                  Đã rồi
                           |                     |
                      Chạy verifier       Kiểm tra publish result,
                                          version, Broker URL/selectors
```

Bước “chạy verifier” phải dùng provider build tương ứng. Không lấy artifact khác tên rồi publish result dưới version mong muốn.

## 7. Cùng tín hiệu đỏ, nhưng ba điều tra khác nhau

Giả sử pipeline checkout chuẩn bị deploy `c201`. Gate không cho phép đi tiếp. Đội cần hỏi:

**Câu A: Có một verification result FAIL phù hợp không?**

Nếu có, đọc interaction mismatch, provider logs và provider state. Đây là hướng **điều tra contract**.

**Câu B: Có một verification result PASS phù hợp không, nhưng thiếu environment metadata?**

Nếu có, đọc deployment history, version mappings, record deployment/release. Đây là hướng **điều tra metadata**.

**Câu C: Không lấy được dữ liệu do Broker network/auth lỗi?**

Nếu có, xem pipeline infrastructure, credentials, retry có giới hạn. Đây là hướng **vận hành hệ thống đánh giá**, không phải breaking change.

Một bảng phân loại ngắn:

| Quan sát | Phân loại bước đầu | Có nên sửa pact? |
|---|---|---|
| `quoteId` thiếu trong actual body, đúng pact đang xét | Mismatch thực sự | Chỉ sửa pact nếu consumer requirement được điều chỉnh có căn cứ |
| Không có verification cho provider version mới | Thiếu bằng chứng | Không |
| Pact mới chưa được provider kéo về | Thiếu bằng chứng | Không |
| Provider state không tạo SKU, HTTP trả 404 | Verification fail do fixture có thể sai | Sửa setup trước |
| CLI không truy cập Broker | Không đánh giá được | Không |
| PASS với cặp version trong production | Có compatibility evidence cho cặp đó | Không cần sửa vì lý do compatibility |

## 8. Phân biệt kết quả chạy test với kết quả deploy compatibility

Ba loại output dễ bị đánh đồng:

1. **Consumer Pact test PASS:** consumer có thể giao tiếp với Pact mock server theo interaction đã khai báo. Nó **không chứng minh** provider thật đáp ứng.
2. **Provider verification PASS:** provider build/version được kiểm thử đáp ứng các pact interactions đã chọn. Nó **không tự biết** deployed partners trong môi trường nào.
3. **can-i-deploy YES theo target environment:** Broker có đủ thông tin để kết luận candidate version tương thích với những application versions phải xét ở environment đó, theo policy/workflow.

Một pipeline có thể có:

```text
Consumer Pact tests: PASS
Provider verification of Pact B by p310: PASS
can-i-deploy checkout@c201 to production: cannot determine
Reason: production provider deployment not recorded / wrong version mapping
```

Đây không phải mâu thuẫn. Hai tầng đầu trả lời “có chạy được test?”, còn tầng deployment cần biết **test đó áp dụng cho cặp version nào đang cùng tồn tại**.

### 8.1. “Provider build xanh” không đồng nghĩa mọi pact PASS

Provider CI có thể còn unit tests, integration tests, pending pacts và các rule đặc biệt. Một build trạng thái thành công không bảo đảm:

- Tất cả pacts đều được chọn.
- Mọi interactions đều PASS.
- Kết quả đều được publish về Broker.
- Các consumer đang deployed đều được xét.

Hãy phân biệt **trạng thái tổng thể của CI job** và **verification result của từng contract**.

## 9. Pending pacts: build được phép tiếp tục nhưng mismatch vẫn là mismatch

Pact Broker/provider verifiers có cơ chế pending pacts trong một số workflow. Ý tưởng: consumer mới publish kỳ vọng mà provider chưa có trách nhiệm phải đáp ứng ngay lập tức; provider pipeline có thể ghi nhận verification failure mà không chặn toàn bộ quá trình phát triển provider.

**Cảnh báo then chốt:**

- Pending là **cơ chế điều phối trách nhiệm và chính sách fail build**, không phải matcher làm kết quả thất bại thành PASS.
- Một verification mismatch đối với pending pact vẫn là failure có thật.
- Không nên dùng `pending` làm bằng chứng cho `can-i-deploy` cặp application versions chưa tương thích.
- Khi consumer version cần đưa vào production, compatibility gate vẫn phải thỏa bằng chứng liên quan.

Ví dụ:

```text
checkout@c202 publishes new Pact C
pricing@p311 currently does not satisfy C
Provider verification C: FAIL
Pact C considered pending for provider build workflow
Provider build may continue according to policy
can-i-deploy checkout@c202 with pricing@p311: NOT compatible
```

Không nên nói “CI xanh nên C tương thích”; chỉ có thể nói CI **chưa bắt buộc** phải chặn provider build vì lỗi pending trong giai đoạn phối hợp.

### 9.1. WIP pacts và selectors không tự tạo evidence

Một số cấu hình Broker có thể lựa chọn WIP pacts để phát hiện sớm nhu cầu mới. Điều đó mở rộng tập pacts được verify, **không làm những pact chưa được chạy tự có result**. Số lượng selectors hoặc policy phức tạp hơn không thay thế việc publish đúng provider version.

## 10. Branch, environment và deployed versions quyết định tập cần xét

Không nên hỏi “Pact mới nhất trên `main` có PASS không?” rồi dùng nó để quyết định mọi deployment.

Xét:

```text
checkout@c100 deployed production -> Pact A
checkout@c110 on main (not deployed) -> Pact B
pricing@p220 deployed production
pricing@p230 candidate for production
```

Khi xét deploy **pricing@p230** vào production, điều quan trọng là p230 có đáp ứng **các consumer versions đang được hỗ trợ trong production**, ví dụ c100/Pact A và các consumer khác. Một Pact B trên main có thể được verify để bắt sớm thay đổi, nhưng không tự thay thế A.

Khi xét deploy **checkout@c110**, cần biết provider version nào thực sự đang chạy production và liệu nó có đáp ứng Pact B hay không.

### 10.1. Ma trận minh họa

| Consumer và pact | pricing@p220 | pricing@p230 |
|---|---|---|
| checkout@c100 / A | PASS | PASS |
| checkout@c110 / B | FAIL | PASS |
| invoicing@i50 / D | PASS | UNKNOWN |

Giả sử production đang có checkout c100 + invoicing i50 + pricing p220.

- **Deploy checkout c110 khi pricing vẫn p220:** không tương thích nếu verification B/p220 FAIL.
- **Deploy pricing p230 khi invoicing i50 vẫn chạy:** **chưa đủ bằng chứng** vì D/p230 UNKNOWN.
- **Sau khi verify D/p230 PASS:** evidence cho các consumer đang triển khai mới đủ theo bảng này.
- **Deploy checkout c110 sau khi pricing p230 đã triển khai:** có evidence B/p230 PASS; tiếp tục kiểm tra đúng target environment và các gate khác.

### 10.2. Thứ tự rollout có thể biến một migration thành an toàn

Một migration thường cần bước trung gian:

1. Provider mới hỗ trợ **cả contract cũ và mới**.
2. Verify provider mới với pact của consumer đang chạy và pact tương lai có liên quan.
3. Deploy provider mới, record deployment.
4. Cho consumer mới chạy `can-i-deploy` với environment hiện hành.
5. Deploy consumer mới, record deployment.
6. Sau khi không còn consumer cũ cần hỗ trợ, cân nhắc bỏ behavior cũ ở release tiếp theo.

Nếu đảo thứ tự và deploy consumer trước khi provider hỗ trợ contract mới, compatibility gate cần chặn.

## 11. Application version cần bất biến để tránh kết quả giả

`checkout-service` có thể build nhiều lần từ một Git commit, và `pricing-service` cũng vậy. Nếu Pact Broker nhận version `main` hoặc `latest` cho mọi lần CI, evidence không còn đáng tin.

Ví dụ:

```text
Build consumer c101 -> Pact A -> publish under version "main"
Build consumer c102 -> Pact B -> publish under version "main"
```

Version `main` không nhận diện một artifact bất biến. Nếu Broker hoặc pipeline thấy A/B gắn cùng chuỗi version, việc hỏi “version main ở production có tương thích không?” trở nên mơ hồ.

Nên dùng immutable identity như commit SHA đủ dài kết hợp build ID nếu cần:

```text
checkout-service@sha-a1b2c3-b1002 -> Pact B
pricing-service@sha-d4e5f6-b2030 -> verified Pact B PASS
```

Pact **content identity** vẫn tách biệt. Hai consumer application versions khác nhau có thể dùng cùng Pact B. Không nên đổi version ứng dụng chỉ vì phải retry publish trên **cùng artifact**; cũng không nên giữ version cũ khi rebuild tạo artifact khác theo version policy.

### 11.1. Cùng pact content chưa chứng minh provider build mới tương thích

Nếu `pricing@p230` đã PASS Pact A, rồi provider rebuild thành `pricing@p231` từ code tương tự, không được suy rằng p231 tự động PASS. Test profile, dependency, serializer hoặc code behavior có thể thay đổi. Dựa vào verification evidence và cơ chế nhận diện/kế thừa hợp lệ của Broker, không tự sao chép PASS vào matrix.

## 12. Ví dụ Java/Spring: consumer pact thể hiện yêu cầu thật

Giả sử `checkout-service` gọi `pricing-service` để tạo báo giá. Adapter production đơn giản:

```java
record QuoteRequest(String sku, int quantity) {}

record QuoteResponse(
    String quoteId,
    BigDecimal amount,
    String currency
) {}

final class PricingClient {
    private final RestClient http;

    PricingClient(String baseUrl) {
        this.http = RestClient.create(baseUrl);
    }

    QuoteResponse requestQuote(QuoteRequest request) {
        return http.post()
            .uri("/v1/quotes")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(QuoteResponse.class);
    }
}
```

Pact consumer test phải thực sự gọi `PricingClient` tới Pact mock server; không chỉ mô tả JSON rồi bỏ qua client.

Một Pact DSL minh họa:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "pricing-service")
class PricingClientPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact quotePact(PactDslWithProvider p) {
        return p
            .given("SKU-42 can be quoted")
            .uponReceiving("checkout requests a quote")
            .path("/v1/quotes")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-42")
                .integerType("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringMatcher(
                    "quoteId", "^Q-[0-9]+$", "Q-100"
                )
                .numberType("amount", 250000)
                .stringValue("currency", "VND"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "quotePact")
    void callsRealAdapter(MockServer server) {
        PricingClient client = new PricingClient(server.getUrl());

        QuoteResponse result = client.requestQuote(
            new QuoteRequest("SKU-42", 2)
        );

        assertEquals("VND", result.currency());
    }
}
```

Ví dụ mang tính hướng dẫn: imports, Pact DSL overload, Pact specification, Spring `RestClient` (Spring Framework 6.1+) và JUnit 5 extension phải khớp các phiên bản thư viện trong dự án. `integerType("quantity", 2)` kiểm tra kiểu số nguyên, không nhất thiết yêu cầu đúng lượng 2 ở mọi matcher; nếu consumer cần exact 2, phải dùng matcher phù hợp.

Nếu consumer đã chạy PASS với Pact mock server, **chưa thể kết luận** pricing provider bất kỳ đang đáp ứng. Cần provider verification.

## 13. Ví dụ Java/Spring: provider verification mới tạo compatibility evidence

Một provider verification có thể khởi động Spring Boot trên HTTP port ngẫu nhiên:

```java
@Provider("pricing-service")
@PactBroker(
    url = "https://pact-broker.example.test"
)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
class PricingProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    PricingContractFixtures fixtures;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port)
        );
    }

    @State("SKU-42 can be quoted")
    void skuCanBeQuoted() {
        fixtures.upsertQuotableSku(
            "tenant-test", "SKU-42", 10
        );
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class
    )
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Ở dự án thật cần có imports, Pact Broker credentials, selectors, provider state fixtures, phù hợp với JWT/tenant và thiết lập publish result. `PricingContractFixtures` ở đây là component minh họa, không phải loại có sẵn của Pact.

**Điểm cần tránh:** mock chính service/serializer đang tạo HTTP response rồi tuyên bố provider thật tương thích. Khi controller/service phải kiểm chứng xử lý báo giá, fixture cần cho chúng chạy thật với database hoặc outbound fake có ranh giới rõ.

### 13.1. Bốn kết quả khi chạy cùng test

| Quan sát ở provider verification | Kết luận hợp lý |
|---|---|
| Trả `201` với expected fields, PASS và publish cho đúng version | Có bằng chứng tương thích với pact đã verify |
| Trả `200`, thiếu `quoteId`, được verifier ghi FAIL | Không đạt contract này; điều tra mismatch |
| Test không khởi động vì datasource lỗi | Chưa có bằng chứng verification hoàn chỉnh; sửa test infrastructure |
| Test PASS nhưng result chỉ có trong local logs, không có trong Broker | Provider có local PASS, nhưng **Broker deployment gate có thể vẫn thiếu evidence** |

### 13.2. Fixture sai có thể tạo một FAIL đánh lạc hướng

Nếu state `SKU-42 can be quoted` không tạo dữ liệu hoặc transaction chưa commit, HTTP request trả `404` trong khi pact mong `201`. Verifier nhìn thấy mismatch và fail, nhưng nguyên nhân có thể thuộc **test setup**. Cần sửa fixture, xác nhận DB/tenant/cache và chạy lại trước khi coi đó là incompatibility của sản phẩm.

Ngược lại, đừng dùng lý do “fixture có thể sai” để bỏ qua mismatch mà chưa chứng minh.

## 14. Pact Broker CLI: đọc từng bước thay vì chỉ nhìn exit code

Một quy trình minh họa với environment đã được quản lý đúng:

### 14.1. Consumer publish pact

```bash
export PACT_BROKER_BASE_URL="https://pact-broker.example.test"
export PACT_BROKER_TOKEN="<CI_SECRET>"
export CONSUMER_VERSION="c201-8fd0a1"

pact-broker publish ./pacts \
  --consumer-app-version "$CONSUMER_VERSION" \
  --branch main
```

Chỉ publish **Pact artifact vừa được consumer test sinh thành công**. Giữ token trong secret manager của CI, không commit credential hoặc in token vào logs.

### 14.2. Provider verification và publish result

Provider CI dùng Pact JVM để lấy pact từ Broker, verify và publish result với provider application version đang build. Các properties thường gặp thuộc nhóm `pact.verifier.publishResults` và `pact.provider.version`; hãy đối chiếu tên/cách cấu hình chính xác với Pact JVM version thực tế, thay vì sao chép từ tài liệu phiên bản khác.

Điều cần kiểm chứng sau bước này: Broker biết **provider version p311** đã verify **pact content B** với trạng thái PASS hay FAIL. Nếu result không xuất hiện, đừng tự suy compatibility từ log CI.

### 14.3. Compatibility check trước deploy

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --to-environment production
```

Ý nghĩa: hỏi về compatibility của **một application version xác định** với các partner versions liên quan ở production.

Đọc đầy đủ output để phân biệt:

- Có verification FAIL cho cặp cần xét?
- Thiếu verification nào?
- Broker có biết deployed versions không?
- Có lỗi authentication/network nên truy vấn chưa hoàn tất không?

**Không được dựa vào exit code một mình để khẳng định cụ thể đây là “incompatible” hay “unknown”**, bởi cách mã hóa kết quả và lỗi phụ thuộc CLI/runtime version. Tuy nhiên, với gate triển khai, mọi trường hợp chưa chứng minh tương thích đều cần dừng theo policy fail-closed.

### 14.4. Record deployment sau khi đã triển khai thành công

```bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --environment production
```

Cần record chính xác **version thực sự đã deploy**, không phải commit mới nhất ở Git hoặc một build khác cùng branch.

Cú pháp ví dụ dựa trên cách dùng Pact Broker CLI phổ biến; khả năng command, lựa chọn environment và record-deployment/release cần được kiểm tra ở version công cụ đang ghim. **Không ghi deployment trước khi deployment thực sự thành công** để “làm cho matrix có dữ liệu”.

## 15. Chọn pact phù hợp: nguyên nhân UNKNOWN bị bỏ qua nhiều nhất

Provider CI có thể verify thành công pact “latest on main”, nhưng production lại chạy một consumer version cũ trên nhánh release. Nếu bỏ qua pact cũ, compatibility evidence cho deployment có thể thiếu.

Các nhóm pact thường cần cân nhắc:

- Consumer versions **đang deployed/released** ở những môi trường cần hỗ trợ.
- Consumer pact **latest trên main** để bắt sớm đổi mới.
- Pact của **matching branch** khi hai team phát triển song song.
- WIP/pending pacts khi workflow được cấu hình thích hợp.

Selectors là **chính sách tìm contract cần verify**, không phải bản thân result. Nếu selector không đưa Pact D của invoicing@i50 vào provider verification, không thể tuyên bố p230 hỗ trợ invoicing chỉ vì “đã chạy provider Pact tests”.

### 15.1. Tránh suy luận từ “latest” đơn độc

`latest on main` trả lời nhánh phát triển hiện có yêu cầu gì, **không nhất thiết** trả lời phiên bản consumer đã deploy đang yêu cầu gì. Các môi trường khác nhau và chiến lược rollout khác nhau đòi metadata tách biệt.

### 15.2. Dữ liệu deployed/released phải được cập nhật

Nếu pipeline triển khai provider p311 thành công nhưng không record deployment, Broker có thể vẫn nhìn thấy p310 ở production. Một `can-i-deploy checkout@c201` sau đó có thể hỏi sai cặp. Cần sửa **deployment recording**, không sửa matcher hay API.

## 16. Khi một provider phục vụ nhiều consumer

Giả sử `pricing-service` được hai ứng dụng sử dụng:

- `checkout-service@c201` cần Pact B, trong đó `POST /v1/quotes` trả `201`.
- `invoicing-service@i50` cần Pact D, trong đó `GET /v1/tax-rates` trả `200` và `currency="VND"`.

Provider candidate `pricing@p312` cho kết quả:

```text
Pact B with checkout@c201: PASS
Pact D with invoicing@i50: FAIL
```

Kết luận:

- Có bằng chứng tương thích với **checkout/c201**.
- Có bằng chứng không tương thích với **invoicing/i50**.
- Nếu cả hai cần được hỗ trợ trong target environment, **provider p312 chưa deploy an toàn vào đó**.

Nếu D **chưa được verify**, trạng thái với invoicing là **UNKNOWN**, không phải FAIL. Nhưng quyết định deploy vẫn dừng, vì tính tương thích đầy đủ chưa được chứng minh.

### 16.1. Phân biệt tổng hợp ba trạng thái

Cho một candidate application version V và tập partner versions được yêu cầu:

```text
Nếu MỌI cặp bắt buộc có evidence PASS hợp lệ
    -> COMPATIBLE theo contract checks

Nếu TỒN TẠI cặp bắt buộc có evidence FAIL
    -> INCOMPATIBLE đối với cặp đó
       (đồng thời có thể còn cặp khác UNKNOWN)

Nếu CHƯA thấy FAIL nhưng một hay nhiều cặp chưa có evidence phù hợp
    -> INSUFFICIENT EVIDENCE / UNKNOWN
```

Đây là **quy tắc phân tích nghiệp vụ khái niệm**, không phải thuật toán nội bộ hoặc format output chính thức của Pact Broker. Khi vừa có FAIL vừa UNKNOWN, phải **báo cả hai nguyên nhân** để không bỏ sót việc cần làm; deployment vẫn bị chặn.

## 17. Không nhầm các trục lỗi: mismatch, fixture, broker và environment

Một bảng xử lý sự cố thực dụng:

| Dấu hiệu | Kiểm tra đầu tiên | Chẩn đoán kỳ vọng | Quyết định trước mắt |
|---|---|---|---|
| HTTP status mismatch | Actual response, controller, exception handler | Contract incompatibility hoặc test config sai | Dừng deploy; điều tra |
| JSON field type mismatch | Jackson/DTO và matching rules | Producer đổi wire format | Dừng; sửa code/contract có căn cứ |
| Missing provider state | `@State` name, fixture, DB commit | Test setup failure | Dừng; sửa fixture |
| Pact not found | Consumer publish result và selectors | Thiếu contract artifact | Dừng; publish/chọn đúng pact |
| Verification result missing | Provider version, publish setting, auth | Thiếu result trong Broker | Dừng; verify/publish lại |
| Deployments unknown | Record-deployment/release | Thiếu environment state | Dừng; đồng bộ metadata |
| CLI timeout/401 | Network, token, Broker availability | Không truy vấn được | Dừng; retry có giới hạn |
| CI PASS nhưng pending Pact FAIL | Per-interaction verification result | Pending chỉ ảnh hưởng build gate | Không coi FAIL là compatible |
| Provider P2 PASS nhưng production P1 | Đúng deployed provider version | Evidence không áp dụng cho cặp thực | Dừng hoặc rollout provider trước |

Một cách ghi incident rõ ràng:

```text
Target: checkout@c201 to production
Expected partner: pricing@p310
Pact content: B
Observed: no verification result for B against p310
Classification: INSUFFICIENT EVIDENCE
Owner: pricing provider CI / Broker metadata
Next action: verify B on p310 or plan supported provider upgrade
Do not: change Pact B to force a green gate
```

Nếu đã có FAIL, incident phải nêu **interaction và mismatch cụ thể** thay vì ghi “Broker không cho deploy” chung chung.

## 18. CI/CD: không được dùng fallback "unknown = success"

Một deployment gate có thể được mô tả bằng pseudocode:

```text
build immutable artifact candidate V
run unit + integration + consumer/provider Pact tests as appropriate
publish pact/verification result using V
ensure Broker has correct deployment metadata

compatibility = query can-i-deploy(V, targetEnvironment)

if compatibility is proven YES:
    continue other release gates (security, migrations, health, approvals)
else:
    stop deployment
    classify cause:
        - explicit verification mismatch
        - missing verification/deployment metadata
        - Broker query/CI infrastructure error
    assign corrective action
```

Không đặt logic:

```text
try:
    ask Broker
catch:
    return true    # nguy hiểm: unknown bị coi là compatible
```

Tuy nhiên, **fail-closed không có nghĩa team không bao giờ được rollback trong sự cố**. Một quy trình emergency override có thể tồn tại với approval, risk assessment và audit trail; phải được thiết kế tách khỏi kết luận compatibility. Không sửa bản ghi verification thành PASS giả để hợp thức hóa override.

### 18.1. Cách báo cáo có ích cho người trực CI

Thay vì:

```text
Deployment FAILED
```

Hãy báo:

```text
Application candidate: checkout@c201
Target: production
Partner: pricing@p310
Pact: B
Evidence: NOT FOUND
Classification: INSUFFICIENT EVIDENCE
Action: run verification against p310 or deploy verified provider first
```

Hoặc:

```text
Application candidate: checkout@c201
Target: production
Partner: pricing@p310
Pact: B
Evidence: FAIL
Mismatch: expected HTTP 201, received HTTP 200
Classification: INCOMPATIBLE
Action: restore required provider behavior / coordinate rollout
```

Hai thông báo đều dừng deploy, nhưng tạo hành động đúng thay vì lãng phí thời gian.

## 19. So sánh Pact Broker với Spring Cloud Contract trong quyết định deploy

Spring Cloud Contract có thể tạo provider tests và stubs từ DSL, sau đó phát hành stub artifacts theo version Maven/Gradle. Những tests này giúp xác minh rằng provider code đáp ứng contract và consumer có thể dùng stub phù hợp.

Tuy nhiên:

- **Generated provider test PASS** là bằng chứng về những contract được test trên một provider build; không tự cho biết production đang chạy consumer versions nào.
- **Stub Runner consumer test PASS** không chứng minh provider thực đang chạy tương thích với tất cả consumer.
- **Stub artifact version** khác ứng dụng version; cần có cách truy vết từ stub tới source/provider build.
- **Pact Broker** tập trung lưu pact consumer/provider, verification results và thông tin version/branch/environment để hỏi compatibility theo cặp.

Nếu đội dùng Spring Cloud Contract, có thể tự xây dựng deployment matrix/gate tương đương bằng CI metadata và registry phù hợp, nhưng không được suy rằng mọi SCC installation tự cung cấp semantics giống `can-i-deploy`. Cách diễn giải **PASS / FAIL / MISSING EVIDENCE** vẫn là tư duy chung cho cả hai phương pháp.

### 19.1. Lời hứa của stub không phải lời hứa của production binary

Một consumer test với stub `pricing-stubs:1.2.0` có thể PASS trong khi production pricing đang dùng version `1.1.0` hoặc một hotfix khác. Phải xác định **application binary thật** và kết quả provider-side tests tương ứng, giống cách Pact workflow phân biệt provider version.

## 20. Bài tập tình huống: phân loại ba kết quả

Một tổ chức có `checkout-service`, `pricing-service` và `invoicing-service`. Những dữ kiện sau là **giả định cho bài tập**, không phải dữ liệu Broker thực:

- `checkout@c70` đang chạy production, dùng Pact A.
- `invoicing@i20` đang chạy production, dùng Pact D.
- `pricing@p90` đang chạy production.
- `checkout@c71` đang chuẩn bị deploy, dùng Pact B.
- `pricing@p91` đang chuẩn bị deploy.
- Pact A/p90: PASS.
- Pact D/p90: PASS.
- Pact B/p90: **FAIL**, response thiếu `discountAmount`.
- Pact A/p91: PASS.
- Pact B/p91: PASS.
- Pact D/p91: **chưa verify**.
- Khi provider test p91 chạy, Pact D chưa được chọn do selector chỉ lấy latest pact của checkout main.

### 20.1. Những câu hỏi cần trả lời

1. Deploy checkout c71 khi pricing production vẫn p90: **compatible, incompatible hay unknown**?
2. Deploy pricing p91 khi checkout c70 và invoicing i20 vẫn chạy production: kết luận gì?
3. p91 đã pass Pact B thì có thể kết luận mọi consumer tương thích không?
4. Nếu p91 chạy verify Pact D và FAIL vì sai `currency`, trạng thái chuyển thành gì?
5. Nếu p91 verify D PASS và publish đúng version, bước tiếp theo là gì?
6. Nếu p91 PASS D ở local nhưng Broker chưa có result, lý do gate có thể tiếp tục chặn là gì?
7. Nếu production đã deploy p91 nhưng quên record deployment, `can-i-deploy checkout@c71` có thể đánh giá nhầm cặp nào?
8. Pending Pact B trên p90 có làm c71 tương thích với p90 không?
9. Nếu provider state test B thiếu SKU dẫn đến 404, phải điều tra như thế nào?
10. Nếu Broker không truy cập được và lệnh CLI thất bại, đó có phải verification FAIL không?
11. Nếu checkout c72 chỉ đổi logging, vẫn dùng Pact B, có nên gắn version mới không?
12. Nếu pricing p92 ra đời từ refactor sâu, có thể copy PASS của p91 cho p92 không?

### 20.2. Hướng giải thích

| Tình huống | Phân loại | Vì sao |
|---|---|---|
| c71 đối diện p90 | **Không tương thích** | Pact B/p90 có FAIL cụ thể |
| p91 đối diện production c70 + i20 | **Chưa đủ bằng chứng** | A/p91 PASS nhưng D/p91 UNKNOWN |
| p91 verify D rồi FAIL | **Không tương thích** với i20 | Có mismatch thật cho Pact D |
| p91 verify D rồi PASS, publish và environment metadata đầy đủ | **Có thể tương thích** theo contract gate | Mọi cặp bắt buộc trong phạm vi đã có PASS |
| p91 PASS local nhưng result chưa lên Broker | **Thiếu bằng chứng trong workflow deploy** | Matrix không có result áp dụng |
| Broker CLI không truy cập được | **Không đánh giá được** | Lỗi công cụ/network, không phải mismatch |
| Pact B pending, verification FAIL | **Vẫn không tương thích** | Pending không chuyển FAIL thành PASS |

Với câu 9, phải xác nhận provider state setup và transaction/tenant/cache trước khi quy trách nhiệm cho contract. Với câu 11, bản consumer c72 vẫn cần định danh ứng dụng bất biến, còn Pact content có thể giữ B. Với câu 12, provider p92 là phiên bản mới cần verification evidence hợp lệ cho tập pact đang hỗ trợ.

### 20.3. Thử viết quyết định cho release meeting

```text
Candidate: pricing@p91
Target: production
Required consumers: checkout@c70 (Pact A), invoicing@i20 (Pact D)
Verified: A/p91 PASS; D/p91 NOT RUN
Decision: HOLD
Reason: INSUFFICIENT EVIDENCE
Owner: pricing contract test pipeline
Action: select and verify D on p91; publish result; rerun can-i-deploy
No change to: consumer Pact D or production provider until evidence exists
```

Sự rõ ràng của mẫu này giúp team phân biệt **“sửa code”** với **“sửa lỗ hổng bằng chứng”**.

## 21. Checklist cho một quyết định triển khai dựa trên contract

- [ ] Candidate được nhận diện bằng application version bất biến gắn với đúng artifact.
- [ ] Consumer Pact tests có chạy qua adapter production và publish đúng version.
- [ ] Provider verification dùng đúng provider artifact/version và target HTTP thực phù hợp.
- [ ] Tập pact selectors bao phủ các consumer versions đang cần hỗ trợ.
- [ ] Provider states, database, auth, clock và outbound dependency test ổn định.
- [ ] Verification results đã được publish lên đúng Broker và đúng provider version.
- [ ] Không nhầm Pact content version với consumer/provider application version.
- [ ] Đã biết target environment có những partner versions nào.
- [ ] Deployment/release metadata đủ và phản ánh trạng thái thực tế.
- [ ] Có PASS cho mọi quan hệ bắt buộc trước khi kết luận compatible.
- [ ] Khi có FAIL, đã xem interaction, actual response và mismatch cụ thể.
- [ ] Khi thiếu result, ghi UNKNOWN/INSUFFICIENT EVIDENCE, không tự gán FAIL.
- [ ] Khi tool không truy cập Broker, coi gate chưa có kết quả, không giả thành PASS.
- [ ] Pending/WIP pacts không bị hiểu thành verification success.
- [ ] Provider CI xanh không bị dùng thay per-pact verification evidence.
- [ ] `can-i-deploy` được hỏi với đúng application version và environment.
- [ ] Không dùng `main`, `latest` hoặc tag mutable làm application version.
- [ ] Không tự sao chép verification PASS từ build cũ sang build mới.
- [ ] Không sửa matcher để che giấu fixture/network/metadata failure.
- [ ] Sau deploy thành công, record đúng version thực sự triển khai.
- [ ] Các release gates khác (security, schema migration, resilience) vẫn được chạy.
- [ ] Có log/audit trail rõ ràng cho mọi emergency override.
- [ ] Thông báo cho đội phân biệt **mismatch**, **thiếu evidence** và **lỗi hạ tầng**.

**Tương thích là khi có bằng chứng PASS áp dụng cho đúng các cặp phiên bản và hợp đồng cần xét. Không tương thích là khi có mismatch đã được xác minh. Chưa đủ bằng chứng là khi chưa thể chứng minh được kết luận nào cho quyết định hiện tại.** Cả FAIL và UNKNOWN đều có thể chặn deployment, nhưng chỉ có FAIL yêu cầu giải quyết tương tác không đạt; UNKNOWN yêu cầu hoàn thiện quá trình xác minh hoặc dữ liệu version/environment. Phân biệt đúng ba kết quả giúp Pact Broker trở thành một compatibility gate đáng tin cậy cho Java/Spring CI/CD, thay vì một đèn đỏ không giải thích được.
