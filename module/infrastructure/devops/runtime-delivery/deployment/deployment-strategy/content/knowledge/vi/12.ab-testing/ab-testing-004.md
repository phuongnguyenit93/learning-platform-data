# Giữ nhóm thử nghiệm ổn định và tránh một người liên tục đổi phiên bản

> **Chương:** Thử nghiệm A/B  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Trong thử nghiệm A/B, một người dùng cần được giữ trong cùng một nhóm đủ lâu để kết quả đo lường có ý nghĩa. Nếu cùng một người thấy phiên bản A ở request đầu, phiên bản B ở request tiếp theo rồi quay lại A sau khi refresh, dữ liệu hành vi sẽ bị trộn lẫn. Người dùng cũng có thể gặp giao diện thay đổi liên tục, mất trạng thái hoặc thực hiện cùng một luồng với hai quy tắc khác nhau.

Để tránh tình trạng đó, hệ thống phải xác định rõ **đơn vị ngẫu nhiên hóa**, tạo **phân nhóm ổn định**, lưu hoặc tái tạo được assignment qua các request, và giữ nguyên quyết định trong suốt vòng đời thử nghiệm. Việc thay đổi tỷ lệ traffic, deploy phiên bản mới, scale Pod hay khởi động lại service không được vô tình tạo lại nhóm cho người dùng đang tham gia.

Sau bài học, người học có thể:

- Chọn đơn vị phân nhóm phù hợp: user, account, device hoặc session.
- Tạo assignment ổn định bằng deterministic bucketing hoặc assignment store.
- Giữ nguyên nhóm khi tăng/giảm traffic và khi cấu hình experiment thay đổi.
- Xử lý đăng nhập, nhiều thiết bị, anonymous user và identity merge.
- Đồng bộ quyết định giữa gateway, frontend và các backend service.
- Phân biệt assignment, exposure và sticky session/load-balancer affinity.
- Phát hiện người dùng bị crossover, sample ratio mismatch và lỗi cache.
- Thiết kế fallback, dừng thử nghiệm và rollback mà không làm nhóm bị xáo trộn.

## 1. Vì sao phải giữ assignment ổn định?

Giả sử một cửa hàng trực tuyến thử nghiệm hai cách trình bày trang thanh toán:

- Nhóm A dùng luồng checkout hiện tại.
- Nhóm B dùng luồng checkout mới.

Nếu một người dùng được gán A ở trang giỏ hàng nhưng sang trang thanh toán lại được gán B, họ có thể mất dữ liệu nhập, thấy nút hoặc thông báo khác nhau, hoặc gửi cùng một giao dịch theo hai quy tắc. Khi phân tích, hệ thống không còn biết kết quả thuộc về A hay B.

Assignment ổn định bảo đảm một đơn vị thử nghiệm nhận cùng một variant ở mọi lần đánh giá trong thời gian thử nghiệm. Quyết định này cần độc lập với Pod đang xử lý request, vị trí địa lý, thời điểm request và số lần refresh.

### 1.1. Những dạng không ổn định thường gặp

| Nguyên nhân | Hiện tượng | Hậu quả |
|---|---|---|
| Chọn variant ngẫu nhiên ở mỗi request | Refresh có thể đổi A thành B | Crossover và trải nghiệm không nhất quán |
| Dùng session ID cho thử nghiệm dài hạn | Người dùng có nhóm mới sau khi session hết hạn | Một người xuất hiện ở nhiều nhóm |
| Dùng bộ nhớ của từng Pod | Request qua Pod khác có assignment khác | Variant đổi theo load balancing hoặc autoscaling |
| Thay salt/hash algorithm | Cùng user ID tạo bucket mới | Nhóm cũ bị xáo trộn sau deploy |
| Thay tỷ lệ và tính lại toàn bộ bucket | User đang ở A có thể chuyển sang B | Kết quả trước/sau không còn cùng population |
| Cache response không phân biệt variant | Người nhóm A có thể nhận nội dung B | Nhiễm chéo giữa nhóm |
| Identity thay đổi khi đăng nhập | Anonymous user và account có assignment khác nhau | Variant có thể đổi giữa phiên |

### 1.2. Assignment ổn định khác sticky session

Sticky session hoặc session affinity cố gắng đưa các request của một client về cùng backend hoặc cùng phiên kết nối. Nó không tự quyết định người dùng thuộc variant A hay B.

Một hệ thống có thể không dùng sticky session nhưng vẫn giữ assignment ổn định bằng cách tính variant từ user ID hoặc đọc assignment từ kho lưu trữ. Ngược lại, sticky session có thể giữ client ở cùng Pod nhưng variant vẫn đổi nếu ứng dụng randomize lại ở mỗi request.

