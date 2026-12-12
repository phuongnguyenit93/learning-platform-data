# Thời điểm ghi nhận khi triển khai cuốn chiếu

Trong một lần triển khai thông thường, nhóm có thể thay toàn bộ phiên bản cũ bằng phiên bản mới rồi ghi nhận kết quả. Nhưng với **triển khai cuốn chiếu** (*rolling deployment*), hai phiên bản của cùng một dịch vụ thường cùng tồn tại trong một khoảng thời gian: một số instance cũ vẫn nhận request, trong khi instance mới đã sẵn sàng và bắt đầu nhận traffic.

Điều này đặt ra câu hỏi quan trọng khi dùng Pact Broker: **nên ghi nhận phiên bản mới đã được triển khai vào thời điểm nào, và khi nào mới ghi nhận phiên bản cũ đã được gỡ khỏi môi trường?**

Nếu ghi nhận phiên bản mới quá sớm, Broker có thể tin rằng một build đã hoạt động dù chưa có instance nào thực sự phục vụ. Nếu gỡ phiên bản cũ quá sớm, Broker có thể không còn biết consumer hoặc provider cũ vẫn đang nhận traffic. Ngược lại, nếu chờ quá lâu mới ghi nhận phiên bản mới, các pipeline khác có thể đánh giá compatibility dựa trên trạng thái môi trường đã lỗi thời.

Bài học này giải thích cách dùng deployment records của Pact Broker trong rolling deployment, kết hợp `can-i-deploy`, `record-deployment` và `record-undeployment` với CI/CD của Java/Spring. Trọng tâm là **ghi nhận theo trạng thái triển khai thực tế**, bảo toàn thông tin khi nhiều phiên bản cùng hoạt động và xử lý rollback an toàn.

## 1. Rolling deployment tạo ra trạng thái nhiều phiên bản cùng hoạt động

Giả sử `order-service` đang chạy phiên bản `o-101`. Nhóm triển khai `o-102` bằng cách thay từng nhóm instance:

- Ban đầu tất cả instance chạy `o-101`.
- Một nhóm nhỏ instance `o-102` được khởi động và health check.
- Load balancer bắt đầu chuyển một phần traffic sang `o-102`.
- Các instance `o-101` tiếp tục phục vụ phần traffic còn lại.
- Sau khi đủ instance mới khỏe mạnh, traffic được chuyển hoàn toàn.
- Instance cũ được drain rồi dừng.

Trong giai đoạn giữa, production **không chạy một version duy nhất**.

```mermaid
sequenceDiagram
    participant LB as Load balancer
    participant OLD as order-service o-101
    participant NEW as order-service o-102
    participant DB as Database

    LB->>OLD: Traffic ban đầu
    Note over OLD: Toàn bộ instance cũ hoạt động
    LB->>NEW: Bắt đầu chuyển một phần traffic
    LB->>OLD: Phần traffic còn lại
    NEW->>DB: Đọc/ghi theo schema tương thích
    OLD->>DB: Tiếp tục đọc/ghi
    Note over OLD,NEW: Hai phiên bản cùng phục vụ
    LB->>NEW: Chuyển toàn bộ traffic
    Note over OLD: Drain và dừng instance cũ
```

Nếu Pact Broker chỉ được thông báo sau khi tất cả instance cũ biến mất, trong một khoảng thời gian Broker không biết `o-102` đã thực sự tham gia phục vụ production. Nếu ghi nhận `o-102` ngay khi mới tạo image hoặc khởi động pod chưa sẵn sàng, Broker lại có thể tin một version chưa hoạt động.

Vì vậy, cần xác định **ranh giới nào được coi là một version đã được triển khai vào environment**.

## 2. Deployment record trong Pact Broker biểu diễn điều gì?

Pact Broker quản lý các pacticipants (ứng dụng tham gia hợp đồng), versions, Pact content, provider verification results và thông tin môi trường. Một **deployment record** liên kết một version cụ thể của một pacticipant với một environment.

Ví dụ:

```text
Environment: production

order-service:
  o-101 -> deployed
  o-102 -> deployed

catalog-service:
  c-202 -> deployed
```

Trong rolling deployment, việc hai version của cùng một pacticipant cùng được ghi nhận là cần thiết nếu cả hai vẫn đang hoạt động trong environment. `o-101` không biến mất khỏi production chỉ vì rollout của `o-102` đã bắt đầu.

Các thao tác thường dùng:

- `record-deployment`: ghi nhận một version đã được triển khai vào environment.
- `record-undeployment`: ghi nhận một version không còn được triển khai trong environment.
- `can-i-deploy`: hỏi Broker liệu version ứng viên có đủ bằng chứng tương thích với những version liên quan đang được ghi nhận ở environment đích hay không.

Những lệnh này **không điều khiển Kubernetes, load balancer hoặc tiến trình rollout**. Chúng cập nhật hoặc truy vấn dữ liệu deployment trong Broker. CI/CD hoặc deployment controller phải xác định trạng thái thực tế và gọi lệnh đúng thời điểm.

### Deployment record khác verification result

| Bằng chứng | Trả lời câu hỏi |
|---|---|
| Pact | Consumer cần tương tác nào? |
| Provider verification result | Provider version đã đáp ứng Pact nào? |
| Deployment record | Version nào đã được triển khai trong environment? |
| `can-i-deploy` | Version ứng viên có đủ bằng chứng tương thích với trạng thái environment hiện được Broker biết không? |

Một provider verification PASS không chứng minh version đã chạy production. Một deployment record không chứng minh version đã PASS mọi Pact. Hai loại bằng chứng bổ sung cho nhau.

## 3. Quy tắc thời điểm: ghi nhận khi version thực sự bắt đầu phục vụ environment

Không nên ghi deployment chỉ vì:

