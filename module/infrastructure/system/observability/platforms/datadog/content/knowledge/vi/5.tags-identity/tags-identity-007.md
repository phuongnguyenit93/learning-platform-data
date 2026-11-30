# Quy ước team, region, cluster và namespace

Khi số service và môi trường tăng, các tag nhận diện cơ bản cần được bổ sung bằng ngữ cảnh tổ chức và nơi triển khai. `team` giúp biết ai chịu trách nhiệm; `region` giúp định vị khu vực; `cluster` và `namespace` giúp tìm phạm vi chạy workload trên nền tảng điều phối.

Những chiều này được dùng trong dashboard, điều tra, định tuyến thông báo và báo cáo sử dụng. Chúng chỉ đáng tin khi mỗi khóa có một nghĩa rõ, giá trị được cấp từ nguồn phù hợp và dữ liệu được kiểm chứng sau khi đi vào Datadog.

Bài học đưa ra một bộ quy ước có thể điều chỉnh cho tổ chức. Với Kubernetes, Datadog thường cung cấp các tag như `kube_cluster_name` và `kube_namespace` trong những triển khai tương ứng. Cần dùng các khóa thực tế có trên dữ liệu, giữ đúng nghĩa thay vì tạo thêm bản sao tùy ý chỉ vì một tài liệu gọi chung là cluster hoặc namespace.

## 1. Bốn chiều trả lời bốn câu hỏi khác nhau

| Chiều | Câu hỏi chính | Ví dụ giá trị | Không nên dùng thay cho |
| --- | --- | --- | --- |
| Team | Nhóm nào chịu trách nhiệm theo quy ước đã chọn? | `checkout` | Tên một cá nhân hoặc toàn bộ danh sách người tham gia |
| Region | Nguồn dữ liệu/workload nằm ở khu vực nào? | `ap-southeast-1` | Môi trường, availability zone hoặc vị trí người dùng |
| Cluster | Workload thuộc cụm triển khai nào? | `commerce-prod-ap-southeast-1-01` | Tên service hoặc tên node |
| Namespace | Phạm vi namespace nào trong cluster? | `checkout` | Danh tính duy nhất trên toàn tổ chức |

Kết hợp với `service`, `env` và `version`, chúng tạo ngữ cảnh để hỏi: service nào, chạy ở môi trường nào, phiên bản nào, thuộc nhóm nào và nằm ở phạm vi tài nguyên nào.

```text
service:checkout-api
env:prod
version:release-42
team:checkout
region:ap-southeast-1
kube_cluster_name:commerce-prod-ap-southeast-1-01
kube_namespace:checkout
```

Đây là một bộ tag minh họa cho workload Kubernetes. Không phải mọi tín hiệu đều có đầy đủ các chiều này, và không phải nguồn nào cũng cần có chúng.

## 2. Xác định hợp đồng cho mỗi khóa

Một quy ước tag cần nhiều hơn danh sách tên khóa. Nên ghi lại:

1. Ý nghĩa chính xác của chiều.
2. Loại dữ liệu hoặc tài nguyên áp dụng.
3. Nguồn cấp giá trị chuẩn.
4. Tập giá trị hoặc quy tắc đặt tên.
5. Người quản lý và cách thay đổi.
6. Cách kiểm tra thiếu, sai hoặc mâu thuẫn.
7. Các đối tượng phụ thuộc như truy vấn, monitor hoặc báo cáo.

Ví dụ mô tả bằng tài liệu thiết kế:

```yaml
tag_contract:
  team:
    meaning: primary_operational_owner_of_workload
    source: service_catalog_or_deployment_metadata
    example: checkout
  region:
    meaning: deployment_region_of_observed_source
    source: trusted_platform_metadata
    example: ap-southeast-1
  cluster_dimension:
    datadog_key: kube_cluster_name
    meaning: kubernetes_cluster_identity
  namespace_dimension:
    datadog_key: kube_namespace
    meaning: namespace_of_observed_workload
```

Đây không phải schema cấu hình Agent. Nó diễn đạt ý định để các công cụ triển khai và nhóm liên quan cùng thực hiện.

### Một nghĩa cho mỗi khóa

