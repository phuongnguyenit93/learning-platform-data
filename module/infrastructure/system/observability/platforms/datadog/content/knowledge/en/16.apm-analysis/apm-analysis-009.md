# Theo dõi dependency map và tác động đến dịch vụ liên quan

Checkout phản hồi chậm hơn sau khi dịch vụ thanh toán tăng độ trễ. Một vài phút sau, thao tác đọc giỏ hàng cũng chậm dù không gọi thanh toán. Có thể các request đang giữ chung thread hoặc connection pool, retry làm tăng tải, hoặc có một yếu tố khác cùng ảnh hưởng. Một bản đồ phụ thuộc giúp xác định những quan hệ cần kiểm tra, nhưng chưa tự chứng minh cơ chế lan truyền đó.

Dependency map trong bối cảnh Datadog APM biểu diễn những quan hệ quan sát được từ telemetry theo phạm vi thời gian, môi trường và các điều kiện tương ứng. Nó giúp đi từ một dịch vụ có triệu chứng tới những bên gọi, phụ thuộc và tài nguyên liên quan.

Bài học hướng dẫn đọc đồ thị, phân biệt hướng gọi với hướng tác động và kiểm chứng bằng số liệu cùng trace mẫu. Bố cục, loại node và các tín hiệu trên bản đồ phụ thuộc khả năng sản phẩm cùng dữ liệu đã được thu thập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích node và cạnh đại diện cho quan hệ nào trong bản đồ.
- Đọc upstream, downstream và chiều gọi mà không nhầm chiều lan tác động.
- Phân biệt đồ thị quan sát với kiến trúc đầy đủ của hệ thống.
- Chọn một đường phụ thuộc để đối chiếu request, lỗi và độ trễ.
- Đánh giá retry, timeout, queue và tài nguyên dùng chung trong tác động dây chuyền.
- Tìm nhóm dịch vụ có thể bị ảnh hưởng mà không gọi toàn bộ chúng là đã lỗi.
- Xác nhận sau thay đổi rằng cả điểm khởi phát cùng những hệ quả đã được xử lý.

Bạn nên hiểu instrumentation, context propagation và các chỉ số request/error/duration có phạm vi riêng.

## 2. Bản đồ là một góc nhìn từ dữ liệu

Một node có thể là service hoặc một thực thể phụ thuộc được công cụ nhận diện theo dữ liệu. Với những khả năng được hỗ trợ, một số phụ thuộc có thể được suy ra từ span phía client ngay cả khi không có server instrumentation đầy đủ ở phía đích.

Một cạnh thường biểu diễn quan hệ gọi hoặc tương tác đã được quan sát. Cần đọc chú giải của giao diện để biết hướng, cách nhóm và loại dữ liệu đang được hiển thị.

```mermaid
flowchart LR
    W[storefront] --> C[checkout-api]
    C --> P[payment-api]
    C --> I[inventory-api]
    C --> D[(orders database)]
    P --> G[Cổng thanh toán]
    I --> S[(stock database)]
```

Sơ đồ là ví dụ logic. Nó không phải kết quả đã đọc từ một organization Datadog thực tế.

### Node không bảo đảm quan sát từ cả hai phía

Một database node có thể cho biết ứng dụng thực hiện thao tác client tới một database được nhận diện. Nó không tự chứng minh đã có mọi metrics nội bộ, truy vấn hoặc trạng thái server của database đó.

Một lời gọi HTTP có span client cũng chưa đảm bảo context được nhận và server span phía bên kia còn trong dữ liệu.

Đọc mỗi cạnh theo mức bằng chứng, không coi mọi mũi tên là một cặp quan sát hoàn chỉnh ở cả hai hệ thống.

## 3. Hướng gọi khác hướng tác động

Trong bài này, quy ước mũi tên:

```text
A → B
A gọi hoặc sử dụng B.
```

Theo cách nói tương đối với A:

- B là downstream dependency của A.
- A là bên upstream gọi B.

Nếu B chậm, A có thể chậm vì chờ. Tác động có thể đi ngược chiều gọi tới các bên phụ thuộc vào A.

```text
Hướng gọi:
storefront → checkout-api → payment-api.

Một hướng tác động có thể xảy ra:
payment-api chậm → checkout-api chờ → storefront phản hồi chậm.
```

Từ upstream/downstream có thể được dùng khác trong một số hệ hoặc quy trình. Khi chia sẻ, viết rõ “bên gọi” và “dịch vụ bị gọi” nếu có nguy cơ nhầm.