| Cơ chế | Giữ điều gì ổn định? | Có đủ để làm A/B assignment không? |
|---|---|---|
| Load balancer affinity | Backend hoặc connection được chọn | Không |
| Cookie session | Định danh phiên trình duyệt | Chỉ phù hợp nếu session là đơn vị thử nghiệm đã chọn |
| Deterministic bucketing | Variant của một unit ID trong cùng experiment | Có, nếu đầu vào và thuật toán không đổi |
| Assignment store | Variant đã được ghi nhận cho unit ID | Có, nếu ghi/đọc nguyên tử và khóa đúng |

## 2. Chọn đơn vị ngẫu nhiên hóa trước khi chạy thử nghiệm

Đơn vị ngẫu nhiên hóa (randomization unit) là thực thể được gán vào một variant. Chọn sai đơn vị có thể làm người dùng đổi nhóm hoặc làm các quan sát không độc lập.

### 2.1. User ID

Gán theo user ID phù hợp khi:

- Người dùng đã đăng nhập trước khi tiếp xúc với thử nghiệm.
- Mục tiêu đo lường là hành vi của từng người.
- Một người có thể dùng nhiều thiết bị nhưng cần thấy cùng variant.

Ưu điểm là assignment có thể giữ qua nhiều phiên và thiết bị nếu tất cả client dùng cùng một identity. Hạn chế là người dùng ẩn danh chưa có user ID và có thể tạo nhiều tài khoản.

### 2.2. Account hoặc organization ID

Gán theo account phù hợp với sản phẩm B2B, workspace hoặc hệ thống nhiều người cùng làm việc trên một tài khoản.

Ví dụ, tất cả thành viên của một workspace cần thấy cùng quy trình tạo báo cáo. Nếu randomize từng user, một người tạo báo cáo theo variant A và người khác mở cùng báo cáo theo variant B, dữ liệu hoặc thao tác có thể không nhất quán.

Khi chọn account làm unit, kết quả thống kê cũng phải phân tích ở cấp account hoặc dùng phương pháp phù hợp với sự phụ thuộc giữa các thành viên cùng account. Không coi mỗi user trong một account là quan sát độc lập nếu variant được gán ở cấp account.

### 2.3. Device ID hoặc anonymous ID

Với người chưa đăng nhập, có thể tạo một ID ngẫu nhiên first-party và lưu trong cookie hoặc storage của ứng dụng. ID này giữ variant qua các lần truy cập trên cùng trình duyệt/thiết bị.

Hạn chế:

- Xóa cookie hoặc storage có thể tạo ID mới và assignment mới.
- Trình duyệt riêng tư hoặc thiết bị khác có thể trở thành một unit khác.
- Khi người dùng đăng nhập, anonymous ID cần được liên kết với identity đã xác thực theo chính sách định trước.
- Không dùng fingerprinting xâm lấn để cố nhận diện người dùng khi họ đã xóa định danh.

### 2.4. Session ID

Session phù hợp khi câu hỏi thử nghiệm chỉ liên quan đến một phiên ngắn, chẳng hạn so sánh cách sắp xếp kết quả trong một lần tìm kiếm. Session không phù hợp nếu người dùng cần thấy cùng variant qua nhiều lần truy cập hoặc nếu metric được đo theo người dùng dài hạn.

Nếu session hết hạn rồi tạo session mới, variant có thể đổi. Đây là hành vi đúng nếu session thực sự là đơn vị thử nghiệm; nếu mục tiêu là user-level experiment, đây là lỗi thiết kế.

### 2.5. Bảng chọn đơn vị

| Mục tiêu thử nghiệm | Unit nên cân nhắc | Lý do |
|---|---|---|
| Thay đổi giao diện cho người dùng đã đăng nhập | User ID | Giữ trải nghiệm qua request và thiết bị |
| Thay đổi workflow dùng chung trong workspace | Account/organization ID | Tránh thành viên cùng workspace thấy hai quy trình |
| Tối ưu trang public cho khách chưa đăng nhập | Anonymous device/browser ID | Có thể giữ variant qua refresh và phiên mới |
| Thử nghiệm chỉ trong một phiên tìm kiếm | Session ID | Phạm vi đo lường kết thúc cùng session |
| Thay đổi thuật toán cấp tenant hoặc tổ chức | Tenant ID | Giảm nhiễm chéo giữa các thành viên của tenant |

Chọn một unit chính trước khi bắt đầu. Không đổi từ user sang session hoặc account giữa chừng chỉ để tăng số mẫu; thay đổi unit sẽ thay đổi population và cách diễn giải kết quả.

## 3. Tạo assignment ổn định bằng deterministic bucketing

Deterministic bucketing tính variant từ các đầu vào ổn định. Cùng experiment ID, unit ID, salt và thuật toán sẽ cho cùng bucket.

### 3.1. Công thức cơ bản

Có thể dùng hàm băm có khóa (HMAC-SHA256) để tạo giá trị phân bố giả ngẫu nhiên nhưng có thể tái tạo:

\[
H = HMAC_{SHA256}(salt, serialize_v1(experiment\_id, unit\_id))
\]