- Build đã hoàn tất.
- Docker image đã được push.
- Manifest Kubernetes đã được apply.
- Pod đã được tạo nhưng chưa Ready.
- Health check nội bộ chưa đạt.
- Rollout command đã trả về trạng thái đang chạy.
- Pipeline mới vượt qua bước `can-i-deploy`.

Một version nên được ghi nhận là deployed khi **deployment controller xác nhận nó đã trở thành một phần của environment theo tiêu chí vận hành đã định nghĩa**. Với rolling deployment, mốc thực tế thường là khi instance mới đã healthy và được phép nhận traffic production.

Có thể phân biệt các mốc:

| Mốc | Tình trạng | Có nên record deployment? |
|---|---|---|
| Build artifact | Chưa có instance | Không |
| Image pushed | Chỉ có artifact trong registry | Không |
| Pod created | Instance chưa sẵn sàng | Không |
| Pod Ready nhưng chưa được đưa vào service | Có thể chưa nhận traffic | Chưa, tùy tiêu chí rollout |
| Instance được đưa vào endpoint/traffic pool production | Version đã tham gia phục vụ | Có thể record theo policy rolling |
| Rollout hoàn tất, phiên bản mới phục vụ theo cấu hình mong muốn | Deployment thành công | Có |
| Instance cũ đã drain và dừng hết | Version cũ không còn hoạt động | Record undeployment cho version cũ |

Điểm cần thống nhất là **“deployed” phải có cùng ý nghĩa trong deployment controller và Pact Broker**. Nếu tổ chức coi một canary nhận 1% traffic là đã deployed, hãy record canary version tại mốc đó. Nếu một instance mới chỉ được khởi động để chạy smoke test nội bộ và chưa phục vụ production, chưa nên ghi nó là version production.

### Mốc ghi nhận trong rolling rollout

Một cách vận hành hữu ích:

1. Trước rollout, chạy `can-i-deploy` cho version mới.
2. Khởi động instance mới và chờ readiness/health checks.
3. Khi instance mới được đưa vào production traffic pool, ghi nhận version mới là deployed.
4. Giữ record của version cũ trong khi còn instance cũ phục vụ traffic.
5. Khi instance cũ đã drain, không còn nhận traffic và được dừng, ghi nhận undeployment của version cũ.

Như vậy, Broker có thể biểu diễn cả hai version trong khoảng chuyển tiếp.

Nếu tổ chức chỉ ghi deployment sau khi rollout hoàn tất, cần bảo đảm các release gate phụ thuộc vào trạng thái environment không chạy trong khoảng chưa cập nhật record, hoặc có cơ chế khóa/điều phối release để tránh đánh giá trên dữ liệu cũ.

## 4. Minh họa timeline của một rolling deployment

Giả sử `order-service` chuyển từ `o-101` sang `o-102`.

```mermaid
flowchart TD
    A["T0: production chỉ có o-101"]
    B["T1: can-i-deploy o-102"]
    C["T2: instance o-102 Ready"]
    D["T3: o-102 bắt đầu nhận traffic"]
    E["T4: record-deployment o-102"]
    F["T5: o-101 và o-102 cùng phục vụ"]
    G["T6: drain instance o-101"]
    H["T7: record-undeployment o-101"]
    I["T8: production chỉ còn o-102"]

    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Bảng deployment record tương ứng:

| Thời điểm | Version đang phục vụ | Broker nên biết |
|---|---|---|
| T0 | `o-101` | `o-101` deployed |
| T1 | `o-101` | `o-101` deployed; kiểm tra candidate `o-102` |
| T2 | `o-101`; `o-102` chưa nhận traffic | Chưa record `o-102` theo tiêu chí traffic-live |
| T3/T4 | `o-101` và `o-102` | Cả hai deployed |
| T5 | Cả hai | Cả hai deployed |
| T6 | `o-102`; `o-101` đang drain | Giữ record cũ cho tới khi thực sự ngừng phục vụ |
| T7/T8 | Chỉ `o-102` | `o-102` deployed; `o-101` undeployed |

Thời điểm T3/T4 cần được đồng bộ với deployment controller. Không nên record `o-102` trước khi có bằng chứng rằng instance đã đủ điều kiện nhận traffic.

## 5. Chạy can-i-deploy trước khi bắt đầu rollout

Trước khi thay instance production, pipeline phải kiểm tra version ứng viên với các consumer/provider versions đang được ghi nhận ở environment đích.

Ví dụ:

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version o-102 \
  --to-environment production
```

Lệnh minh họa giả định Pact Broker CLI và Broker hỗ trợ environment workflow; URL, credential và tên version được cấu hình trong CI. `o-102` phải ánh xạ tới đúng artifact sẽ được triển khai.

Với lệnh trên, Broker dùng các Pact và verification results phù hợp để đánh giá version `order-service@o-102` với các phiên bản liên quan đang được ghi nhận trong `production`. Nếu thiếu bằng chứng hoặc có mismatch theo policy, pipeline cần dừng trước khi đưa version vào traffic.

### Không dùng version build khác với version deploy

Một lỗi nguy hiểm là:

1. `can-i-deploy` kiểm tra `o-102`.
2. Pipeline rebuild image và triển khai một artifact khác.
3. Deployment record vẫn ghi `o-102`.

Khi đó Broker tin rằng artifact đã được kiểm tra đang chạy, trong khi production có thể chạy nội dung khác. Hãy build một lần, kiểm tra artifact đó và promote đúng digest/version qua các môi trường.

### Kiểm tra cả phía provider lẫn consumer

Nếu `order-service` là consumer HTTP của `catalog-service`, việc deploy order mới cần bằng chứng tương thích với catalog đang chạy. Nếu deploy catalog mới, provider cần đáp ứng các consumer versions đang hoạt động.