Nếu `team` khi thì là nhóm phát triển, khi thì là nhóm trực, khi thì là đơn vị trả chi phí, báo cáo theo team sẽ khó diễn giải. Có thể cần các chiều riêng nếu tổ chức thực sự có nhiều vai trò khác nhau.

Tương tự, `region` không nên mang giá trị tên một trung tâm dữ liệu ở nguồn này nhưng mang mã nhóm khách hàng ở nguồn khác. Tên gần giống không làm hai khái niệm trở thành cùng một chiều.

## 3. Quy ước team: xác định đúng người chịu trách nhiệm

### 3.1. Chọn vai trò sở hữu chính

Một quy ước phổ biến cho dữ liệu ứng dụng là:

```text
team = nhóm chịu trách nhiệm vận hành chính của workload
```

Giá trị nên là định danh nhóm ổn định như `checkout` hoặc `platform-runtime`. Tránh dùng email cá nhân hoặc tên người đang trực trong tuần, vì người và lịch trực thay đổi nhanh hơn danh tính service.

Tag có thể hỗ trợ tìm nhóm nhưng không tự cập nhật lịch trực hoặc gửi thông báo. Đường định tuyến phải được cấu hình bằng cơ chế tương ứng.

### 3.2. Phân biệt chủ ứng dụng và chủ hạ tầng

Một node Kubernetes có thể phục vụ workload của nhiều nhóm. Gắn mọi dữ liệu node với `team:checkout` chỉ vì một Pod checkout đang chạy ở đó sẽ làm sai phạm vi.

Có thể dùng quy ước như:

| Nguồn | Ngữ cảnh sở hữu phù hợp |
| --- | --- |
| Log/span/metric của checkout | `team:checkout` khi nguồn xác định đúng workload |
| Dữ liệu quản trị node dùng chung | Một chiều như `infra_team:platform-runtime` nếu đó là nghĩa được chọn |
| Dữ liệu của nền tảng dùng chung | Chủ sở hữu nền tảng theo schema của tổ chức |

Không bắt buộc phải dùng đúng khóa `infra_team`; điều cần giữ là không trộn hai vai trò trong cùng một ý nghĩa không rõ ràng.

### 3.3. Nguồn cấp team

Nguồn chuẩn có thể là danh mục service, template triển khai hoặc metadata được nhóm quản lý. Ví dụ, Pod có label:

```yaml
example.com/team: checkout
```

Agent có thể ánh xạ label sang tag bằng khả năng được hỗ trợ. Label ở namespace hoặc trên một đối tượng khác cần cơ chế thu thập/ánh xạ phù hợp; nó không tự trở thành label của mọi Pod.

Nếu cùng một service được cấu hình bởi nhiều pipeline, các pipeline nên dùng cùng nguồn dữ liệu về chủ sở hữu. Tránh một nơi lấy tên nhóm hiện tại còn nơi khác giữ một giá trị cũ trong file tĩnh.

### 3.4. Khi thay đổi chủ sở hữu

Chuyển service từ nhóm này sang nhóm khác có thể ảnh hưởng:

- Nơi nhận thông báo.
- Dashboard và danh sách service theo team.
- Báo cáo sử dụng hoặc phân bổ chi phí.
- Quyền hoặc chính sách dùng team làm phạm vi khi được hỗ trợ.
- Tài liệu xử lý sự cố.

Ghi lại thời điểm hiệu lực và cách đọc dữ liệu lịch sử. Dữ liệu đã lưu có thể vẫn mang tag nhóm cũ. Không mặc định một thay đổi triển khai sẽ viết lại lịch sử.

## 4. Quy ước region: vị trí của nguồn được quan sát

### 4.1. Giữ nghĩa ở cấp triển khai

Với workload cloud, region thường có thể lấy từ metadata nhà cung cấp hoặc nền tảng. Ví dụ một giá trị có thể là `ap-southeast-1` theo quy ước của môi trường đó.

Nếu các nền tảng có cách đặt tên khác nhau, lưu thêm ngữ cảnh nhà cung cấp khi cần và xây quy tắc diễn giải rõ. Không tự rút ngắn nhiều region khác nhau thành một tên chung làm mất khả năng định vị.

### 4.2. Region khác availability zone

