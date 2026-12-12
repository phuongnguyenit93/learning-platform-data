# Chờ kết quả xác minh mới mà không bỏ qua cổng triển khai

Trong hệ thống microservices dùng Pact, consumer có thể công bố hợp đồng mới trong khi provider verification vẫn đang chạy ở một pipeline khác. Khi deployment pipeline hỏi Pact Broker trước khi verification hoàn tất, Broker có thể chưa có kết quả cho đúng cặp phiên bản. Trạng thái này thường được gọi là **unknown** hoặc **chưa có đủ bằng chứng**.

Một pipeline đáng tin cậy phải biết chờ kết quả mới trong một khoảng thời gian có giới hạn, truy vấn lại đúng phiên bản và môi trường, rồi quyết định theo kết quả thực tế. **Chờ không có nghĩa là cho qua**: hết thời hạn mà Broker vẫn chưa có bằng chứng thì cổng phải tiếp tục chặn triển khai hoặc chuyển sang quy trình xử lý ngoại lệ được kiểm soát.

Bài thuộc chương **Triển khai tương thích**, trong lộ trình thực hành kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là điều phối provider verification bất đồng bộ, chờ kết quả mới, phân biệt trạng thái UNKNOWN/FAIL/PASS, xử lý timeout và giữ tính toàn vẹn của cổng `can-i-deploy` trong CI/CD.

## 1. Vì sao kết quả xác minh có thể đến sau cổng triển khai?

Giả sử có hai dịch vụ:

- `order-service` là consumer, gọi API tồn kho của provider.
- `inventory-service` là provider, cung cấp `GET /api/stock/{sku}`.

Consumer CI chạy Pact test, sau đó công bố Pact mới lên Pact Broker. Khi Broker nhận Pact, webhook có thể kích hoạt pipeline provider. Pipeline này phải khởi động Spring Boot, chuẩn bị provider state, chạy các interaction rồi công bố kết quả verification.

Trong khi đó, pipeline triển khai của `inventory-service` có thể đã build xong artifact và muốn kiểm tra khả năng deploy. Nếu nó truy vấn Broker trước khi provider verification hoàn tất, Broker có thể chưa có kết quả cho phiên bản provider đang xét.

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant W as Webhook / Provider CI
    participant P as Provider verification
    participant D as Deployment pipeline
    C->>B: Publish Pact + consumer version
    B-->>W: Webhook: Pact published
    W->>P: Start provider verification
    D->>B: can-i-deploy(provider version, staging)
    B-->>D: UNKNOWN: chưa có verification result
    P->>P: Start Spring Boot, prepare states, verify
    P->>B: Publish result + provider version
    D->>B: Retry can-i-deploy
    B-->>D: PASS hoặc FAIL theo Matrix
    D->>D: Chỉ deploy nếu gate cho phép
```

Hai pipeline hoạt động độc lập. Thời điểm build hoàn tất của provider không bảo đảm thời điểm verification result đã được ghi nhận. Nếu deployment pipeline kiểm tra quá sớm, nó có thể nhận unknown dù verification đang chạy bình thường.

## 2. Ba trạng thái phải phân biệt

Không nên gộp mọi kết quả không phải PASS thành một lỗi chung. Với cổng tương thích, cần phân biệt ít nhất ba tình huống:

| Trạng thái | Ý nghĩa | Hành động đúng |
|---|---|---|
| **PASS / compatible** | Broker có bằng chứng xác minh phù hợp cho các phiên bản được hỏi | Cho phép đi tiếp qua cổng contract, nếu các điều kiện khác cũng đạt |
| **FAIL / incompatible** | Có kết quả xác minh cho thấy provider không đáp ứng một hợp đồng liên quan | Chặn triển khai; sửa implementation hoặc phối hợp thay đổi hợp đồng |
| **UNKNOWN / insufficient evidence** | Chưa có kết quả phù hợp, kết quả chưa được publish, hoặc dữ liệu phiên bản/môi trường chưa đủ | Chờ trong giới hạn hoặc bổ sung bằng chứng; không tự coi là PASS |

`UNKNOWN` và `FAIL` không giống nhau:

- `UNKNOWN` nói rằng **chưa biết** tổ hợp phiên bản có tương thích hay không.
- `FAIL` nói rằng **đã có bằng chứng không tương thích** trong phạm vi interaction được kiểm tra.

Nếu một verification job vẫn đang chạy, unknown có thể chỉ là trạng thái tạm thời. Nếu job đã kết thúc nhưng không publish kết quả, unknown có thể kéo dài cho đến khi pipeline được sửa hoặc verification được chạy lại.

### Trạng thái tổng thể của build không thay thế kết quả từng Pact

Một số quy trình Pact có pending/WIP Pact. Trong trường hợp đó, provider build có thể không thất bại tổng thể dù một Pact mới chưa được đáp ứng. Cần xem kết quả verification theo từng Pact/interaction và trạng thái pending, không chỉ nhìn exit code xanh.

**Pending không biến một interaction FAIL thành PASS**, và không được dùng pending như cách bỏ qua compatibility gate cho consumer sắp được triển khai.

## 3. Vì sao không được bỏ qua cổng khi Broker trả UNKNOWN?

Giả sử provider version `i-305` chuẩn bị deploy lên staging. `can-i-deploy` chưa tìm thấy verification result cho Pact mới của `order-service` version `o-812`.

Nếu pipeline diễn giải unknown thành “không có lỗi nên cho deploy”, nó đã biến thiếu bằng chứng thành một quyết định tương thích giả.

Một thay đổi phá vỡ tích hợp có thể đi qua theo chuỗi:

1. Consumer publish Pact mới.
2. Provider verification chưa chạy hoặc chưa hoàn tất.
3. Deployment pipeline hỏi Broker quá sớm.
4. Broker trả unknown.
5. Pipeline coi unknown là thành công và triển khai provider.
6. Consumer được triển khai sau đó, hoặc consumer đang chạy bị ảnh hưởng bởi provider mới.
7. Lỗi tích hợp chỉ xuất hiện ở runtime.

Đây là **fail-open**: hệ thống cho phép hành động nhạy cảm khi chưa có đủ bằng chứng. Cổng triển khai tương thích nên vận hành theo nguyên tắc **fail-closed**: chỉ cho deploy khi điều kiện tương thích được chứng minh; FAIL hoặc UNKNOWN đều không cho đi tiếp.

Không có nghĩa phải dừng mọi hoạt động phát triển. Build, unit tests, provider verification và các công việc không phụ thuộc deployment vẫn có thể tiếp tục. Chỉ bước deploy vào môi trường được bảo vệ cần chờ quyết định rõ ràng.

## 4. Cách chờ có giới hạn bằng can-i-deploy

Pact Broker CLI hỗ trợ cơ chế retry khi kết quả `can-i-deploy` còn unknown. Ví dụ:

```bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version i-305 \
  --to-environment staging \
  --retry-while-unknown 180 \
  --retry-interval 10
