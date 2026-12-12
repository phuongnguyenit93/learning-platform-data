# Quản lý nhiều application instance hoặc nhiều môi trường dùng chung

Một ứng dụng Spring Boot có thể chạy hàng chục replica trong Kubernetes, đồng thời có nhiều phiên bản cùng tồn tại trong lúc rolling update hoặc canary. Cùng lúc đó, một hệ thống có thể có các môi trường `staging`, `production`, `production-eu` và `production-us`, trong đó nhiều service độc lập cùng chia sẻ một môi trường. Nếu nhóm chỉ publish Pact và chạy `can-i-deploy` mà không quản lý chính xác **application version nào đang được triển khai ở đâu**, Pact Broker có thể đánh giá thiếu hoặc sai các quan hệ tương thích.

Điểm cốt lõi là phân biệt **instance**, **application version**, **participant** và **deployment environment**. Mười replica chạy cùng một build thường là một ứng dụng participant với một version trong một môi trường; chúng không phải mười consumer/provider khác nhau. Ngược lại, hai version khác nhau của cùng một ứng dụng có thể cùng hoạt động trong thời gian rollout và đều cần được tính đến khi đánh giá tương thích. Một version được triển khai ở staging cũng không mặc nhiên là version đang chạy ở production.

Bài thuộc chương **Triển khai tương thích** trong module thực hành contract testing Java/Spring với Pact, Pact Broker và Spring Cloud Contract. Nội dung tập trung vào cách mô hình hóa nhiều instance, nhiều version và nhiều môi trường dùng chung; ghi nhận deployment/undeployment; đánh giá candidate version trước rollout; quản lý blue-green, canary, multi-region và shared staging; đồng bộ trạng thái Broker với Kubernetes/CI/CD; và tránh các kết luận sai từ dữ liệu triển khai cũ.

## 1. Bốn khái niệm phải tách biệt

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Participant / application** | `orders-api` | Một ứng dụng logic tham gia hợp đồng với consumer/provider |
| **Application version** | `orders-api@p204` | Một build bất biến, được xác định bằng Git SHA/build ID/artifact identity |
| **Application instance** | Pod `orders-api-7c9d-x1` | Một bản chạy của ứng dụng/version trong runtime |
| **Deployment environment** | `production`, `staging` | Nơi version ứng dụng được triển khai và cần kiểm soát tương thích |

Giả sử Kubernetes đang chạy:

```text
Environment: production
Participant: orders-api
Application version: p204

Pods:
  orders-api-7c9d-a1
  orders-api-7c9d-b2
  orders-api-7c9d-c3
  orders-api-7c9d-d4
```

Bốn pod trên cùng chạy `orders-api@p204`. Về contract testing, đây thường là **một participant/version được deploy vào một environment**. Pact Broker không cần một Pact participant riêng cho mỗi pod. Pod name, IP, replica index hoặc node name không phải application version.

Nếu rolling update bắt đầu và một số pod cũ vẫn phục vụ request:

```text
Environment: production
Participant: orders-api

Old version p204:
  pod-a
  pod-b

New version p205:
  pod-c
  pod-d
```

Lúc này **hai application versions** có thể cùng tồn tại trong một environment. Chúng có ý nghĩa tương thích khác nhau và không nên bị gộp thành một nhãn `orders-api@production`. Workflow phải biết cả hai version còn có thể nhận traffic trong thời gian chuyển đổi.

## 2. Mô hình deployment trong Pact Broker

Pact Broker quản lý Pact/verification theo participant và application version. Thông tin deployment cho biết **version nào đã được triển khai tới environment nào**. Những dữ liệu này hỗ trợ chọn các consumer versions cần bảo vệ và đánh giá một candidate có thể deploy vào môi trường đích hay không.

Một mô hình khái niệm:

```text
Participant: orders-api
  Version p204
    Verification results:
      checkout-service@c101 -> PASS
      shipping-service@s75 -> PASS
    Deployments:
      staging
      production

  Version p205
    Verification results:
      checkout-service@c102 -> PASS
      shipping-service@s75 -> PASS
    Deployments:
      staging
```

Đây là minh họa về quan hệ, không phải bản dump API cố định. Điểm cần lưu ý:

- **Verification result** nói một provider version đáp ứng một Pact/consumer version cụ thể trong lần verify.
- **Deployment record** nói application version đã được triển khai vào environment.
- **Release record** (nếu workflow sử dụng) có thể biểu diễn một version đã phát hành theo chính sách tổ chức; không tự động đồng nghĩa với deployment ở một môi trường cụ thể.
- **Environment name** phân biệt staging với production hoặc các vùng production có vòng đời độc lập.
- **Instance count** không phải thông tin thay thế cho participant/version/environment.

Pact Broker không tự dò Kubernetes cluster để suy ra pod nào đang chạy. CI/CD hoặc deployment automation phải **ghi nhận trạng thái thực tế** thông qua CLI/API được hỗ trợ. Nếu ghi sai version hoặc bỏ quên undeployment, quyết định tương thích có thể dựa trên trạng thái lỗi thời.

## 3. Một service có nhiều replica cùng version

Giả sử `catalog-api@p300` được triển khai trên 12 pod trong `production`, tất cả được tạo từ cùng một artifact digest:

```text
catalog-api@p300
  production
    replica 1
    replica 2
    ...
    replica 12
```