`can-i-deploy` phải được gọi cho **đúng pacticipant ứng viên**, version ứng viên và environment đích. Không lấy kết quả gate của consumer thay cho provider hoặc ngược lại.

## 6. Ghi nhận version mới trong khi version cũ vẫn chạy

Khi instance mới đã được đưa vào traffic pool, dùng:

```bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version o-102 \
  --environment production
```

Đây là thao tác ghi deployment record, không phải lệnh triển khai. Nó cần được gọi sau khi deployment controller xác nhận version `o-102` đã thực sự được triển khai theo tiêu chí production đã chọn.

Trong giai đoạn rollout, **không gỡ record `o-101` chỉ vì `o-102` đã được record**. Cả hai version đang phục vụ nên Broker cần biết cả hai.

Mô hình:

```text
production:
  order-service:
    o-101: deployed
    o-102: deployed
```

Điều này đặc biệt quan trọng khi `o-101` và `o-102` có Pact khác nhau. Các service khác có thể cần tương thích với cả hai trong khoảng thời gian chuyển tiếp.

### Nếu Broker hoặc workflow không thể biểu diễn nhiều version cùng lúc?

Hãy xác minh khả năng quản lý deployed versions của Broker/version đang sử dụng. Nếu workflow chỉ ghi được một version hoặc hệ thống tự động thay thế record cũ, không được giả định rằng nó đang mô tả đúng rolling state.

Các phương án kiểm soát:

- Dùng environment/deployment model được hỗ trợ để biểu diễn nhiều versions nếu khả dụng.
- Điều phối release khác trong thời gian rollout để không dựa trên trạng thái Broker chưa phản ánh đầy đủ.
- Bổ sung cơ chế kiểm soát tương thích ở deployment orchestrator.
- Ghi rõ hạn chế và không tuyên bố `can-i-deploy` bao phủ giai đoạn mixed-version nếu dữ liệu không biểu diễn được trạng thái đó.

Không tự tạo một environment giả cho từng replica nếu điều đó làm sai ý nghĩa môi trường release. Nếu cần phân vùng theo region/cell, hãy định nghĩa environment theo chính sách nhất quán và sử dụng đúng tên trong mọi pipeline.

## 7. Chỉ ghi undeployment khi version cũ không còn phục vụ

Khi tất cả instance `o-101` đã được drain, không còn nhận request và được dừng, pipeline mới ghi nhận:

```bash
pact-broker record-undeployment \
  --pacticipant order-service \
  --version o-101 \
  --environment production
```

Sau thao tác, trạng thái kỳ vọng:

```text
production:
  order-service:
    o-102: deployed
    o-101: undeployed
```

**Không record undeployment ở đầu rollout.** Nếu vẫn còn một nhóm instance `o-101` nhận traffic, Broker cần giữ thông tin version cũ. Xóa record quá sớm có thể làm release gate của service khác bỏ qua một consumer/provider version vẫn đang hoạt động.

Ngược lại, nếu đã dừng hết instance cũ nhưng quên ghi undeployment, Broker có thể tiếp tục đánh giá tương thích với một version không còn chạy. Điều này thường làm gate bảo thủ hơn, gây chặn triển khai không cần thiết hoặc khiến đội vận hành hiểu sai trạng thái production.

### Đừng nhầm “không còn traffic” với “không còn deployed”

Một instance có thể tạm thời không nhận request vì load balancer, nhưng vẫn sẵn sàng được đưa lại vào traffic. Cần dựa vào **deployment lifecycle và trạng thái thực của orchestrator**, không chỉ nhìn một khoảng thời gian không có request trong access log.

Tiêu chí undeploy nên bao gồm:

- Tất cả replica/instance cũ đã dừng hoặc bị loại khỏi khả năng phục vụ.
- Không còn worker/job cũ tiếp tục tiêu thụ message nếu service có consumer nền.
- Không còn vùng/cluster khác đang chạy version cũ nếu cùng được quản lý trong một environment.
- Rollback không còn có thể đưa version đó trở lại traffic mà không tạo deployment record mới.

Nếu một worker cũ vẫn consume Kafka trong khi HTTP pods đã được thay thế, version cũ vẫn có thể là một phần của environment. Phải tính cả workload nền trong định nghĩa deployment.

## 8. Các phiên bản đồng thời có ý nghĩa gì với compatibility?

Giả sử `order-service@o-101` và `order-service@o-102` cùng phục vụ production. `catalog-service@c-301` chuẩn bị triển khai một thay đổi response.

```mermaid
flowchart LR
    O1["order-service o-101"]
    O2["order-service o-102"]
    C["catalog-service c-301"]
    O1 -->|"GET product"| C
    O2 -->|"GET product"| C
    Note["Provider candidate cần đáp ứng các Pact đang được dùng"]
    C --> Note
```

Ví dụ matrix:

| Pact consumer | `catalog@c-300` | `catalog@c-301` |
|---|---|---|
| `order@o-101` (cũ) | PASS | PASS |
| `order@o-102` (mới) | FAIL | PASS |

Nếu `o-101` còn phục vụ, `c-301` phải giữ tương thích với Pact của `o-101` trước khi được triển khai vào environment đó. Việc `o-102` đã PASS không làm Pact cũ biến mất.

Đây là lý do deployment records cần phản ánh **nhiều version đang hoạt động**, thay vì chỉ version được xem là mới nhất.

### Expand-and-contract khi nâng cấp contract

Một trình tự an toàn thường là:

1. Provider mở rộng response để hỗ trợ cả field cũ và field mới.
2. Provider verification PASS với Pact cũ và Pact mới.
3. Provider được rolling deploy; trong giai đoạn overlap, giữ records của cả hai version.
4. Consumer mới được rolling deploy và vẫn tương thích với provider hiện tại.
5. Sau khi không còn consumer cũ, mới cân nhắc bỏ field cũ.
6. Ghi nhận undeployment của các versions cũ đúng lúc chúng không còn phục vụ.