### Không phải mọi cạnh đều truyền cùng mức tác động

Cache, fallback, circuit breaker, timeout hoặc cách chạy bất đồng bộ có thể giảm hoặc đổi tác động. Một dependency chậm không tự làm mọi caller lỗi.

Đồ thị cho những đường có thể cần kiểm tra, còn dữ liệu kết quả cùng thiết kế ứng dụng cho biết tác động thực tế.

## 4. Xác nhận phạm vi trước khi đọc quan hệ

Ghi:

```text
Organization và site.
Environment.
Khoảng thời gian cùng múi giờ.
Service hoặc nhóm được chọn.
Version, region hoặc những filter khác nếu áp dụng.
Loại dữ liệu và chú giải của bản đồ.
```

Một bản đồ toàn bộ ngày có thể gồm các quan hệ không hoạt động trong 10 phút sự cố. Một bản đồ production khác staging ngay cả khi tên service giống nhau.

### Đồ thị hợp nhiều request không phải một trace

Giả sử trong cùng cửa sổ có cạnh A→B và B→C. Chúng có thể đến từ các request hoặc workflow khác nhau.

Không tự kết luận một request cụ thể đã đi A→B→C chỉ từ hai cạnh có mặt trên bản đồ. Mở trace phù hợp để xác nhận đường thực thi của mẫu đó.

### Bản đồ hiện tại không tự là lịch sử đầy đủ

Nếu quan hệ không còn xuất hiện trong cửa sổ mới, có thể không có lưu lượng tương ứng, dữ liệu bị thiếu hoặc hệ đã đổi route. Cần đối chiếu thời gian và telemetry trước khi nói dependency đã bị gỡ khỏi kiến trúc.

## 5. Cạnh vắng mặt chưa chứng minh không có phụ thuộc

Những khả năng cần xem xét:

- Thao tác chưa được instrument.
- Client hoặc server library chưa được integration hỗ trợ theo cách đang dùng.
- Context bị mất qua HTTP, queue hoặc async.
- Dữ liệu chưa tới hoặc không còn trong phạm vi được xem.
- Sampling hoặc chính sách dữ liệu làm thiếu quan sát liên quan.
- Filter loại service, env hoặc nguồn.
- Tên service hoặc mapping đích bị phân tán.
- Trong cửa sổ đó không có lời gọi thật.

Bản đồ không thay inventory hay tài liệu thiết kế hệ thống. Nó là bằng chứng hành vi quan sát được cần đối chiếu với những nguồn khác.

### Cạnh có mặt cũng cần ngữ nghĩa

Một cạnh với lưu lượng lớn có thể là hành vi bình thường hoặc retry bất thường. Một cạnh mới có thể do tính năng mới, instrumentation được bổ sung hoặc đổi cách đặt tên.

Không gán “rủi ro” chỉ từ độ đậm của đường. Đọc chỉ số, phạm vi và kỳ vọng của service.

## 6. Từ một dịch vụ có triệu chứng, đi hai hướng

Giả sử `checkout-api` có P95 tăng.

### Đi về phía downstream

Kiểm tra các phụ thuộc mà checkout gọi:

- Lời gọi nào tăng duration hoặc error?
- Có thay đổi số lần gọi trên một request không?
- Có retry, timeout hoặc nhánh fallback không?
- Có nguồn dùng chung như database, cache hoặc queue chịu áp lực không?

### Đi về phía upstream

Kiểm tra các bên gọi checkout:

- Những hành trình nào có thể bị ảnh hưởng?
- Có caller nào giảm request hoặc tăng lỗi không?
- Caller có timeout sớm hơn checkout hoàn tất không?
- Có một nhóm route hoặc khách hàng theo phạm vi dữ liệu được phép bị tác động riêng không?

Downstream giúp tìm nơi cần kiểm tra cơ chế. Upstream giúp đánh giá phạm vi tác động. Hai hướng không tự chứng minh nguyên nhân gốc hoặc số người dùng bị ảnh hưởng.

## 7. Đối chiếu số liệu ở node và cạnh