Trong trường hợp này:

1. Dùng **một participant name**: `catalog-api`.
2. Dùng **một application version**: `p300`.
3. Ghi nhận deployment cho `catalog-api@p300` trong `production` theo workflow của tổ chức.
4. Không tạo 12 participant names như `catalog-api-pod-1`, `catalog-api-pod-2`...
5. Không publish cùng Pact dưới version riêng cho từng replica.
6. Nếu một pod bị restart nhưng vẫn chạy cùng version, không cần coi đó là một application release mới.

Pact Broker đánh giá tương thích ở ranh giới **ứng dụng/version**, không phải từng process instance. Việc có 12 pod có thể ảnh hưởng load balancing, availability và khả năng rollout, nhưng không tạo ra 12 bộ hợp đồng độc lập nếu chúng cùng đại diện một version ứng dụng.

### 3.1. Khi nào hai instance thực sự là hai application versions?

Đừng chỉ nhìn image tag hoặc pod name. Cần xác định chúng có chạy **artifact/hành vi API khác nhau** hay không:

| Runtime | Mô hình hợp đồng phù hợp |
|---|---|
| 12 pod cùng image digest, cùng cấu hình API | Một participant/version trong environment |
| 6 pod p300 và 6 pod p301 cùng nhận traffic | Hai versions đang hoạt động trong cùng environment |
| Hai pod cùng version nhưng cấu hình routing khác nhau, contract behavior khác nhau | Xem xét version/configuration identity và tách deployment boundary nếu cần |
| Hai ứng dụng có tên logic khác nhau, cùng dùng một codebase | Hai participants nếu vòng đời/contract interface độc lập |
| Một pod chạy sidecar proxy khác version nhưng API contract của application không đổi | Sidecar thường không phải Pact participant; kiểm thử proxy/transport riêng nếu có ảnh hưởng |

Nếu cấu hình runtime làm thay đổi hành vi API theo tenant/region/feature flag, version code giống nhau chưa chắc mô tả đầy đủ compatibility. Cần quyết định **feature/configuration nào là một phần của contract** và test các profile quan trọng, thay vì nhân bản participant cho mọi pod.

## 4. Một môi trường có nhiều application instances và nhiều service

Một environment như `production` thường chứa nhiều participant:

```mermaid
flowchart TD
    E["Environment: production"]
    E --> C["checkout-service@c101"]
    E --> O["orders-api@p204"]
    E --> P["payments-api@p88"]
    E --> S["shipping-service@s75"]
    C --> O
    C --> P
    O --> S
```

Mỗi ứng dụng có **version riêng** và deployment record riêng, dù chúng cùng chia sẻ cluster, namespace hoặc cloud account. Pact Broker dùng quan hệ Pact/verification giữa các participant để hỗ trợ đánh giá compatibility.

Ví dụ bảng trạng thái:

| Participant | Version ở production | Số replica minh họa | Quan hệ cần bảo vệ |
|---|---:|---:|---|
| `checkout-service` | `c101` | 8 | Gọi orders-api và payments-api |
| `orders-api` | `p204` | 6 | Được checkout gọi; phát message cho shipping |
| `payments-api` | `p88` | 4 | Được checkout gọi |
| `shipping-service` | `s75` | 5 | Nhận message từ orders-api |

Khi deploy `orders-api@p205`, câu hỏi không chỉ là “Pact của checkout feature có PASS không?”. Cần bảo vệ **những consumer versions đang triển khai ở production** và các consumer khác theo policy. Nếu p205 bỏ một field mà `checkout-service@c101` đang dùng, provider deployment có thể phá production dù Pact của một consumer candidate khác đã PASS.

## 5. Nhiều môi trường dùng chung: staging không phải production

Cùng một participant version có thể được triển khai qua nhiều môi trường:

```text
checkout-service@c101
  -> dev
  -> integration
  -> staging
  -> production
```

Một deployment record ở `staging` chỉ cho biết `c101` đã được deploy vào staging. Nó **không chứng minh** version đó đang chạy ở production. Tương tự, Pact verification PASS không tự tạo deployment record cho bất kỳ environment nào.

| Environment | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| `dev` | Các nhóm có thể tích hợp nhanh trên candidate versions không? | Checkout feature c102 với catalog feature p205 |
| `integration` | Những service versions trong integration stack có tương thích không? | Orders p205 + shipping s76 |
| `staging` | Candidate release đã triển khai vào staging có tương thích với các participant ở staging không? | Catalog p205 + checkout c102 |
| `production` | Version nào thực sự đang chạy và có thể tương tác với candidate? | Catalog p204 + checkout c101 |
| `production-eu` | Khu vực EU có vòng đời triển khai riêng không? | Catalog p205 + checkout c102 |
| `production-us` | Khu vực US có thể đang chạy version khác không? | Catalog p204 + checkout c101 |

Nếu staging và production dùng chung Pact Broker, nên giữ **environment names riêng biệt và ổn định**. Đừng đặt tất cả thành `live` hoặc `default` chỉ để lệnh CLI ngắn hơn: dữ liệu sẽ không còn phân biệt nơi version được triển khai.

### 5.1. Environment là ranh giới vận hành, không nhất thiết là cluster