Một region có thể gồm nhiều zone. Nếu muốn điều tra sự cố ở cấp zone, dùng chiều phù hợp của nguồn dữ liệu thay vì đưa tên zone vào `region` ở một số service.

Nếu `region` có lúc là region, có lúc là zone, phân nhóm cùng một khóa sẽ trộn các cấp địa lý/hạ tầng khác nhau.

### 4.3. Region không phải nơi ở của người dùng

Một người dùng ở Việt Nam có thể gọi service chạy tại region khác. Dữ liệu địa lý của người dùng và vị trí triển khai trả lời hai câu hỏi riêng.

Tag `region` trong hợp đồng này mô tả nguồn quan sát, không mô tả quốc gia của người dùng. Nếu cần phân tích địa lý người dùng, thiết kế chiều riêng với dữ liệu và chính sách phù hợp.

### 4.4. Region của workload không phải Datadog site

Datadog site là phạm vi dịch vụ nhận và xử lý dữ liệu theo tài khoản. Tag region của nguồn không thay đổi điểm đến của Agent.

Một workload có `region:ap-southeast-1` không tự chứng minh dữ liệu quan sát được lưu ở một vị trí tương ứng. Điểm đến cần được xác định bằng cấu hình site và đường gửi thực tế.

### 4.5. Nguồn không có region rõ ràng

Một SaaS hoặc metric tổng hợp toàn hệ thống có thể không có region triển khai phù hợp để gán. Không đoán từ tên miền hoặc đặt một region ngẫu nhiên để đủ schema.

Có thể đánh dấu chiều không áp dụng theo hợp đồng, hoặc giữ thiếu có chủ đích cùng cách diễn giải rõ. Giá trị `global` chỉ phù hợp khi thực sự mô tả một phạm vi toàn cục đã được định nghĩa, không dùng thay cho “chưa biết”.

## 5. Quy ước cluster: định danh đủ rõ để không nhầm cụm

### 5.1. Tên cluster cần duy nhất trong phạm vi sử dụng

Hai cloud account có thể cùng đặt cluster tên `prod`. Khi dữ liệu vào một organization, tag cluster đó không đủ để phân biệt.

Có thể chọn một tên logic đủ rõ, ví dụ:

```text
commerce-prod-ap-southeast-1-01
commerce-prod-ap-southeast-2-01
commerce-staging-ap-southeast-1-01
```

Tên gợi ý product/phạm vi, môi trường và khu vực, nhưng các thành phần vẫn cần có tag riêng. Không buộc mọi truy vấn phải phân tích chuỗi tên cluster để lấy `env` hoặc region.

Một cách khác là dùng tên cluster cùng các tag account/provider/region để tạo định danh đầy đủ. Chọn cách nào cũng cần nhất quán và không làm người dùng nhầm hai nguồn thành một.

### 5.2. Dùng khóa thực tế của tích hợp

Trong nhiều triển khai Kubernetes với Datadog, chiều cluster được thể hiện qua `kube_cluster_name`. Cấu hình nền tảng hoặc Agent có cách khai báo tên cluster theo phương thức triển khai.

Một khóa cấu hình tên `cluster_name` và một tag đầu ra `kube_cluster_name` thuộc hai lớp khác nhau. Không suy ra tên tag chỉ bằng cách đọc tên tùy chọn cấu hình.

Nếu tổ chức có thêm tag `cluster` dùng chung cho nhiều loại nền tảng, cần định nghĩa quan hệ giữa nó và các tag tích hợp. Tránh tạo hai khóa cùng nghĩa nhưng có giá trị không đồng nhất.

### 5.3. Cluster không phải node hoặc service

Một cluster chứa nhiều node, namespace và service. Tên node không nên được đưa vào khóa cluster; tên service cũng không thay thế tên cluster.

Phân nhóm theo cluster giúp tìm miền triển khai bị ảnh hưởng. Sau đó có thể đi sâu theo namespace, node hoặc workload bằng các chiều tương ứng.

### 5.4. Khi tạo lại hoặc thay thế cluster

Cần quyết định tên đang mô tả một cụm logic lâu dài hay một lần hiện thực hóa tài nguyên. Nếu dùng lại cùng tên sau khi tạo lại cluster, lịch sử trước và sau có thể nằm trong cùng nhóm.