```

Ví dụ minh họa yêu cầu:

- Kiểm tra participant `inventory-service`.
- Dùng đúng provider version `i-305`.
- Đánh giá với môi trường đích `staging`.
- Nếu kết quả vẫn unknown, tiếp tục thử trong thời hạn được cấu hình.
- Khoảng cách giữa các lần thử được điều chỉnh bằng retry interval.

Các cờ retry phụ thuộc phiên bản Pact Broker CLI đang dùng; hãy kiểm tra `pact-broker can-i-deploy --help` trong môi trường dự án trước khi áp dụng. Không thay version bằng `latest`, tên branch hoặc tên environment.

**Điểm quan trọng:** `--retry-while-unknown` chỉ xử lý trạng thái chưa có đủ bằng chứng theo cơ chế CLI hỗ trợ. Nó không phải tùy chọn bỏ qua một kết quả FAIL. Khi Broker có bằng chứng không tương thích, cổng phải báo lỗi và dừng; không tiếp tục retry với hy vọng FAIL tự biến thành PASS.

### Điều gì xảy ra khi hết thời gian chờ?

Nếu hết 180 giây mà kết quả vẫn unknown, lệnh không được xem là thành công tương thích. Pipeline phải:

- Dừng trước bước deploy.
- Ghi lại provider version, môi trường đích, thời gian chờ và thông tin lỗi/trạng thái Broker.
- Xác định provider verification chưa chạy, đang chạy quá lâu, hoặc publish result thất bại.
- Cho phép chạy lại cổng sau khi bằng chứng đã được cập nhật, nhưng phải dùng lại đúng artifact/version.

Thời hạn là một **giới hạn vận hành**, không phải lý do để hạ thấp điều kiện an toàn.

## 5. Chọn đúng version và environment trong mỗi lần retry

Một lỗi điều phối phổ biến là lần retry sau dùng dữ liệu khác với lần đầu:

- Lần đầu kiểm tra `inventory-service i-305` vào `staging`.
- Lần thứ hai vô tình dùng version `latest`.
- Hoặc retry vào `production` vì biến môi trường bị thay đổi.
- Hoặc pipeline deploy artifact `i-306` trong khi chỉ có kết quả verification cho `i-305`.

Mỗi lần gọi `can-i-deploy` phải giữ nguyên **bộ ba định danh**:

| Định danh | Ví dụ | Tại sao phải cố định? |
|---|---|---|
| Participant | `inventory-service` | Tránh truy vấn nhầm dịch vụ |
| Version | `i-305` | Gắn bằng chứng với đúng artifact đã verify |
| Environment | `staging` | Đối chiếu đúng các participant versions đang được ghi nhận ở nơi chuẩn bị deploy |

Có thể thêm build ID và deployment request ID vào log để truy nguyên, nhưng chúng không thay thế participant version trong Broker.

### Không tái sử dụng một version cho nhiều artifact

Nếu `i-305` đã được verify nhưng pipeline build lại nội dung khác và vẫn gọi nó là `i-305`, Broker không thể phân biệt hai implementation. Dùng version bất biến như commit SHA hoặc artifact version; nếu nội dung thay đổi, tạo version mới và chạy verification cho version đó.

## 6. Điều phối provider verification bất đồng bộ

Có hai kiểu tổ chức thường gặp.

### Kiểu A — Provider CI tự chạy khi có thay đổi

Provider pipeline được kích hoạt khi provider code thay đổi. Pipeline tải Pact theo consumer version selectors, chạy verification rồi publish kết quả. Deployment pipeline có thể bắt đầu sau khi provider build hoàn tất, nhưng vẫn phải chờ verification result nếu hai job chạy độc lập.

### Kiểu B — Pact Broker webhook kích hoạt provider CI

Khi consumer publish Pact mới, Broker phát webhook đến provider CI. Provider pipeline tải hợp đồng mới và chạy verification. Consumer hoặc provider deployment pipeline có thể chờ kết quả được công bố.

Luồng webhook:

```mermaid
flowchart TD
    C[Consumer publish Pact] --> B[(Pact Broker)]
    B --> WH[Webhook event]
    WH --> CI[Provider CI job]
    CI --> LOAD[Load Pact selectors]
    LOAD --> VERIFY[Provider verification]
    VERIFY --> PUB[Publish result]
    PUB --> B
    B --> MATRIX[Update compatibility evidence]
    MATRIX --> G[Deployment gate retry]