| Góc nhìn | Câu hỏi | Giới hạn cần nhớ |
| --- | --- | --- |
| Request của service | Service nhận hoặc xử lý bao nhiêu công việc theo operation? | Không tự bằng số lần gọi phụ thuộc |
| Lưu lượng trên quan hệ | Có bao nhiêu lần tương tác theo dữ liệu cạnh? | Có thể gồm retry hoặc nhiều lời gọi cho một request |
| Error của caller | Kết quả bên gọi có lỗi theo instrumentation không? | Có thể khác lỗi trong một dependency attempt |
| Error phía phụ thuộc | Lời gọi hoặc service đích ghi nhận lỗi thế nào? | Cần biết đang xem client hay server span |
| Duration phía client | Thời gian của thao tác gọi theo ranh giới client | Không tự là CPU hoặc thời gian server thuần |
| Duration phía server | Thời gian xử lý được instrument ở đích | Có thể không bao phủ mọi phần trước khi vào server |

Đọc đơn vị rate/count, cửa sổ và cách tổng hợp trước khi so.

### Một request có thể tạo nhiều lời gọi

Một handler có thể gọi inventory ba lần hoặc gửi hai lần retry payment. Số lời gọi dependency cao hơn request không tự là thu trùng.

Cần xác định đó là hành vi thiết kế, N+1 calls, retry hay duplicate instrumentation. Trace mẫu cùng mã giúp phân biệt.

## 8. Duration hai phía không trừ đơn giản thành thời gian mạng

Client span có thể bao gồm chờ pool, kết nối, gửi request hoặc đọc response theo integration. Server span có thể bắt đầu sau một phần thời gian đó.

Trước khi lấy chênh lệch, kiểm tra:

- Có đúng cùng một lần gọi không?
- Có retry hoặc proxy trung gian không?
- Ranh giới đo hai bên là gì?
- Có streaming hoặc đọc body kéo dài không?
- Context cùng clock có được hiểu đúng không?
- Có phần instrumentation thiếu hoặc bị lọc không?

Nếu chưa xác nhận, chênh lệch chỉ là một manh mối về phần ngoài ranh giới server span, chưa phải network latency đã đo chính xác.

Một node đỏ hoặc một cạnh dài không tự là nguyên nhân sâu nhất. Nó có thể đang chịu tác động từ một dịch vụ khác phía sau.

## 9. Retry có thể khuếch đại tải

Mô hình đơn giản:

```text
λ: request đầu vào mỗi giây.
f: phần request có gọi một dependency.
k: số lời gọi logic dependency trên một request thuộc nhóm đó.
a: số attempts trung bình trên mỗi lời gọi logic, gồm retry.

Attempts dependency mỗi giây ≈ λ × f × k × a.
```

Ví dụ giả định:

```text
Checkout nhận 200 request/giây.
80% request gọi payment.
Mỗi request thuộc nhóm đó cần một lời gọi logic.
```

Khi attempts trung bình là 1,1:

```text
200 × 0,8 × 1 × 1,1 = 176 attempts/giây.
```

Nếu attempts tăng lên 3:

```text
200 × 0,8 × 1 × 3 = 480 attempts/giây.
```

Request đầu vào không đổi nhưng dependency nhận nhiều attempts hơn. Đây là mô hình lập luận, chưa tính mọi backoff, hủy hoặc điều kiện routing.

### Điều cần kiểm chứng

Dùng dữ liệu phù hợp về attempts hoặc trace mẫu, không lấy số dòng trace được giữ làm tổng chắc chắn. Kiểm tra chính sách retry, timeout và idempotency của thao tác.

Không tăng retry như phản xạ khi dependency đã quá tải. Nó có thể làm tác động dây chuyền mạnh hơn, tùy thiết kế.

## 10. Tài nguyên dùng chung có thể lan ảnh hưởng ngoài đường gọi trực tiếp

Checkout có hai route:

```text
POST /orders → payment-api.
GET /cart → không gọi payment-api.
```

Nếu request tạo đơn giữ chung thread hoặc pool trong lúc chờ payment, route đọc giỏ hàng cũng có thể chậm do cạnh tranh tài nguyên tại checkout.

Bản đồ service-level chỉ cho một phần bối cảnh. Để kiểm tra, cần thêm:

- Request in-flight hoặc queue.
- Thread pool, connection pool theo khả năng đo.
- Metrics tài nguyên từng instance.
- Traces của cả hai resource.
- Timeout cùng cách hủy công việc.

Đừng kết luận `GET /cart` gọi payment chỉ vì cả hai cùng suy giảm. Cơ chế có thể là tài nguyên dùng chung, một phụ thuộc khác hoặc một yếu tố chưa được xác nhận.

## 11. Các cơ chế cô lập thay đổi mức lan tác động