Không xóa field chỉ vì nhánh main đã chuyển sang field mới. Các versions ở release branch, worker cũ hoặc region khác có thể vẫn cần field đó.

## 9. Xử lý rollback trong khi rolling deployment

Một rollout có thể thất bại sau khi một phần instance mới đã nhận traffic. Ví dụ `o-102` có lỗi tăng latency hoặc lỗi nghiệp vụ; deployment controller quyết định quay về `o-101`.

Trạng thái có thể diễn ra:

1. Ban đầu `o-101` deployed.
2. Một phần `o-102` được đưa vào traffic; ghi nhận `o-102`.
3. Rollback bắt đầu; `o-102` bị drain và ngừng phục vụ.
4. `o-101` tiếp tục hoặc được đưa lại vào traffic.
5. Ghi nhận undeployment của `o-102` sau khi không còn instance nào chạy.
6. Bảo đảm record `o-101` phản ánh trạng thái deployed hiện tại.

Nếu `o-101` chưa từng bị record undeployment, không cần ghi một deployment mới chỉ để “đánh dấu lại” khi nó vẫn được ghi nhận deployed. Nếu đã có giai đoạn thực sự undeployed rồi sau đó được triển khai lại, cần record deployment mới khi nó trở lại environment.

### Rollback chưa hoàn tất không được ghi quá sớm

Không ghi undeployment `o-102` khi vẫn còn một instance lỗi nhưng chưa dừng và còn nhận traffic. Nếu rollback thất bại và version mới vẫn phục vụ một phần traffic, Broker cần phản ánh mixed state hoặc release gate phải được khóa cho tới khi trạng thái được xử lý.

### Phân biệt rollback với release mới

Rollback về artifact cũ không biến artifact cũ thành một version mới. Dùng đúng version bất biến của artifact cũ; không đặt một version giả như `rollback-latest`. Broker cần nhận diện đúng build đã được xác minh và hiện được triển khai.

## 10. Canary và blue-green cũng có thể có nhiều version cùng hoạt động

### 10.1. Canary deployment

Canary đưa một phần traffic tới version mới để đánh giá trước khi mở rộng. Khi canary đã được đưa vào production traffic và có khả năng phục vụ request thật, nó là một version đang deployed theo tiêu chí environment.

Ví dụ:

```text
production:
  catalog-service:
    c-300: 95% traffic
    c-301: 5% traffic
```

Broker không cần biết tỷ lệ 95/5 nếu deployment record không mô hình hóa traffic weight; điều quan trọng là **cả hai versions đang được sử dụng**. Nếu tổ chức muốn theo dõi tỷ lệ traffic, dùng telemetry/deployment platform phù hợp. Không giả định Pact Broker là traffic manager.

Nếu canary thất bại và bị loại khỏi traffic, record undeployment cho canary version sau khi nó không còn hoạt động. Nếu canary được mở rộng thành rollout hoàn chỉnh, không cần ghi một version mới chỉ vì tỷ lệ traffic tăng; version vẫn là cùng artifact.

### 10.2. Blue-green deployment

Trong blue-green, hai pool có thể cùng tồn tại:

- Blue chạy version cũ.
- Green chạy version mới.
- Traffic được chuyển dần hoặc chuyển tại một thời điểm.

Nếu cả hai pool đều có khả năng phục vụ traffic production trong thời gian chuyển tiếp, cả hai versions cần được xem là deployed ở `production` theo mô hình trạng thái thực tế. Nếu green chỉ được kiểm tra trong môi trường pre-production tách biệt, nó thuộc environment đó cho tới khi được đưa vào production.

**Màu blue/green là cách triển khai, không tự động là tên environment Pact Broker.** Chỉ tạo environment `blue` và `green` nếu chúng thật sự là các môi trường release riêng với mục đích và lifecycle rõ ràng.

## 11. Deployment nhiều region hoặc nhiều cluster

Một service có thể rolling deploy ở nhiều region:

```text
production:
  region-a:
    order-service o-102
  region-b:
    order-service o-101
```

Nếu Pact Broker chỉ có một environment `production`, nhóm cần quyết định có biểu diễn nhiều versions cùng deployed trong environment đó hay không. Nếu release gate phải đánh giá riêng từng region, có thể cần các environment riêng như `production-region-a` và `production-region-b`, nếu cách mô hình này phù hợp với tổ chức.

Điều quan trọng là không trộn hai mô hình:

- **Một environment toàn production:** ghi tất cả versions đang hoạt động ở mọi region được coi là một môi trường release.
- **Nhiều environment theo region/cell:** mỗi region có deployment records và gate riêng.

Nếu cùng một version được ghi ở nhiều environment, pipeline phải sử dụng nhất quán tên environment khi gọi `can-i-deploy` và `record-deployment`.

Không nên tạo environment riêng chỉ vì tên cluster khác nhau nếu quyết định phát hành vẫn cần đánh giá toàn bộ production. Mô hình cần phục vụ câu hỏi release thực tế, không chỉ sao chép topology hạ tầng.

## 12. Cấu hình pipeline theo các mốc rollout

Một pipeline rolling deployment có thể tách thành các giai đoạn:

```mermaid
flowchart TD
    A["Build immutable artifact"]
    B["Pact provider/consumer tests"]
    C["can-i-deploy candidate"]
    D["Start new instances"]
    E["Readiness + health checks"]
    F["Add new instances to production traffic"]
    G["record-deployment new version"]
    H["Monitor mixed-version period"]
    I{"Rollout successful?"}
    J["Drain old instances"]
    K["record-undeployment old version"]
    L["Deployment complete"]
    X["Rollback / stop new traffic"]
    Y["Drain new instances"]
    Z["record-undeployment new version"]

    A --> B --> C --> D --> E --> F --> G --> H --> I
    I -->|Yes| J --> K --> L
    I -->|No| X --> Y --> Z
```