Lấy một phần đầu của digest để tạo bucket trong khoảng 0–9999:

\[
bucket = integer(H[0:8]) \bmod 10000
\]

Sau đó ánh xạ các khoảng bucket cố định sang variant. Ví dụ:

| Khoảng bucket | Variant | Tỷ lệ |
|---|---|---:|
| 0–4999 | control | 50% |
| 5000–9999 | treatment | 50% |

Với cùng `experiment_id`, `unit_id` và `salt`, một user luôn nhận cùng variant. Khi cần nhiều variant, chia khoảng thành nhiều đoạn không chồng lấn và tổng độ dài bằng 10.000.

### 3.2. Ví dụ triển khai

```python
import hashlib
import hmac

BUCKET_COUNT = 10_000

def stable_bucket(experiment_id: str, unit_id: str, secret_salt: bytes) -> int:
    experiment_bytes = experiment_id.encode("utf-8")
    unit_bytes = unit_id.encode("utf-8")
    message = (
        b"assignment-v1"
        + len(experiment_bytes).to_bytes(4, "big")
        + experiment_bytes
        + len(unit_bytes).to_bytes(4, "big")
        + unit_bytes
    )
    digest = hmac.new(secret_salt, message, hashlib.sha256).digest()
    value = int.from_bytes(digest[:8], byteorder="big", signed=False)
    return value % BUCKET_COUNT

def assign_variant(experiment_id: str, unit_id: str, secret_salt: bytes) -> str:
    bucket = stable_bucket(experiment_id, unit_id, secret_salt)
    if bucket < 5_000:
        return "control"
    return "treatment"
```

Đây là ví dụ minh họa. Trong production, cần quản lý salt an toàn, version thuật toán và cách mã hóa unit ID thống nhất giữa các ngôn ngữ. Không log salt hoặc dùng một secret chung cho mọi experiment nếu cần tách miền assignment.

### 3.3. Các đầu vào phải giữ nguyên

Để kết quả không đổi qua deploy:

- `experiment_id` phải ổn định trong suốt thử nghiệm.
- `unit_id` phải là định danh canonical theo randomization unit đã chọn.
- Salt/secret và phiên bản thuật toán phải được pin.
- Cách chuẩn hóa chuỗi, encoding, phân tách trường và chuyển byte sang integer phải giống nhau giữa các service; dùng serialization không nhập nhằng, chẳng hạn length-prefix hoặc định dạng canonical có version.
- Bảng ánh xạ bucket sang variant phải được version hóa và không tự thay đổi.

Không dùng `hash()` mặc định của một runtime nếu thuật toán có thể thay đổi giữa process, phiên bản ngôn ngữ hoặc lần khởi động. Không dùng timestamp, request ID ngẫu nhiên hoặc Pod name làm đầu vào cho assignment dài hạn.

### 3.4. Không thay đổi bucket map của người đang tham gia

Nếu hệ thống đổi khoảng bucket của control/treatment giữa chừng, cùng một user có thể nhận variant khác dù hash không đổi.

Ví dụ ban đầu:

- 0–4999: control.
- 5000–9999: treatment.

Nếu sau đó đổi thành 0–7999 control và 8000–9999 treatment, một số người treatment sẽ chuyển sang control. Điều này làm nhiễm chéo và thay đổi cohort đang được đo.

Khi muốn mở rộng số người tham gia, hãy tách **enrollment** khỏi **variant assignment**:

1. Tính bucket enrollment ổn định cho mỗi unit.
2. Nếu bucket nằm trong ngưỡng được phép tham gia, unit đủ điều kiện vào experiment.
3. Tính variant bằng một bucket/khóa riêng với ánh xạ variant cố định.
4. Khi tăng tỷ lệ enrollment, mở rộng ngưỡng cho những unit chưa tham gia; giữ nguyên assignment đã tạo.

Ví dụ: enrollment ban đầu 10%, sau đó tăng lên 20%. Người đã được enrollment trong 10% đầu vẫn giữ variant cũ; nhóm mới được thêm vào sẽ được chia theo cùng quy tắc control/treatment. Không tính lại variant của người đang tham gia.

Nếu cần thay tỷ lệ giữa control và treatment, hãy giữ assignment hiện tại cho các unit đã được gán và áp dụng chính sách mới cho unit chưa được enrollment, hoặc kết thúc experiment cũ và tạo experiment mới với định nghĩa rõ ràng. Không âm thầm đổi variant của người đang tham gia.

## 4. Lưu assignment và xử lý nhiều request đồng thời

Deterministic bucketing giúp tái tạo quyết định nhưng không thay thế hoàn toàn assignment store. Kho lưu trữ hữu ích để audit, xử lý identity merge, ghi nhận thời điểm tham gia và bảo đảm quyết định không đổi khi cấu hình được cập nhật.

### 4.1. Mô hình dữ liệu gợi ý

