# Quản lý topology, workload và fault scenario bằng cấu hình có phiên bản

## Phạm vi bài học

Bài học thuộc module VALIDATION_TESTING_TYPE_RELIABILITY_TEST — kiểm thử độ tin cậy. Trọng tâm là mô tả môi trường, tải và lỗi bằng cấu hình có phiên bản để một bài kiểm thử có thể được xem xét, tái lập, chạy lại và đối chiếu giữa các lần phát hành.

Một bài kiểm thử độ tin cậy thường gồm nhiều thành phần: topology của cụm dịch vụ, phụ thuộc bên ngoài, dữ liệu thử, workload, chính sách fault injection, điều kiện phục hồi và tiêu chí đo lường. Nếu các thông tin này nằm rải rác trong lệnh shell, dashboard, biến môi trường hoặc thao tác thủ công, nhóm kiểm thử khó biết chính xác lần chạy đã dùng cấu hình nào. Khi kết quả khác nhau, họ cũng khó phân biệt thay đổi của phần mềm với thay đổi của môi trường.

Cấu hình có phiên bản biến những yếu tố đó thành đầu vào có thể kiểm tra và truy vết. Mỗi lần chạy cần liên kết được với phiên bản cấu hình, phiên bản workload, phiên bản kịch bản lỗi, image hoặc build của dịch vụ, dữ liệu nền và kết quả đo. Nhờ vậy, nhóm có thể kiểm tra SLI/SLO, chạy dài hạn, fault injection, failover và phục hồi sau sự cố theo cùng một quy trình.

Sau bài học, người học có thể:

- Mô hình hóa topology, quan hệ phụ thuộc và phạm vi tài nguyên được kiểm thử.
- Mô tả workload cùng tốc độ, phân bố, thời lượng và điều kiện dừng.
- Định nghĩa fault scenario có thứ tự, thời gian, phạm vi tác động và bước phục hồi rõ ràng.
- Quản lý thay đổi cấu hình bằng version, review, validation và lịch sử bất biến.
- Tạo một test run có thể tái lập và truy ngược tới toàn bộ đầu vào.
- Kiểm tra kết quả theo invariant, SLI/SLO, RTO/RPO và bằng chứng phục hồi.

## 1. Vì sao cần cấu hình có phiên bản?

Một kết quả kiểm thử chỉ có ý nghĩa khi biết chính xác điều kiện tạo ra nó. Ví dụ, hai lần chạy cùng một build có thể cho thời gian failover khác nhau vì lần đầu có ba replica, lần sau chỉ có hai; workload lần đầu tăng đều, lần sau tạo burst; hoặc fault lần đầu cắt một đường mạng, lần sau vô tình cắt cả đường quản trị.

Nếu cấu hình không được lưu cùng kết quả, báo cáo chỉ ghi “failover mất 18 giây” mà không thể trả lời các câu hỏi:

- Dịch vụ chạy trên topology nào và có bao nhiêu replica?
- Phiên bản cấu hình quorum, timeout và retry là gì?
- Workload có bao nhiêu client, tốc độ tăng ra sao và phân bố request thế nào?
- Fault bắt đầu khi nào, tác động vào node hoặc dependency nào, kéo dài bao lâu?
- Điều kiện phục hồi được đánh giá bằng health check hay bằng thao tác nghiệp vụ thành công?
- Dữ liệu nào đã được xác nhận trước sự cố và được đối soát sau phục hồi?
- Kết quả thuộc build, image, dataset và phiên bản kịch bản nào?

Cấu hình có phiên bản giúp mỗi lần chạy trở thành một phép thử có thể tái dựng. Nó cũng cho phép review thay đổi trước khi chạy, phát hiện cấu hình không hợp lệ sớm và so sánh kết quả giữa hai phiên bản một cách có căn cứ.

Một nguyên tắc thực tế: test run phải tham chiếu tới một snapshot cấu hình bất biến. Nếu file cấu hình được sửa sau khi chạy, kết quả cũ vẫn phải trỏ về nội dung cũ hoặc mã định danh nội dung của snapshot đó.

## 2. Ba lớp cấu hình chính

Nên tách cấu hình thành ba lớp có trách nhiệm rõ ràng.

### 2.1. Topology

Topology mô tả các thành phần và quan hệ giao tiếp trong môi trường thử nghiệm:

- Dịch vụ, node, replica, shard, zone hoặc region.
- Vai trò của từng thành phần: leader, follower, worker, consumer, gateway hoặc storage.
- Đường giao tiếp và dependency: database, cache, message broker, DNS, API đối tác.
- Giới hạn tài nguyên: CPU, memory, connection pool, quota hoặc dung lượng.
- Ranh giới lỗi: node, process, container, host, zone, network link hoặc dependency.
- Chính sách khôi phục: restart, reschedule, rejoin, rebuild replica hoặc restore dữ liệu.