Một environment có thể trải trên nhiều Kubernetes clusters hoặc nhiều vùng nếu tổ chức triển khai và release chúng như **một đơn vị logic**. Ngược lại, cùng một cluster có thể chứa staging và production với chính sách deploy hoàn toàn độc lập.

Quy tắc lựa chọn:

- Dùng **một environment** khi các instances/regions được release, rollback và đánh giá compatibility như một đơn vị.
- Dùng **environment riêng** khi chúng có vòng đời triển khai độc lập, khác phiên bản đang phục vụ hoặc cần quyết định can-i-deploy riêng.
- Không tạo environment cho mỗi pod, mỗi node hoặc mỗi lần pipeline chạy.
- Không gộp hai môi trường chỉ vì chúng nằm cùng cluster.
- Đặt tên ổn định, ví dụ `staging`, `production`, `production-eu`, `production-us`, rồi dùng nhất quán trong mọi pipeline.

### 5.2. Shared staging chứa versions từ nhiều nhánh

Một integration/staging environment có thể chứa:

```text
checkout-service@c102 (feature branch)
catalog-api@p205 (main candidate)
orders-api@p204 (release)
payments-api@p89 (hotfix)
```

Đây không nhất thiết là một release set đồng nhất. Để kiểm soát:

1. Ghi nhận version thực tế của **từng participant** được deploy.
2. Trước khi thay một service, đánh giá candidate version với các participant liên quan đang hoạt động ở environment đó.
3. Sau khi deploy, ghi nhận version mới.
4. Khi version cũ ngừng phục vụ, cập nhật trạng thái undeployment.
5. Nếu môi trường được reset hoặc teardown, không giữ deployment records cũ như thể vẫn đang chạy.

Một staging shared không nên dùng chung một version label như `staging-latest` cho tất cả services. Mỗi participant có application version riêng.

## 6. Nhiều version của cùng một participant cùng hoạt động

Trường hợp này xuất hiện trong rolling update, blue-green hoặc canary. Ví dụ `orders-api@p204` và `orders-api@p205` cùng có thể nhận traffic trong một thời gian.

```mermaid
flowchart TD
    U["Traffic router / load balancer"]
    U --> A["orders-api@p204 (old)"]
    U --> B["orders-api@p205 (new)"]
    A --> C["Database / dependencies"]
    B --> C
    D["Pact Broker environment: production"]
    D -.-> A
    D -.-> B
```

Trong thời gian overlap, một consumer có thể được định tuyến ngẫu nhiên tới p204 hoặc p205. Nếu p205 đã đổi response theo cách p204 không hỗ trợ, một Pact verification PASS của p205 **không bảo đảm mọi request trong rollout đều tương thích**.

### 6.1. Rolling update

Một rollout có thể tiến triển:

| Giai đoạn | Version đang nhận traffic | Hành động quản lý deployment |
|---|---|---|
| Trước rollout | p204 | p204 là version đang hoạt động |
| Bắt đầu rollout | p204 + p205 | Cần policy thể hiện cả hai version còn có thể phục vụ request |
| Đang chuyển đổi | p204 + p205 | Giữ bằng chứng tương thích của consumer với cả hai |
| Hoàn tất | p205 | Sau khi p204 đã drain/không còn phục vụ, gỡ trạng thái active của p204 |
| Rollback | p204 được bật lại | Ghi nhận lại trạng thái thực tế theo version rollback |

Nếu Pact Broker/workflow của tổ chức hỗ trợ ghi nhận nhiều application versions cùng deployed trong một environment, ghi nhận cả versions còn phục vụ trong giai đoạn overlap. Nếu phiên bản công cụ hoặc mô hình vận hành không biểu diễn trực tiếp được đồng thời, **không giả vờ chỉ có p205**: dùng release gate bổ sung hoặc environment/rollout model phù hợp để kiểm tra compatibility với cả p204 và p205 cho đến khi version cũ đã ngừng nhận traffic.

### 6.2. Blue-green deployment

Trong blue-green, hai deployment slots có thể chứa:

```text
Blue:  orders-api@p204 (currently serving)
Green: orders-api@p205 (candidate)
```

Nếu green chỉ được dựng để smoke test và chưa nhận traffic production, nhóm cần quy ước liệu nó thuộc `staging`/candidate environment hay đã được tính là deployment production. Khi switch traffic, cập nhật deployment records theo **thời điểm ứng dụng thực sự trở thành version hoạt động**. Nếu cả hai có thể nhận traffic trong giai đoạn chuyển tiếp, phải bảo vệ consumer với cả hai.

Không ghi p205 vào production ngay khi image được pull hoặc pod được tạo nếu nó chưa được đưa vào phạm vi production theo định nghĩa environment của tổ chức. Ngược lại, không chờ đến khi mọi traffic hoàn tất chuyển đổi mới kiểm tra tương thích; gate phải chạy trước khi bắt đầu switch.

### 6.3. Canary deployment

Canary có thể chỉ đưa 5% traffic tới p205, còn 95% tới p204. Tỷ lệ nhỏ không làm compatibility risk biến mất: một consumer request được route tới p205 vẫn cần nhận response hợp lệ.

Trong canary:

- Verify p205 với Pact của consumer versions đang hoạt động.
- Nếu p204 vẫn nhận traffic, tiếp tục bảo vệ các consumer tương thích với p204.
- Khi ghi nhận environment, phản ánh **cả hai versions đang phục vụ** nếu mô hình Broker/workflow hỗ trợ.
- Theo dõi metrics/rollback độc lập với Pact; Pact không đo latency/error rate.
- Khi canary rollback, cập nhật deployment records để p205 không bị coi là đang phục vụ production nếu đã dừng.