Điều đó có thể là chủ đích, nhưng phải giữ đủ mốc thay đổi và định danh tài nguyên để điều tra khi cần. Không tự thêm timestamp mới vào mọi tag metric mỗi lần khởi động chỉ để giải quyết lịch sử.

## 6. Quy ước namespace: luôn hiểu trong ngữ cảnh cluster

### 6.1. Namespace không duy nhất trên toàn fleet

Namespace `checkout` có thể tồn tại ở nhiều cluster. Vì vậy:

```text
kube_namespace:checkout
```

chưa đủ để xác định một phạm vi triển khai duy nhất. Kết hợp với `kube_cluster_name`, môi trường và region khi phù hợp.

Một truy vấn chỉ theo namespace có thể cố ý tổng hợp toàn fleet, nhưng không nên bị hiểu là đang xem một cluster duy nhất.

### 6.2. Namespace và service không có quan hệ một đối một

Một namespace có thể chứa nhiều service. Một service cũng có thể chạy ở nhiều namespace theo mô hình triển khai của tổ chức.

Không tự gán `service` bằng namespace cho mọi span hoặc log. Điều đó có thể gộp nhiều ứng dụng không cùng danh tính.

### 6.3. Namespace không tự xác định môi trường

Một namespace có tên `checkout-prod` gợi ý môi trường, nhưng cần giá trị `env` được cấp và kiểm chứng riêng. Với mô hình cluster tách theo môi trường, namespace có thể chỉ là `checkout` ở cả staging và production.

Không phụ thuộc vào quy tắc suy đoán từ tên namespace nếu có nguồn cấu hình đáng tin cậy hơn.

### 6.4. Namespace ngắn hạn

Preview hoặc bài kiểm thử có thể tạo nhiều namespace. Định danh namespace thực tế hữu ích để điều tra, nhưng nếu liên tục phát sinh giá trị mới, cần đánh giá tác động lên số nhóm dữ liệu và việc giữ ngữ cảnh.

Có thể bổ sung một chiều ổn định mô tả loại workload hoặc nhóm thử khi cần. Không thay namespace thực bằng một tên giả ở mọi dữ liệu chỉ để giảm số nhóm nếu điều đó làm mất khả năng xác định nguồn.

### 6.5. Tag namespace không thay chính sách truy cập Kubernetes

Namespace là phạm vi kỹ thuật của Kubernetes; tag `kube_namespace` là ngữ cảnh trong dữ liệu Datadog. Một bộ lọc theo tag không tự thực thi Kubernetes RBAC, cũng không tự giới hạn quyền truy vấn trong Datadog.

Nếu cần dùng tag trong một cơ chế quản lý phạm vi truy cập được hỗ trợ, phải xác nhận cơ chế thực thi và kiểm thử bằng danh tính phù hợp.

## 7. Áp dụng tag theo loại nguồn

Không bắt mọi nguồn phải có bốn chiều bằng cách gán giá trị đoán. Một bảng áp dụng có thể như sau:

| Nguồn | Team | Region | Cluster | Namespace |
| --- | --- | --- | --- | --- |
| Workload Kubernetes | Nhóm sở hữu workload | Region của triển khai nếu xác định được | Cluster nguồn | Namespace nguồn |
| Node Kubernetes | Chủ hạ tầng theo chiều đã định nghĩa | Region của node | Cluster nguồn | Không thuộc một namespace ứng dụng duy nhất |
| Database managed | Nhóm phụ trách dịch vụ/database | Region của tài nguyên | Không tự gán cluster Kubernetes của bên gọi | Không tự gán namespace của ứng dụng bên gọi |
| Ứng dụng trên VM | Nhóm sở hữu ứng dụng | Region hoặc vị trí theo hợp đồng | Chỉ có nếu thật sự thuộc một cluster được định nghĩa | Không áp dụng Kubernetes namespace |
| Metric tổng hợp nhiều region | Chủ sở hữu metric | Theo phạm vi metric, có thể không có một region đơn | Theo ý nghĩa dữ liệu | Theo ý nghĩa dữ liệu |

Bảng là một ví dụ về cách suy nghĩ. Tổ chức cần chọn khóa thực tế cùng quy tắc của mình, đặc biệt khi có nhiều loại cluster hoặc nền tảng.

