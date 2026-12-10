# Lỗi độc lập, lỗi tương quan và nguyên nhân chung

Một hệ thống thường được thiết kế với nhiều bản sao, nhiều node hoặc nhiều vùng triển khai để một thành phần có thể tiếp tục phục vụ khi thành phần khác gặp sự cố. Cách thiết kế này chỉ tăng độ tin cậy khi các thành phần dự phòng không cùng bị ảnh hưởng bởi một điều kiện lỗi. Nếu hai replica cùng dùng một nguồn điện, cùng một tuyến mạng, cùng cấu hình sai hoặc cùng phụ thuộc vào một dịch vụ xác thực duy nhất, việc nhân đôi replica có thể không tạo ra mức bảo vệ như kỳ vọng.

Khi xây dựng mô hình độ tin cậy, cần phân biệt ba tình huống:

- **Lỗi độc lập (independent failures):** việc một thành phần lỗi không làm thay đổi xác suất lỗi của thành phần khác trong mô hình và điều kiện đã xác định.
- **Lỗi tương quan (correlated failures):** trạng thái lỗi của các thành phần có quan hệ thống kê hoặc phụ thuộc vận hành; khi một thành phần lỗi, khả năng thành phần khác cũng lỗi thay đổi.
- **Lỗi do nguyên nhân chung (common-cause failures):** một nguyên nhân hoặc sự kiện chung làm hỏng nhiều thành phần, thường đồng thời hoặc trong cùng một khoảng thời gian.

Phân biệt đúng các mô hình này giúp đánh giá giá trị thực của redundancy, chọn cách bố trí dự phòng, thiết kế fault injection và xác định liệu kiểm thử đã bao phủ những rủi ro có thể làm mất đồng thời nhiều lớp bảo vệ hay chưa.

## 1. Vì sao mô hình lỗi ảnh hưởng đến kết luận về độ tin cậy?

Giả sử một dịch vụ có hai instance chạy song song. Thiết kế cho rằng nếu instance A dừng, instance B vẫn tiếp nhận traffic. Nếu lỗi của A và B độc lập, xác suất cả hai cùng hỏng trong một khoảng thời gian có thể nhỏ hơn đáng kể xác suất một instance hỏng.

Nhưng nếu cả hai instance:

- chạy trên cùng một host vật lý;
- nằm trong cùng một rack hoặc availability zone;
- dùng chung một load balancer;
- lấy cấu hình từ cùng một nguồn có thể phát hành giá trị sai;
- cùng kết nối đến một database duy nhất;
- dùng chung chứng thư hoặc secret sắp hết hạn;
- phụ thuộc vào cùng một control plane;
- được cập nhật bằng cùng một bản phát hành có lỗi;

thì một sự kiện có thể làm mất cả hai instance hoặc khiến chúng cùng không thể phục vụ. Mô hình độc lập sẽ đánh giá thấp rủi ro này.

**Failure model (mô hình lỗi)** mô tả những cách thành phần hoặc hệ thống có thể hỏng, điều kiện kích hoạt, quan hệ giữa các sự kiện và hậu quả đối với chức năng. Mô hình cần nêu rõ phạm vi hệ thống, thời gian quan sát, giả định về môi trường, loại lỗi và khả năng phục hồi.

Mục tiêu không phải dự đoán chính xác mọi sự cố có thể xảy ra. Mục tiêu là làm rõ những giả định đang được dùng để thiết kế redundancy và tạo ra các kịch bản kiểm thử đủ sức xác minh các giả định đó.

## 2. Lỗi độc lập (independent failures)

Hai sự kiện lỗi A và B được xem là độc lập trong một mô hình xác suất nếu biết A xảy ra không làm thay đổi xác suất B xảy ra, và ngược lại:

**P(B | A) = P(B)**

Tương đương, khi các xác suất được xác định trong cùng một phạm vi và khoảng thời gian:

**P(A ∩ B) = P(A) × P(B)**

Độc lập là một giả định của mô hình, không phải thuộc tính tự nhiên chỉ có vì hai thành phần mang tên khác nhau hoặc chạy trên hai máy khác nhau. Cần có cơ sở kiến trúc và dữ liệu để biện minh cho giả định này.

### 2.1. Ví dụ về redundancy với lỗi độc lập

Giả sử hai instance giống nhau phục vụ một chức năng theo cơ chế active-active. Trong một cửa sổ quan sát đã chọn, xác suất một instance gặp lỗi làm nó không thể phục vụ là 1% (p = 0,01). Giả sử lỗi hai instance độc lập và hệ thống chỉ mất chức năng khi cả hai cùng lỗi.