## 7. Nhiều môi trường production hoặc nhiều region

Một tổ chức có thể triển khai cùng một service vào nhiều vùng:

```text
orders-api@p204
  production-eu: p204
  production-us: p203
  production-apac: p204
```

Dùng chung participant `orders-api` vì đây vẫn là một ứng dụng logic; nhưng **deployment environment** khác nhau nếu mỗi region có release/rollback riêng. Khi chuẩn bị deploy p205 vào `production-us`, `can-i-deploy` phải đánh giá theo environment đó, không suy từ kết quả staging hoặc production-eu.

| Kịch bản | Environment modeling gợi ý |
|---|---|
| Ba region luôn rollout cùng một version và rollback cùng nhau | Có thể coi là một logical `production` |
| EU và US có lịch release/consumer versions riêng | `production-eu` và `production-us` riêng |
| Một service có tenant-specific release độc lập | Cân nhắc environment/rollout boundary theo mức độc lập thực tế |
| Nhiều cluster active-active nhưng cùng release train | Có thể là một logical environment nếu release policy thống nhất |
| Cluster blue/green chỉ là slot nội bộ | Không nhất thiết là environment Pact riêng; xác định theo traffic và release policy |

**Không nhân bản participant name theo region** nếu interface logic và vòng đời ứng dụng vẫn là một. Tách environment để biểu đạt nơi triển khai, không tạo participant giả như `orders-api-eu`/`orders-api-us` trừ khi chúng thực sự là các ứng dụng logic khác nhau với contract lifecycle độc lập.

## 8. Chọn đúng versions để đánh giá trước deploy

Khi một provider candidate được triển khai, các consumer versions cần bảo vệ thường là những versions **đã deployed/released** trong target environment. Khi một consumer candidate được triển khai, cần xét các provider versions đang deployed ở environment đó.

Ví dụ production:

| Consumer | Version | Provider | Version |
|---|---|---|---|
| `checkout-service` | c101 | `orders-api` | p204 |
| `shipping-service` | s75 | `orders-api` | p204 |
| `billing-service` | b38 | `payments-api` | q88 |

Candidate provider `orders-api@p205` cần tương thích với checkout c101 và shipping s75 đang hoạt động. Nếu chỉ verify checkout c102 feature branch, p205 có thể vẫn phá shipping s75.

Candidate consumer `checkout-service@c102` muốn deploy vào production cần tương thích với `orders-api@p204` và những provider dependencies khác đang deployed ở đó. Nếu p205 chỉ có ở staging, không dùng verification PASS với p205 để kết luận c102 tương thích production p204.

### 8.1. Provider candidate và consumer candidate có hai góc nhìn

| Candidate | Câu hỏi release gate |
|---|---|
| Provider version mới | Những consumer versions nào đang chạy trong environment đích và họ có còn được provider mới đáp ứng? |
| Consumer version mới | Những provider versions nào đang chạy trong environment đích và consumer mới có gọi/đọc được chúng? |
| Một service vừa consumer vừa provider | Phải xét cả quan hệ upstream và downstream của participant đó |
| Một release train nhiều service | Đánh giá candidate versions theo từng participant và tập version thực sự được rollout cùng nhau |

Một service như `orders-api` có thể vừa là provider của `checkout-service`, vừa là consumer của `inventory-api`. Việc deploy p205 phải xem cả Pact mà orders cung cấp lẫn Pact mà orders tiêu thụ. Đừng chỉ nhìn một phía của participant.

## 9. Ghi nhận deployment và undeployment

Sau khi deploy thực sự thành công, pipeline có thể ghi nhận:

```bash
pact-broker record-deployment \
  --pacticipant orders-api \
  --version "$ORDERS_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Ví dụ này cần Pact Broker CLI và flags tương ứng với phiên bản đang dùng. `ORDERS_VERSION` phải là version ứng dụng thực sự đã deploy, không phải branch name, pod name hay version của consumer. Token phải lấy từ CI secret store.

Khi version cũ không còn được deploy, một workflow có thể dùng lệnh undeployment tương ứng, ví dụ:

```bash
pact-broker record-undeployment \
  --pacticipant orders-api \
  --version "$OLD_ORDERS_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Cú pháp/khả năng của `record-undeployment` phụ thuộc CLI/Broker version; cần kiểm tra toolchain đã ghim. Ý nghĩa vận hành là **gỡ thông tin version khỏi environment khi version đó không còn được deploy**. Không chạy undeployment cho p204 nếu một số pod p204 vẫn có thể nhận traffic.

### 9.1. Thời điểm ghi nhận

| Thời điểm | Nên làm gì? | Vì sao |
|---|---|---|
| Trước deploy | Chạy `can-i-deploy` cho candidate/environment | Đánh giá compatibility trước khi thay đổi môi trường |
| Deployment bắt đầu nhưng chưa thành công | Không ghi deployment như đã hoàn tất chỉ dựa vào lệnh khởi chạy | Trạng thái thực tế chưa được xác nhận |
| Candidate bắt đầu nhận traffic | Ghi nhận theo chính sách active deployment, đồng thời giữ old version nếu còn active | Broker phải phản ánh rollout overlap |
| Rollout hoàn tất và old version drain | Ghi nhận candidate; gỡ old deployment khi không còn hoạt động | Tránh dữ liệu cũ làm sai selection |
| Rollback thành công | Ghi nhận lại version thực tế đang phục vụ và gỡ candidate nếu đã dừng | Broker phải khớp trạng thái runtime |
| Scale replicas cùng version | Không cần tạo application version mới | Replica count không thay đổi contract identity |