### 7.1. Phân biệt thiếu với không áp dụng

Thiếu `kube_namespace` trên dữ liệu database managed có thể là bình thường. Thiếu cùng tag trên một log container Kubernetes cần được xem xét theo khả năng tuyến thu thập.

Báo cáo chất lượng nên tính trên tập dữ liệu thực sự cần có tag. Nếu mẫu số gồm mọi nguồn, tỷ lệ thiếu có thể tạo kết luận sai.

### 7.2. Giá trị unknown cần chính sách

Một sentinel như `unknown` giúp gom các trường hợp chưa xác định, nhưng không sửa được nguồn cấp metadata. Nếu dùng, cần có người xử lý và cách đo số lượng còn tồn tại.

Không âm thầm thay một môi trường chưa biết thành `prod` hoặc gán nhóm mặc định chỉ để báo cáo không còn ô trống. Dữ liệu trông đầy đủ nhưng sai nghĩa khó phát hiện hơn dữ liệu thiếu rõ ràng.

## 8. Nguồn cấp tag và đường truyền metadata

Một luồng điển hình:

```mermaid
flowchart LR
    P[Danh mục service và cấu hình nền tảng] --> W[Labels hoặc cấu hình workload]
    W --> A[Agent đọc metadata và nhận diện nguồn]
    A --> D[Tags trên dữ liệu trong Datadog]
    I[Instrumentation ứng dụng] --> D
    D --> Q[Truy vấn, dashboard, monitor và báo cáo]
```

### 8.1. Dùng nguồn đáng tin cậy cho từng chiều

- Team lấy từ nguồn quản lý sở hữu workload.
- Region lấy từ metadata nền tảng hoặc cấu hình đã xác nhận.
- Cluster lấy từ định danh cụm được cấu hình rõ ràng.
- Namespace lấy từ namespace thực tế của workload.

Không phải mọi đường dữ liệu đều tự làm giàu cùng tập tag. Agent cần liên hệ nguồn với workload; thư viện tracing có thể cần ngữ cảnh trực tiếp; log pipeline có thể thêm hoặc chuẩn hóa trường theo cấu hình.

### 8.2. Giữ một nguồn chuẩn cho cùng ý nghĩa

Nếu Agent gắn `team:platform` ở cấp dùng chung còn Pod gắn `team:checkout`, cần biết hai thông tin có cùng nghĩa hay không. Nếu là hai vai trò, dùng các chiều riêng rõ ràng; nếu là cùng một vai trò, sửa nguồn mâu thuẫn.

Tránh xử lý bằng cách đưa cả hai team vào mọi truy vấn. Cách đó che sự thiếu nhất quán và có thể làm sai phạm vi báo cáo hoặc chính sách.

## 9. Sử dụng các chiều trong điều tra

Giả sử một service checkout chậm ở production.

### Bước 1: giới hạn service và môi trường

Bắt đầu bằng danh tính ứng dụng cùng môi trường để tránh trộn với bài thử hoặc workload khác.

### Bước 2: so sánh theo region

Xem một region có khác các region còn lại không. Đối chiếu lưu lượng và tài nguyên được cấp, tránh chỉ so trung bình của nhóm có tải rất khác nhau.

### Bước 3: thu hẹp cluster

Nếu một region có nhiều cluster, phân nhóm tiếp để tìm cụm bị ảnh hưởng. Tên cluster cần đủ rõ để không gộp nhầm tài nguyên ở account khác.

### Bước 4: xác định namespace và workload

Trong cluster, kiểm tra namespace và các service liên quan. Nếu chỉ một namespace có vấn đề, tiếp tục xem thay đổi triển khai hoặc phụ thuộc của nhóm workload đó.

### Bước 5: tìm team chịu trách nhiệm

Dùng metadata sở hữu để xác định nhóm xử lý, rồi dùng traces và logs để đi sâu vào thao tác cụ thể. Tag chung tạo phạm vi; trace/span ID hợp lệ mới giúp nối chi tiết của cùng công việc.

Một ví dụ truy vấn gauge có thể là:

```text
avg:shop.queue.depth{env:prod,team:checkout} by {region}
```