```

Webhook là tín hiệu kích hoạt, **không phải bằng chứng verification đã hoàn tất**. Việc nhận webhook thành công chỉ cho biết hệ thống đã nhận yêu cầu xử lý. Cần đợi provider job thực sự chạy xong và publish kết quả.

### Bảo đảm webhook không tạo ra bằng chứng giả

- Xác thực nguồn webhook theo cơ chế được Broker/CI hỗ trợ.
- Xử lý retry của webhook và sự kiện trùng lặp một cách idempotent.
- Ghi lại Pact content/consumer version đã kích hoạt job.
- Provider job phải xác minh đúng Pact mới, không chỉ chạy một tập Pact cũ từ cache.
- Publish kết quả cùng provider version chính xác.
- Nếu webhook thất bại hoặc provider job không được tạo, deployment gate vẫn phải giữ unknown và chặn deploy.

## 7. Chờ unknown khác với chờ provider job hoàn tất

Hai trạng thái có liên quan nhưng không đồng nhất:

1. **Provider job đang chạy:** CI đã nhận việc và đang khởi động ứng dụng, chuẩn bị state, verify interactions.
2. **Broker đang thiếu verification result:** Matrix chưa có bằng chứng phù hợp để trả lời câu hỏi deploy.

Provider job có thể chạy thành công nhưng bước publish thất bại vì token hết hạn. Khi ấy job có thể báo lỗi publish, còn Broker vẫn unknown. Ngược lại, provider job có thể chưa được kích hoạt dù deployment pipeline đang retry.

Do đó, nếu cần quan sát chính xác, hãy theo dõi cả:

- Trạng thái CI job.
- Kết quả provider verification.
- Trạng thái publish lên Broker.
- Trạng thái `can-i-deploy`.

Không nên chỉ poll CI job rồi giả định Broker đã nhận result. Cũng không nên chỉ poll Broker mà bỏ qua việc xác định tại sao provider job chưa chạy.

## 8. Mẫu pipeline: verify, publish, rồi mới kiểm tra deploy

Một quy trình provider CI đơn giản:

```text
1. Build artifact với provider version bất biến.
2. Khởi động Spring Boot trong test environment.
3. Lấy Pact cần xác minh từ Broker theo selectors.
4. Chạy Pact provider verification.
5. Publish verification result với cùng provider version.
6. Lưu test report và log.
```

Deployment pipeline:

```text
1. Chọn artifact/version đã build và verify.
2. Gọi can-i-deploy cho participant/version/environment đích.
3. Nếu UNKNOWN: chờ/retry trong thời hạn đã định.
4. Nếu FAIL: dừng, xử lý mismatch.
5. Nếu vẫn UNKNOWN khi hết hạn: dừng, xử lý thiếu bằng chứng.
6. Nếu PASS: tiếp tục các deployment checks khác.
7. Deploy đúng artifact đã kiểm tra.
8. Chỉ sau khi deploy thành công, record deployment lên Broker.
```

Điểm bắt buộc là **không đổi artifact giữa verification và deployment**. Nếu provider verification chạy với một build nhưng deployment lấy một artifact khác, cổng không còn chứng minh phiên bản được triển khai là phiên bản đã verify.

## 9. Ví dụ script CI với retry có giới hạn

Một bước shell trên Linux runner có thể dùng lệnh CLI trực tiếp:

```bash
set -euo pipefail

PROVIDER_VERSION=immutable-commit-sha
TARGET_ENVIRONMENT=staging

test -n "$PROVIDER_VERSION"

pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version "$PROVIDER_VERSION" \
  --to-environment "$TARGET_ENVIRONMENT" \
  --retry-while-unknown 180 \
  --retry-interval 10