### 9.2. Idempotency và retry của deployment pipeline

Deployment controller có thể retry một step do timeout dù Broker đã nhận request trước đó. Pipeline cần xử lý an toàn:

- Dùng đúng participant/version/environment cho mỗi lần record.
- Nếu CLI báo lỗi, kiểm tra trạng thái Broker trước khi tạo một version giả để “né” conflict.
- Không gắn cùng version với nội dung Pact khác nhau.
- Ghi deployment sau khi xác minh rollout thành công.
- Ghi nhận rollback/undeployment một cách nhất quán.

Nếu một deployment step bị gọi hai lần, trạng thái cuối cùng phải phản ánh **một version đã triển khai**, không tạo ra hàng loạt participant/version nhân tạo.

## 10. Dùng can-i-deploy khi có nhiều environment

Ví dụ hỏi trước khi triển khai `orders-api@p205` vào production:

```bash
pact-broker can-i-deploy \
  --pacticipant orders-api \
  --version "$ORDERS_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Đối với staging:

```bash
pact-broker can-i-deploy \
  --pacticipant orders-api \
  --version "$ORDERS_VERSION" \
  --to-environment staging \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Đây là hai câu hỏi khác nhau. Một candidate có thể được phép vào staging nhưng bị chặn ở production vì production có consumer versions cũ chưa tương thích. Cũng có thể production đã chạy provider mới, trong khi staging vẫn đang ở provider cũ do môi trường bị lệch version.

Không dùng một biến `ENV=production` hardcode cho mọi pipeline nếu cùng build được promote qua nhiều môi trường. Mỗi lần gate phải biết **target environment cụ thể**.

### 10.1. Nhiều region và lệnh can-i-deploy

Nếu EU/US là hai môi trường độc lập, có thể hỏi riêng:

```bash
pact-broker can-i-deploy --pacticipant orders-api --version "$ORDERS_VERSION" --to-environment production-eu
pact-broker can-i-deploy --pacticipant orders-api --version "$ORDERS_VERSION" --to-environment production-us
```

Hai dòng trên lược bỏ authentication/URL cho dễ đọc; pipeline thật phải cung cấp đầy đủ cấu hình. Nếu một candidate chỉ deploy vào EU, không cần kết luận thay cho US. Nhưng nếu cùng release train sẽ triển khai vào cả hai region, cần cả hai gate đạt trước khi tuyên bố release hoàn tất.

## 11. Shared environment và nhiều service thay đổi đồng thời

Một staging environment có thể chứa candidate của nhiều nhóm:

```text
staging:
  checkout-service@c102
  catalog-api@p205
  orders-api@p205
  payments-api@q89
  shipping-service@s76
```

Các versions này có thể thuộc các branch/build khác nhau. Một service thay đổi có thể làm nhiều participant compatibility bị ảnh hưởng. Ví dụ `orders-api@p205` vừa thêm message field mới, vừa đổi HTTP response; nó cần kiểm tra các consumer của HTTP API và message consumer liên quan.

### 11.1. Release matrix cho shared staging

Một bảng release coordination có thể gồm:

| Participant candidate | Version | Environment | Các quan hệ cần gate |
|---|---|---|---|
| `checkout-service` | c102 | staging | Provider catalog, orders, payments |
| `catalog-api` | p205 | staging | Consumer checkout, search |
| `orders-api` | p205 | staging | Consumer checkout; message consumer shipping |
| `payments-api` | q89 | staging | Consumer checkout, billing |
| `shipping-service` | s76 | staging | Provider message orders-api |

Bảng này là **công cụ điều phối nội bộ**, không thay thế Broker records. Mỗi ứng dụng cần publish/verify Pact với đúng participant/version và record deployment của chính nó.

### 11.2. Không deploy đồng thời những candidate chưa có thứ tự an toàn

Nếu checkout c102 yêu cầu field mới từ catalog p205, staging phải đảm bảo catalog p205 đã có trước hoặc cả hai candidate được deploy theo chiến lược có thể rollback. Pact compatibility giúp phát hiện interface mismatch, nhưng không tự lên lịch deploy, chạy database migration hoặc giải quyết race condition giữa hai pipeline.

Nên xác định dependency order:

1. Provider mở rộng tương thích ngược.
2. Provider candidate được verify và deploy.
3. Consumer candidate được gate trên provider version thực tế ở staging/production.
4. Consumer deploy.
5. Khi không còn consumer cũ, mới cân nhắc bỏ behavior cũ.

Nếu thay đổi bắt buộc breaking, cần versioned endpoint/message schema hoặc một kế hoạch coordinated release được kiểm soát.

## 12. Ephemeral environments, preview deployments và branch environments

Một PR có thể tạo môi trường tạm:

```text
pr-482:
  checkout-service@c102
  catalog-api@p205
  orders-api@p205
```