Topology nên chỉ rõ phạm vi mà fault injection được phép tác động. Ví dụ, “partition node A” chưa đủ cụ thể nếu không nói partition những link nào, chiều đi hay hai chiều, có giữ đường tới storage hay không và có làm mất kênh quản trị hay không.

### 2.2. Workload

Workload mô tả hành vi tạo tải và dữ liệu quan sát:

- Loại thao tác nghiệp vụ và tỷ trọng của từng loại.
- Số client hoặc worker đồng thời.
- Tốc độ request, ramp-up, ramp-down và burst.
- Phân bố payload, kích thước request/response và key truy cập.
- Thời lượng chạy, số vòng lặp và điều kiện kết thúc.
- Mẫu dữ liệu, seed sinh dữ liệu và cách tạo operation ID.
- Retry, timeout, think time và hành vi khi nhận lỗi.

Workload cần đại diện cho hành vi thực tế và có khả năng tái lập. Nếu workload sử dụng dữ liệu ngẫu nhiên, cần ghi seed và thuật toán sinh dữ liệu; nếu dùng trace đã thu thập, cần ghi mã phiên bản và quy tắc ẩn thông tin nhạy cảm.

### 2.3. Fault scenario

Fault scenario mô tả sự cố được tiêm vào môi trường:

- Loại fault: packet loss, delay, partition, process pause, process crash, dependency timeout, quota exhaustion hoặc storage slowdown.
- Đối tượng và phạm vi tác động.
- Điều kiện bắt đầu: thời gian tương đối, metric threshold hoặc trạng thái workload.
- Thời lượng, cường độ và hướng tác động.
- Thứ tự giữa các fault khi có nhiều bước.
- Điều kiện dừng và cách gỡ fault.
- Điều kiện phục hồi và tiêu chí pass/fail.

Fault scenario cần diễn đạt cả hành động gây lỗi và hành động kết thúc lỗi. Một kịch bản chỉ mô tả “làm mất kết nối” mà không có bước heal hoặc cleanup có thể để lại môi trường ở trạng thái không xác định, làm sai các lần chạy sau.

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Topology | Thành phần nào kết nối với thành phần nào? | 3 node consensus, 1 database, 1 broker |
| Workload | Hệ thống đang thực hiện việc gì và với cường độ nào? | 250 request/giây, 70% đọc, 30% ghi |
| Fault scenario | Lỗi nào được tạo, ở đâu và trong bao lâu? | Delay 300 ms trên link giữa leader và một follower trong 90 giây |

Ba lớp có thể được lưu trong các file riêng để dễ tái sử dụng, nhưng một test run phải khóa được chính xác phiên bản của cả ba.

## 3. Thiết kế cấu trúc cấu hình

Cấu trúc nên đủ rõ để con người review và máy có thể kiểm tra. Ví dụ thư mục cho một bộ kiểm thử:

    reliability-suite/
      suite.yml
      topology/
        consensus-three-node.yml
        dependency-chain.yml
      workload/
        steady-mixed-traffic.yml
        burst-and-recovery.yml
      faults/
        leader-network-partition.yml
        dependency-latency.yml
        storage-overload.yml
      schemas/
        suite.schema.json
        topology.schema.json
        workload.schema.json
        fault.schema.json
      baselines/
        service-slo.yml
      README.md

suite.yml là manifest liên kết các phần:

    apiVersion: reliability.test/v1
    kind: TestSuite
    metadata:
      name: consensus-failover-under-load
      version: 3.2.0
      owner: reliability-team
    spec:
      topology: topology/consensus-three-node.yml
      workload: workload/steady-mixed-traffic.yml
      faults:
        - faults/leader-network-partition.yml
      slo: baselines/service-slo.yml
      duration: 45m
      cleanupPolicy: always

Đây là ví dụ minh họa về cách tổ chức; tên trường và schema phải được chuẩn hóa theo runner thực tế. Không nên để một file trộn lẫn định nghĩa topology, thông số workload, credential, lệnh shell tùy ý và logic cleanup không được kiểm soát.

Một topology mẫu:

    apiVersion: reliability.test/v1
    kind: Topology
    metadata:
      name: consensus-three-node
      version: 2.1.0
    spec:
      nodes:
        - id: node-a
          role: voter
          zone: zone-a
          resources:
            cpu: 2
            memoryMiB: 4096
        - id: node-b
          role: voter
          zone: zone-b
          resources:
            cpu: 2
            memoryMiB: 4096
        - id: node-c
          role: voter
          zone: zone-c
          resources:
            cpu: 2
            memoryMiB: 4096
      services:
        - id: consensus
          replicas: 3
          members: [node-a, node-b, node-c]
        - id: database
          replicas: 1
          durable: true
      links:
        - from: consensus
          to: database
          protocol: tcp
          purpose: commit