```

Ví dụ trên giả định `PROVIDER_VERSION` là version đã dùng cho provider verification và artifact. Nếu biến này rỗng hoặc không ánh xạ tới build thực, job phải thất bại trước khi gọi gate. Trong CI thực tế, Broker URL và token nên được cung cấp qua secret/environment configuration, không hard-code vào script.

`set -e` khiến pipeline dừng khi lệnh gate trả exit code thất bại. Vì vậy:

- PASS: bước gate thành công và job tiếp tục.
- FAIL: lệnh trả lỗi, job dừng.
- UNKNOWN quá thời hạn retry: lệnh không được coi là PASS, job dừng.
- Lỗi kết nối/authentication: job dừng vì không thể đưa ra quyết định có căn cứ.

Không viết logic kiểu:

```bash
# KHÔNG AN TOÀN
pact-broker can-i-deploy ... || echo "Continue deployment"
```

Cách này biến mọi lỗi — gồm FAIL, UNKNOWN, mất kết nối và sai credential — thành trạng thái tiếp tục. Nếu cần phân loại exit code để đưa ra thông báo riêng, vẫn phải giữ nguyên điều kiện **chỉ PASS mới được deploy**.

## 10. Retry interval, timeout và tải lên Broker

Chọn thời gian retry phải dựa trên thời gian thực tế của provider pipeline.

Ví dụ:

- Khởi động Spring Boot: 15–40 giây.
- Chuẩn bị Testcontainers và provider states: 10–60 giây.
- Chạy các Pact interactions: 20–90 giây.
- Publish verification result: 2–15 giây.
- Tổng thời gian dự kiến: khoảng 1–3 phút tùy số interaction và dependency.

Đây chỉ là ước lượng thiết kế để chọn timeout, không phải SLA cố định. Hệ thống nhiều consumer hoặc provider test cần database/broker container có thể lâu hơn.

| Cấu hình | Quá ngắn | Quá dài |
|---|---|---|
| Retry interval | Gửi truy vấn liên tục, tăng tải và log noise | Phát hiện kết quả chậm hơn mức cần thiết |
| Tổng thời gian retry | Dễ chặn deploy dù provider job sắp hoàn tất | Giữ runner và pipeline lâu, trì hoãn feedback |
| Provider job timeout | Job bị cắt trước khi publish | Tài nguyên CI bị giữ lâu khi test treo |
| Publish timeout | Result chưa kịp được Broker nhận | Pipeline chờ lâu khi Broker/network có vấn đề |

Chọn retry interval đủ thưa để tránh polling quá mức. Thời hạn tổng phải lớn hơn thời gian provider verification thông thường nhưng vẫn có giới hạn rõ ràng.

**Không tăng timeout vô hạn để che một provider job bị treo.** Nếu quá thời hạn, cần điều tra nguyên nhân và chạy lại có kiểm soát.

## 11. Xử lý từng kết quả khi đang chờ

### 11.1. Broker trả PASS

Đây là kết quả mong muốn, nhưng cần kiểm tra rằng nó áp dụng đúng:

- Provider participant và version đang chuẩn bị deploy.
- Environment đích.
- Consumer versions liên quan.
- Các Pact/interaction cần được hỗ trợ.
- Artifact deploy thực tế đúng với artifact đã verify.

Sau đó vẫn chạy các cổng khác như security, integration, smoke và phê duyệt phát hành nếu quy trình yêu cầu.

### 11.2. Broker trả FAIL

FAIL nghĩa là đã có bằng chứng không tương thích trong tổ hợp được hỏi. Không tiếp tục retry như thể đây chỉ là độ trễ publish.

Hướng xử lý:

1. Xác định consumer Pact nào FAIL.
2. Đọc mismatch: request, response, metadata hay provider state.
3. Xác định breaking change là ngoài ý muốn hay thay đổi API có kế hoạch.
4. Sửa provider để giữ backward compatibility, hoặc phối hợp consumer nâng cấp theo trình tự.
5. Chạy lại provider verification cho provider version mới.
6. Publish result mới và truy vấn lại gate với đúng version mới.

Không sửa status của cổng bằng tay để biến FAIL thành PASS.

### 11.3. Broker trả UNKNOWN

Unknown cần được xử lý như **chưa đủ bằng chứng**:

1. Kiểm tra provider verification job đã được kích hoạt chưa.
2. Nếu đang chạy, chờ trong thời hạn đã định.
3. Nếu chưa chạy, kiểm tra webhook/CI trigger và chính sách selector.
4. Nếu test đã pass nhưng Broker chưa có result, kiểm tra publish configuration, token và network.
5. Nếu selector không lấy đúng Pact, sửa policy rồi chạy verification lại.
6. Nếu hết thời gian mà vẫn unknown, dừng deploy và chuyển sang chẩn đoán.

### 11.4. Broker hoặc mạng không truy cập được

Đây không phải PASS, cũng không phải bằng chứng FAIL của API. Nhưng deployment gate không thể xác định tương thích, nên bước deploy vẫn phải dừng. Khôi phục kết nối và chạy lại truy vấn cùng version/environment.

## 12. Pending Pact và WIP Pact: không nhầm trạng thái job với trạng thái tương thích

Trong Pact Broker, pending/WIP hỗ trợ nhóm provider nhận phản hồi từ hợp đồng mới mà không nhất thiết khóa toàn bộ provider build khi consumer đang phát triển song song.

Ví dụ consumer feature publish Pact yêu cầu trường `warehouseCode`. Provider chưa hỗ trợ và verification FAIL. Nếu Pact đang pending, provider job có thể vẫn báo success theo policy pending. Tuy nhiên, **interaction đó vẫn chưa được chứng minh tương thích**.

Khi deployment pipeline chờ kết quả mới:

- Không suy từ provider CI xanh rằng Pact pending đã PASS.
- Đọc kết quả verification cụ thể của Pact và provider version.
- Xác định consumer version đó có nằm trong tập participant cần triển khai cùng nhau hay chưa.
- Nếu consumer sắp được triển khai, phải có bằng chứng provider đáp ứng contract của nó.
- Nếu Pact thuộc một feature chưa được phát hành, có thể tiếp tục phát triển độc lập theo policy, nhưng không dùng trạng thái pending để bỏ qua cổng tương thích của môi trường đích.

**Retry unknown không phải cơ chế xử lý FAIL pending.** Nếu Broker đã có kết quả FAIL, retry chỉ để chờ unknown sẽ không biến nó thành PASS. Cần sửa code/hợp đồng hoặc thay đổi kế hoạch phát hành.

## 13. Chống race condition giữa publish, verification và deployment

Một tình huống khó là hai pipeline chạy gần như đồng thời:

- Consumer publish Pact mới.
- Provider verification được kích hoạt.
- Deployment pipeline bắt đầu kiểm tra compatibility.
- Một phiên bản consumer khác được deploy vào môi trường giữa các lần truy vấn.

Có thể xảy ra race condition nếu cổng không cố định version và môi trường.

### Các nguyên tắc kiểm soát

1. **Cố định provider version** trước khi bắt đầu verification.
2. **Cố định environment đích** cho toàn bộ lần chờ.
3. **Không dùng `latest`** trong lần retry.
4. Đảm bảo provider CI publish result cho đúng Pact content đã tải.
5. Sau khi `can-i-deploy` PASS, triển khai đúng artifact/version đã hỏi.
6. Ghi deployment record ngay sau khi deploy thành công theo quy trình.
7. Nếu môi trường thay đổi trong khi pipeline chờ, chạy lại compatibility gate theo trạng thái mới trước khi deploy.
8. Nếu artifact được rebuild hoặc thay đổi, dùng version mới và xác minh lại.

### Ví dụ race condition

```mermaid
sequenceDiagram
    participant G as Deploy gate
    participant B as Broker
    participant V as Provider CI
    participant E as Environment
    G->>B: can-i-deploy i-305 to staging
    B-->>G: UNKNOWN
    V->>B: Publish verification PASS for i-305
    G->>B: Retry can-i-deploy i-305 to staging
    B-->>G: PASS
    E->>E: Consumer deployment changes
    G->>B: Recheck if environment/version state changed
    B-->>G: Re-evaluate Matrix
    G->>E: Deploy only after current gate passes