Một bảng assignment có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| `experiment_id` | Định danh experiment |
| `unit_type` | user, account, device hoặc session |
| `unit_key` | ID đã chuẩn hóa hoặc giá trị pseudonymous |
| `variant` | control, treatment hoặc tên arm |
| `bucket` | Bucket đã tính khi phân nhóm |
| `assignment_version` | Version thuật toán/config dùng lúc gán |
| `assigned_at` | Thời điểm assignment được tạo |
| `identity_version` | Version quy tắc định danh/merge |
| `first_exposed_at` | Thời điểm unit thực sự thấy hoặc dùng variant lần đầu |

Ràng buộc duy nhất nên là `(experiment_id, unit_type, unit_key)`. Khi hai request đầu tiên đến đồng thời, thao tác tạo assignment phải atomic để chỉ một variant được ghi nhận.

Ví dụ SQL khái niệm:

```sql
CREATE TABLE experiment_assignments (
    experiment_id       VARCHAR(100) NOT NULL,
    unit_type           VARCHAR(32)  NOT NULL,
    unit_key            VARCHAR(128) NOT NULL,
    variant             VARCHAR(64)  NOT NULL,
    bucket              INTEGER      NOT NULL,
    assignment_version  INTEGER      NOT NULL,
    assigned_at         TIMESTAMP    NOT NULL,
    first_exposed_at    TIMESTAMP NULL,
    PRIMARY KEY (experiment_id, unit_type, unit_key)
);
```

Schema production còn cần index, retention, mã hóa hoặc pseudonymization cho unit key, quyền truy cập và chính sách xóa dữ liệu phù hợp.

### 4.2. Quy trình đọc hoặc tạo assignment

1. Xác định experiment đang active và unit ID canonical.
2. Tìm assignment hiện có theo khóa duy nhất.
3. Nếu đã có, trả lại variant đã lưu; không tính lại theo traffic config mới.
4. Nếu chưa có và unit đủ điều kiện, tính bucket/variant bằng thuật toán ổn định.
5. Ghi assignment bằng insert-if-absent hoặc upsert có điều kiện.
6. Nếu request khác đã tạo trước, đọc lại bản ghi đã thắng và dùng variant đó.
7. Ghi event assignment theo cơ chế idempotent.

Pseudo-code:

```text
get_or_create_assignment(experiment, unit):
    existing = store.get(experiment.id, unit.type, unit.key)
    if existing:
        return existing.variant

    if not is_eligible(experiment, unit):
        return experiment.default_variant

    candidate = deterministic_variant(experiment, unit)
    inserted = store.insert_if_absent(experiment, unit, candidate)

    if inserted:
        emit_assignment_event_once(experiment, unit, candidate)
        return candidate

    return store.get(experiment.id, unit.type, unit.key).variant
```

Không dùng thao tác `read → randomize → write` không có ràng buộc duy nhất. Hai request đồng thời có thể tạo hai variant khác nhau và trả hai kết quả cho cùng một người.

Nếu assignment event được gửi qua message broker, có thể ghi assignment row và outbox event trong cùng transaction database. Một publisher riêng gửi outbox event theo cơ chế retry/idempotent. Cách này tránh trường hợp assignment đã commit nhưng process dừng trước khi phát event, khiến analytics không biết một unit đã được gán.

### 4.3. TTL và retention của assignment

Không đặt TTL assignment ngắn hơn thời gian thử nghiệm cộng cửa sổ đo lường. Nếu assignment hết hạn trong lúc experiment còn active, người dùng có thể được phân nhóm lại.

Retention nên bao phủ:

- Thời gian người dùng có thể quay lại và tiếp tục luồng.
- Thời gian attribution/conversion window.
- Rollback window và thời gian điều tra sau release.
- Yêu cầu lưu trữ/xóa dữ liệu theo chính sách của tổ chức.

Sau khi experiment kết thúc, có thể archive hoặc xóa assignment theo retention policy. Nếu cần tái sử dụng kết quả lịch sử, giữ dữ liệu phân tích pseudonymous và metadata version cần thiết theo chính sách được duyệt.

## 5. Giữ nhóm ổn định khi deploy và scale hệ thống

### 5.1. Không lưu assignment trong memory của Pod

Nếu Pod A randomize user thành control rồi lưu trong memory, request tiếp theo đến Pod B có thể randomize lại thành treatment. Autoscaling, rolling update, node replacement hoặc restart sẽ làm mất trạng thái.

Các cách phù hợp:

- Tính variant deterministic từ unit ID và config cố định.
- Lưu assignment trong database hoặc distributed store dùng chung.
- Có thể cache assignment ở từng Pod nhưng cache chỉ là bản sao có thể làm mới từ nguồn chuẩn.

Không dùng local memory làm nguồn sự thật cho experiment có nhiều replica.

### 5.2. Truyền assignment giữa các service

Nếu frontend/gateway gán variant rồi gọi nhiều backend, các service cần nhận cùng một context. Có thể truyền `experiment_id`, `variant`, `assignment_version` và một subject key pseudonymous trong internal request context.