Không phải mọi ephemeral environment đều cần được ghi thành một environment vĩnh viễn trên Pact Broker. Chọn theo mục tiêu:

- Nếu môi trường tạm dùng để chạy integration/preview có vòng đời độc lập và cần `can-i-deploy` theo đúng versions ở đó, có thể đăng ký environment name riêng hoặc dùng cơ chế environment phù hợp của Broker version.
- Nếu chỉ là test namespace tự hủy sau vài phút, có thể giữ kết quả verification và CI artifacts mà không tạo một deployment environment lâu dài, miễn release policy không cần query nó.
- Nếu tạo environment riêng theo PR, cần cleanup records khi preview bị hủy; nếu không Broker có thể nghĩ các versions vẫn đang deployed.
- Không tái sử dụng một tên ephemeral cố định cho nhiều PR đồng thời nếu chúng có versions khác nhau và vòng đời độc lập.

### 12.1. Tên environment nên ổn định và có nghĩa

Một quy ước có thể là:

```text
development
integration
staging
production
production-eu
production-us
preview-pr-482
```

Đây là ví dụ; tổ chức chọn tên theo release policy. Tránh:

- `prod-current` và `production` dùng lẫn lộn cho cùng môi trường.
- Mỗi build tạo một environment mới không bao giờ dọn.
- Dùng Git branch làm environment dù đó là khái niệm source control.
- Gộp staging và production vì cùng một Kubernetes cluster.
- Đặt participant name chứa environment, ví dụ `orders-api-staging`.

## 13. Blue-green, canary và mixed-version compatibility

Một điểm quan trọng khi nhiều application instances cùng phục vụ là **consumer không nhất thiết gọi được một version cố định**. Load balancer, service mesh hoặc gateway có thể route request tới bất kỳ instance nào.

### 13.1. Tương thích khi rolling update

Nếu p204 và p205 cùng phục vụ, mọi consumer version được route tới cả hai cần tương thích với **cả p204 và p205** trong thời gian overlap. Có thể diễn đạt:

```text
Consumer c101
  -> can receive response from orders-api p204
  -> can receive response from orders-api p205

Compatibility required during overlap:
  c101 <-> p204 = PASS
  c101 <-> p205 = PASS
```

Nếu p205 xóa field c101 cần, chỉ verify c101 với p205 là FAIL; còn nếu p204 cũng không hiểu field mới mà consumer c102 yêu cầu, c102 không nên được rollout trước khi tất cả traffic có thể route tới provider hỗ trợ nó hoặc consumer có fallback tương thích.

### 13.2. Expand–contract giúp tránh khoảng trống compatibility

Để triển khai thay đổi response:

1. **Expand provider:** thêm field mới, giữ field cũ.
2. Verify provider với consumer versions cũ và mới.
3. Deploy provider mới, giữ khả năng tương thích với consumer cũ.
4. Deploy consumer mới đọc field mới.
5. Theo dõi và chờ mọi consumer cũ ngừng sử dụng field cũ.
6. **Contract:** loại bỏ field cũ trong một release provider riêng, sau khi gate chứng minh không còn consumer cần.

Pact Broker deployment records hỗ trợ xác định consumer versions đang hoạt động; chúng không tự phát hiện consumer chạy ngoài hệ thống hoặc client không đăng ký. Vì vậy cần đảm bảo mọi consumer production được quản lý trong Broker.

## 14. Rollback và trạng thái môi trường

Rollback không chỉ là chạy lại image cũ; nó thay đổi **version đang hoạt động** và vì thế thay đổi dữ liệu compatibility mà Broker cần.

Giả sử:

```text
Trước deploy:
  orders-api@p204 active in production

Sau canary:
  orders-api@p204 + orders-api@p205 active

Sau rollback:
  orders-api@p204 active
  orders-api@p205 stopped
```

Quy trình sau rollback:

1. Xác minh p205 đã thực sự dừng nhận traffic.
2. Giữ/khôi phục deployment record của p204.
3. Gỡ record p205 khỏi production khi nó không còn được deploy theo chính sách.
4. Kiểm tra Broker hiện phản ánh đúng active version.
5. Đánh giá lại các candidate consumer/provider sắp deploy.

Không gỡ p205 nếu một phần region/cluster vẫn chạy nó. Nếu rollback chỉ ở EU nhưng US vẫn p205, cập nhật environment tương ứng thay vì gỡ toàn bộ records cho participant/version ở mọi nơi.

## 15. Shared database, schema migration và giới hạn của contract deployment

Pact contract testing kiểm tra **giao diện giữa ứng dụng**, không tự xác minh toàn bộ database schema hoặc rollout strategy. Khi nhiều application versions cùng chạy, database migration có thể tạo một rủi ro song song:

- p204 mong đợi column `old_status`.
- p205 chuyển sang `order_state`.
- Rolling update khiến cả hai cùng truy cập một database.
- Pact HTTP contracts vẫn có thể PASS nếu API mapping che giấu khác biệt, nhưng migration có thể làm một version crash.

Cần áp dụng expand–contract cho database:

1. Thêm schema mới mà version cũ vẫn đọc được.
2. Deploy code hỗ trợ cả schema cũ/mới.
3. Migrate dữ liệu.
4. Chuyển toàn bộ traffic.
5. Sau khi version cũ không còn hoạt động, loại bỏ schema cũ.