Topology cần thể hiện dependency thực tế. Nếu gateway, worker và database có đường giao tiếp khác nhau, mô hình phải biểu diễn đủ các đường đó để kịch bản fault không vô tình bỏ qua một đường ghi.

## 4. Quy tắc versioning và quản lý thay đổi

### 4.1. Version của cấu hình

Mỗi cấu hình nên có định danh và version. Có thể dùng semantic versioning nếu nhóm định nghĩa rõ ý nghĩa:

- Major: thay đổi không tương thích với schema hoặc cách diễn giải trước đó.
- Minor: thêm khả năng hoặc trường tùy chọn mà runner cũ có thể bỏ qua an toàn.
- Patch: sửa mô tả hoặc giá trị không làm thay đổi ý nghĩa cấu hình theo chính sách của nhóm.

Không nên tăng version một cách máy móc. Thay đổi số replica, cách phân vùng mạng, tốc độ tải hoặc timeout có thể làm kết quả kiểm thử khác đáng kể; chúng phải tạo một phiên bản cấu hình mới có thể truy vết.

Ngoài version do con người đặt, nên tính content digest của nội dung chuẩn hóa. Digest giúp phát hiện trường hợp cùng version nhưng file đã bị sửa. Nếu dùng nhiều file, manifest cần khóa digest của từng file thành phần hoặc digest của một gói đã đóng dấu.

### 4.2. Cấu hình bất biến cho mỗi lần chạy

Khi runner tạo test run, nó nên:

1. Resolve manifest và mọi tham chiếu.
2. Kiểm tra version và schema.
3. Lưu snapshot nội dung đã resolve.
4. Tính digest cho snapshot và các artifact liên quan.
5. Tạo run ID duy nhất.
6. Chỉ chạy dựa trên snapshot đó.
7. Gắn run ID và digest vào log, metric, trace và báo cáo.

Không nên tải lại nhánh cấu hình “latest” giữa lúc chạy. Nếu file thay đổi trong khi test đang thực thi, các bước đầu và cuối có thể dùng hai bộ thông số khác nhau mà không có dấu vết.

### 4.3. Review và phê duyệt thay đổi

Một thay đổi cấu hình có thể nguy hiểm tương tự thay đổi code. Quy trình review nên kiểm tra:

- Phạm vi tài nguyên và môi trường chịu tác động.
- Fault có thể làm mất kết nối quản trị hoặc phá hủy dữ liệu hay không.
- Workload có vượt giới hạn tài nguyên và quota được cấp không.
- Thời lượng và điều kiện dừng có hợp lý không.
- Cleanup có thể chạy ngay cả khi runner bị lỗi giữa chừng không.
- Thay đổi có làm sai baseline SLI/SLO hoặc cách đo RTO/RPO không.
- Kết quả có còn so sánh được với baseline cũ hay cần tạo baseline mới.

Mỗi thay đổi nên có người chịu trách nhiệm, lý do, review và lịch sử commit. Cấu hình đã dùng trong báo cáo phải được lưu theo commit hoặc artifact ID bất biến.

## 5. Schema validation và kiểm tra ngữ nghĩa

Kiểm tra cú pháp YAML/JSON chỉ xác nhận file có thể parse. Nó không chứng minh cấu hình hợp lệ về mặt vận hành.

Nên có ít nhất ba tầng validation:

**Tầng cú pháp:** file parse được, kiểu dữ liệu đúng, không có khóa trùng hoặc cấu trúc sai.

**Tầng schema:** trường bắt buộc có mặt; enum, kiểu, giới hạn và cấu trúc tham chiếu đúng. Ví dụ duration phải dương, replicas phải là số nguyên dương, fault type phải thuộc tập runner hỗ trợ.

**Tầng ngữ nghĩa:** các giá trị có hợp lý khi kết hợp với nhau. Ví dụ:

- Fault target phải tồn tại trong topology.
- Một partition phải tham chiếu tới link hoặc nhóm node hợp lệ.
- Workload phải nhắm tới service có endpoint trong topology.
- Tổng số client và tốc độ tải không vượt giới hạn được khai báo.
- Thời lượng fault không vượt thời lượng test.
- Điều kiện heal phải tồn tại và có thể thực thi.
- SLO phải có đơn vị, cửa sổ đo và điều kiện tính rõ ràng.
- RTO/RPO phải có mốc bắt đầu, mốc kết thúc và nguồn dữ liệu đo.

Ví dụ một lỗi validation có thể chỉ ra rõ đường dẫn trường:

    ERROR faults[0].target:
      target "node-z" does not exist in topology.nodes
    ERROR faults[0].duration:
      20m exceeds suite.maxFaultDuration of 10m
    ERROR workload.rate:
      1200 requests/second exceeds declared test quota of 800

Thông báo lỗi nên giúp người viết tìm đúng trường và hiểu cách sửa. Runner không nên tự âm thầm thay giá trị lỗi bằng mặc định, vì điều đó làm kết quả không còn tương ứng với cấu hình đã review.