Nguyên tắc:

- Chỉ gateway hoặc assignment service đáng tin cậy được tạo context.
- Xóa header cùng tên do client gửi ở ranh giới vào hệ thống.
- Ký hoặc xác thực context nội bộ nếu request đi qua mạng không tin cậy.
- Các service downstream đọc assignment đã có; không tự randomize lại.
- Nếu thiếu context, dùng fallback đã định nghĩa hoặc gọi assignment service; không randomize độc lập theo từng service.

Nếu assignment store hoặc assignment service tạm thời không truy cập được, không randomize lại theo từng request. Với unit chưa từng được gán, có thể tạm dùng stable default hoặc giữ enrollment mới cho đến khi dịch vụ phục hồi. Chỉ tái tạo bằng deterministic bucketing khi experiment config, salt, identity và quy tắc assignment đã được xác minh bất biến; với assignment đã lưu hoặc identity đã merge, nguồn dữ liệu chuẩn vẫn là bản ghi assignment.

Ví dụ header nội bộ:

```text
X-Experiment-Id: checkout-flow-v2
X-Experiment-Variant: treatment
X-Assignment-Version: 3
X-Assignment-Token: <signed-internal-context>
```

Đây là header minh họa, không phải chuẩn bắt buộc. Không đưa raw user ID, email hoặc thông tin cá nhân vào header chỉ để thuận tiện routing. Nếu dùng token ký, xác minh chữ ký, audience, expiry và quyền phát hành.

### 5.3. Cache phải phân biệt variant

Một cache trả response theo URL nhưng không xét variant có thể trả nội dung treatment cho người control hoặc ngược lại.

Với cache phía ứng dụng, key có thể cần gồm:

```text
cache_key = resource + experiment_id + variant + relevant_config_version
```

Với CDN/shared HTTP cache, không cache response cá nhân hóa như response dùng chung nếu cache key không chứa đúng chiều phân biệt. Dùng `Cache-Control: private` hoặc `no-store` khi phù hợp; nếu cần cache theo variant, cấu hình cache key và `Vary` theo cơ chế được CDN hỗ trợ, đồng thời kiểm tra không làm lộ dữ liệu cá nhân.

Không thêm raw user ID vào cache key một cách tùy tiện vì cardinality và quyền riêng tư. Chỉ thêm chiều cần thiết để tránh nhiễm chéo giữa variant.

### 5.4. Version hóa cấu hình experiment

Mỗi lần thay đổi rule, salt, variant map hoặc eligibility cần có version rõ ràng. Tuy nhiên, tăng config version không có nghĩa được phép gán lại người đang tham gia.

Lưu version assignment để biết một user được gán theo chính sách nào. Nếu thay đổi chỉ là metadata hoặc sửa lỗi không ảnh hưởng assignment, giữ nguyên bucket và variant. Nếu thay đổi làm thay đổi population hoặc variant semantics, nên tạo experiment mới hoặc có migration plan rõ ràng.

## 6. Identity resolution: đăng nhập, nhiều thiết bị và anonymous user

Identity là nguồn gây đổi nhóm phổ biến khi một người truy cập trước lúc đăng nhập rồi tiếp tục sau khi đăng nhập.

### 6.1. Chọn thời điểm gán

Nếu thử nghiệm ảnh hưởng dữ liệu tài khoản hoặc workflow sau đăng nhập, cách đơn giản nhất là chỉ gán sau khi xác thực và dùng user/account ID canonical.

Nếu cần thử nghiệm trang public trước đăng nhập, dùng anonymous ID first-party ổn định. Khi user đăng nhập, cần chính sách liên kết assignment anonymous với identity đã xác thực.

### 6.2. Chính sách identity merge

Có ba hướng phổ biến:

| Chính sách | Cách làm | Khi phù hợp |
|---|---|---|
| Assign after login | Chỉ gán khi đã có user/account ID | Experiment yêu cầu identity ổn định và không cần đo pre-login |
| Anonymous assignment rồi link | Gán theo anonymous ID; khi đăng nhập, liên kết assignment với account theo quy tắc đã định | Cần trải nghiệm nhất quán từ trang public đến sau đăng nhập |
| Account-level precedence | Khi đăng nhập, assignment account là nguồn chuẩn; xử lý xung đột với anonymous assignment theo chính sách | Experiment được randomize ở cấp account và có thể chấp nhận một lần chuyển có kiểm soát trước exposure |

Nếu anonymous user đã nhìn thấy treatment rồi đăng nhập vào account đang ở control, việc đổi ngay sang control có thể tạo crossover. Với experiment yêu cầu trải nghiệm liền mạch, cần chọn unit phù hợp ngay từ đầu hoặc giữ assignment đã được exposure trong luồng hiện tại và ghi nhận identity conflict để xử lý theo quy tắc đã phê duyệt.