Xác suất cả hai cùng lỗi trong cửa sổ đó là:

**P(A ∩ B) = 0,01 × 0,01 = 0,0001 = 0,01%**

Trong ví dụ đơn giản này, xác suất mất đồng thời hai instance là 0,01%. Kết quả phụ thuộc vào các giả định: cùng cửa sổ thời gian, cùng định nghĩa failure, mỗi instance có xác suất lỗi như nhau và không có nguyên nhân chung. Đây không phải cam kết availability thực tế của một hệ thống phân tán.

Với một hệ thống hai thành phần mắc nối tiếp (series), cả hai phải hoạt động để dịch vụ thành công. Nếu các lỗi độc lập, xác suất hệ thống hoạt động là tích xác suất hoạt động của từng thành phần. Với hai thành phần dự phòng song song (parallel), hệ thống còn hoạt động khi ít nhất một thành phần còn hoạt động; xác suất mất dịch vụ là xác suất cả hai cùng lỗi.

### 2.2. Điều kiện để giả định độc lập hợp lý

Khi đánh giá hai thành phần có độc lập hay không, hãy xem xét:

- **Tách biệt vật lý:** có dùng chung máy chủ, rack, nguồn điện, switch, tuyến mạng hoặc trung tâm dữ liệu không?
- **Tách biệt vùng lỗi:** một sự cố availability zone có thể tác động đến cả hai không?
- **Tách biệt dependency:** hai instance có cùng phụ thuộc database, DNS, identity provider, message broker hoặc dịch vụ bên ngoài không?
- **Tách biệt thay đổi:** một bản phát hành, feature flag, cấu hình hoặc thao tác vận hành có thể tác động đồng thời không?
- **Tách biệt dữ liệu và quyền truy cập:** cùng một lỗi quyền, secret, chứng thư hoặc schema có thể làm cả hai không hoạt động không?
- **Tương tác tải:** khi một instance dừng, tải chuyển sang instance còn lại có khiến nó quá tải và cũng hỏng không?

Một cặp instance có thể có lỗi phần cứng tương đối độc lập nhưng vẫn có lỗi phần mềm tương quan vì cùng chạy một binary. Độc lập cần được xét theo từng loại failure mode, không gắn chung một nhãn cho toàn bộ hệ thống.

### 2.3. Kiểm thử giả định độc lập

Một kịch bản kiểm thử có thể dừng một instance và xác minh instance còn lại tiếp tục phục vụ. Nhưng chỉ một lần thử như vậy chưa chứng minh hai instance độc lập trước mọi loại lỗi.

Nên kiểm tra riêng các lớp lỗi:

1. Dừng tiến trình của một instance.
2. Mất host hoặc node chứa instance đó.
3. Mất một tuyến mạng hoặc một vùng triển khai.
4. Thay đổi cấu hình không hợp lệ trong phạm vi có kiểm soát.
5. Làm chậm hoặc ngắt dependency dùng chung.
6. Chuyển tải sang replica còn lại và theo dõi saturation.

Sau mỗi lần thử, ghi rõ failure domain bị tác động, thành phần còn hoạt động, SLI của hành trình người dùng và trạng thái dữ liệu. Nếu chỉ dừng process nhưng cả hai instance vẫn dùng chung database và database chưa được thử, kết luận chỉ áp dụng cho lỗi process.

## 3. Lỗi tương quan (correlated failures)

Lỗi tương quan xảy ra khi khả năng các thành phần cùng lỗi có quan hệ với nhau. Khi A lỗi, xác suất B lỗi có thể cao hơn hoặc thấp hơn xác suất nền của B. Trong đánh giá độ tin cậy, điều đáng quan tâm thường là **tương quan dương**: một sự kiện làm nhiều thành phần có khả năng lỗi cùng tăng lên.

Một cách nhận diện là so sánh:

- Xác suất B lỗi trong điều kiện bình thường: P(B).
- Xác suất B lỗi khi A đã lỗi: P(B | A).

Nếu P(B | A) lớn hơn P(B), mô hình độc lập không phù hợp với dữ liệu hoặc điều kiện đang xét. Điều này chưa tự chứng minh nguyên nhân chung; có thể A trực tiếp làm B lỗi, hoặc cả hai cùng chịu tác động từ một yếu tố thứ ba.

### 3.1. Những nguồn tạo ra tương quan