### Giai đoạn 1: Build và kiểm thử

Tạo provider version bất biến, ví dụ commit SHA + build ID hoặc mapping tới image digest. Chạy Pact provider verification trên đúng artifact/implementation, kiểm tra các Pact cần hỗ trợ và publish result.

### Giai đoạn 2: Release gate

Chạy:

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version o-102 \
  --to-environment production
```

Nếu gate không đủ bằng chứng, dừng trước khi đưa version mới vào production. Không coi UNKNOWN là PASS.

### Giai đoạn 3: Deploy và chờ readiness

Orchestrator tạo instance mới. Chỉ khi readiness, health và policy traffic đã đạt, instance mới mới đủ điều kiện được coi là live. Pod chỉ ở trạng thái `Running` chưa đủ nếu application chưa sẵn sàng.

### Giai đoạn 4: Record new version

Khi version mới được đưa vào production traffic, ghi nhận:

```bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version o-102 \
  --environment production
```

Trong khoảng overlap, giữ version cũ trong danh sách deployed.

### Giai đoạn 5: Drain và undeploy old version

Sau khi instance cũ đã ngừng nhận traffic và các worker liên quan đã dừng, ghi nhận:

```bash
pact-broker record-undeployment \
  --pacticipant order-service \
  --version o-101 \
  --environment production
```

Lệnh minh họa giả định CLI/Broker hỗ trợ environment workflow và credential được cấp đúng. Cần kiểm tra cú pháp phiên bản CLI đang sử dụng.

### Lưu ý về tính đồng bộ

Broker và deployment orchestrator là hai hệ thống riêng. Có thể xảy ra tình huống instance đã nhận traffic nhưng lệnh record thất bại vì mạng/Broker unavailable. Pipeline phải có bước retry/idempotency hoặc reconciliation để cập nhật trạng thái sau đó. Không được tiếp tục các release phụ thuộc vào dữ liệu deployment đã cũ mà không có cơ chế khóa hoặc xử lý rõ.

## 13. Xử lý lỗi khi ghi deployment record

Các lỗi thường gặp:

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `record-deployment` bị 401/403 | Credential thiếu quyền ghi deployment | Dùng identity deployment recorder phù hợp |
| Broker timeout sau khi traffic đã chuyển | Network/Broker unavailable | Retry có kiểm soát và đối chiếu record trước khi gọi lại |
| Version mới không xuất hiện trong environment | Ghi sai pacticipant/version/environment | So sánh metadata với build và deployment manifest |
| Version cũ bị xóa khỏi record quá sớm | Gọi undeployment ở đầu rollout | Chỉ ghi khi không còn instance/worker cũ hoạt động |
| Version cũ vẫn được coi là deployed sau khi dừng | Quên `record-undeployment` | Bổ sung reconciliation sau khi xác minh trạng thái thật |
| Version mới record dù pod chưa Ready | Trigger record dựa trên lệnh apply thay vì trạng thái live | Chuyển trigger sang readiness/traffic activation |
| Rollback nhưng record mới còn tồn tại | Chưa ghi undeployment cho version rollback | Ghi sau khi version mới ngừng phục vụ |
| `can-i-deploy` bỏ sót một version cũ | Deployment record không phản ánh overlap | Kiểm tra lifecycle của từng version trong environment |
| Hai rollout đồng thời ghi trạng thái không nhất quán | Thiếu lock/serialization của release pipeline | Điều phối theo environment hoặc app, reconcile sau mỗi rollout |
| Gate fail dù provider tương thích | Record cũ còn sót hoặc selector/version metadata sai | Kiểm tra verification và deployed versions, không bỏ qua gate |

### Không retry mù thao tác ghi

Nếu request `record-deployment` timeout, client không biết chắc Broker đã nhận hay chưa. Gọi lại vô điều kiện có thể tạo sự kiện trùng hoặc gây khó khăn cho audit tùy API/version. Trước khi retry, kiểm tra trạng thái hiện tại qua API/CLI được hỗ trợ hoặc dùng thao tác có tính idempotent theo phiên bản. Mỗi lần ghi cần có log version, environment, deployment ID và kết quả.

## 14. Khi Broker chưa phản ánh đúng trạng thái thực tế

Một pipeline có thể bị gián đoạn giữa bước chuyển traffic và bước record. Ví dụ:

- `o-102` đã nhận traffic.
- Job ghi `record-deployment` bị timeout.
- `o-101` vẫn đang chạy.
- Một pipeline khác gọi `can-i-deploy` trong lúc Broker chỉ biết `o-101`.

Nếu pipeline khác không biết `o-102` đã tham gia traffic, quyết định của nó có thể dựa trên tập consumer/provider chưa đầy đủ.

### Biện pháp vận hành

1. **Serialize deployment theo environment hoặc pacticipant:** tránh nhiều release thay đổi cùng dữ liệu deployment đồng thời.
2. **Dùng trạng thái rollout từ orchestrator:** đây là nguồn sự thật cho instance nào thực sự hoạt động.
3. **Reconcile Broker records:** định kỳ đối chiếu versions trong Broker với workload đang phục vụ.
4. **Chặn release liên quan trong cửa sổ không đồng bộ:** nếu không thể đảm bảo Broker đã cập nhật, tạm dừng release gate có phụ thuộc vào dữ liệu đó.
5. **Ghi log correlation ID:** liên kết deployment event, CI job, version và Broker request.
6. **Đảm bảo record undeployment chỉ sau khi drain:** tránh xóa thông tin về version vẫn có thể nhận traffic.

Không nên tự động “sửa” Broker bằng cách xóa toàn bộ records rồi ghi lại theo suy đoán. Hãy xác định trạng thái thực, cập nhật đúng từng version và giữ dấu vết thao tác.

## 15. Triển khai cuốn chiếu và database migration

Một lý do lớn khiến rolling deployment cần tương thích nhiều version là **schema database thường dùng chung** giữa instance cũ và mới.

Ví dụ `order-service@o-101` đọc cột `price`, còn `o-102` chuyển sang `price_minor`.

Nếu migration xóa `price` ngay khi `o-102` bắt đầu chạy, các instance `o-101` còn hoạt động có thể lỗi.

Một chiến lược expand-and-contract:

1. **Expand:** thêm `price_minor`, giữ `price`.
2. Deploy code mới có thể đọc dữ liệu phù hợp; nếu cần, dual-write hoặc backfill.
3. Rolling deploy, để `o-101` và `o-102` cùng hoạt động trong giai đoạn overlap.
4. Theo dõi và xác nhận không còn instance cũ/consumer cũ.
5. **Contract:** sau khi không còn code cũ phụ thuộc `price`, mới bỏ cột/field cũ.

Pact Broker giúp bảo vệ giao tiếp service-to-service, nhưng **không tự xác minh database migration an toàn cho hai version đồng thời**. Cần migration tests, integration tests và quy trình expand-and-contract riêng.

### Deployment record không phải migration record

Broker biết application version nào được deploy; nó không biết migration SQL nào đã chạy hoặc schema DB hiện tại là gì. Đừng dùng deployment record để thay thế migration tracking hoặc kiểm tra compatibility giữa code và database schema.

## 16. Worker nền và consumer message trong rolling deployment

Với một service có cả HTTP API và Kafka listener, “không còn nhận HTTP traffic” chưa chắc version cũ đã ngừng hoạt động. Instance cũ có thể vẫn consume message hoặc chạy scheduled jobs.

Ví dụ:

- `inventory-service@i-101` và `i-102` cùng chạy.
- Cả hai có Kafka consumer group hoặc một số consumer instances vẫn hoạt động.
- Một message mới có thể được xử lý bởi version cũ hoặc mới tùy partition/rebalance.

Khi ghi undeployment, cần định nghĩa deployment của ứng dụng bao gồm các workload nào. Nếu HTTP deployment đã thay xong nhưng worker cũ còn tiêu thụ message, không nên ghi toàn bộ `inventory-service@i-101` là undeployed nếu deployment record đại diện cho cả service.

Các cách tổ chức:

- Ghi nhận version của service khi mọi workload thuộc version đó đã dừng.
- Nếu API và worker được triển khai như các pacticipants độc lập, đặt tên/version riêng và quản lý environment riêng.
- Nếu dùng chung pacticipant, chờ tất cả thành phần cùng version được drain.
- Kiểm tra event/schema compatibility trong thời gian hai phiên bản producer/consumer cùng hoạt động.

Pact message contract bảo vệ payload/metadata mà consumer phụ thuộc; nó không tự đảm bảo rebalance, retry, offset commit hoặc thứ tự message. Các hành vi đó cần integration test với broker.

## 17. Canary và tỷ lệ traffic: có cần ghi từng phần trăm?

Pact Broker deployment record biểu diễn **version được triển khai**, không phải hệ thống phân phối traffic chi tiết. Ví dụ `catalog@c-301` nhận 5% traffic và `c-300` nhận 95%:

```text
production:
  catalog-service:
    c-300: 95% traffic
    c-301: 5% traffic