Không tự động ghi đè assignment chỉ vì có identity mới. Cần quyết định trước:

- Assignment nào được ưu tiên nếu hai identity đã có variant khác nhau?
- Thời điểm nào được phép merge: trước exposure, sau exposure hay chỉ ở session tiếp theo?
- Cách ghi nhận xung đột và tránh tính một người hai lần trong phân tích?
- Người dùng có thể dùng nhiều account hoặc nhiều thiết bị không?

### 6.3. Cookie và storage cho anonymous ID

Nếu dùng cookie first-party để lưu anonymous ID:

- Dùng ID ngẫu nhiên, không nhúng PII.
- Đặt `Secure`, `HttpOnly` nếu JavaScript không cần đọc trực tiếp và `SameSite` phù hợp luồng đăng nhập.
- Thiết lập thời hạn phù hợp với experiment và chính sách consent/retention.
- Không dùng cookie làm bằng chứng xác thực; nó chỉ là định danh thử nghiệm pseudonymous.
- Có chính sách khi cookie bị xóa, hết hạn hoặc bị chặn.

Nếu cần đọc ID ở frontend, cân nhắc API server trả assignment thay vì để script truy cập cookie nhạy cảm. Tuân thủ chính sách consent và quyền riêng tư áp dụng cho sản phẩm.

## 7. Assignment, exposure và dữ liệu phân tích

Một người được gán vào variant không có nghĩa họ đã nhìn thấy hoặc sử dụng variant đó. Phải phân biệt hai sự kiện.

### 7.1. Assignment event

Assignment event ghi nhận unit được phân vào variant nào, khi nào, theo experiment/config version nào. Đây là cơ sở kiểm tra phân phối mẫu và phân tích theo nguyên tắc intention-to-treat (phân tích theo nhóm được gán).

### 7.2. Exposure event

Exposure event chỉ ghi khi người dùng thực sự được tiếp xúc với thay đổi theo định nghĩa của experiment, ví dụ component treatment được render thành công hoặc workflow treatment bắt đầu.

Không ghi exposure chỉ vì backend đã tính variant nếu nội dung chưa được hiển thị. Ngược lại, nếu variant ảnh hưởng quyết định backend mà không có UI, exposure có thể được định nghĩa tại thời điểm logic đó thực sự được áp dụng.

### 7.3. Ghi event idempotent

Để tránh đếm một người nhiều lần:

- Assignment event có khóa idempotency theo experiment và unit.
- Exposure event có thể ghi một lần cho unit/experiment hoặc theo lần exposure nếu phân tích cần đo tần suất; phải chọn rõ định nghĩa.
- Event phải chứa experiment ID, unit type/key pseudonymous, variant, config version, timestamp và source.
- Gắn correlation ID để đối chiếu request và event.
- Không gửi raw PII hoặc secret vào analytics event.

Ví dụ schema event:

```json
{
  "event": "experiment_exposure",
  "experiment_id": "checkout-flow-v2",
  "unit_type": "user",
  "unit_key": "pseudonymous-unit-key",
  "variant": "treatment",
  "assignment_version": 3,
  "exposure_point": "checkout_form_rendered",
  "event_id": "stable-idempotency-key",
  "occurred_at": "2026-11-30T10:15:00Z"
}
```

Đây là dữ liệu minh họa. `unit_key` cần được pseudonymize theo chính sách; `event_id` phải được tạo sao cho retry không tạo bản ghi exposure trùng.

### 7.4. Phát hiện crossover và Sample Ratio Mismatch

Theo dõi các tín hiệu:

- Một unit có nhiều hơn một variant trong cùng experiment.
- Tỷ lệ control/treatment thực tế khác đáng kể tỷ lệ dự kiến.
- Assignment event có nhưng exposure event không có theo mức bất thường.
- Exposure đến từ variant không khớp assignment store.
- Phân phối variant thay đổi đột ngột sau deploy, cache invalidation hoặc cập nhật config.

Sample Ratio Mismatch (SRM) là dấu hiệu số lượng quan sát giữa các nhóm không phù hợp với tỷ lệ phân bổ dự kiến. Nguyên nhân có thể là lỗi eligibility, assignment, logging, filtering, identity merge hoặc dữ liệu bị mất. Không vội diễn giải kết quả A/B khi SRM chưa được điều tra.

Đếm theo đúng randomization unit. Nếu randomize theo account, không kiểm tra tỷ lệ bằng cách đếm từng user member như các quan sát độc lập.

## 8. Thay đổi tỷ lệ, dừng thử nghiệm và rollback

### 8.1. Tăng enrollment mà không đổi nhóm cũ

Giả sử experiment ban đầu enroll 10% user, chia 50/50 control và treatment. Sau một ngày, nhóm muốn mở rộng enrollment lên 30%.

Quy trình:

1. Giữ nguyên experiment ID, salt, variant map và assignment đã lưu.
2. Chỉ tăng ngưỡng enrollment cho những unit chưa được enroll.
3. User đã có assignment tiếp tục nhận đúng variant cũ.
4. Kiểm tra số unit mới tham gia và tỷ lệ variant trong cohort mới.
5. Ghi config version và thời điểm thay đổi để phân tích có thể tách cohort theo giai đoạn nếu cần.

Không tính lại toàn bộ user bằng một ngưỡng variant mới. Việc mở rộng population và việc thay đổi tỷ lệ giữa các arm là hai thay đổi khác nhau.

### 8.2. Dừng enrollment nhưng giữ assignment để đo lường

Khi dừng tuyển thêm người tham gia:

- Tắt eligibility/enrollment cho unit mới.
- Giữ assignment hiện tại cho người đã tham gia trong thời gian cần thiết để hoàn tất luồng.
- Tiếp tục ghi exposure và outcome theo định nghĩa.
- Không xóa assignment ngay khi tắt flag.

### 8.3. Rollback chức năng mà không randomize lại

Nếu treatment gây lỗi:

1. Dừng enrollment và tắt hoặc chuyển routing/feature flag về hành vi an toàn.
2. Nếu cần, buộc code path stable cho toàn bộ request để bảo vệ người dùng.
3. Giữ nguyên assignment lịch sử để phân tích theo nhóm ban đầu.
4. Ghi rõ thời điểm rollback và exposure cuối cùng.
5. Đối soát dữ liệu hoặc side effect đã phát sinh ở treatment.
6. Chỉ tạo experiment ID mới khi bắt đầu một thử nghiệm khác.

Việc buộc tất cả request chạy stable trong tình huống khẩn cấp là một fallback vận hành; nó không có nghĩa phải ghi đè assignment gốc. Giữ assignment lịch sử giúp phân tích mức độ phơi nhiễm và tác động của treatment trước khi rollback.

### 8.4. Thay đổi thuật toán hoặc salt

Không thay salt hoặc hash algorithm giữa experiment đang chạy. Nếu secret cần rotate vì lý do bảo mật, dùng quy trình version hóa và giữ khả năng đọc assignment cũ; không để rotation tự động tạo variant mới.

Nếu cần thay thuật toán:

- Giữ assignment store làm nguồn sự thật cho unit đã có bản ghi.
- Chỉ dùng thuật toán mới cho experiment mới hoặc unit chưa được enrollment theo một migration plan có kiểm soát.
- Ghi `assignment_version` và test tính nhất quán giữa các service.
- Không xóa bản ghi cũ cho đến khi experiment và attribution window kết thúc.

## 9. Ví dụ cấu hình và luồng xử lý

### 9.1. Cấu hình experiment có version

```yaml
experiment:
  id: checkout-flow-v2
  status: active
  randomization_unit: user
  assignment_algorithm: hmac-sha256-v1
  salt_ref: secret/experiments/checkout-flow-v2
  bucket_count: 10000
  enrollment:
    threshold: 1000
    version: 2
  variants:
    - name: control
      start: 0
      end: 4999
    - name: treatment
      start: 5000
      end: 9999
  assignment_ttl_days: 90
```

Ví dụ trên enroll 10% theo bucket enrollment riêng và chia những người được enroll thành hai nhóm 50/50. Cần dùng salt/key riêng cho enrollment và variant, hoặc domain separation trong message để tránh hai phép băm trùng mục đích. Các giá trị phải được lưu version hóa; không thay `variants` khi experiment đang chạy nếu điều đó làm đổi nhóm đã gán.

`assignment_ttl_days: 90` chỉ là giá trị minh họa. Thời hạn thực tế phải bao phủ thời gian experiment hoạt động, conversion/attribution window, rollback window và yêu cầu retention; không để assignment hết hạn khi người dùng vẫn đang tham gia.

### 9.2. Domain separation cho enrollment và variant

Để không dùng cùng một hash input cho hai quyết định khác nhau, thêm namespace vào message:

```text
HMAC(salt, "checkout-flow-v2:enrollment:" + unit_id)
HMAC(salt, "checkout-flow-v2:variant:" + unit_id)
```

Enrollment quyết định unit có tham gia không. Variant quyết định unit đã tham gia thuộc arm nào. Khi tăng enrollment threshold, variant assignment của người đã tham gia không đổi.

### 9.3. Luồng đánh giá variant ở request

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / App
    participant I as Identity resolver
    participant A as Assignment service
    participant S as Assignment store
    participant B as Backend services
    C->>G: Request
    G->>I: Resolve canonical experiment unit
    I-->>G: unit_type + pseudonymous unit_key
    G->>A: Get assignment(experiment, unit)
    A->>S: Read existing assignment
    alt Assignment exists
        S-->>A: Stored variant
    else New eligible unit
        A->>A: Deterministic bucket and variant
        A->>S: Atomic insert-if-absent
        S-->>A: Winning assignment
    end
    A-->>G: Stable variant + assignment version
    G->>B: Forward trusted experiment context
    B-->>G: Result for assigned variant
    G-->>C: Response