**Tải và quá tải dây chuyền**

Một instance bị dừng khiến traffic dồn sang instance còn lại. Instance còn lại tăng CPU, memory, connection pool và queue depth, rồi cũng mất khả năng phục vụ. Lỗi thứ hai được kích hoạt bởi sự cố đầu tiên thông qua cơ chế chuyển tải.

**Dependency dùng chung**

Nhiều service có thể cùng phụ thuộc vào database, DNS, identity provider, message broker hoặc API bên ngoài. Khi dependency chậm, nhiều service cùng tăng latency hoặc timeout. Sự kiện có thể bắt đầu ở một dependency rồi lan đến nhiều thành phần.

**Tài nguyên và giới hạn dùng chung**

Các workload tách process nhưng vẫn chia sẻ CPU, memory, disk I/O, connection limit hoặc network bandwidth. Một workload tiêu thụ quá mức có thể làm workload khác suy giảm.

**Thay đổi phần mềm và cấu hình**

Một bản phát hành có lỗi, một feature flag bật sai hoặc một cấu hình timeout không phù hợp có thể tác động đến nhiều instance cùng lúc. Tách máy chủ không bảo vệ được trước một lỗi logic giống nhau.

**Hiệu ứng dây chuyền (cascading failure)**

Một thành phần chậm khiến request tích tụ. Client hoặc worker retry làm tăng tải. Queue tăng, thread pool cạn, dependency bị quá tải và các service phụ thuộc tiếp tục timeout. Một lỗi ban đầu tạo ra chuỗi lỗi có liên hệ.

### 3.2. Phân biệt tương quan thống kê và quan hệ nhân quả

Hai dịch vụ cùng lỗi trong một khoảng thời gian không đủ để kết luận dịch vụ này gây ra lỗi của dịch vụ kia. Có thể cả hai cùng bị ảnh hưởng bởi mất điện, lỗi DNS hoặc một thay đổi chung.

Để phân tích, cần kết hợp:

- timeline có timestamp đồng bộ;
- topology và dependency graph;
- metric theo từng failure domain;
- log và distributed trace có correlation ID;
- lịch triển khai, thay đổi cấu hình và thao tác vận hành;
- dữ liệu về tải, network, tài nguyên và trạng thái nền tảng.

Ví dụ: API đặt hàng và API tra cứu cùng tăng lỗi lúc 10:00. Trace cho thấy cả hai gọi identity provider và cùng timeout. Điều này hỗ trợ giả thuyết dependency chung gây ảnh hưởng, nhưng cần kiểm tra thêm trạng thái identity provider, network và các service khác trước khi kết luận nguyên nhân.

### 3.3. Kiểm thử lỗi tương quan

Kiểm thử cần tái hiện điều kiện làm tăng xác suất lỗi đồng thời. Một số kịch bản:

- Dừng một replica, sau đó quan sát replica còn lại dưới tải chuyển sang.
- Tăng độ trễ dependency dùng chung và đo ảnh hưởng trên các service phụ thuộc.
- Tạo backlog ở message broker rồi quan sát worker, database và API liên quan.
- Giới hạn network bandwidth hoặc connection pool trong môi trường thử nghiệm.
- Thực hiện một thay đổi cấu hình có phạm vi giới hạn để xác minh cơ chế canary, rollback và phân phối cấu hình.
- Kiểm tra retry đồng loạt sau khi dependency phục hồi để phát hiện retry storm.

Không nên chỉ tiêm hai lỗi độc lập cùng lúc rồi gọi đó là kiểm thử tương quan. Một kịch bản tương quan cần có giả thuyết về mối quan hệ giữa các sự kiện, ví dụ lỗi A làm tăng tải lên B, hoặc dependency D khiến A và B cùng timeout.

## 4. Lỗi do nguyên nhân chung (common-cause failures)

Lỗi do nguyên nhân chung (CCF) xảy ra khi một nguyên nhân hoặc sự kiện chung làm hỏng nhiều thành phần dự phòng. Đây là rủi ro đặc biệt quan trọng vì nó có thể vô hiệu hóa nhiều lớp redundancy cùng lúc.

Ví dụ:

- Mất điện hoặc sự cố làm mát ảnh hưởng nhiều máy chủ trong cùng cơ sở.
- Lỗi switch, router hoặc tuyến mạng chung làm các node không thể liên lạc.
- Lỗi DNS, identity provider, certificate authority hoặc control plane làm nhiều service cùng không hoạt động.
- Secret hoặc chứng thư dùng chung hết hạn, bị thu hồi hoặc bị cấu hình sai.
- Một bản phát hành có lỗi được triển khai đồng loạt trên mọi replica.
- Một schema migration không tương thích làm nhiều phiên bản ứng dụng cùng lỗi.
- Một thao tác vận hành xóa hoặc sửa nhầm tài nguyên dùng chung.
- Một lỗi bảo mật hoặc quyền truy cập làm mất khả năng sử dụng chung một kho dữ liệu.
- Một sự cố vùng cloud hoặc nhà cung cấp tác động đến nhiều thành phần cùng khu vực.

### 4.1. Common cause và common mode

Hai thuật ngữ thường được dùng gần nhau:

- **Common-cause failure** nhấn mạnh nguyên nhân chung tạo ra nhiều lỗi.
- **Common-mode failure** nhấn mạnh nhiều thành phần hỏng theo cùng một kiểu hoặc cùng một cơ chế.

Một nguyên nhân chung có thể làm các thành phần hỏng theo cùng một mode. Ví dụ, một bản phát hành có lỗi khiến mọi replica cùng crash. Tuy nhiên, các thành phần cũng có thể cùng biểu hiện một mode lỗi do nhiều nguyên nhân riêng biệt. Khi phân tích, nên ghi riêng nguyên nhân được xác định, failure mode quan sát được và phạm vi thành phần bị ảnh hưởng.

### 4.2. Vì sao redundancy không đủ chống CCF?

Hai bản sao ứng dụng ở hai máy chủ có thể bảo vệ trước lỗi một máy chủ. Nhưng nếu cả hai cùng nằm trong một availability zone, một sự cố cấp zone có thể làm cả hai mất khả năng phục vụ.

Hai database replica ở hai vùng có thể vẫn cùng dùng một hệ thống quản lý khóa duy nhất. Nếu key không thể truy cập, dữ liệu mã hóa không đọc được dù bản sao database còn nguyên.

Hai cụm ứng dụng có thể chạy khác phiên bản nhưng cùng dùng DNS hoặc identity provider. Khi dependency đó lỗi, sự khác biệt phiên bản không giúp duy trì chức năng.

Vì vậy, cần thiết kế **failure-domain isolation (cô lập miền lỗi)**: tách các thành phần dự phòng khỏi những điểm có thể cùng bị tác động, trong phạm vi rủi ro và chi phí cho phép. Việc tách có thể áp dụng cho vùng, nguồn điện, mạng, tài khoản quản trị, control plane, dependency, dữ liệu, quy trình triển khai và quyền vận hành.

### 4.3. Mô hình xác suất đơn giản có thành phần nguyên nhân chung

Giả sử hai instance có xác suất lỗi độc lập là p trong một cửa sổ quan sát, nếu không có sự kiện nguyên nhân chung. Gọi q là xác suất xảy ra sự kiện common-cause làm cả hai instance không thể phục vụ trong cùng cửa sổ đó.

Trong mô hình minh họa đơn giản, xác suất hệ thống mất cả hai là:

**P(system down) = q + (1 − q) × p²**

Công thức này giả định:

- sự kiện common-cause có thể làm cả hai instance mất chức năng;
- nếu không có common-cause, hai lỗi riêng lẻ độc lập;
- p được hiểu là xác suất lỗi riêng của mỗi instance trong điều kiện không có common-cause;
- cùng một cửa sổ thời gian và định nghĩa hệ thống down được dùng cho mọi xác suất.

Ví dụ, p = 0,01 và q = 0,005:

- Nếu bỏ qua common-cause, p² = 0,0001, tương đương 0,01%.
- Khi thêm q, xác suất mất dịch vụ theo mô hình là 0,005 + 0,995 × 0,0001 = 0,0050995, tương đương khoảng 0,51%.

Trong ví dụ này, thành phần nguyên nhân chung làm rủi ro lớn hơn nhiều so với ước tính chỉ dựa trên độc lập. Các giá trị chỉ minh họa tác động của giả định; không nên lấy q từ cảm tính hoặc dùng công thức này như mô hình đầy đủ cho một hệ thống phức tạp.

### 4.4. Beta-factor model trong phân tích CCF

Trong phân tích độ tin cậy của các hệ thống có nhiều thành phần dự phòng, một cách mô hình hóa phổ biến là beta-factor model. Tham số β biểu diễn phần tỷ lệ lỗi của một thành phần được quy cho các nguyên nhân chung trong mô hình đã chọn.

Một cách diễn giải trực quan:

- Phần (1 − β) của tần suất lỗi được mô hình hóa như lỗi riêng của từng thành phần.
- Phần β được mô hình hóa như thành phần lỗi có thể ảnh hưởng đồng thời đến các thành phần dự phòng.

Beta-factor là giả định mô hình hóa, không phải một hằng số phổ quát. Giá trị β phụ thuộc vào loại hệ thống, mức tách biệt, dữ liệu lịch sử, quy trình vận hành và phạm vi failure mode. Với hệ thống phần mềm, cần cẩn thận vì lỗi thiết kế, bản phát hành chung và dependency bên ngoài có thể không phù hợp với một mô hình phần cứng đơn giản. Nếu sử dụng beta-factor, phải nêu rõ cách ước lượng và giới hạn áp dụng.

## 5. Lập bản đồ failure domain và dependency

Trước khi chọn kịch bản kiểm thử, hãy lập danh sách các thành phần và các miền lỗi có thể ảnh hưởng đến chúng.

| Lớp | Ví dụ thành phần | Failure domain cần xem xét |
|---|---|---|
| Ứng dụng | Process, container, VM, worker | Process, host, node, image, bản phát hành |
| Hạ tầng | Compute, storage, power, cooling | Rack, zone, region, nhà cung cấp |
| Mạng | NIC, switch, router, firewall, DNS | Subnet, tuyến mạng, thiết bị chung, DNS zone |
| Dữ liệu | Database, replica, cache, object storage | Cluster, storage backend, replication link, schema |
| Nền tảng | Scheduler, orchestration, control plane | Control plane, API quản trị, admission policy |
| Bảo mật và danh tính | IAM, identity provider, KMS, secrets, certificates | Tài khoản, tenant, key, issuer, credential chung |
| Vận hành | CI/CD, config service, feature flag, automation | Pipeline, quyền quản trị, quy trình rollout, nguồn cấu hình |
| Bên ngoài | Payment gateway, SaaS, API đối tác | Nhà cung cấp, tuyến kết nối, quota, vùng dịch vụ |

Với mỗi thành phần, ghi:

- Thành phần phụ thuộc vào đâu để khởi động và phục vụ request?
- Thành phần nào phụ thuộc vào nó?
- Thành phần dự phòng có thực sự tách biệt không?
- Một thay đổi hoặc sự cố ở lớp nào có thể tác động đồng thời?
- Khi một miền lỗi mất, hệ thống còn đường phục vụ nào?
- Có cơ chế degraded mode, cache, queue, retry hoặc failover không?
- Dữ liệu sau khi chuyển đổi có thể đối soát và hội tụ không?

Dependency graph nên biểu diễn cả quan hệ dữ liệu và quan hệ điều khiển. Ví dụ, ứng dụng có thể đọc dữ liệu từ database replica nhưng vẫn cần control plane để nhận cấu hình hoặc identity provider để xác thực. Chỉ vẽ đường request chính có thể bỏ sót một dependency cần thiết để hệ thống vận hành.

## 6. Thiết kế ma trận kiểm thử theo mô hình lỗi

Một ma trận kiểm thử giúp tránh tập trung quá nhiều vào lỗi đơn lẻ ở process trong khi bỏ sót failure domain chung.

| Mô hình | Giả thuyết | Kịch bản kiểm thử | Bằng chứng chính |
|---|---|---|---|
| Độc lập | Một instance hỏng, instance khác tiếp tục phục vụ | Dừng một process hoặc node | SLI, traffic distribution, error rate, trạng thái instance |
| Độc lập theo vùng | Một vùng hỏng, vùng còn lại duy trì chức năng | Cô lập một vùng thử nghiệm theo kế hoạch | Failover time, latency, dữ liệu, RTO |
| Tương quan do tải | Mất một replica không làm replica còn lại quá tải | Dừng một replica khi tải đại diện đang chạy | CPU, memory, queue, latency, saturation |
| Tương quan do dependency | Dependency chậm không làm nhiều service cùng sụp đổ | Tiêm latency/timeout vào dependency giả lập | Trace, retry, circuit breaker, SLI của từng service |
| Tương quan do retry | Nhiều client retry không tạo đợt quá tải thứ hai | Mô phỏng lỗi tạm thời rồi phục hồi dependency | Retry rate, backoff, queue depth, recovery curve |
| Nguyên nhân chung do cấu hình | Cấu hình sai được chặn hoặc rollback trước khi ảnh hưởng toàn cụm | Phát hành cấu hình canary không hợp lệ trong môi trường thử | Phạm vi rollout, detection, rollback, số replica bị ảnh hưởng |
| Nguyên nhân chung do danh tính | Mất identity provider có degraded mode hoặc quy trình phục hồi phù hợp | Làm identity provider giả lập timeout | Tỷ lệ lỗi xác thực, cache/token behavior, SLI người dùng |
| Nguyên nhân chung do dữ liệu | Replica không cùng mất dữ liệu hoặc sai lệch khi một backend lỗi | Mô phỏng lỗi replication/storage có kiểm soát | Replication lag, transaction audit, reconciliation |
| Nguyên nhân chung do nền tảng | Mất control plane không làm data plane ngừng ngay nếu thiết kế cho phép | Kiểm tra tình huống control plane gián đoạn trên môi trường phù hợp | Khả năng tiếp tục phục vụ, cảnh báo, thao tác phục hồi |