| Cơ chế ứng dụng | Câu hỏi khi đọc tác động |
| --- | --- |
| Timeout | Caller chờ bao lâu, phía đích còn xử lý sau đó không? |
| Retry | Có tăng attempts cùng tải, có giới hạn và backoff không? |
| Circuit breaker | Có ngừng gọi theo điều kiện, caller trả kết quả gì? |
| Fallback | Người dùng nhận kết quả chấp nhận được hay dữ liệu suy giảm? |
| Cache | Tỷ lệ hit thay đổi có làm tăng tải dependency không? |
| Tách pool hoặc bulkhead | Nhánh bị lỗi có cô lập với route khác không? |
| Queue bất đồng bộ | Lỗi đích chuyển thành backlog hoặc chậm hoàn tất thế nào? |

Tên cơ chế không tự chứng minh nó được cấu hình hoặc hoạt động đúng. Kiểm tra logs, metrics cùng traces của tình huống thực tế.

Một circuit breaker mở có thể làm số calls trên cạnh giảm, nhưng chức năng nghiệp vụ vẫn đang suy giảm. Cạnh ít lưu lượng hơn không tự là phục hồi.

## 12. Xử lý bất đồng bộ và dependency map

Producer có thể đưa việc vào queue rồi phản hồi, consumer xử lý sau. Bản đồ có thể thể hiện các quan hệ messaging theo khả năng instrumentation cùng context.

Cần tách:

```text
API tiếp nhận thành công.
Message được gửi hoặc được chấp nhận.
Thời gian chờ queue.
Consumer bắt đầu và hoàn tất xử lý.
Kết quả nghiệp vụ cuối.
```

API duration thấp không loại trừ khách hàng chờ lâu để nhận kết quả sau cùng. Worker lỗi có thể không làm request tiếp nhận HTTP lỗi ngay.

Đánh giá backlog, tuổi công việc và kết quả hoàn tất. Không ép mọi tương tác qua queue thành một chuỗi HTTP đồng bộ rồi cộng duration theo cùng cách.

Nếu propagation qua queue thiếu, quan hệ đồ thị có thể không đầy đủ. Đối chiếu cấu hình cùng metadata message theo cơ chế được hỗ trợ, không tự nối ID bằng tay để đồ thị trông liền.

## 13. Tìm tập dịch vụ có thể bị ảnh hưởng

Một cách lập danh sách:

1. Chọn node hoặc dependency đang có dấu hiệu bất thường.
2. Tìm các caller trực tiếp trong phạm vi dữ liệu.
3. Với từng caller, kiểm tra request, error, duration và resource bị tác động.
4. Tiếp tục tới caller của chúng nếu có bằng chứng phù hợp.
5. Đánh giá các nguồn dùng chung và workflow async liên quan.
6. Phân loại mức chắc chắn của từng tác động.

Có thể dùng bảng:

| Dịch vụ hoặc hành trình | Quan hệ | Trạng thái bằng chứng |
| --- | --- | --- |
| Checkout | Gọi payment trực tiếp | Đã thấy duration và timeout tăng trong cùng nhóm request |
| Storefront | Gọi checkout | Cần xác nhận trải nghiệm cùng lỗi phía client |
| Cart route | Chia sẻ tài nguyên trong checkout | Có dấu hiệu chậm, cơ chế đang kiểm tra |
| Notifications | Workflow nền liên quan đơn hàng | Chưa có bằng chứng bị ảnh hưởng |

Phân biệt “có đường liên quan” với “đã xác nhận tác động”. Một tập reachable trên đồ thị là phạm vi tiềm năng để kiểm tra, không tự là blast radius thực tế.

## 14. Tình huống minh họa: payment chậm và tác động dây chuyền

Giả sử số liệu cùng cửa sổ cho thấy:

- Request đầu vào checkout gần mức nền.
- Client duration gọi payment tăng rõ.
- Attempts trên mỗi lời gọi logic tăng theo dữ liệu đã xác nhận.
- Error rate cùng P95 checkout tăng.
- Một số route khác trong checkout cũng chậm.

### Bước 1: xác nhận scope

Giữ production, cùng service/operation, thời gian và version phù hợp. Kiểm tra số nguồn gửi dữ liệu không giảm.

### Bước 2: xem cạnh checkout→payment

Đối chiếu client spans với server data payment nếu có. Kiểm tra những phần lỗi là timeout ở caller, lỗi phản hồi từ payment hay một điều kiện khác.