```

Luồng này bảo đảm mọi service downstream dùng cùng assignment. Nếu ứng dụng đánh giá variant ở nhiều tầng, phải thống nhất unit key và experiment config; không để mỗi service tự chọn variant độc lập.

## 10. Bài thực hành: giữ nhóm ổn định qua nhiều request và deploy

Thực hiện trên staging với hai variant giả lập. Không thay đổi trải nghiệm hoặc dữ liệu người dùng production.

1. **Chọn unit.** Chọn user, account hoặc anonymous ID; giải thích vì sao unit phù hợp với mục tiêu đo lường.
2. **Tạo experiment.** Định nghĩa experiment ID, salt reference, thuật toán, bucket map, enrollment threshold và variant.
3. **Gán lần đầu.** Gửi nhiều request từ cùng unit; xác minh mọi request trả cùng variant.
4. **Kiểm tra nhiều Pod.** Gửi request qua nhiều replica, restart Pod và scale Deployment; xác minh assignment không thay đổi.
5. **Kiểm tra đồng thời.** Gửi nhiều request đầu tiên cùng lúc cho một unit chưa có assignment; xác minh store chỉ ghi một variant.
6. **Tăng enrollment.** Mở rộng threshold từ 10% lên 20%; xác minh unit đã được gán không đổi variant và cohort mới được thêm đúng quy tắc.
7. **Kiểm tra identity.** Thử anonymous user đăng nhập, nhiều thiết bị và account có sẵn assignment; xác minh chính sách merge và ghi nhận xung đột.
8. **Kiểm tra cache.** Gửi request cho hai variant cùng URL; xác minh cache không trả nội dung chéo nhóm.
9. **Kiểm tra analytics.** So sánh assignment event, exposure event, crossover count và tỷ lệ variant thực tế.
10. **Rollback.** Tắt treatment theo runbook, giữ assignment lịch sử và xác minh tất cả request dùng fallback stable.

Bảng ghi nhận:

| Chỉ số | Kết quả |
|---|---|
| Randomization unit | … |
| Experiment ID / assignment version | … |
| Variant map và enrollment threshold | … |
| Số unit được assign theo variant | … |
| Số unit thực sự exposed theo variant | … |
| Số unit có nhiều variant (crossover) | … |
| SRM check và kết quả | … |
| Assignment consistency qua Pod/restart | … |
| Kết quả race test khi assign đồng thời | … |
| Identity merge conflict | … |
| Cache contamination test | … |
| Thời gian từ rollback đến khi treatment ngừng được phục vụ | … |
| Assignment lịch sử còn nguyên sau rollback | … |

**Tiêu chí hoàn thành:** người học chứng minh một unit nhận cùng variant qua nhiều request, Pod và lần deploy; xử lý được request đồng thời mà không tạo hai assignment; mở rộng enrollment không làm đổi nhóm cũ; phát hiện được crossover/SRM; và rollback chức năng mà vẫn giữ dữ liệu assignment phục vụ phân tích.

## 11. Checklist trước khi chạy A/B experiment

- [ ] Đã xác định randomization unit và lý do chọn.
- [ ] Experiment ID, salt, thuật toán và bucket map được version hóa.
- [ ] Assignment được lưu bền vững hoặc tái tạo deterministic từ đầu vào ổn định.
- [ ] Assignment store có khóa duy nhất và thao tác insert-if-absent/upsert nguyên tử.
- [ ] Không randomize lại ở mỗi request hoặc lưu nguồn sự thật trong memory của Pod.
- [ ] Enrollment và variant assignment là hai quyết định tách biệt.
- [ ] Thay đổi tỷ lệ không làm đổi variant của unit đã tham gia.
- [ ] Có chính sách anonymous ID, login, nhiều thiết bị và identity merge.
- [ ] Frontend/gateway/backend dùng cùng assignment context đáng tin cậy.
- [ ] Cache phân biệt variant và không làm nhiễm chéo nội dung.
- [ ] Assignment event và exposure event có định nghĩa, khóa idempotency và dữ liệu pseudonymous.
- [ ] Có kiểm tra crossover và Sample Ratio Mismatch.
- [ ] Rollback có thể buộc stable mà không xóa assignment lịch sử.
- [ ] TTL/retention bao phủ experiment, conversion window và rollback window.
- [ ] Có owner, runbook và bằng chứng kiểm thử consistency qua deploy/scale.

**Nguyên tắc vận hành:** chọn đúng đơn vị phân nhóm trước khi thử nghiệm; gán một lần và giữ quyết định bằng assignment store hoặc deterministic bucketing; không thay đổi bucket map của người đã tham gia; truyền cùng context qua mọi service; và tách assignment khỏi exposure để dữ liệu thử nghiệm phản ánh đúng trải nghiệm thực tế.