```

Không phải mọi hệ thống cần khóa môi trường trong toàn bộ thời gian retry, nhưng phải có cơ chế phát hiện thay đổi participant versions hoặc đánh giá lại ngay trước bước triển khai. Nếu deployment environment thay đổi sau khi gate PASS, kết quả cũ có thể không còn trả lời đúng trạng thái hiện tại.

## 14. Đảm bảo publish verification result là bước bắt buộc

Provider test có thể chạy thành công nhưng Broker vẫn không có bằng chứng mới nếu:

- Chưa bật tùy chọn publish result.
- Token chỉ có quyền đọc.
- Provider version không được truyền.
- Broker URL khác môi trường deployment gate đang truy vấn.
- Network timeout sau khi test đã kết thúc.
- Pipeline bị hủy trước bước publish.
- Kết quả được publish cho version khác với artifact chuẩn bị deploy.

Một cấu hình Pact JVM thường gặp trong CI có dạng:

```properties
pact.verifier.publishResults=true
pact.provider.version=immutable-build-version
pact.provider.branch=main
```

Các thuộc tính cụ thể cần đối chiếu phiên bản Pact JVM và cách Gradle/Maven test runner truyền system properties. `immutable-build-version` là placeholder, cần được thay bằng commit SHA/build ID thật.

Cần kiểm tra log bước publish và Broker result. Không chỉ nhìn dòng “Tests passed” trong JUnit report.

### Không dùng cùng một version cho các build khác nhau

Nếu build A và build B đều được publish dưới `inventory-service:latest`, kết quả verification có thể bị gắn mơ hồ. Dùng version bất biến để kết quả PASS luôn chỉ rõ implementation nào đã được xác minh.

## 15. Không ghi deployment trước khi deployment thực sự hoàn tất

Sau khi `can-i-deploy` PASS, pipeline mới **được phép đi tiếp qua cổng hợp đồng**. Nó chưa được phép ghi nhận deployment thành công ngay lập tức.

Ví dụ:

```bash
# Gate trước deploy
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version i-305 \
  --to-environment staging \
  --retry-while-unknown 180 \
  --retry-interval 10