Không phải mọi kịch bản đều cần chạy trên production. Những thử nghiệm có thể làm mất dữ liệu, ảnh hưởng vùng rộng hoặc làm gián đoạn khách hàng cần môi trường chuyên biệt, phê duyệt vận hành và giới hạn tác động rõ ràng. Bài học này tập trung vào cách mô hình hóa và xác minh; lựa chọn môi trường phải dựa trên mức rủi ro và quy trình của tổ chức.

## 7. Ví dụ: hai replica nhưng có dependency chung

Giả sử dịch vụ đặt hàng chạy hai replica ở hai node khác nhau. Cả hai cùng gọi một database và một identity provider. Thiết kế hiện tại giả định replica là dự phòng độc lập.

**Mô hình ban đầu**

- Replica A và B chạy trên hai node khác nhau.
- Cả hai node nằm trong cùng một zone.
- Cả hai replica dùng chung database cluster.
- Cả hai cần identity provider để xác thực request.
- Cấu hình timeout và secret được phân phối từ cùng một config service.

Nếu chỉ kiểm thử dừng replica A, replica B tiếp tục phục vụ và bài test đạt. Tuy nhiên, kết quả đó chỉ chứng minh khả năng chịu lỗi process hoặc node đơn lẻ trong điều kiện thử.

**Các giả thuyết cần kiểm tra thêm**

1. Nếu zone bị cô lập, replica B có còn đường mạng và tài nguyên để phục vụ không?
2. Nếu database chậm, hai replica có cùng timeout và retry gây quá tải không?
3. Nếu identity provider không phản hồi, request đã xác thực trước đó có được xử lý theo chính sách an toàn không?
4. Nếu secret chung hết hạn, cả hai replica có cùng mất kết nối không?
5. Nếu config service phát hành timeout quá ngắn, cơ chế canary có ngăn rollout đến toàn bộ replica không?
6. Nếu A dừng, B nhận toàn bộ traffic có vượt giới hạn tải và tiếp tục hoạt động ổn định không?

**Kết quả mong đợi**

- Một lỗi process hoặc node không làm mất toàn bộ chức năng.
- Dependency chậm được giới hạn bằng timeout, retry có backoff và circuit breaker phù hợp.
- Mất dependency chung được phát hiện và xử lý theo degraded mode đã định nghĩa.
- Cấu hình hoặc secret không hợp lệ không được phát tán không kiểm soát.
- Sau khi dependency phục hồi, backlog và request retry được xử lý mà không tạo quá tải mới.
- Dữ liệu đơn hàng và trạng thái thanh toán vẫn thỏa mãn invariant nghiệp vụ.

Kịch bản này cho thấy việc có hai replica chỉ giải quyết một phần mô hình lỗi. Đánh giá độ tin cậy phải xét toàn bộ dependency và failure domain của hành trình đặt hàng.

## 8. Quy trình thực hiện một bài kiểm thử failure model

Có thể triển khai theo các bước sau:

1. **Chọn chức năng quan trọng:** xác định hành trình người dùng, SLI/SLO và dữ liệu không được phép sai.
2. **Vẽ ranh giới hệ thống:** liệt kê service, node, vùng, dependency, control plane, data plane và nhà cung cấp ngoài.
3. **Xác định failure mode:** process crash, network partition, timeout, overload, cấu hình sai, lỗi dữ liệu, credential hết hạn hoặc dependency outage.
4. **Phân loại quan hệ lỗi:** giả định độc lập, tương quan hay nguyên nhân chung; ghi cơ sở và độ không chắc chắn của giả định.
5. **Đưa ra giả thuyết:** mô tả điều gì vẫn phải hoạt động, thành phần nào bị ảnh hưởng và điều kiện đạt có thể đo.
6. **Thiết lập baseline:** ghi tải, latency, error rate, queue, resource usage, trạng thái dữ liệu và topology.
7. **Tiêm một điều kiện lỗi có kiểm soát:** bắt đầu với phạm vi nhỏ, quan sát phản ứng và mở rộng chỉ khi điều kiện an toàn cho phép.
8. **Kiểm tra lan truyền:** xem thành phần dự phòng, dependency và các service liên quan có cùng suy giảm không.
9. **Khôi phục và đối soát:** loại bỏ lỗi, kiểm tra backlog, replication, dữ liệu và hành trình người dùng.
10. **Ghi bằng chứng và cập nhật mô hình:** đánh dấu giả thuyết đúng, sai hoặc chưa đủ dữ liệu; chuyển phát hiện thành thay đổi thiết kế, cảnh báo hoặc runbook.

Mỗi lần chạy nên có người chịu trách nhiệm, giới hạn phạm vi, điều kiện dừng và cách khôi phục. Đặc biệt, kịch bản common-cause có thể tác động nhiều thành phần cùng lúc; cần kiểm tra cơ chế rollback và đường liên lạc vận hành trước khi thực hiện.

## 9. Ví dụ đặc tả kịch bản kiểm thử

Ví dụ dưới đây kiểm tra giả thuyết rằng hai replica không cùng mất chức năng khi một dependency chung trở nên chậm. Dependency được mô phỏng trong môi trường thử nghiệm.

~~~yaml
scenario: shared-dependency-latency
objective: Verify replicas degrade safely when a shared dependency is slow
failure_model:
  type: correlated
  shared_dependency: identity-provider
hypothesis: >
  A timeout at the shared identity provider does not exhaust both
  application replicas or cause an uncontrolled retry storm.
preconditions:
  - Two application replicas are healthy
  - Identity provider is a test simulator
  - Baseline traffic and SLI are recorded
injection:
  target: identity-provider-simulator
  fault: latency-and-timeout
  duration: 3m
  scope: test-tenant
observations:
  - request_success_rate
  - authentication_error_rate
  - request_latency_p95
  - retry_rate
  - circuit_breaker_state
  - cpu_and_memory_per_replica
  - queue_depth
acceptance:
  - Retry attempts remain within the configured limit
  - Both replicas remain observable and recoverable
  - User-facing behavior follows the approved degraded-mode policy
  - No unauthorized request is accepted
  - Pending work completes or is safely reconciled after recovery
stop_conditions:
  - Error rate exceeds the test safety threshold
  - Both replicas become unhealthy
  - Test traffic affects unrelated tenants
recovery:
  - Remove injected latency and timeout
  - Verify identity provider health
  - Reconcile pending requests
  - Confirm both replicas and user journey are stable
evidence:
  - Metrics, logs, traces, timestamps, and test run identifier
~~~

Kịch bản này có mô hình lỗi tương quan vì hai replica dùng chung identity provider. Nó không chứng minh mọi nguyên nhân chung đều đã được kiểm tra. Các nguyên nhân chung khác như DNS, network, secret, control plane hoặc bản phát hành cần kịch bản riêng.

## 10. Đọc kết quả và cập nhật giả định

Sau khi chạy thử, hãy phân loại kết quả:

- **Giả thuyết được xác nhận:** hành vi quan sát phù hợp với mô hình và các tiêu chí đạt.
- **Giả thuyết bị bác bỏ:** thành phần dự phòng hoặc chức năng quan trọng bị ảnh hưởng ngoài dự kiến.
- **Chưa đủ bằng chứng:** phạm vi thử, dữ liệu hoặc khả năng quan sát chưa đủ để kết luận.

Nếu hai replica cùng lỗi sau khi dependency chung timeout, hãy xác định nguyên nhân trực tiếp: retry storm, thread pool cạn, token refresh đồng loạt, circuit breaker không hoạt động hay dependency làm nghẽn luồng xử lý. Đừng chỉ ghi “cả hai replica đều down”; cần nối timeline và trace để hiểu đường lan truyền.

Nếu một bài test đạt, hãy ghi chính xác giới hạn: loại lỗi, môi trường, tải, topology, thời gian, số lần lặp và dependency đã mô phỏng. Một bài test dừng process thành công không thể được dùng làm bằng chứng cho khả năng chống lỗi vùng hoặc common-cause do cấu hình.