Pact có thể bổ sung test API behavior trong các giai đoạn đó nhưng **không thay thế migration tests, database compatibility tests hoặc operational rollout checks**.

## 16. CI/CD mẫu cho nhiều instance và nhiều environment

Một pipeline deployment có thể được chia thành:

```text
A. Build & verify
   1. Build artifact, assign immutable application version.
   2. Run consumer Pact tests (if this app consumes providers).
   3. Publish consumer Pact.
   4. Run provider Pact verification (if this app provides contracts).
   5. Publish verification results for this provider version.

B. Pre-deployment gate
   6. Identify target environment.
   7. Query can-i-deploy for candidate participant/version/environment.
   8. Confirm rollout plan and old versions that will remain active.

C. Deploy
   9. Roll out artifact to instances.
  10. Observe health and routing.
  11. When version is actually deployed/serving, record-deployment.

D. Transition / cleanup
  12. During overlap, keep records for versions still active where supported.
  13. After old version is drained, record-undeployment.
  14. On rollback, restore records to match actual state.
```

Đây là trình tự kiến trúc, không phải script deploy chạy trực tiếp. Với Kubernetes, deployment controller/Helm/Argo CD/Spinnaker hoặc pipeline riêng có thể thực hiện các bước. Điều quan trọng là **Broker state được cập nhật từ kết quả deployment thực**, không từ mong muốn của pipeline.

### 16.1. Mẫu lệnh cho một môi trường

```bash
pact-broker can-i-deploy \
  --pacticipant orders-api \
  --version "$ORDERS_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"

# Chỉ sau khi rollout thực sự thành công:
pact-broker record-deployment \
  --pacticipant orders-api \
  --version "$ORDERS_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Cú pháp và options cần đối chiếu Pact Broker CLI version. Không gọi `record-deployment` trước gate hoặc trước khi rollout thành công.

### 16.2. Mẫu lệnh cho staging rồi production

```bash
pact-broker can-i-deploy --pacticipant orders-api --version "$ORDERS_VERSION" --to-environment staging
# Deploy staging, verify rollout, rồi record staging.

pact-broker can-i-deploy --pacticipant orders-api --version "$ORDERS_VERSION" --to-environment production
# Deploy production, verify rollout, rồi record production.
```

Các lệnh rút gọn để minh họa **mỗi environment là một quyết định riêng**; pipeline thực cần URL/token và xử lý lỗi. Không dùng kết quả staging PASS làm lý do bỏ qua production gate.

## 17. Những lỗi phổ biến khi mô hình hóa nhiều instances/môi trường

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Broker hiển thị hàng chục versions cho một service | Dùng pod name/replica ID làm application version | Dùng version build bất biến chung cho các replicas cùng artifact |
| can-i-deploy production chặn dù staging PASS | Production có consumer/provider versions khác staging | Xem đúng target environment và deployed versions |
| can-i-deploy PASS nhưng một pod cũ vẫn trả API lỗi | Chỉ ghi candidate mới, bỏ version cũ đang nhận traffic | Phản ánh mixed-version overlap và kiểm tra cả hai |
| Provider candidate chỉ verify một consumer | Selector bỏ qua consumer khác đang deployed | Chọn deployed/released consumer versions theo policy |
| Broker vẫn nghĩ old version đang chạy sau rollout | Thiếu undeployment/cleanup record | Gỡ record sau khi version thực sự ngừng phục vụ |
| Broker không biết version đã rollback | Không cập nhật deployment state sau rollback | Ghi nhận lại version thực tế và gỡ candidate đã dừng |
| Staging/production bị trộn | Dùng chung environment name | Chuẩn hóa tên môi trường ổn định |
| Hai region có version khác nhưng can-i-deploy coi như một | Gộp environment dù release độc lập | Tách environment theo release boundary |
| Mỗi PR tạo environment mãi mãi | Không cleanup preview records | Gắn lifecycle cleanup khi teardown |
| Nhiều pod khác config nhưng cùng version gây behavior mismatch | Application version không đại diện cấu hình ảnh hưởng contract | Xác định config/feature profile trong build/deployment identity hoặc test riêng |
| record-deployment gọi trước khi rollout hoàn tất | Pipeline cập nhật Broker quá sớm | Chỉ record sau xác nhận rollout thành công |
| Token Broker xuất hiện trong log | In command/env trực tiếp | Secret masking, không log credentials |
| Blue-green candidate bị coi là active production trước khi switch | Định nghĩa environment/traffic không rõ | Chốt policy deployed vs serving và ghi nhận nhất quán |
| Rollback một region làm mất record toàn hệ thống | Dùng environment gộp quá rộng | Tách region nếu rollback/release độc lập |
| Shared staging cho kết quả không tái lập | Các team thay versions cùng lúc | Pin versions, record mỗi deploy và chạy gate theo candidate set |

## 18. Bài tập: đọc trạng thái Broker trước khi rollout

### Tình huống A — nhiều replicas cùng version

```text
Environment: production
orders-api:
  8 pods running p204
Broker records:
  orders-api@p204 -> production
```

**Kết luận:** trạng thái hợp lý nếu tám pod đều cùng artifact/version và không có version khác phục vụ. Không cần tám deployment records riêng theo pod.

### Tình huống B — rolling update còn hai version

```text
Environment: production
orders-api:
  4 pods p204
  4 pods p205