## 6. Mô tả workload có thể tái lập

Workload nên phân biệt tải ổn định, tải tăng dần, burst, soak và tải phục hồi. Mỗi loại trả lời một câu hỏi khác nhau.

- **Steady load:** hệ thống có giữ SLI/SLO trong điều kiện tải ổn định không?
- **Ramp load:** năng lực tăng tải và ngưỡng bão hòa nằm ở đâu?
- **Burst:** hệ thống phản ứng ra sao khi lượng yêu cầu tăng đột ngột?
- **Soak/long-running:** có rò rỉ tài nguyên, backlog tăng dần hoặc suy giảm theo thời gian không?
- **Recovery load:** sau failover, hệ thống có xử lý backlog và trở về trạng thái ổn định không?

Một workload cần khai báo tối thiểu:

- Số client đồng thời hoặc mô hình arrival rate.
- Tỷ lệ thao tác đọc/ghi và phân bố loại request.
- Thời gian ramp-up, steady, burst và ramp-down.
- Payload size, key distribution và data set.
- Timeout, retry và backoff.
- Seed hoặc trace version để tái lập dữ liệu.
- Điều kiện dừng khi lỗi hoặc khi vượt ngưỡng an toàn.

Ví dụ workload hỗn hợp:

    apiVersion: reliability.test/v1
    kind: Workload
    metadata:
      name: steady-mixed-traffic
      version: 1.4.0
    spec:
      target: order-api
      arrivalRate:
        unit: requestsPerSecond
        phases:
          - duration: 5m
            rate: 50
          - duration: 30m
            rate: 250
          - duration: 5m
            rate: 50
      mix:
        - operation: read
          weight: 70
        - operation: write
          weight: 30
      data:
        dataset: orders-small-v5
        seed: 48152
      client:
        timeout: 2s
        retry:
          maxAttempts: 2
          backoff: exponential

Nếu runner dùng mô hình virtual users thay vì arrival rate, hãy khai báo rõ số user, think time và cách phân phối. Không so sánh trực tiếp kết quả của hai mô hình tải nếu chưa quy đổi và giải thích khác biệt.

Workload cho bài kiểm thử phục hồi cần giữ lại operation ID và trạng thái từng thao tác. Điều này cho phép phân biệt request đã được gửi, đã được xác nhận, timeout nhưng có thể đã commit và request bị từ chối. Dữ liệu đó là đầu vào cho đối soát consistency và RPO.

## 7. Mô tả fault scenario theo cấu trúc

Một fault scenario tốt có các thành phần:

1. Preconditions: topology và trạng thái cần có trước khi bắt đầu.
2. Trigger: điều kiện kích hoạt fault.
3. Target: thành phần, link hoặc dependency chịu tác động.
4. Action: loại lỗi và tham số cường độ.
5. Duration: thời gian áp dụng hoặc điều kiện kết thúc.
6. Observation: metric/log/trace cần theo dõi.
7. Recovery: cách heal fault và khôi phục thành phần.
8. Assertions: invariant và SLO phải được giữ.
9. Cleanup: hành động dọn dẹp dù test pass, fail hay runner bị gián đoạn.

Ví dụ kịch bản partition leader:

    apiVersion: reliability.test/v1
    kind: FaultScenario
    metadata:
      name: leader-network-partition
      version: 2.0.0
    spec:
      preconditions:
        leaderCount: 1
        workloadState: steady
      target:
        component: node-a
        links:
          - node-a-to-node-b
          - node-a-to-node-c
      action:
        type: networkPartition
        direction: bidirectional
      trigger:
        after: 10m
      duration: 90s
      recovery:
        action: healPartition
        verify:
          - nodeRejoined
          - replicationCaughtUp
      assertions:
        - noStaleWriteAccepted
        - acknowledgedWritesPreserved
        - rtoWithinObjective

Kịch bản phải mô tả rõ các link bị cắt. Nếu mục tiêu là mô phỏng leader bị tách khỏi quorum nhưng vẫn còn đường tới storage, cấu hình phải giữ đường storage đó. Nếu fault vô tình cắt cả đường storage, test sẽ không kiểm tra được việc sink từ chối ghi từ leader cũ.

### 7.1. Fault đơn và fault kết hợp

Bắt đầu bằng fault đơn để xác định phản ứng cơ bản. Sau đó mới kết hợp nhiều fault theo thứ tự có chủ đích, ví dụ:

- Tăng latency dependency rồi mới làm failover.
- Tạo burst workload khi một replica bị restart.
- Partition leader, bầu leader mới, sau đó làm chậm storage trong lúc node cũ tái gia nhập.
- Tạo backlog ở broker rồi phục hồi consumer với tải nền vẫn tiếp tục.

Mỗi fault bổ sung phải có giả thuyết và invariant riêng. Không nên thêm nhiều fault đồng thời chỉ để làm kịch bản “khó hơn”, vì kết quả sẽ khó quy nguyên nhân và tái lập.