Các phát hiện có thể dẫn đến cải tiến:

- đặt replica ở các failure domain khác nhau;
- loại bỏ dependency không cần thiết khỏi đường xử lý quan trọng;
- bổ sung timeout, retry budget, backoff, jitter và circuit breaker;
- triển khai cấu hình theo canary và có rollback;
- tách quyền quản trị hoặc nguồn secret quan trọng;
- bổ sung cache hoặc degraded mode có kiểm soát;
- cải thiện quan sát dependency và cảnh báo theo hành trình người dùng;
- diễn tập failover và phục hồi dữ liệu theo RTO/RPO.

## 11. Những nhầm lẫn thường gặp

- **Coi hai máy chủ là độc lập:** chúng có thể dùng chung rack, zone, mạng, DNS, database hoặc control plane.
- **Coi hai sự kiện cùng lúc là nguyên nhân chung:** cùng thời điểm chỉ cho thấy đồng xuất hiện; cần bằng chứng về nguyên nhân hoặc quan hệ phụ thuộc.
- **Coi tương quan là nhân quả:** P(B | A) tăng không tự chứng minh A gây ra B; có thể tồn tại yếu tố thứ ba.
- **Coi lỗi độc lập là không bao giờ xảy ra đồng thời:** hai lỗi độc lập vẫn có thể cùng xảy ra; độc lập nói về xác suất có điều kiện, không phải cấm đồng thời.
- **Chỉ kiểm thử lỗi process:** bỏ sót lỗi vùng, dependency, cấu hình, chứng thư, control plane và dữ liệu.
- **Chỉ tiêm lỗi riêng lẻ:** bỏ sót sự cố dây chuyền khi tải chuyển sang replica còn lại hoặc retry đồng loạt.
- **Cho rằng replica khác phiên bản luôn an toàn hơn:** khác phiên bản có thể giảm một số lỗi chung nhưng cũng tạo rủi ro tương thích, migration và vận hành.
- **Bỏ qua recovery:** hệ thống có thể tiếp tục phục vụ nhưng dữ liệu chưa nhất quán hoặc backlog không thể xử lý.
- **Khái quát kết quả quá mức:** một lần thử trong staging không chứng minh mọi failure domain production đều độc lập.

## 12. Checklist đánh giá mô hình lỗi

- [ ] Đã xác định hành trình người dùng và chức năng cần duy trì.
- [ ] Đã lập danh sách thành phần, dependency và failure domain.
- [ ] Đã phân biệt lỗi process, node, zone, region, dependency, cấu hình và vận hành.
- [ ] Giả định độc lập có cơ sở kiến trúc hoặc dữ liệu hỗ trợ.
- [ ] Đã xác định các cặp hoặc nhóm thành phần có thể lỗi tương quan.
- [ ] Đã liệt kê các nguyên nhân chung có thể làm mất nhiều replica.
- [ ] Đã xem xét shared network, storage, DNS, identity, secrets, control plane và deployment pipeline.
- [ ] Có kịch bản kiểm tra tải chuyển sang replica còn lại.
- [ ] Có kịch bản kiểm tra dependency chung và retry/cascading failure.
- [ ] Có điều kiện dừng, phạm vi ảnh hưởng và quy trình khôi phục.
- [ ] Đã quan sát SLI, metric, log, trace và trạng thái dữ liệu.
- [ ] Đã xác minh failover, consistency và hành trình người dùng sau khi lỗi kết thúc.
- [ ] Kết luận ghi rõ giả thuyết, bằng chứng, giới hạn và hành động cải tiến.

## 13. Ghi nhớ

Lỗi độc lập là giả định xác suất rằng việc một thành phần hỏng không làm thay đổi khả năng thành phần khác hỏng trong mô hình đã xác định. Lỗi tương quan cho thấy trạng thái lỗi của các thành phần có quan hệ thống kê hoặc phụ thuộc vận hành. Lỗi do nguyên nhân chung xảy ra khi một sự kiện hoặc nguyên nhân chung làm hỏng nhiều thành phần dự phòng.

Redundancy chỉ có giá trị khi các bản sao được bảo vệ trước những failure mode liên quan. Vì vậy, kiểm thử độ tin cậy cần đi xa hơn việc dừng một process: phải xem xét failure domain, dependency, tải sau failover, cấu hình, danh tính, mạng, control plane và dữ liệu. Mỗi kết luận cần gắn với giả thuyết, phạm vi thử và bằng chứng quan sát được.