Sau khi xác định region, có thể phân nhóm nguồn Kubernetes theo:

```text
avg:shop.queue.depth{env:prod,team:checkout,region:ap-southeast-1} by {kube_cluster_name,kube_namespace}
```

Các truy vấn giả định metric có những tag tương ứng và phép trung bình phù hợp mục tiêu. Với nhiều hàng đợi độc lập hoặc nguồn đo lặp, phải xem lại phép tổng hợp để tránh hiểu sai.

## 10. Dùng trong dashboard, monitor và báo cáo

### 10.1. Dashboard

Các biến team, region, cluster và namespace giúp chọn phạm vi. Cần biết widget nào dùng biến nào và mặc định có đang là “tất cả” hay không.

Một bộ chọn namespace chỉ hữu ích khi người xem vẫn biết cluster đang chọn. Nếu cho phép mọi cluster, phải trình bày rõ kết quả là tổng hợp trên nhiều phạm vi.

### 10.2. Monitor

Chia cảnh báo theo region hoặc cluster giúp xác định nơi ảnh hưởng. Chia quá sâu đến mọi namespace hoặc tài nguyên có thể tạo nhiều nhóm thông báo, trong khi gộp quá rộng có thể che một nhóm nhỏ nhưng quan trọng.

Chọn mức nhóm theo trách nhiệm xử lý và mức độ ảnh hưởng, rồi xác nhận hành vi khi tag thiếu hoặc nhóm không còn dữ liệu.

### 10.3. Định tuyến theo team

Tag team có thể hỗ trợ quy tắc định tuyến đã được cấu hình. Cần kiểm tra nguồn team và nơi nhận sau khi chuyển chủ sở hữu hoặc đổi tên nhóm.

Đừng coi việc tag đã xuất hiện là bằng chứng thông báo đã đến đúng người. Phép thử đầu cuối cần xác nhận cả điều kiện monitor và đường gửi thông báo.

### 10.4. Báo cáo sử dụng

Các chiều giúp chia khối lượng hoặc tài nguyên theo nhóm và nơi triển khai. Cần ghi rõ đại lượng đang báo cáo: số host, số chuỗi metric, khối lượng logs hoặc một dạng sử dụng khác.

Dữ liệu thiếu team hoặc region cần được thể hiện, không bỏ khỏi tổng mà không giải thích. Một báo cáo phân bổ chỉ đáng tin khi hiểu mức bao phủ của tag và phạm vi dữ liệu.

## 11. Quản lý chất lượng và cardinality

### 11.1. Những phép kiểm tra có giá trị

- Giá trị có nằm trong danh mục cho phép hoặc quy tắc tên không.
- Có nhiều cách viết cho cùng một team hoặc region không.
- Có cluster trùng tên ở các phạm vi cần phân biệt không.
- Namespace có được diễn giải cùng cluster không.
- Workload có team đúng với danh mục service không.
- Có các giá trị mâu thuẫn từ nhiều lớp cấu hình không.
- Những nguồn áp dụng có thiếu tag quan trọng không.
- Có chiều tăng số giá trị bất thường sau triển khai không.

### 11.2. Định nghĩa mẫu số rõ ràng

“Tỷ lệ nguồn có team” cần nói nguồn là service, tài nguyên hay bản ghi. Tỷ lệ theo số service khác tỷ lệ theo số log; một service có log rất nhiều có thể chi phối tỷ lệ theo bản ghi.

Chọn cách đo phù hợp mục tiêu và ghi rõ phạm vi. Nếu traces được lấy mẫu, một tỷ lệ tính từ tập trace được giữ không tự đại diện cho mọi request.

### 11.3. Kiểm soát cardinality

Team và region thường có tập giá trị tương đối ổn định. Cluster và namespace có thể tăng khi nền tảng mở rộng hoặc tạo môi trường ngắn hạn.

Theo dõi tổ hợp thực sự xuất hiện, tránh thêm mỗi ID phiên thử hoặc timestamp vào các chiều này. Không đổi tên cluster/namespace liên tục chỉ để mang thông tin đã có ở version hoặc sự kiện thay đổi.

Tối ưu cần giữ khả năng xác định nguồn. Việc bỏ mọi chiều triển khai có thể giảm số nhóm nhưng làm mất dữ liệu điều tra quan trọng.