### 7.2. Điều kiện trigger và thời gian

Trigger có thể dựa trên thời gian tương đối, trạng thái dịch vụ hoặc metric. Trigger theo trạng thái giúp kịch bản ít phụ thuộc vào thời gian khởi động cố định, nhưng điều kiện phải có timeout để tránh đợi vô hạn.

Ví dụ: chỉ partition leader sau khi workload đạt steady state và p95 latency nằm trong baseline trong ít nhất hai phút. Nếu điều kiện không đạt trong thời gian chờ, test phải dừng với lý do setup failure thay vì tiếp tục tiêm fault trong trạng thái không phù hợp.

## 8. An toàn khi thực thi fault injection

Fault injection có thể làm gián đoạn dịch vụ hoặc gây mất dữ liệu. Runner phải giới hạn phạm vi và có khả năng dừng khẩn cấp.

Các nguyên tắc cần đưa vào cấu hình và runner:

- Chỉ cho phép target thuộc môi trường test đã được khai báo.
- Kiểm tra nhãn môi trường và danh tính tài nguyên trước khi áp dụng fault.
- Giới hạn cường độ, thời lượng, số target và số fault đồng thời.
- Có deadline toàn cục cho test run.
- Có kill switch hoặc lệnh abort độc lập với hệ thống đang bị fault.
- Luôn thực thi cleanup trong finally/finalizer hoặc cơ chế tương đương.
- Lưu trạng thái fault đã áp dụng để có thể heal sau khi runner restart.
- Không đặt credential, token hoặc secret trực tiếp trong file cấu hình.
- Không cho phép trường command tùy ý chạy shell trên host nếu chưa có cơ chế kiểm soát.
- Ghi audit log cho người khởi chạy, run ID, target, thời điểm và hành động.

Nếu cleanup thất bại, run phải được đánh dấu là môi trường chưa sạch và chặn lần chạy tiếp theo trên cùng tài nguyên cho tới khi trạng thái được xác minh. Không nên coi cleanup failure là cảnh báo không ảnh hưởng.

## 9. Gắn cấu hình với SLI/SLO, RTO và RPO

Cấu hình phải mô tả không chỉ fault mà cả cách đánh giá kết quả. Mỗi assertion cần chỉ rõ metric, đơn vị, cửa sổ thời gian và ngưỡng.

Một baseline minh họa:

    apiVersion: reliability.test/v1
    kind: ReliabilityObjectives
    metadata:
      name: order-api-objectives
      version: 1.1.0
    spec:
      sli:
        availability:
          metric: successful_requests
          denominator: eligible_requests
          window: 5m
        latency:
          metric: request_duration
          percentile: 95
          unit: milliseconds
      slo:
        availability:
          minimum: 99.5
        latency:
          p95Maximum: 300
      recovery:
        rto:
          maximum: 120s
          start: faultInjected
          end: successfulBusinessProbe
        rpo:
          maximumLostAcknowledgedOperations: 0

Các con số chỉ minh họa cách biểu diễn, không phải ngưỡng khuyến nghị chung. Mục tiêu thực tế phải lấy từ SLO và hợp đồng phục hồi của hệ thống.

Định nghĩa điểm bắt đầu và kết thúc rất quan trọng. Ví dụ, RTO có thể bắt đầu lúc fault được tiêm và kết thúc khi thao tác nghiệp vụ hợp lệ đầu tiên thành công, nhưng một hệ thống có thể yêu cầu thêm điều kiện backlog giảm và replication ổn định. Nếu chỉ kết thúc tại lúc leader mới được bầu, phép đo sẽ bỏ qua phần phục hồi data plane.

Đối với RPO, cấu hình nên nêu cách nhận diện thao tác đã được xác nhận, ví dụ operation ID và commit record. Request timeout chưa chắc đã thất bại; nó có thể đã commit nhưng response bị mất. Vì vậy, phép đo phải đối chiếu ledger và trạng thái cuối thay vì chỉ đếm request có response.

Cần phân biệt ba loại assertion:

- Safety: không có stale write được chấp nhận, không có hai authority cùng commit, không mất dữ liệu đã xác nhận ngoài RPO.
- Liveness: leader mới được bầu, request hợp lệ trở lại, backlog được xử lý và node cũ tái gia nhập.
- Performance: latency, throughput và error rate đáp ứng ngưỡng SLO trong các cửa sổ đã định.

Một run chỉ đạt khi các assertion bắt buộc được đánh giá riêng. Availability đạt không thể bù cho một invariant consistency bị vi phạm.

## 10. Chạy dài hạn và kiểm thử độ ổn định

Cấu hình chạy dài hạn (soak) nên khai báo rõ:

- Thời lượng và tải nền.
- Chu kỳ tiêm lỗi và khoảng nghỉ giữa các chu kỳ.
- Số lần failover tối đa.
- Thời gian ổn định bắt buộc trước khi bắt đầu fault kế tiếp.
- Metric tích lũy: memory, file descriptor, connection, queue depth, replication lag.
- Quy tắc lưu mẫu dữ liệu và log.
- Điều kiện dừng khi có invariant bị vi phạm.

Ví dụ, một suite có thể chạy tải ổn định trong 6 giờ và tạo một fault nhỏ mỗi 30 phút. Sau mỗi fault, runner đợi service đáp ứng SLO, đối soát operation ID, xác minh replication lag và ghi lại token/term. Chu kỳ tiếp theo chỉ bắt đầu sau khi điều kiện phục hồi đã đạt.

Không nên chỉ lưu trung bình toàn bộ thời gian. Một hệ thống có thể có latency trung bình tốt nhưng backlog hoặc memory tăng đều. Hãy lưu chuỗi thời gian và phân vị theo từng giai đoạn: trước fault, trong fault, failover, recovery và steady state sau phục hồi.

Khi test dài hạn bị dừng, runner cần ghi rõ trạng thái cuối của từng fault, từng node và từng workload generator. Đây là điều kiện để lần chạy tiếp theo không vô tình kế thừa một môi trường bị lỗi.

## 11. CI: kiểm tra cấu hình trước khi chạy thử nghiệm

CI có thể kiểm tra cấu hình trước khi cấp tài nguyên hoặc tiêm fault. Một pipeline điển hình:

    1. Checkout commit chứa test suite.
    2. Parse manifest và resolve tham chiếu.
    3. Validate schema và ngữ nghĩa.
    4. Kiểm tra policy, quota, target và secret reference.
    5. Tính digest cho cấu hình đã resolve.
    6. Tạo môi trường tạm và kiểm tra topology.
    7. Chạy smoke test không có fault.
    8. Chạy workload baseline.
    9. Thực thi fault scenario.
    10. Heal fault và chạy recovery verification.
    11. Thu thập metric, log, trace và data reconciliation.
    12. Đánh giá assertion, tạo báo cáo và lưu artifact.
    13. Cleanup và xác minh môi trường sạch.

Nên phân biệt kiểm tra tĩnh với thực thi có chi phí. Parse, schema validation, policy và reference check có thể chạy ở mọi pull request. Các bài soak nhiều giờ hoặc fault injection nặng có thể chạy theo lịch, trên nhánh tích hợp hoặc trước release.

Kết quả CI nên lưu:

- Commit SHA của test suite.
- Digest của manifest, topology, workload, fault và objective.
- Build/image digest của dịch vụ.
- Phiên bản runner và plugin fault injector.
- Environment ID, topology thực tế sau khi provision và sai lệch so với cấu hình.
- Run ID, timestamp và người khởi chạy.
- Log, metric, trace, ledger và báo cáo assertion.
- Trạng thái cleanup.

Nếu một tham chiếu trỏ tới nhánh hoặc tag có thể di chuyển, CI phải resolve thành commit hoặc digest cố định trước khi chạy. Không để kết quả chỉ ghi “dùng bản mới nhất”.

## 12. Phát hiện configuration drift

Configuration drift là khác biệt giữa cấu hình mong muốn và môi trường thực tế. Drift có thể làm mất khả năng tái lập dù file cấu hình trong repository không đổi.

Ví dụ:

- Topology khai báo ba replica nhưng môi trường chỉ có hai.
- CPU limit khác với cấu hình được review.
- Network policy còn sót từ một lần chạy trước.
- Runner dùng phiên bản fault injector khác.
- Một dependency được trỏ sang endpoint mới.
- Timeout hoặc retry bị override bởi biến môi trường ngoài manifest.

Trước khi test, runner nên thu thập trạng thái thực tế và so sánh với cấu hình đã resolve. Mọi khác biệt phải được phân loại:

- **Blocking drift:** thay đổi ảnh hưởng tính hợp lệ của phép thử; không được chạy.
- **Allowed variance:** khác biệt được cho phép và có giới hạn rõ ràng, phải ghi vào metadata của run.
- **Informational drift:** không ảnh hưởng phép thử nhưng vẫn cần lưu để truy vết.

Không tự động “sửa cho giống” mà không ghi nhận. Nếu runner provision lại môi trường, phải lưu cả cấu hình mong muốn và kết quả thực tế sau provision.

## 13. Quản lý dữ liệu, secret và thông tin nhạy cảm

Cấu hình kiểm thử thường cần endpoint, credential reference, dataset và thông tin môi trường. Không nên lưu secret trực tiếp trong YAML hoặc commit.

Thay vào đó:

- Dùng tên secret reference hoặc workload identity.
- Cấp quyền tối thiểu cho runner và thu hồi sau run.
- Ghi phiên bản secret reference khi cần truy vết, nhưng không ghi giá trị secret.
- Ẩn token, header, dữ liệu cá nhân và payload nhạy cảm khỏi log.
- Dùng dataset tổng hợp hoặc đã được ẩn danh.
- Lưu seed và phiên bản dataset để tái lập mà không lưu thông tin cá nhân.
- Áp dụng retention policy cho trace, log và bản ghi có dữ liệu nhạy cảm.

Nếu dữ liệu bị thay đổi trong lúc chạy, phải ghi rõ chính sách reset, snapshot và cleanup. Test consistency cần phân biệt dữ liệu ban đầu, thao tác đã gửi, thao tác đã commit và trạng thái sau phục hồi.

## 14. Ví dụ hoàn chỉnh: dependency chậm trong khi tải ổn định

Mục tiêu: xác minh API vẫn bảo vệ SLO và phục hồi khi dependency phản hồi chậm.

**Topology**

- order-api có hai replica.
- order-api gọi inventory-service.
- inventory-service sử dụng database.
- Metrics và tracing được thu thập ở gateway, service và database.

**Workload**

- 200 request/giây trong 20 phút.
- 60% đọc trạng thái đơn hàng, 40% tạo hoặc cập nhật đơn.
- Mỗi thao tác ghi có operation ID.
- Client timeout là 2 giây; retry tối đa một lần với backoff.
- Dataset có seed cố định.

**Fault**

- Sau 5 phút tải ổn định, thêm 500 ms latency vào link order-api tới inventory-service.
- Giữ fault trong 2 phút.
- Sau đó gỡ latency và quan sát recovery trong ít nhất 5 phút.

**Assertions**

- p95 latency và error rate được đánh giá theo SLO.
- Không có operation ID tạo side effect trùng.
- Timeout không được tự coi là thao tác thất bại; phải đối soát trạng thái cuối.
- Backlog hoặc request in-flight trở về mức nền sau khi heal.
- Metric và trace cho thấy thời điểm fault, thời điểm heal và thời điểm phục hồi.
- RTO được tính theo mốc đã khai báo; RPO được kiểm tra từ ledger thao tác đã xác nhận.

**Bằng chứng**

- Manifest và digest của ba lớp cấu hình.
- Run ID và build digest của order-api.
- Timeline fault injection.
- Metric latency, throughput, error rate và dependency timeout.
- Trace của request thành công, timeout và retry.
- Ledger operation ID trước và sau recovery.
- Báo cáo đối chiếu SLI/SLO và RTO/RPO.

Nếu lỗi chỉ làm tăng latency nhưng không tạo timeout, đó vẫn là kết quả hợp lệ để đánh giá degradation. Nếu runner không chứng minh được fault đã được áp dụng lên đúng link, lần chạy phải được đánh dấu invalid thay vì kết luận service đã vượt qua fault.

## 15. Đọc và so sánh kết quả giữa các phiên bản

Khi so sánh hai lần chạy, cần khóa hoặc ghi nhận mọi yếu tố có thể làm kết quả thay đổi:

| Yếu tố | Bằng chứng cần giữ |
|---|---|
| Service build | Commit SHA và image digest |
| Test suite | Commit SHA và manifest digest |
| Topology | Version, digest và topology thực tế |
| Workload | Version, digest, seed hoặc trace ID |
| Fault scenario | Version, digest và timeline thực thi |
| Objectives | Version và ngưỡng SLI/SLO, RTO/RPO |
| Runner | Version, plugin và cấu hình runner |
| Environment | Region/zone, quota, tài nguyên và drift |
| Dataset | Version, seed, snapshot hoặc data fixture |
| Result | Run ID, metric, trace, ledger và assertion |

Nếu topology hoặc workload thay đổi giữa hai lần chạy, báo cáo phải chỉ ra thay đổi đó. Không nên quy mọi khác biệt cho build của dịch vụ. Khi cần đánh giá tác động của một thay đổi, chỉ thay một yếu tố chính trong từng phép so sánh hoặc thiết kế nhóm thử nghiệm đủ để cô lập nguyên nhân.

## 16. Lỗi thường gặp

- **Dùng cấu hình latest:** kết quả có thể không tái lập vì tham chiếu thay đổi giữa các lần chạy.
- **Chỉ kiểm tra cú pháp:** file parse được nhưng target không tồn tại hoặc fault không thể cleanup.
- **Không khóa dependency:** cùng manifest nhưng runner hoặc fault injector khác nhau làm hành vi thay đổi.
- **Trộn secret vào YAML:** dễ lộ credential qua repository, log và artifact.
- **Không ghi seed hoặc dataset version:** dữ liệu đầu vào thay đổi giữa các lần chạy.
- **Không mô tả đường giao tiếp:** fault có thể tác động sai link hoặc bỏ qua đường ghi.
- **Thiếu heal và cleanup:** môi trường còn fault sau khi run kết thúc.
- **Dùng trigger chỉ theo thời gian:** fault có thể xảy ra trước khi workload đạt trạng thái mong muốn.
- **Không kiểm tra drift:** môi trường thực tế khác topology đã review.
- **Chỉ đo health endpoint:** service có thể healthy nhưng thao tác nghiệp vụ chưa phục hồi.
- **Không giữ ledger operation ID:** không thể xác minh ghi đã xác nhận, retry và RPO.
- **Gộp safety với performance:** latency đạt SLO không chứng minh consistency đúng.
- **Không lưu cấu hình thực thi:** file nguồn không phản ánh override hoặc giá trị được runner resolve.