### Bước 3: tiếp tục downstream của payment

Nếu payment đang chờ cổng thanh toán, nó có thể là trung gian chịu ảnh hưởng. Không dừng ở node payment chỉ vì node đó đầu tiên có màu bất thường.

### Bước 4: đánh giá upstream cùng tài nguyên chung

Xem storefront và các resource checkout. Kiểm tra in-flight, pool hoặc queue để kiểm chứng giả thuyết caller giữ tài nguyên lâu.

### Bước 5: chọn hành động theo bằng chứng

Những lựa chọn như rollback, giảm tải, điều chỉnh một cấu hình hoặc dùng cơ chế khôi phục đã thiết kế phải theo quyền và runbook. Không chọn hành động chỉ từ vị trí node trên bản đồ.

### Bước 6: xác nhận kết quả

Xem cả dependency, checkout, caller cùng backlog liên quan. Payment hết lỗi nhưng checkout vẫn có hàng đợi không có nghĩa tác động đã kết thúc.

## 15. So trước và sau thay đổi phải giữ topology có thể so sánh

Khi so rollout hoặc một hành động khôi phục, kiểm tra:

```text
Cùng môi trường và nhóm dịch vụ.
Cùng khoảng đủ đại diện về lưu lượng.
Cùng loại operation hoặc resource logic.
Version cùng số instance.
Định nghĩa lỗi và duration.
Tập nguồn telemetry.
Thay đổi instrumentation hoặc naming.
```

Một bản đồ có ít node hơn có thể do service được gộp tên, hết lưu lượng hoặc mất dữ liệu. Nhiều node hơn có thể do thêm coverage hoặc định danh động, không phải hệ tự nhiên phức tạp hơn trong một phút.

Nếu thay tên service hoặc quy tắc nhận diện dependency, ghi mốc để giải thích lịch sử. Query cùng monitor cũ có thể không tự theo tên mới.

## 16. Giữ danh tính service và dependency ổn định

Những vấn đề thường làm bản đồ khó đọc:

- Service name chứa pod ID hoặc version mỗi lần phát hành.
- Hostname đích động bị diễn giải thành quá nhiều danh tính phụ thuộc.
- Cùng một hệ thống có nhiều tên alias không được quản lý.
- Env thiếu hoặc dùng không nhất quán.
- Một sidecar bị gán tên service ứng dụng ngoài ý định.

Dùng service logic ổn định cùng `env`, `version` và metadata phù hợp để phân tách. Nếu cần mapping phụ thuộc, sử dụng khả năng được hỗ trợ và kiểm chứng ý nghĩa sau mapping.

Không gom mọi database hoặc HTTP target thành một node chỉ để giảm số lượng. Làm vậy có thể mất khả năng nhận diện hệ phụ thuộc đang lỗi.

Cardinality cần được đánh giá cả khi những field đó được dùng để sinh metrics. Một ID có ích trong trace không nên mặc định là tag trên mọi custom metric.

## 17. Tác động người dùng không thể suy chỉ từ node count

Một service có nhiều caller có thể có phạm vi ảnh hưởng tiềm năng rộng, nhưng mức tác động còn phụ thuộc:

- Tỷ lệ request thực sự sử dụng chức năng đó.
- Thao tác có nằm trên đường bắt buộc không.
- Cache, fallback và cách xử lý lỗi.
- Tính đồng bộ hoặc bất đồng bộ.
- Mục tiêu của hành trình người dùng.
- Nhóm tài nguyên hoặc vùng thật sự bị ảnh hưởng.

Một dependency ít caller nhưng phục vụ thanh toán quan trọng có thể cần ưu tiên cao. Một node nhiều cạnh nhưng lỗi ở một route ít quan trọng cần được đánh giá theo dữ liệu và mục tiêu, không theo hình ảnh đơn thuần.

Khi có dữ liệu trải nghiệm hoặc kết quả nghiệp vụ, đối chiếu để xác nhận khách hàng có hoàn tất tác vụ không. Backend thành công chưa tự bao phủ mọi phần giao diện.

## 18. Những lỗi lập luận cần tránh