## 12. Thay đổi quy ước mà không làm mất ngữ cảnh

Khi đổi tên team, khóa tag hoặc quy ước cluster:

1. Xác định nguồn cấp và đối tượng phụ thuộc.
2. Chọn thời điểm bắt đầu dùng chuẩn mới.
3. Thử ở một phạm vi nhỏ.
4. Xác nhận dữ liệu mới trên những tín hiệu quan trọng.
5. Cập nhật truy vấn, monitor, báo cáo và định tuyến liên quan.
6. Ghi cách đọc dữ liệu lịch sử còn theo chuẩn cũ.
7. Loại bỏ cấu hình chuyển tiếp khi đã đạt tiêu chí.

Nếu tạm thời phát cả dữ liệu theo tên cũ và mới, cần kiểm tra nguy cơ chuỗi hoặc nguồn trùng. Không cộng các series cũ/mới mà chưa biết chúng có đo cùng một công việc hay tài nguyên không.

Một thay đổi tag có thể ảnh hưởng chính sách truy cập nếu hệ thống đang dùng tag trong cơ chế hạn chế được hỗ trợ. Cần kiểm chứng bằng danh tính đại diện, gồm dữ liệu đúng phạm vi, ngoài phạm vi và thiếu tag.

## 13. Những lỗi quy ước thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Team là tên người | Khó duy trì khi đổi người hoặc lịch trực | Định danh nhóm ổn định và đường liên hệ riêng |
| Team của node được coi là team của mọi ứng dụng | Báo cáo và định tuyến sai | Phân biệt sở hữu hạ tầng với workload |
| Region chứa cả region lẫn zone | Phân nhóm không cùng cấp | Giữ hai chiều theo nghĩa riêng |
| Region được hiểu là Datadog site | Nhầm điểm đến dữ liệu | Xác nhận cấu hình gửi độc lập với tag nguồn |
| Cluster chỉ có tên `prod` ở nhiều account | Gộp nhầm tài nguyên | Tên đủ rõ hoặc bộ chiều định danh đầy đủ |
| Namespace được xem là duy nhất | Trộn nhiều cluster | Kết hợp với cluster và môi trường phù hợp |
| Namespace bị dùng làm service tự động | Gộp nhiều ứng dụng | Giữ ranh giới service theo ứng dụng/instrumentation |
| Tự điền giá trị để hết thiếu | Dữ liệu đầy nhưng sai nghĩa | Phân biệt không áp dụng, chưa biết và lỗi cấp tag |
| Sửa tag nhưng quên đối tượng phụ thuộc | Dashboard, monitor, báo cáo lệch | Có danh sách phụ thuộc và kế hoạch chuyển đổi |

## 14. Bài thực hành xây bộ quy ước

Chọn một hệ thống có ít nhất hai service và một phạm vi triển khai được phép quan sát.

1. Định nghĩa nghĩa của team, region, cluster và namespace trong hệ thống đó.
2. Ghi khóa Datadog thực tế cho từng chiều, gồm các tag tích hợp đang có.
3. Chọn nguồn cấp chuẩn và người quản lý cho từng giá trị.
4. Lập bảng áp dụng cho workload, node và một dịch vụ phụ thuộc.
5. Tìm một nguồn dữ liệu mới và xác nhận tag thực tế.
6. Viết truy vấn lọc theo service/env rồi phân nhóm theo region hoặc cluster/namespace.
7. Nêu một trường hợp tên trùng và cách phân biệt.
8. Kiểm tra một nguồn thiếu hoặc có giá trị mâu thuẫn, ghi cách xử lý.
9. Mô tả tác động khi team chuyển chủ sở hữu hoặc cluster được thay thế.
10. Chọn một phép đo chất lượng tag có mẫu số rõ ràng.

Bộ quy ước đạt yêu cầu khi người học xác định được ai chịu trách nhiệm và workload chạy ở đâu mà không phải đoán từ tên tài nguyên. Các chiều có nghĩa rõ, nguồn cấp ổn định và cách kiểm chứng thực tế giúp Datadog hỗ trợ điều tra cùng quản lý quy mô lớn hơn mà vẫn giữ ngữ cảnh chính xác.