# Triển khai artifact i-305 bằng công cụ deployment của tổ chức.
# Chỉ chạy record-deployment nếu bước deploy thật đã thành công.

pact-broker record-deployment \
  --pacticipant inventory-service \
  --version i-305 \
  --environment staging
```

Hai lệnh có vai trò khác nhau:

- `can-i-deploy`: đánh giá bằng chứng tương thích, không triển khai.
- `record-deployment`: cập nhật Broker rằng version đã được triển khai, không thực hiện deployment.

Nếu deployment thất bại giữa chừng, không record version mới như thể nó đang phục vụ. Nếu rollback về `i-301`, record trạng thái môi trường cần phản ánh version thực tế sau rollback theo cơ chế Broker đang dùng.

Việc ghi nhận sai môi trường làm các selector deployed/released và quyết định can-i-deploy trong tương lai mất độ tin cậy.

## 16. Mẫu job CI: chờ unknown nhưng chặn mọi trường hợp khác

Ví dụ một job deployment trên runner Linux:

```yaml
deploy-staging:
  stage: deploy
  script:
    - |
      set -euo pipefail

      PROVIDER_VERSION=immutable-commit-sha
      TARGET_ENV=staging

      test -n "$PROVIDER_VERSION"

      pact-broker can-i-deploy \
        --pacticipant inventory-service \
        --version "$PROVIDER_VERSION" \
        --to-environment "$TARGET_ENV" \
        --retry-while-unknown 180 \
        --retry-interval 10

      ./deploy-inventory-service.sh "$PROVIDER_VERSION"

      pact-broker record-deployment \
        --pacticipant inventory-service \
        --version "$PROVIDER_VERSION" \
        --environment "$TARGET_ENV"