| Nhận định | Vấn đề | Hướng kiểm chứng |
| --- | --- | --- |
| Node đỏ là nguyên nhân gốc | Có thể chịu ảnh hưởng từ downstream | Xem trace cùng những phụ thuộc tiếp theo |
| Không có cạnh nên không có lời gọi | Coverage hoặc phạm vi có thể thiếu | Đối chiếu instrumentation, mã và thời gian |
| Mọi node reachable đều đã bị ảnh hưởng | Reachability chỉ là quan hệ tiềm năng | Kiểm tra kết quả thực tế của từng nhóm |
| Ít calls hơn nghĩa đã tốt | Circuit breaker, traffic mất hoặc telemetry lỗi | Xem request, kết quả và freshness |
| Cộng latency mọi cạnh là thời gian request | Có song song, retry và ranh giới khác | Đọc timeline cùng đường thực thi |
| Error client bằng error server | Điều kiện hai phía có thể khác | So đúng span và contract |
| Thêm retry sẽ khôi phục ổn định | Có thể khuếch đại tải | Đo attempts, capacity và chính sách |
| Map mới ít node hơn nghĩa kiến trúc đơn giản hơn | Có thể naming hoặc dữ liệu đổi | Kiểm tra danh tính cùng độ bao phủ |

## 19. Mẫu ghi nhận dependency và tác động

```text
Tác động hoặc câu hỏi điều tra:
Organization / site / env:
Khoảng thời gian và múi giờ:
Service / version / filter trên bản đồ:

Quy ước hướng cạnh:
Dependency đang kiểm tra:
Bằng chứng quan hệ: client / server / suy ra theo dữ liệu
Phần instrumentation hoặc propagation còn thiếu:

Caller trực tiếp:
Những dịch vụ tiềm năng liên quan:
Những dịch vụ đã xác nhận tác động:
Resource / request / error / duration tương ứng:
Attempts và retry nếu có:
Queue / pool / hạ tầng dùng chung:

Trace hoặc logs mẫu được phép:
Giả thuyết cùng bằng chứng mâu thuẫn:
Hành động và tiêu chí kiểm tra:
Kết quả ở dependency, caller và backlog:
Giới hạn còn tồn tại:
```

Không đưa credential, token hoặc payload người dùng không cần thiết vào báo cáo. Dùng mã tham chiếu theo quyền và ghi đủ scope để người khác tái hiện.

## 20. Bài tập thực hành tư duy

Một bản đồ có A→B và B→C. A chậm, B có lỗi, C không có metrics server. Người điều tra kết luận mọi request A đều đi qua C, C không có lỗi vì không thấy số liệu và cần tăng retry từ A để khắc phục.

Hãy trả lời:

1. Vì sao hai cạnh tổng hợp chưa chứng minh đường của mọi request A?
2. Không có metrics server C cho phép kết luận gì và chưa cho phép kết luận gì?
3. Cần trace hoặc dữ liệu nào để hiểu lỗi B có liên quan C không?
4. Tăng retry có thể làm tải trên B hoặc C thay đổi ra sao?
5. Làm sao xác định các caller nào thực sự bị tác động?
6. Nếu route khác của A cũng chậm nhưng không gọi B, cần kiểm tra cơ chế dùng chung nào?
7. Khi C hồi phục, cần xem những điều kiện nào trước khi nói toàn hành trình đã tốt?
8. Mốc thời gian, env cùng những giới hạn coverage cần được ghi thế nào?

Bài làm đạt yêu cầu khi phân biệt topology quan sát, đường request mẫu và tác động đã được chứng minh.

## 21. Tự kiểm tra

1. Dependency map là bản đồ kiến trúc đầy đủ hay đồ thị theo dữ liệu trong scope nào?
2. Hướng gọi và hướng lan tác động có thể khác nhau ra sao?
3. Một node phụ thuộc được nhận diện chưa tự cung cấp dữ liệu gì ở phía server?
4. Vì sao graph hợp nhiều request không thể thay một trace cụ thể?
5. Request count và dependency attempts cần được đối chiếu theo đơn vị nào?
6. Retry, timeout và tài nguyên chung có thể khuếch đại tác động như thế nào?
7. Bất đồng bộ làm việc đọc ảnh hưởng theo thời gian khác HTTP đồng bộ ra sao?
8. Reachability khác tác động thực tế ở những điều kiện nào?
9. Bằng chứng nào xác nhận dependency cùng những dịch vụ liên quan đã phục hồi?

Hãy trả lời bằng một cạnh, bên gọi, bên bị gọi và các chỉ số trong cùng khoảng. Dependency map hữu ích khi nó giúp chọn đúng nơi kiểm tra và đánh giá đúng phạm vi tác động, đồng thời không thay thế bằng chứng về cơ chế của sự cố.