## 17. Checklist triển khai

**Trước khi chạy**

- [ ] Manifest có version và owner.
- [ ] Topology mô tả đủ node, role, link và dependency.
- [ ] Workload có tốc độ, phân bố, thời lượng và dữ liệu tái lập.
- [ ] Fault scenario có precondition, target, action, duration, recovery và cleanup.
- [ ] Schema và semantic validation đã PASS.
- [ ] Mọi tham chiếu đã resolve thành version/digest cố định.
- [ ] Secret được lấy qua reference an toàn.
- [ ] SLO, RTO và RPO có định nghĩa, đơn vị và mốc đo.
- [ ] Policy xác nhận target thuộc môi trường được phép kiểm thử.

**Trong khi chạy**

- [ ] Run ID và digest được gắn vào log, metric và trace.
- [ ] Runner ghi lại topology thực tế và configuration drift.
- [ ] Workload đạt đúng phase trước khi fault bắt đầu.
- [ ] Fault được áp dụng đúng target và đúng cường độ.
- [ ] Kill switch và deadline vẫn hoạt động.
- [ ] Operation ID và trạng thái commit được ghi nhận.
- [ ] Assertion safety, liveness và performance được đánh giá riêng.

**Sau khi chạy**

- [ ] Fault đã được heal.
- [ ] Cleanup hoàn tất và môi trường được xác minh sạch.
- [ ] Dữ liệu được đối soát theo operation ID.
- [ ] RTO/RPO được tính theo định nghĩa đã khóa.
- [ ] Artifact cấu hình, metric, trace và báo cáo được lưu.
- [ ] Kết quả có thể truy ngược tới build và toàn bộ phiên bản đầu vào.
- [ ] Mọi sai lệch hoặc giới hạn của phép thử được ghi rõ.

## 18. Mẫu báo cáo một test run

| Trường | Nội dung |
|---|---|
| Run ID | Mã duy nhất của lần chạy |
| Mục tiêu | Giả thuyết và invariant cần xác minh |
| Suite | Version, commit và digest |
| Topology | Version, digest, trạng thái thực tế và drift |
| Workload | Version, digest, seed, rate và thời lượng |
| Fault | Version, target, action, cường độ, thời điểm và thời lượng |
| Service build | Commit SHA và image digest |
| Runner | Version và plugin |
| Objectives | SLI/SLO, RTO/RPO và cách tính |
| Kết quả safety | Stale operation, consistency, acknowledged write và side effect |
| Kết quả liveness | Failover, recovery, rejoin và backlog |
| Kết quả performance | Latency, throughput, error rate và tài nguyên |
| Cleanup | PASS/FAIL và trạng thái môi trường |
| Bằng chứng | Log, metric, trace, ledger và artifact |
| Kết luận | PASS/FAIL/INVALID theo từng assertion |
| Hạn chế | Drift, điều kiện chưa mô phỏng hoặc dữ liệu thiếu |

Một run có thể INVALID nếu fault không được áp dụng đúng target, cấu hình bị thay đổi giữa chừng hoặc cleanup thất bại khiến trạng thái môi trường không xác định. Phân biệt INVALID với FAIL: FAIL nghĩa là phép thử hợp lệ và hệ thống không đạt assertion; INVALID nghĩa là không đủ cơ sở kết luận.

## Kết luận

Quản lý topology, workload và fault scenario bằng cấu hình có phiên bản giúp kiểm thử độ tin cậy trở thành quy trình có thể review, tái lập và truy vết. Topology xác định hệ thống cùng ranh giới lỗi; workload mô tả hành vi và cường độ; fault scenario định nghĩa sự cố, điều kiện kích hoạt và phục hồi. Manifest liên kết các thành phần này thành đầu vào bất biến cho mỗi test run.

Để kết quả có giá trị, cần validate cả cú pháp, schema và ngữ nghĩa; khóa mọi tham chiếu bằng version hoặc digest; phát hiện drift; bảo vệ secret; giới hạn phạm vi fault injection; và luôn xác minh cleanup. Mỗi run phải lưu build, cấu hình đã resolve, workload, fault timeline, SLI/SLO, operation ledger và bằng chứng RTO/RPO. Khi đó, nhóm có thể so sánh các lần chạy, điều tra thay đổi và chứng minh hệ thống giữ được tính nhất quán cũng như phục hồi theo mục tiêu đã công bố.