```

Đây là cấu trúc CI minh họa, không phải cấu hình hoàn chỉnh cho mọi nền tảng. `PROVIDER_VERSION` phải là version đã dùng cho build/verification; script deploy phải triển khai đúng artifact tương ứng. Secrets Broker được cấp ngoài YAML thông qua CI secret variables.

Những thuộc tính an toàn:

- `set -euo pipefail` làm job dừng khi gate hoặc deploy thất bại.
- `test -n` ngăn version rỗng.
- Retry chỉ chờ unknown trong giới hạn.
- FAIL, UNKNOWN hết thời hạn, lỗi Broker hoặc lỗi xác thực đều dừng trước deployment.
- Record deployment chỉ chạy sau khi lệnh deploy hoàn tất thành công.

**Không thêm `|| true`, `continue-on-error` hoặc fallback tự động deploy** quanh `can-i-deploy`. Nếu muốn cung cấp cơ chế override khẩn cấp, nó phải là một quy trình phê duyệt riêng, có người chịu trách nhiệm, lý do và audit trail; không được ngụy trang thành kết quả contract PASS.

## 17. Khi nào nên kích hoạt lại verification thay vì chỉ chờ?

Retry hữu ích khi verification đang chạy và chỉ cần thời gian để publish. Nếu không có job nào thực hiện verification, retry sẽ chỉ truy vấn unknown nhiều lần.

| Dấu hiệu | Chờ thêm? | Hành động |
|---|---|---|
| Provider CI đang chạy, thời gian trong giới hạn | Có | Tiếp tục retry unknown |
| Provider CI đã PASS, bước publish đang chạy | Có thể | Theo dõi publish và retry trong giới hạn |
| Provider CI chưa được kích hoạt | Không chỉ chờ | Kiểm tra webhook/trigger và chạy provider verification |
| Provider CI thất bại do application startup | Không | Sửa lỗi khởi động và chạy lại |
| Provider verification FAIL | Không | Đọc mismatch, sửa implementation hoặc phối hợp hợp đồng |
| Publish thất bại do token hết hạn | Không chỉ chờ | Sửa quyền/secret, publish result hợp lệ |
| Broker tạm thời mất kết nối | Có thể retry truy vấn theo policy vận hành | Giữ deploy chặn cho đến khi truy vấn được kết quả |
| Selector không lấy Pact cần thiết | Không | Sửa selectors, chạy verification lại với tập hợp đúng |
| Version provider được publish sai | Không | Chạy/publish lại cho version bất biến chính xác |

Có thể thiết kế webhook để tự kích hoạt lại provider verification khi có Pact mới hoặc khi provider build mới. Tuy nhiên, việc kích hoạt lại phải tránh chạy trùng không kiểm soát và phải bảo đảm kết quả cuối cùng gắn đúng provider version.

## 18. Quan sát và lưu dấu vết trong pipeline

Khi cổng phải chờ, người vận hành cần biết **đang chờ điều gì** thay vì nhìn một job đứng im.

Nên ghi nhận:

- Provider participant, immutable version và branch.
- Consumer versions/Pact được chọn.
- Environment đích.
- Thời điểm bắt đầu và số lần retry.
- Kết quả từng lần `can-i-deploy`: unknown, PASS, FAIL hoặc lỗi truy cập.
- Provider verification CI job ID và trạng thái.
- Số interaction đã verify, trạng thái pending/WIP nếu có.
- Kết quả publish lên Broker.
- Kết quả deployment và record deployment.

Ví dụ log minh họa:

```text
10:00:00 Gate started
10:00:01 provider=inventory-service version=i-305 environment=staging
10:00:02 can-i-deploy=UNKNOWN
10:00:12 can-i-deploy=UNKNOWN
10:00:22 provider verification job=PV-882 status=RUNNING
10:00:37 provider verification job=PV-882 status=PASSED
10:00:42 publish verification result=SUCCESS
10:00:52 can-i-deploy=PASS
10:00:53 deployment started for artifact=i-305
```

Đây là ví dụ log minh họa. Không ghi token, credential hoặc payload chứa dữ liệu nhạy cảm vào log. Cũng nên lưu URL/ID có thể truy cập báo cáo Pact Broker/CI để điều tra.

## 19. Những lỗi thiết kế cần tránh

**1. Chuyển UNKNOWN thành PASS.** Thiếu bằng chứng không chứng minh tương thích. Giữ cổng chặn cho đến khi có kết quả hợp lệ.

**2. Retry cả FAIL.** FAIL đã có bằng chứng mismatch; retry không thay thế việc sửa lỗi. Chỉ retry unknown theo chính sách chờ.

**3. Chờ vô thời hạn.** Runner bị giữ, pipeline khó vận hành và vấn đề trigger/publish bị che khuất. Đặt timeout rõ ràng và xử lý hết hạn như gate không đạt.

**4. Dùng `latest` ở mỗi lần truy vấn.** Các lần retry có thể hỏi những artifact khác nhau. Cố định participant/version/environment.

**5. Nhầm provider job PASS với Broker publish PASS.** Test có thể xanh nhưng kết quả chưa được lưu. Kiểm tra bước publish riêng.

**6. Dùng pending để cho deploy consumer mới.** Pending chỉ thay đổi cách provider build phản ứng với Pact mới; không tạo bằng chứng tương thích cho consumer sắp triển khai.

**7. Bỏ qua số interaction bằng 0.** Không có test chạy không phải là xác minh thành công. Kiểm tra Pact selectors và số lượng tương tác mong đợi.

**8. Record deployment trước khi deploy.** Làm dữ liệu environment sai và khiến can-i-deploy trong tương lai đối chiếu sai versions.

**9. Deploy artifact khác version đã verify.** Bằng chứng không còn gắn với thứ thực sự được phát hành. Giữ artifact immutable xuyên suốt pipeline.

**10. Cho phép tiếp tục khi Broker không truy cập được.** Không thể đưa ra quyết định có căn cứ. Dừng deployment và khôi phục kết nối.

## 20. Quy trình xử lý khi chờ kết quả quá thời hạn

Khi retry hết hạn và vẫn unknown, cần một quy trình ngắn, có thể lặp lại:

1. **Giữ deployment blocked.** Không tự chuyển sang deploy.
2. **Xác định provider job.** Có job nào được kích hoạt cho đúng Pact và provider version không?
3. **Xem trạng thái job.** Đang chạy, bị queue, failed, cancelled hay chưa được tạo?
4. **Nếu verification đã pass, kiểm tra publish.** Broker có nhận result cho đúng provider version không?
5. **Kiểm tra selectors.** Provider job có lấy đúng consumer versions/Pacts cần hỗ trợ không?
6. **Kiểm tra Broker access.** URL, token, quyền ghi/đọc, TLS và network có hoạt động không?
7. **Chạy lại verification có kiểm soát nếu cần.** Dùng cùng artifact/version và tập Pact đúng; không tạo version giả.
8. **Truy vấn lại gate.** Chỉ đi tiếp khi kết quả trả lời PASS cho đúng environment.
9. **Nếu vẫn chưa giải quyết được, chuyển cho người phụ trách.** Ghi rõ nguyên nhân, bằng chứng còn thiếu và artifact đang bị chặn.

Việc cho phép người có thẩm quyền xử lý ngoại lệ không có nghĩa pipeline tự bỏ qua. Ngoại lệ cần quy trình riêng, có audit trail và đánh giá rủi ro; kết quả vẫn phải được ghi là ngoại lệ chứ không giả dạng PASS.

## 21. Liên hệ với Spring Cloud Contract

Spring Cloud Contract cũng hỗ trợ kiểm thử hợp đồng trong hệ sinh thái Java/Spring, nhưng việc phân phối contract/stub và kết quả có thể đi qua artifact repository, generated tests hoặc các cơ chế tích hợp khác. `can-i-deploy`, Pact Broker Matrix và provider version selectors là luồng đặc trưng của Pact.

Dù dùng công cụ nào, nguyên tắc điều phối vẫn tương tự:

- Consumer công bố hợp đồng mới.
- Provider verification được kích hoạt và chạy trên implementation cụ thể.
- Kết quả xác minh được lưu ở nơi mà deployment pipeline có thể truy vấn.
- Pipeline chờ bằng chứng bất đồng bộ trong thời hạn giới hạn.
- Thiếu bằng chứng hoặc mismatch không được biến thành PASS.
- Artifact được deploy phải đúng với artifact đã được xác minh.

Không áp dụng cờ CLI Pact Broker cho Spring Cloud Contract nếu dự án không dùng Pact Broker. Hãy dùng cơ chế trạng thái và gate tương ứng với hệ thống quản lý contract/stub của dự án.

## 22. Bài thực hành: xử lý một lần can-i-deploy UNKNOWN

Giả sử:

- Provider `inventory-service` version `i-305` đã build.
- Consumer `order-service` version `o-812` vừa publish Pact mới.
- Webhook đã kích hoạt provider verification job `PV-882`.
- Deployment pipeline hỏi `can-i-deploy i-305 to staging` và nhận unknown.

### Câu hỏi 1: Có nên deploy vì provider CI trước đó đã xanh?

Không. Cần xác định lần xanh đó verify Pact/version nào và result có được publish cho `i-305` hay không. Pact mới của `o-812` có thể chưa được xác minh.

### Câu hỏi 2: Provider job đang RUNNING thì làm gì?

Giữ deployment blocked và retry unknown trong thời hạn đã cấu hình. Không tạo một artifact mới trong lúc chờ, không đổi môi trường hoặc provider version của lần kiểm tra.

### Câu hỏi 3: Provider job PASS nhưng Broker vẫn unknown?

Kiểm tra publish step: `pact.verifier.publishResults`, provider version, Broker URL, quyền ghi và lỗi mạng. JUnit PASS không tự bảo đảm Broker đã nhận result.

### Câu hỏi 4: Sau khi publish, Broker trả FAIL?

Dừng. Đọc mismatch và sửa implementation/contract hoặc phối hợp thay đổi consumer. Không tiếp tục retry chỉ để đợi FAIL biến thành PASS.

### Câu hỏi 5: Sau 180 giây vẫn unknown?

Gate thất bại do thiếu bằng chứng. Giữ deploy blocked, lưu log và điều tra trigger/verification/publish. Có thể chạy lại gate sau khi kết quả mới được công bố, với cùng artifact/version.

### Câu hỏi 6: Broker trả PASS thì deploy ngay được không?

PASS cho biết cổng contract đạt đối với các phiên bản/môi trường được hỏi. Pipeline vẫn phải chạy các kiểm tra deployment khác. Deploy đúng artifact `i-305`; chỉ record deployment sau khi triển khai thành công.

## 23. Checklist cho cổng chờ verification

| Câu hỏi | Điều kiện chấp nhận |
|---|---|
| Đang hỏi đúng participant không? | `inventory-service` đúng provider cần triển khai |
| Version có bất biến không? | Cùng version được dùng ở build, verify, publish, gate và deploy |
| Environment có cố định không? | Mọi lần retry hỏi cùng môi trường đích |
| Pact cần thiết đã được chọn chưa? | Consumer versions/selectors bao phủ nhóm cần hỗ trợ |
| Provider verification có được kích hoạt không? | Có job ID hoặc cơ chế trigger có thể quan sát |
| Kết quả chi tiết có được xem không? | PASS/FAIL/pending được phân biệt |
| Publish có hoàn tất không? | Broker lưu result cho đúng provider version |
| Retry có giới hạn không? | Có tổng timeout và retry interval |
| UNKNOWN hết hạn được xử lý thế nào? | Dừng deploy, báo thiếu bằng chứng |
| FAIL được xử lý thế nào? | Dừng deploy, chẩn đoán mismatch; không retry để lờ đi |
| Broker/network lỗi thì sao? | Không deploy khi không thể truy vấn kết quả |
| PASS rồi có triển khai đúng artifact không? | Artifact chính là version đã verify |
| Deployment record được ghi khi nào? | Chỉ sau khi deployment thật thành công |

## 24. Ghi nhớ

Khi provider verification và deployment pipeline chạy bất đồng bộ, trạng thái unknown có thể xuất hiện bình thường trong lúc kết quả mới đang được tạo và công bố. Cách xử lý an toàn là **chờ có giới hạn, truy vấn lại đúng participant/version/environment và chỉ cho phép triển khai khi Broker trả kết quả tương thích phù hợp**.

- **PASS:** có bằng chứng tương thích cho phạm vi phiên bản/môi trường được hỏi.
- **FAIL:** có bằng chứng không tương thích; phải sửa trước khi deploy.
- **UNKNOWN:** chưa có đủ bằng chứng; chờ trong thời hạn hoặc điều tra, không coi là PASS.
- **Timeout hoặc Broker unavailable:** không thể ra quyết định có căn cứ; giữ cổng triển khai đóng.
- **Pending/WIP:** hỗ trợ phát triển song song nhưng không biến mismatch thành bằng chứng tương thích.

Trong quy trình Java/Spring dùng Pact, `can-i-deploy --retry-while-unknown` có thể giúp deployment pipeline chờ provider verification bất đồng bộ mà không phải tự viết vòng polling. Dù dùng cơ chế nào, phải giữ nguyên version và environment, theo dõi bước publish result, xử lý timeout như một cổng chưa đạt và chỉ record deployment sau khi artifact đã được triển khai thực tế.