Traffic can route to both
Broker records:
  orders-api@p205 -> production
```

**Kết luận:** Broker record hiện thiếu thông tin p204 nếu p204 vẫn có thể nhận traffic. Phải bảo vệ consumer với cả hai version trong giai đoạn overlap. Cần cập nhật workflow/model để biểu diễn đúng trạng thái hỗn hợp; không gỡ p204 sớm.

### Tình huống C — staging PASS, production UNKNOWN

```text
orders-api@p205:
  staging: deployed
  production: not deployed

can-i-deploy p205 -> staging: PASS
can-i-deploy p205 -> production: UNKNOWN
```

**Kết luận:** không dùng staging PASS thay cho production. UNKNOWN có nghĩa thiếu hoặc không đủ bằng chứng theo dữ liệu Broker/policy; cần xác minh và gate đúng môi trường.

### Tình huống D — cùng service có hai region

```text
orders-api@p204 -> production-eu
orders-api@p203 -> production-us
Candidate p205 is intended for production-us only
```

**Kết luận:** đánh giá `p205` với `production-us`. Không gỡ hoặc thay record `production-eu` nếu khu vực EU vẫn chạy p204.

### Tình huống E — rollback sau canary

```text
Before canary:
  p204 active

Canary:
  p204 + p205 receive traffic

Rollback complete:
  only p204 receives traffic
Broker still records:
  p204 + p205
```

**Kết luận:** sau khi xác nhận p205 không còn được deploy/serving, cập nhật undeployment theo environment. Nếu không, các quyết định tiếp theo có thể bị ảnh hưởng bởi một version không còn hoạt động.

### Tình huống F — provider đổi schema khi consumer cũ vẫn chạy

```text
checkout-service@c101 -> requires order.total.currency
orders-api@p205 -> removed order.total.currency
production:
  checkout c101 active
  orders p204 active
Candidate: deploy p205
```

**Kết luận:** provider candidate không nên deploy nếu nó phá consumer c101 đang chạy. Phải giữ field, migrate consumer trước hoặc tạo API version mới theo kế hoạch. Việc p205 tương thích với một consumer feature khác không đủ.

## 19. Checklist vận hành Pact Broker cho nhiều instances và môi trường

- [ ] Participant name đại diện ứng dụng logic, không chứa pod, replica hoặc environment.
- [ ] Application version là build/artifact identity bất biến; các replicas cùng build dùng cùng version.
- [ ] Nếu nhiều versions cùng phục vụ traffic, release policy biết và biểu diễn tất cả versions còn active.
- [ ] Không gỡ deployment record của old version trước khi traffic đã drain.
- [ ] Environment names ổn định, phân biệt staging/production và các region có vòng đời độc lập.
- [ ] Nhiều services trong cùng environment có deployment records riêng theo participant/version.
- [ ] Một version ở staging không được coi là đã deploy ở production.
- [ ] Provider candidate được kiểm tra với consumer versions đang deployed/released trong target environment.
- [ ] Consumer candidate được kiểm tra với provider versions đang deployed trong target environment.
- [ ] Service vừa consumer vừa provider được đánh giá ở cả hai phía quan hệ.
- [ ] Pact/verification results được publish đúng application version.
- [ ] `can-i-deploy` được gọi với đúng participant, candidate version và target environment.
- [ ] `record-deployment` chỉ chạy sau khi deployment thực sự thành công.
- [ ] `record-undeployment` chỉ chạy khi version thực sự không còn được deploy/serve theo policy.
- [ ] Rollback cập nhật lại Broker state cho version quay về và candidate bị dừng.
- [ ] Blue-green/canary/rolling update có chính sách mixed-version compatibility.
- [ ] Shared staging ghi nhận từng participant/version, không dùng một nhãn chung.
- [ ] Preview environments có cleanup khi teardown, tránh stale deployment records.
- [ ] Multi-region được tách environment khi release/rollback độc lập.
- [ ] Broker không bị coi là hệ thống tự khám phá pod; deployment automation chịu trách nhiệm cập nhật records.
- [ ] Credentials nằm trong secret store và không xuất hiện trong logs.
- [ ] Database migrations, routing, health, latency và rollout mechanics vẫn có test riêng ngoài Pact.

## Kết luận

Quản lý nhiều application instance hoặc nhiều môi trường dùng chung đòi hỏi giữ đúng ba trục: **ứng dụng logic (participant), build cụ thể (application version) và nơi triển khai (environment)**. Nhiều pod cùng chạy một version thường là một deployment identity; nhiều versions cùng nhận traffic trong rolling/blue-green/canary phải được tính đến trong compatibility policy; một version ở staging không đại diện cho version đang chạy production; và nhiều service cùng environment vẫn có version/deployment records riêng.

Pact Broker chỉ có thể hỗ trợ quyết định đúng khi CI/CD ghi nhận **trạng thái triển khai thật**. Hãy gate candidate bằng `can-i-deploy` trước rollout, ghi `record-deployment` sau khi deploy thành công, giữ old version trong thời gian nó còn phục vụ và cập nhật undeployment/rollback khi trạng thái thay đổi. Khi environment names phản ánh đúng ranh giới release, application versions bất biến và mọi active versions được tính đến, các nhóm Java/Spring có thể triển khai song song nhiều instance/region mà vẫn kiểm soát được breaking changes ở ranh giới service.