```

Không cần tạo một deployment record cho mỗi lần tỷ lệ thay đổi 5% → 10% → 25%. Những thay đổi weight thuộc traffic management/observability. Broker chỉ cần biết các versions đang được triển khai trong environment theo semantics đã chọn.

Nếu canary thất bại và bị loại khỏi traffic, record undeployment cho canary version sau khi nó không còn hoạt động. Nếu canary được mở rộng thành rollout hoàn chỉnh, không cần ghi một version mới chỉ vì tỷ lệ traffic tăng; version vẫn là cùng artifact.

### Canary chưa nhận traffic thật

Một version mới chỉ chạy smoke test trong isolated test environment không nên được record như deployed vào production. Ghi nó vào environment test/staging thích hợp. Nếu canary chạy trên production nhưng chưa nhận traffic do đang shadow-only, tổ chức phải định nghĩa shadow deployment có thuộc production deployment hay không và áp dụng nhất quán. Không để mỗi pipeline diễn giải khác nhau.

## 18. Những gì can-i-deploy có thể và không thể biết trong giai đoạn overlap

Khi Broker có records cho cả version cũ và mới, `can-i-deploy` có thể đánh giá candidate với các versions liên quan đang được ghi nhận trong environment, dựa trên Pact và verification results.

Nhưng nó không tự biết:

- Một pod đã bị crash nhưng record chưa cập nhật.
- Load balancer còn route traffic tới instance cũ.
- Một worker đang chạy trong cluster khác.
- Một phiên bản chỉ nhận 1% traffic hay 80%.
- Một database migration đã hoàn tất hay chưa.
- Một version có thể được rollback trong vài giây.
- Broker vừa mất kết nối và chưa nhận deployment event.

Do đó, kết quả `can-i-deploy` **đúng theo dữ liệu Broker đang có**, không phải phép đọc trực tiếp topology runtime. Deployment controller phải giữ dữ liệu Broker cập nhật.

### Đánh giá candidate trong khi rollout khác đang chạy

Nếu `catalog-service` đang rolling từ `c-300` sang `c-301`, một release pipeline khác muốn deploy `order-service@o-102` không nên chỉ giả định catalog là `c-301`. Trong overlap, cả `c-300` và `c-301` có thể đang phục vụ.

Chính sách an toàn:

- Record cả hai provider versions khi chúng thực sự deployed.
- Consumer candidate phải tương thích với mọi provider version còn hoạt động theo policy.
- Chỉ bỏ version cũ sau khi không còn phục vụ.
- Nếu Broker chưa cập nhật, khóa các release có phụ thuộc tới khi reconcile xong.

## 19. Kiểm tra trạng thái sau mỗi lần chuyển mốc

Sau các lệnh ghi, CI nên xác nhận Broker phản ánh đúng trạng thái mong đợi bằng API/CLI read operations mà phiên bản hỗ trợ.

Ví dụ ma trận kỳ vọng:

| Giai đoạn | `order@o-101` | `order@o-102` |
|---|---|---|
| Trước rollout | Deployed | Không deployed |
| Instance mới Ready nhưng chưa live | Deployed | Không deployed |
| Version mới bắt đầu nhận traffic | Deployed | Deployed |
| Đang drain bản cũ | Deployed | Deployed |
| Drain hoàn tất, old stopped | Không deployed | Deployed |
| Rollback, new stopped | Deployed | Không deployed |

Đây là **mô hình trạng thái mong muốn**, không phải output cố định của mọi CLI. Hãy dùng truy vấn environment/deployed versions tương ứng với Pact Broker đang dùng và đối chiếu với orchestrator.

### Kiểm tra không được thay đổi dữ liệu

Các bước readback status phải là truy vấn chỉ đọc. Không dùng lệnh record để “thử xem trạng thái hiện tại” vì record là thao tác ghi. Nếu cần kiểm tra quyền, dùng environment test và danh tính test.

## 20. Bảo mật và phân quyền cho deployment records

Ghi deployment ảnh hưởng các quyết định compatibility sau này, vì vậy không nên cấp quyền này cho mọi consumer/provider test job.

Một mô hình trách nhiệm:

| Job/identity | Quyền cần thiết |
|---|---|
| Consumer CI | Publish Pact |
| Provider CI | Read Pact, publish verification result |
| Release gate | Read compatibility / `can-i-deploy` |
| Deployment recorder | Record deployment/undeployment cho app và environment được giao |
| Platform admin | Quản trị Broker, credentials, environments, webhook |

Tên role là mô hình thiết kế; quyền native của Broker phụ thuộc deployment/edition. Nếu Broker không có scope chi tiết theo pacticipant/environment, dùng gateway hoặc kiểm soát CI phù hợp và kiểm chứng quyền thực tế.

**Không dùng token provider verifier để ghi deployment production** nếu provider job không chịu trách nhiệm triển khai. Nếu workflow dùng một token rộng, sự cố ở test job có thể làm sai dữ liệu môi trường và ảnh hưởng release gate.

## 21. Thời điểm ghi nhận khi rollout bị pause

Một rollout có thể bị pause vì lỗi health check hoặc tỷ lệ error tăng. Ví dụ:

- `o-101` đang phục vụ.
- `o-102` đã nhận 10% traffic.
- Rollout bị pause.
- Nhóm điều tra và quyết định tiếp tục hoặc rollback sau đó.

Nếu `o-102` vẫn nhận traffic, giữ cả hai deployment records. **Pause không đồng nghĩa undeploy.**

Nếu orchestrator chuyển toàn bộ traffic về `o-101` nhưng giữ pod `o-102` ở trạng thái không nhận traffic để điều tra, cần định nghĩa `deployed` có tính đến khả năng pod có thể quay lại nhận traffic ngay hay không. Một quy ước chặt chẽ là giữ record cho version còn trong production rollout lifecycle và chỉ undeploy khi đã quyết định loại bỏ nó, mọi traffic/worker đã dừng và không còn khả năng phục vụ.

Không ghi undeployment chỉ vì deployment job báo `paused`; record phản ánh version deployed, không phản ánh trạng thái tiến độ của pipeline.

## 22. Xử lý retry và idempotency của record operation

Một request ghi Broker có thể timeout sau khi server đã xử lý. CI không biết request thất bại trước hay sau khi Broker lưu record.

Thiết kế pipeline nên:

1. Lưu lại deployment event ID hoặc correlation ID trong hệ thống CI.
2. Sau timeout, truy vấn trạng thái deployed versions.
3. So sánh với trạng thái mong đợi từ orchestrator.
4. Chỉ retry thao tác ghi nếu cần thiết và theo semantics của CLI/API version.
5. Log rõ thao tác đã được xác nhận hay chưa.
6. Reconcile định kỳ nếu Broker và orchestrator tạm thời lệch nhau.

Không giả định mọi endpoint ghi đều idempotent chỉ vì lệnh CLI có tên giống nhau. Hãy kiểm tra API semantics của phiên bản triển khai và tránh tạo record dư thừa hoặc ghi sai lifecycle.

## 23. Checklist vận hành rolling deployment với Pact Broker

- [ ] Candidate version được build một lần và có định danh bất biến.
- [ ] Pact consumer/provider verification đã chạy trên đúng artifact/version cần triển khai.
- [ ] `can-i-deploy` được gọi trước khi đưa version mới vào environment.
- [ ] Environment name thống nhất giữa can-i-deploy, record-deployment và record-undeployment.
- [ ] Readiness/health criteria được định nghĩa trước.
- [ ] Version mới chỉ được record khi đã thực sự được triển khai theo tiêu chí environment.
- [ ] Nếu version mới và cũ cùng phục vụ, cả hai đều được ghi nhận deployed.
- [ ] Không record undeployment version cũ ở đầu rollout.
- [ ] Chỉ undeploy version cũ sau khi tất cả instance/worker đã dừng phục vụ.
- [ ] Nếu rollback, giữ/khôi phục record cho version đang chạy và undeploy version bị loại sau khi nó ngừng hoạt động.
- [ ] Canary/blue-green được mô hình hóa theo environment thực, không theo tên màu tùy tiện.
- [ ] Nhiều region/cluster có chính sách environment rõ ràng.
- [ ] Deployment recorder có credential riêng và quyền tối thiểu.
- [ ] Lỗi Broker không làm pipeline giả định record đã được cập nhật.
- [ ] Có readback/reconciliation giữa Broker và orchestrator.
- [ ] Release khác không chạy dựa trên dữ liệu environment đã biết là stale.
- [ ] Database migrations và message workers được tính vào khoảng overlap.
- [ ] Các phiên bản cũ chỉ được bỏ hỗ trợ khi không còn consumer/provider version nào cần chúng theo policy.

## 24. Bài tập tình huống

### Tình huống A — Ghi deployment ngay khi tạo pod

Kubernetes tạo pod `o-102`, nhưng pod chưa Ready và chưa được đưa vào service. CI gọi `record-deployment`.

**Câu hỏi:** Có phù hợp không?

**Phân tích:** Chưa, nếu tiêu chí production deployment là version đã sẵn sàng và có thể nhận traffic. Pod mới tồn tại không đồng nghĩa nó đã phục vụ environment. Chờ readiness và traffic activation theo policy.

### Tình huống B — Gỡ version cũ ngay khi rollout bắt đầu

Một nhóm instance `o-102` đã nhận traffic, nhưng `o-101` vẫn phục vụ 70%. Pipeline gọi `record-undeployment o-101`.

**Câu hỏi:** Broker sẽ thiếu thông tin gì?

**Phân tích:** Nó không còn biết consumer/provider `o-101` vẫn đang hoạt động. Các release gate tiếp theo có thể bỏ qua Pact của version cũ và cho phép một thay đổi phá vỡ instance còn phục vụ. Giữ record cũ tới khi drain xong.

### Tình huống C — Broker unavailable sau khi chuyển traffic

`o-102` đã nhận traffic, nhưng request `record-deployment` timeout.

**Câu hỏi:** Có nên tiếp tục release service khác dựa trên trạng thái Broker cũ?

**Phân tích:** Không nên giả định Broker đã biết `o-102`. Cần truy vấn để xác định record đã được ghi hay chưa, retry có kiểm soát, reconcile với orchestrator và tạm khóa release phụ thuộc nếu chưa thể xác nhận.

### Tình huống D — Rollback sau khi canary thất bại

`o-102` nhận 5% traffic và được record. Canary thất bại, traffic chuyển về `o-101`, nhưng một worker `o-102` vẫn đang xử lý hàng đợi.

**Câu hỏi:** Đã được undeploy `o-102` chưa?

**Phân tích:** Chưa nếu worker cũ vẫn hoạt động và deployment record đại diện cho toàn service. Cần dừng/drain worker, xác nhận không còn workload `o-102`, rồi mới record undeployment.

### Tình huống E — Provider mới PASS với consumer mới, fail với consumer cũ

`catalog@c-301` PASS Pact của `order@o-102` nhưng FAIL Pact của `order@o-101`, vẫn đang phục vụ 30% production traffic.

**Câu hỏi:** Có thể deploy `c-301` không?

**Phân tích:** Không đủ tương thích trong overlap. Phải giữ behavior tương thích với `o-101`, nâng consumer cũ trước, hoặc thiết kế lộ trình chuyển đổi bảo đảm không còn traffic cũ trước khi loại bỏ contract đó.

### Tình huống F — Chỉ một environment cho nhiều region

Region A đã hoàn tất rollout `o-102`, region B vẫn chạy `o-101`. Broker chỉ có `production`.

**Câu hỏi:** Nên ghi version nào?

**Phân tích:** Nếu `production` đại diện toàn bộ hệ thống, cả `o-101` và `o-102` đều deployed cho tới khi region B hoàn tất. Nếu tổ chức cần release gate độc lập theo region, hãy mô hình hóa environments riêng và áp dụng nhất quán cho mọi pipeline.

### Tình huống G — Rollout pause

`o-102` đang nhận 10% traffic; rollout pause nhưng chưa rollback.

**Câu hỏi:** Có nên record undeployment vì pipeline không tiến triển?

**Phân tích:** Không. Version vẫn đang phục vụ traffic nên vẫn deployed. Chỉ undeploy sau khi version thực sự ngừng hoạt động và được loại khỏi rollout lifecycle.

### Tình huống H — can-i-deploy xanh trước rollout, nhưng trong overlap có consumer mới được deploy

`catalog@c-301` đã qua gate khi production chỉ có `order@o-101`. Trong lúc rollout, `order@o-102` được deploy và bắt đầu nhận traffic.

**Câu hỏi:** Kết quả gate trước đó có bảo đảm mọi trạng thái sau đó không?

**Phân tích:** Không. `can-i-deploy` là đánh giá tại thời điểm dựa trên bằng chứng Broker có. Khi deployment records thay đổi, các quyết định tiếp theo cần chạy lại gate với trạng thái cập nhật. Nên serialize hoặc điều phối các rollout có quan hệ tương thích.

## Kết luận

Trong triển khai cuốn chiếu, **phiên bản mới và cũ có thể cùng là một phần của environment**. Hãy chạy `can-i-deploy` trước rollout, ghi `record-deployment` khi version mới thực sự trở thành một phần của môi trường phục vụ, giữ record version cũ trong toàn bộ thời gian nó còn nhận traffic hoặc xử lý công việc, rồi chỉ ghi `record-undeployment` sau khi version đó đã được drain và dừng.

Pact Broker không quan sát Kubernetes, load balancer hay Kafka worker để tự xác định mốc này. CI/CD phải lấy trạng thái từ deployment controller, cập nhật Broker chính xác và reconcile khi có lỗi hoặc rollback. Khi deployment records phản ánh đúng mọi version đang hoạt động, `can-i-deploy` mới có đủ bối cảnh để bảo vệ các lần phát hành độc lập khỏi thay đổi phá vỡ hợp đồng.

