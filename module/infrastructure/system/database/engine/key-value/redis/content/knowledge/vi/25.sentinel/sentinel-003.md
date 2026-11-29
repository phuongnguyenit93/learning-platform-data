# Quorum, đa số và điều kiện quyết định chuyển đổi trong Redis Sentinel

## 1. Bài toán: ba Sentinel nhưng chỉ còn hai nhìn thấy primary

Giả sử một ứng dụng Java dùng Redis để giữ phiên đăng nhập, bộ đếm, cache khóa học và một số trạng thái cần độ sẵn sàng cao. Redis triển khai dưới dạng **một primary và hai replica**, được giám sát bởi **ba tiến trình Sentinel** đặt trên các máy/vùng lỗi khác nhau.

~~~text
        +------------------------+
        | Ứng dụng Java          |
        | Sentinel-aware client  |
        +-----------+------------+
                    |
       hỏi primary hiện tại qua Sentinel
                    |
      +-------------+-------------+
      |             |             |
  Sentinel S1   Sentinel S2   Sentinel S3
      |             |             |
      +-------------+-------------+
                    |
            Redis primary P
             /            \
        replica R1       replica R2
~~~

Một lúc, mạng phân vùng: S1 và S2 không còn liên lạc được với P; S3 vẫn truy cập P. S1 và S2 có thể cùng kết luận P không khả dụng từ góc quan sát của chúng. Nhưng **điều đó có đủ để nâng R1 thành primary mới không?** Câu trả lời phụ thuộc nhiều điều kiện: `quorum` được cấu hình, số Sentinel được biết đến, phiếu bầu leader trong từng epoch, khả năng liên lạc giữa các Sentinel và sự tồn tại của replica đủ điều kiện.

Nếu chỉ nhớ “quorum = 2 tức hai Sentinel có thể tự đổi primary”, thiết kế sẽ dễ mắc lỗi khi tăng hệ thống lên năm Sentinel hoặc khi gặp phân vùng mạng.

Bài thuộc chương **Sentinel** của dịch vụ `DATABASE_ENGINE_KEY_VALUE_REDIS`. Nó liên hệ trực tiếp với replication, persistence, Redis Cluster, quản lý kết nối Java, dữ liệu String/Hash/Set/Sorted Set/Streams và rủi ro mất write khi chuyển đổi.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả vai trò của Sentinel và sự khác biệt giữa **primary/replica dữ liệu** với **Sentinel giám sát**.
2. Giải thích `SDOWN` (subjectively down) và `ODOWN` (objectively down).
3. Phân biệt **quorum phát hiện lỗi** với **đa số để bầu người điều phối failover**.
4. Tính số phiếu tối thiểu cho các ví dụ 1, 2, 3 và 5 Sentinel.
5. Hiểu vì sao `CKQUORUM` báo OK vẫn chưa bảo đảm failover chắc chắn thành công.
6. Mô tả epoch, phiếu bầu leader và các bước chọn/promote replica.
7. Phân tích phân vùng mạng, mất Sentinel, mất replica và giới hạn nhất quán khi failover.
8. Cấu hình/lập kế hoạch một nhóm Sentinel, kiểm tra bằng redis-cli và tích hợp Java/Jedis.
9. Thiết kế lab có kiểm soát cùng chỉ số giám sát và tiêu chí nghiệm thu.
10. Biết khi nào Sentinel không thay thế được giải pháp replication đồng bộ hoặc transaction bền vững.

## 2. Sentinel giải quyết vấn đề gì?

Redis Sentinel là hệ thống giám sát và điều phối **high availability** cho mô hình Redis primary–replica. Một nhóm Sentinel có thể:

- **Monitoring:** kiểm tra primary, replica và các Sentinel khác.
- **Notification:** phát sự kiện trạng thái, phục vụ quan sát.
- **Automatic failover:** điều phối việc chọn replica làm primary mới khi điều kiện cho phép.
- **Configuration provider:** để client tìm địa chỉ primary hiện tại qua tên logical service.

Sentinel **không**:

- Là node lưu bản sao dữ liệu ứng dụng theo cơ chế thay thế cho Redis replica.
- Lưu mọi write bằng giao thức majority-commit như một hệ cơ sở dữ liệu consensus.
- Phân shard dữ liệu như Redis Cluster.
- Bảo đảm mọi write từng được primary trả thành công đều còn sau failover.
- Thực hiện transaction xuyên Redis và SQL/database khác.
- Khôi phục được primary nếu **không có replica đủ điều kiện** để promote.

### 2.1. Phân biệt hai tập node

| Tập node | Vai trò | Tham gia bầu leader Sentinel? | Có chứa dữ liệu Redis? |
|---|---|---|---|
| Redis primary | Nhận phần lớn thao tác write | Không phải Sentinel voter | Có |
| Redis replica | Sao chép dữ liệu từ primary | Không phải Sentinel voter | Có |
| Sentinel S1 | Giám sát, bỏ phiếu/điều phối | Có | Không giữ dataset ứng dụng |
| Sentinel S2 | Giám sát, bỏ phiếu/điều phối | Có | Không giữ dataset ứng dụng |
| Sentinel S3 | Giám sát, bỏ phiếu/điều phối | Có | Không giữ dataset ứng dụng |

**Ba Redis data nodes không đồng nghĩa ba phiếu Sentinel.** Tương tự, ba Sentinel không đồng nghĩa một write đã được ba bản sao dữ liệu xác nhận.

### 2.2. Tên master giám sát

Sentinel quản lý một primary theo tên logic, chẳng hạn `mymaster` hoặc `redis-course-master`. Đây là **tên được dùng trong cấu hình và discovery**, không phải một Redis key trong dataset.

Ví dụ:

~~~text
sentinel monitor mymaster 10.0.10.11 6379 2
~~~

Trong dòng này:

- `mymaster`: tên service giám sát.
- `10.0.10.11` và `6379`: địa chỉ primary ban đầu.
- `2`: **quorum phát hiện ODOWN** của cấu hình đó.

Con số cuối **không phải** số replica, số primary, số Sentinel đang chạy, hay số phiếu đủ cho mọi lần bầu leader.

## 3. Hai cấp độ nhận định lỗi: SDOWN và ODOWN

### 3.1. SDOWN — một Sentinel tự nhận định node không khả dụng

`SDOWN` (*subjectively down*) là nhận định **cục bộ** của một Sentinel về một node Redis hoặc Sentinel khác. Nó dựa trên quan sát phản hồi/khả năng liên lạc trong một khoảng thời gian đủ dài theo cấu hình `down-after-milliseconds` và logic phát hiện của Redis Sentinel.

Ví dụ:

~~~text
S1 không nhận được phản hồi hợp lệ từ primary P
→ sau ngưỡng configured down-after
→ S1 đánh dấu P là SDOWN

S2 vẫn liên lạc được với P
→ S2 chưa đánh dấu P là SDOWN
~~~

Hai Sentinel có thể có nhận định khác nhau ở cùng thời điểm do network partition, packet loss, scheduling, timeout hoặc tải hệ thống.

**SDOWN không phải bằng chứng khách quan rằng process Redis primary đã chết.** Nó có thể vẫn chạy và nhận write từ các client bên phía mạng khác.

### 3.2. ODOWN — đủ Sentinel đồng ý primary bị lỗi

`ODOWN` (*objectively down*) đối với một primary được xác lập khi Sentinel quan sát rằng **đủ số Sentinel đồng ý primary không khả dụng theo quorum đã cấu hình**. Việc thu thập đánh giá dùng cơ chế giao tiếp Sentinel với các Sentinel ngang hàng, ví dụ yêu cầu tình trạng master down qua giao thức Sentinel.

Với quorum 2:

~~~text
S1: P SDOWN
S2: P SDOWN
S3: P không SDOWN

Hai Sentinel đồng ý → có thể đạt ODOWN từ góc nhóm có thông tin đó
~~~

ODOWN là một **điều kiện nhận diện master cần failover**, không tự có nghĩa replica đã được promote. Redis Sentinel còn phải có người điều phối được phép tiến hành và một replica đủ điều kiện.

### 3.3. Quy tắc nhớ

~~~mermaid
flowchart TD
    A["Một Sentinel thấy primary không phản hồi"] --> B["SDOWN: nhận định cục bộ"]
    B --> C{"Đủ đánh giá down theo quorum?"}
    C -- "Không" --> D["Chưa xác lập ODOWN"]
    C -- "Có" --> E["ODOWN: lỗi được nhóm xác nhận"]
    E --> F{"Có leader được đa số ủy quyền?"}
    F -- "Không" --> G["Không tự động failover"]
    F -- "Có" --> H{"Replica có thể promote?"}
    H -- "Không" --> I["Failover chưa hoàn thành"]
    H -- "Có" --> J["Promote và cập nhật cấu hình"]
~~~

### 3.4. Chỉ primary được dùng ODOWN để kích hoạt failover

Sentinel cũng theo dõi replica và các Sentinel khác, nhưng khái niệm xác nhận `ODOWN` để bắt đầu failover **gắn với primary đang được giám sát**. Không suy rằng mọi replica SDOWN sẽ kích hoạt một cuộc bầu primary mới.

Ví dụ: R1 không truy cập được, P vẫn khỏe, R2 vẫn đồng bộ. Sentinel cần ghi nhận/giám sát R1, **không** chuyển primary chỉ vì một replica mất kết nối.

## 4. Quorum: ngưỡng để chấp nhận nhận định lỗi

Giả sử nhóm Sentinel được cấu hình:

~~~text
sentinel monitor mymaster 10.0.10.11 6379 2
~~~

Quorum `Q=2` nghĩa là cần đủ hai Sentinel đồng ý về tình trạng primary không khả dụng để đạt điều kiện ODOWN theo cơ chế Redis.

### 4.1. Quorum không phải “số máy có thể mất”

Đây là nhầm lẫn phổ biến:

> “Quorum bằng 2, vậy hệ thống chịu lỗi được 2 Sentinel.”

**Sai.** Quorum là ngưỡng các đánh giá xuống trạng thái down, không phải định nghĩa số lỗi được phép.

Số Sentinel còn có thể liên lạc được, số Sentinel được phát hiện/biết đến và **đa số cần cho leader election** mới quyết định liệu failover có được ủy quyền hay không.

### 4.2. Quorum thấp và cao đánh đổi điều gì?

| Quorum | Ưu điểm tương đối | Rủi ro/đánh đổi |
|---|---|---|
| Thấp, ví dụ 1/3 | Dễ đạt ODOWN | Một Sentinel nhìn sai do network có thể xác lập down; vẫn cần đa số leader để failover |
| Trung bình, ví dụ 2/3 | Hai quan sát đồng thuận trước ODOWN | Khi chỉ một Sentinel nhìn thấy sự cố, ODOWN không đạt |
| Cao, ví dụ 4/5 | Yêu cầu nhiều quan sát cùng nhận định down | Khi một số Sentinel bị cách ly, failover có thể không bắt đầu |
| Bằng toàn bộ, ví dụ 5/5 | Chỉ xác nhận down khi cả năm cùng đồng ý | Mất một Sentinel hoặc thông tin đánh giá có thể khiến không đạt quorum |

Chọn quorum không chỉ theo mong muốn “failover nhanh nhất”, mà theo topology và mức rủi ro false failover so với downtime.

### 4.3. Quorum được cấu hình theo **từng primary logic**

Một Sentinel có thể giám sát nhiều primary logic với các `sentinel monitor` khác nhau. Quorum được đặt theo **tên master giám sát**, không phải một con số toàn cục của tất cả Redis data nodes.

Nếu `course-master` có quorum 2 và `report-master` có quorum 3, đừng trộn phiếu của hai nhóm master đó. Mỗi cấu hình có tình trạng và epoch failover của riêng mình.

## 5. Đa số: điều kiện ủy quyền leader failover

### 5.1. Công thức majority

Giả sử có `N` Sentinel được hệ thống **biết đến** trong nhóm giám sát một primary, số phiếu đa số là:

\[
M(N) = \left\lfloor\frac{N}{2}\right\rfloor+1.
\]

Ví dụ:

| N Sentinel đã biết | M để đạt đa số |
|---:|---:|
| 1 | 1 |
| 2 | 2 |
| 3 | 2 |
| 4 | 3 |
| 5 | 3 |
| 6 | 4 |
| 7 | 4 |

Đây là majority của **Sentinel voter set**, **không phải** số Redis replica đang sống.

### 5.2. Quorum để ODOWN; đa số để bầu leader

Để tự động chuyển đổi có thể được tiến hành, phải phân biệt hai cổng:

1. **Phát hiện lỗi:** có đủ các đánh giá primary down theo quorum `Q`.
2. **Được ủy quyền:** một Sentinel ứng cử leader cần được bầu bằng **đa số** các Sentinel đã biết trong epoch liên quan, tránh nhiều bên cùng tự ý điều phối failover.

Nếu quorum yêu cầu lớn hơn số đa số, vẫn phải có đủ ý kiến để đạt quorum ODOWN. Trong cách nhìn năng lực tối thiểu của hệ thống, điều kiện số lượng có thể tóm tắt là **đáp ứng cả `Q` và `M`**; giá trị `max(Q, M)` là một ngưỡng kiểm tra số lượng hữu ích, **không** phải phép bỏ qua tiến trình bầu leader, timeout hay tình trạng replica.

### 5.3. Tình huống với ba và năm Sentinel

| N | Q | Đủ ODOWN khi | Cần đa số để ủy quyền | Kết luận |
|---:|---:|---:|---:|---|
| 3 | 1 | 1 nhận định down | 2 phiếu leader | Phát hiện nhạy, vẫn phải bầu đa số |
| 3 | 2 | 2 nhận định down | 2 phiếu leader | Cấu hình HA thường dùng |
| 3 | 3 | 3 nhận định down | 2 phiếu leader | Yêu cầu tất cả đồng ý ODOWN, dễ mất liveness |
| 5 | 2 | 2 nhận định down | 3 phiếu leader | **ODOWN chưa đủ failover** khi chỉ có 2 Sentinel |
| 5 | 3 | 3 nhận định down | 3 phiếu leader | Quorum và majority cùng ngưỡng |
| 5 | 4 | 4 nhận định down | 3 phiếu leader | Dù đủ 3 phiếu leader vẫn cần 4 đánh giá down |
| 5 | 5 | 5 nhận định down | 3 phiếu leader | Mất một thành viên có thể không đạt ODOWN |

**Ví dụ quan trọng:** năm Sentinel, `Q=2`. Khi chỉ hai Sentinel quan sát primary bị mất và chúng chỉ còn liên lạc được với nhau, hai Sentinel có thể đủ để nhận định `ODOWN` nhưng **không đủ đa số ba phiếu để ủy quyền failover**. Redis sẽ không tự dùng quorum 2 thay cho đa số 3.

### 5.4. Vì sao thường chọn số Sentinel lẻ?

Với majority voting, ba Sentinel có majority 2; bốn Sentinel có majority 3. Thêm Sentinel thứ tư có thể không tăng mức chịu lỗi của bầu cử nếu so với nhóm ba Sentinel đặt trên các failure domain phù hợp.

Tuy nhiên, số lẻ chỉ là quy tắc thiết kế đơn giản. **Phân bố lỗi độc lập** mới quan trọng: đặt cả ba Sentinel trên cùng một host hoặc một switch duy nhất không tạo khả năng chịu mất host/switch đó.

### 5.5. Cần hiểu “known Sentinels”

Sentinel có thể **tự phát hiện các Sentinel khác** giám sát cùng master qua cơ chế giao tiếp, thường có thông tin qua kênh `__sentinel__:hello`. Danh sách node được biết đến là state động, không đơn thuần lấy số dòng `sentinel monitor` trong file của một máy.

Khi một Sentinel không còn kết nối được, nó không lập tức bị xóa khỏi khái niệm known voter set của tất cả các Sentinel còn lại. Do đó không được tính majority bằng số **hiện đang online theo dashboard** rồi suy “chỉ còn một Sentinel thì majority bây giờ là 1”.

Trong một sự cố thật, phải kiểm tra trạng thái phát hiện và danh sách Sentinel ở **nhiều node**, vì các node có thể thấy một bức tranh chưa nhất quán trong cửa sổ mạng lỗi.

## 6. Quyết định failover là quy trình gồm nhiều điều kiện

### 6.1. Nhìn theo chuỗi điều kiện

~~~mermaid
flowchart TD
    A["Primary có dấu hiệu không phản hồi"] --> B["Sentinel cục bộ đánh SDOWN"]
    B --> C{"Quorum đánh giá primary down?"}
    C -- "Không" --> C1["Theo dõi tiếp, không ODOWN"]
    C -- "Có" --> D["ODOWN"]
    D --> E["Mở vòng bầu leader theo epoch"]
    E --> F{"Ứng cử viên đạt đa số phiếu?"}
    F -- "Không" --> F1["Chờ/thử epoch khác theo cơ chế"]
    F -- "Có" --> G["Leader được ủy quyền"]
    G --> H{"Có replica đạt tiêu chí lựa chọn?"}
    H -- "Không" --> H1["Failover thất bại/chờ, không có primary mới"]
    H -- "Có" --> I["Yêu cầu replica chuyển thành primary"]
    I --> J{"Promotion xác nhận thành công?"}
    J -- "Không" --> J1["Timeout/tiếp tục cơ chế failover"]
    J -- "Có" --> K["Reconfigure replica còn lại"]
    K --> L["Công bố config mới theo epoch"]
    L --> M["Client khám phá primary mới"]
~~~

Đây là sơ đồ khái niệm, không mô tả từng state machine nội bộ hoặc toàn bộ trường hợp retry/timeout.

### 6.2. Leader election theo configuration epoch

Redis Sentinel sử dụng cơ chế **epoch/term** để quản lý các lần ứng cử và cấu hình failover mới:

- Các Sentinel có thể đề cử/ủy quyền một Sentinel điều phối một lần failover trong một epoch.
- Phiếu bầu cho leader gắn với epoch để hạn chế nhiều ứng cử cùng giành quyền điều phối.
- Một Sentinel leader được đa số ủy quyền sẽ điều phối chọn replica, promotion và thông báo cấu hình.
- Sau failover, cấu hình primary mới có **configuration epoch** để phân biệt cấu hình mới với cấu hình cũ trong quá trình truyền thông tin giữa Sentinels.

Epoch **không** phải số phiên bản của tất cả những write dữ liệu Redis và không biến Redis replication thành majority consensus log.

### 6.3. Được bầu leader ≠ replica được promote thành công

Ngay cả khi đã thỏa quorum và leader election, failover còn phụ thuộc:

- Có ít nhất một replica phù hợp không bị đánh giá là xuống/từ chối.
- Replica đủ mới, trạng thái replication được chấp nhận và không bị cấu hình loại khỏi lựa chọn.
- Sentinel leader có thể gửi lệnh promotion và nhận phản hồi trong timeout.
- Redis replica có thể hoàn thành vai trò primary mà không gặp lỗi hạ tầng/ACL.
- Các replica khác được reconfigure theo primary mới.
- Client chuyển địa chỉ/kết nối đúng, xử lý connection cũ phù hợp.

Như vậy, `CKQUORUM` trả OK chỉ xác nhận một phần điều kiện ở thời điểm kiểm tra, **không chứng minh mọi bước failover sau đó sẽ thành công**.

## 7. Replica nào được chọn làm primary mới?

Khi failover được ủy quyền, Sentinel tìm trong các replica hiện có để chọn ứng viên. Không phải mọi replica đều thích hợp.

### 7.1. Các yếu tố lựa chọn

Sentinel có thể cân nhắc:

- Replica còn phản hồi và có tình trạng kết nối khả dụng.
- Thời gian mất liên lạc với primary, độ trễ hoặc trạng thái replication.
- `replica-priority`: giá trị 0 có ý nghĩa **không chọn replica đó để promote**.
- Replication offset: mức độ cập nhật tương đối của replica.
- Những tiêu chí thứ tự khác/tie-break dựa trên thông tin replica và implementation.

Trong nhiều phiên bản Redis, các replica có priority thấp hơn về **giá trị số dương** được ưu tiên hơn nếu đáp ứng điều kiện khác; khi cùng priority, replica có offset cập nhật hơn thường được ưu tiên. Tuy nhiên, lựa chọn cuối vẫn phải theo thuật toán và version Redis cụ thể.

### 7.2. Ví dụ bảng ứng viên

| Replica | replica-priority | Tình trạng | Nhận xét |
|---|---:|---|---|
| R1 | 100 | Connected, lag nhỏ | Có thể phù hợp |
| R2 | 0 | Connected | **Không được chọn promote** theo priority 0 |
| R3 | 50 | Disconnected lâu | Priority tốt nhưng có thể bị loại vì trạng thái |
| R4 | 200 | Connected, lag nhỏ | Có thể là ứng viên nếu thỏa điều kiện |

Không thể kết luận R3 chắc thắng chỉ vì 50 nhỏ hơn 100. Sentinel kiểm tra tính đủ điều kiện trước, rồi mới xếp hạng các ứng viên có thể promote.

### 7.3. Không có replica phù hợp thì không thể hoàn tất failover

Giả sử cả ba Sentinel đều còn sống và bầu leader thành công, nhưng:

- Không cấu hình replica nào; hoặc
- Tất cả replica đều offline/không đủ điều kiện; hoặc
- Tất cả replica đều có `replica-priority 0`.

Khi đó Redis Sentinel **không thể tự tạo một bản sao dữ liệu mới từ không khí** để phục vụ client. Quorum/majority không thay thế được một replica có state thực tế.

### 7.4. Mất write do replication bất đồng bộ

Redis replication thường **bất đồng bộ**. Ví dụ:

~~~text
T0  Client → primary P: INCR counter   → P trả "101"
T1  P mất điện, write chưa tới R1/R2
T2  Sentinel phát hiện, đạt ODOWN và bầu leader
T3  R1 được promote làm primary mới
T4  Client đọc counter ở R1 → có thể thấy "100"
~~~

Điều này vẫn có thể xảy ra dù:

- Có ba hoặc năm Sentinel.
- Quorum và đa số đều đạt.
- Quá trình promotion về mặt HA thành công.

Vì vậy **quorum của Sentinel là quorum quan sát/điều phối**, không phải xác nhận data write đã được đa số replica lưu bền.

Cần kết hợp persistence RDB/AOF, chiến lược replication, backup, độ trễ, reconciliation và nguồn dữ liệu có thẩm quyền. Các cơ chế như `WAIT` hay cấu hình `min-replicas-to-write`/`min-replicas-max-lag` có thể giảm một số cửa sổ rủi ro theo cấu hình, nhưng **không tự tạo bảo đảm nhất quán tuyệt đối trong mọi sự cố**.


## 8. Kịch bản mạng phân vùng: vì sao có ODOWN nhưng không có failover?

### 8.1. Năm Sentinel, quorum 2, phân vùng 2–3

Giả sử năm Sentinel đã phát hiện nhau và giám sát cùng `mymaster`:

~~~text
                       Network partition
       +--------------------------------+     +----------------------+
       | Vùng A                         |  X  | Vùng B               |
       | S1, S2                         |  X  | S3, S4, S5           |
       | Không liên lạc được primary P  |  X  | Có thể còn thấy P    |
       +--------------------------------+     +----------------------+

Cấu hình: N=5; Q=2; majority=3
~~~

**Vùng A (S1, S2):**

- Nếu cả hai thấy P mất phản hồi đủ lâu, phía này có thể đạt điều kiện **ODOWN** theo quorum 2.
- Nhưng S1/S2 chỉ tiếp cận được hai phiếu, **chưa đạt majority 3** của năm Sentinel đã biết.
- Vùng A không được tự ý tiến hành một failover được đa số ủy quyền chỉ vì có hai phiếu đánh giá lỗi.

**Vùng B (S3, S4, S5):**

- Phía này có thể tiếp cận đa số ba Sentinel.
- Nhưng nếu họ vẫn thấy P khỏe, **không có lý do đạt ODOWN** và tự promote replica.
- Nếu họ cũng thực sự mất P, vẫn cần đạt quorum down và các bước bầu leader, chọn replica.

Đây là hai điều kiện **độc lập về ý nghĩa**: thấy primary down chưa đủ phiếu để bầu leader; đủ người bầu leader chưa đủ nhận định primary down.

### 8.2. Ba Sentinel, quorum 2, phân vùng 2–1

~~~text
S1 ---- S2       |       S3 ---- P
  cùng nhìn P lỗi |        thấy P hoạt động
                  |
                partition
~~~

Nếu S1/S2 có quorum 2, tiếp cận đa số 2 và có replica hợp lệ, họ **có thể điều phối failover**. Trong khi đó P ở bên S3 có thể vẫn chạy và thậm chí tiếp nhận write từ một số client nếu chưa bị chặn.

Đây là lý do **Sentinel HA không đồng nghĩa fencing hoàn hảo đối với old primary**. Sau partition, có thể tồn tại khoảng thời gian mà client ở hai phía thấy những primary khác nhau. Redis/Sentinel có cơ chế điều chỉnh cấu hình khi mạng hồi phục, nhưng không bảo đảm mọi thao tác của client trên old primary sẽ được hòa giải không mất dữ liệu.

Với dữ liệu nhạy cảm, cân nhắc:

- Dùng client Sentinel-aware luôn tra địa chỉ primary hiện tại và làm mới kết nối sau failover.
- Kiểm soát thời gian tồn tại của kết nối cũ và retry có kiểm soát.
- Cấu hình `min-replicas-to-write` và `min-replicas-max-lag` phù hợp để giảm khả năng primary bị cô lập tiếp tục nhận write (không loại bỏ hoàn toàn cửa sổ).
- Có cơ chế idempotency/đối soát với nguồn có thẩm quyền.
- Phân bố Sentinel theo fault domain và thiết kế mạng tránh phân vùng không cân xứng.

### 8.3. Một Sentinel quan sát sai có thể dẫn tới gì?

Với `N=3`, `Q=1`, chỉ một Sentinel mất liên lạc với primary đã có thể tạo nhận định ODOWN. Nhưng để một leader bắt đầu failover tự động vẫn cần majority của nhóm Sentinel đã biết. Nếu các Sentinel khác vẫn coi primary khỏe, tình trạng bầu cử và hành vi phụ thuộc các đánh giá/vote thực tế; **không được suy rằng quorum 1 sẽ luôn lập tức đổi primary**.

Cấu hình quorum thấp làm hệ thống nhạy hơn với lỗi quan sát cục bộ, nên phải được chọn dựa trên kiểm thử fault injection thay vì chỉ mong phát hiện nhanh.

### 8.4. Nếu quorum đặt cao hơn đa số

Với `N=5, Q=4`:

- Một nhóm ba Sentinel có thể tiếp cận nhau để bầu đa số.
- Nhưng nếu chỉ ba Sentinel đánh giá primary down, **chưa đủ Q=4 để xác lập ODOWN**.
- Do đó không tự động bắt đầu chuyển đổi chỉ từ ba người, dù ba là majority.

Điều này minh họa: **majority không ghi đè yêu cầu quorum**.

## 9. Cấu hình Sentinel và những ngưỡng liên quan

### 9.1. Ví dụ lab với ba Sentinel độc lập

Giả sử Redis primary ở `10.0.10.11:6379` và hai replica khác đã được cấu hình theo primary này. Ba tiến trình Sentinel có cấu hình tương ứng trên **ba host/fault domain khác nhau**, cùng tên master và cùng ngưỡng quorum:

~~~text
# sentinel.conf trên host S1
port 26379
sentinel monitor mymaster 10.0.10.11 6379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
~~~

~~~text
# sentinel.conf trên host S2
port 26379
sentinel monitor mymaster 10.0.10.11 6379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
~~~

~~~text
# sentinel.conf trên host S3
port 26379
sentinel monitor mymaster 10.0.10.11 6379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
~~~

Những khối trên là **ví dụ cấu hình**, chưa gồm ACL/TLS, authentication, protected mode, bind/network routing hoặc cấu hình replication ở Redis data nodes. Không nên copy nguyên vào production.

Các dòng:

| Cấu hình | Mục đích | Không nên hiểu thành |
|---|---|---|
| `sentinel monitor mymaster host port 2` | Giám sát primary ban đầu và đặt quorum 2 | Hai replica bắt buộc, hoặc chỉ hai phiếu để leader |
| `down-after-milliseconds ... 10000` | Ngưỡng liên quan phát hiện node không phản hồi cục bộ | Cam kết failover hoàn tất sau đúng 10 giây |
| `failover-timeout ... 180000` | Tham số timeout cho những giai đoạn/việc thử lại failover | Một deadline duy nhất bảo đảm toàn bộ tác vụ |
| `parallel-syncs ... 1` | Số replica được reconfigure đồng thời theo primary mới trong pha phù hợp | Số Sentinel cần đồng ý hoặc số replica cần có |
| `port 26379` | Cổng Redis Sentinel service | Cổng primary dữ liệu (thường là 6379) |

### 9.2. Sentinel có thể ghi lại cấu hình

Redis Sentinel **cần quyền ghi tệp cấu hình Sentinel** cho những metadata/thay đổi cấu hình được nó quản lý, như topology, epoch và primary mới sau failover. Một file sentinel.conf chỉ đọc hoặc cấu hình volume không cho ghi có thể khiến Sentinel hoạt động không đúng kỳ vọng qua restart.

Tại production cần xác minh:

- Service user có quyền ghi đúng đường dẫn cấu hình, không mở quyền bừa bãi.
- File nằm trên volume phù hợp và không bị container recreate làm mất metadata quan trọng.
- Kế hoạch backup/config management không liên tục ghi đè cấu hình mới bằng bản primary cũ.
- Các thành viên Sentinel có thể khám phá nhau và ghi nhận epoch/config mới.
- Cơ chế restart đảm bảo theo đúng version/role và không tạo nhiều Sentinel giả sử cùng identity.

Không chỉ dùng một tệp cấu hình bất biến rồi cho rằng Sentinel sẽ tự điều chỉnh mãi mãi.

### 9.3. Redis Sentinel cần thông tin kết nối và quyền

Ngoài việc Sentinel nhìn thấy primary, cần:

- Sentinel ↔ Redis primary/replica truy cập qua mạng phù hợp.
- Sentinel ↔ Sentinel trao đổi thông tin, phát hiện nhau và xác lập quorum/leader.
- Redis replica cấu hình replication phù hợp, có thể được promotion.
- Quyền ACL/authentication phù hợp cho Sentinel quản lý Redis trong bản Redis đang chạy.
- Khi dùng TLS, tên endpoint/certificate và cổng được cấu hình nhất quán.
- Khi NAT/container, địa chỉ được các node công bố phải được các node còn lại truy cập được.

Một instance Sentinel có thể báo đang chạy nhưng nếu mạng/ACL cấm giao tiếp với những Sentinel khác, **không có nghĩa nhóm sẽ đạt majority**.

### 9.4. Cẩn trọng với tham số nhạy cảm

`down-after-milliseconds` quá thấp dễ tạo SDOWN do pause/packet loss. Quá cao kéo dài thời gian phát hiện sự cố. `failover-timeout` quá thấp trong mạng chậm có thể gây việc thử lại không ổn định; quá cao có thể trì hoãn khôi phục.

Không chọn giá trị theo cảm tính. Cần đo Redis/server latency, network jitter, failover rehearsal và SLA. Những con số trong ví dụ chỉ là điểm bắt đầu thử nghiệm, **không phải cấu hình tối ưu phổ quát**.

## 10. Lệnh quan sát quorum, majority và discovery

### 10.1. Kết nối tới Sentinel đúng cổng

Trong môi trường lab với ba Sentinel:

~~~bash
redis-cli -h 10.0.20.11 -p 26379
~~~

Ở đây `26379` là cổng Sentinel. Những lệnh `SENTINEL ...` chạy trên kết nối tới **Sentinel**, không phải cổng Redis primary `6379` bình thường.

Khi có TLS/auth, cần tham số và quyền tương ứng của môi trường. Không ghi secret vào command log, ticket hay tài liệu huấn luyện.

### 10.2. SENTINEL CKQUORUM

~~~redis
SENTINEL CKQUORUM mymaster
~~~

Lệnh kiểm tra liệu Sentinel đang hỏi có thông tin/trạng thái cho phép đạt **quorum** và **khả năng được đa số ủy quyền failover** theo mô hình Sentinel tại thời điểm đó hay không.

Một phản hồi thành công có thể mang dạng ý nghĩa:

~~~text
+OK ... usable Sentinels. Quorum and failover authorization can be reached
~~~

Ngược lại, một phản hồi lỗi có thể cho biết thiếu quorum hoặc đa số. **Không tự hiểu số Sentinels được liệt kê trong output là tất cả Sentinel mong muốn theo sơ đồ kiến trúc**: cần kiểm tra discovery và deployment inventory.

Đặc biệt, `CKQUORUM` thành công **không** có nghĩa:

- Primary đang down.
- ODOWN đã được xác lập.
- Có replica đủ điều kiện được promote.
- Một lần failover đã hoàn thành.
- Dữ liệu Redis đã durable trên replica.
- Các client Java đã chuyển connection sang primary mới.

CKQUORUM là phép kiểm tra **năng lực quyết định trong điều kiện hiện tại**, không phải mô phỏng failover thật.

### 10.3. Kiểm tra danh sách primary và Sentinel

~~~redis
SENTINEL MASTERS
SENTINEL MASTER mymaster
SENTINEL SENTINELS mymaster
SENTINEL REPLICAS mymaster
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
INFO sentinel
~~~

Các lệnh có mục đích khác nhau:

| Lệnh | Nội dung chính |
|---|---|
| `SENTINEL MASTERS` | Các primary logic mà Sentinel giám sát |
| `SENTINEL MASTER mymaster` | Trạng thái và cấu hình của một primary, có thể có flags, quorum, epoch |
| `SENTINEL SENTINELS mymaster` | Các Sentinel ngang hàng mà node đang biết |
| `SENTINEL REPLICAS mymaster` | Các replica đã được Sentinel phát hiện |
| `SENTINEL GET-MASTER-ADDR-BY-NAME mymaster` | Địa chỉ primary hiện tại do Sentinel đang hỏi biết |
| `INFO sentinel` | Tóm tắt thông tin Sentinel theo khả năng server |
| `SENTINEL CKQUORUM mymaster` | Kiểm tra khả năng đạt quorum và ủy quyền failover |

Tên lệnh cũ `SENTINEL SLAVES` có thể xuất hiện trong tài liệu/log cũ; ưu tiên cú pháp được version thực tế hỗ trợ.

### 10.4. Đọc flags và thời điểm phải nghi ngờ

Một bản ghi `SENTINEL MASTER mymaster` có thể chứa trạng thái/flags như `master`, `s_down`, `o_down` cùng những thuộc tính về down-after, configuration epoch và replica/Sentinel count tùy version.

Cách đọc:

- `s_down`: Sentinel đang hỏi **tự thấy** primary down.
- `o_down`: Sentinel đang hỏi đã xác lập down **theo quorum**.
- `master` với địa chỉ mới: cấu hình primary mà Sentinel đó hiện biết.
- `quorum`: ngưỡng cấu hình, không phải tổng phiếu election.
- `num-other-sentinels` hoặc thông tin tương tự: dữ liệu discovery; cần đối chiếu từng node.

Các Sentinel có thể tạm thời trả địa chỉ primary khác nhau ngay sau failover hoặc partition. Cần kiểm tra config epoch, propagation và client behavior, không tự kết luận chỉ bằng một node trả địa chỉ cũ.

### 10.5. Vì sao không thử SENTINEL FAILOVER trên production?

~~~text
SENTINEL FAILOVER mymaster
~~~

Đây là **lệnh can thiệp** để yêu cầu failover thủ công, không phải lệnh đọc tình trạng. Hành vi được định nghĩa riêng, có thể không dựa trên quy trình xác nhận ODOWN tự động giống điều kiện đang nghiên cứu.

Không chạy nó chỉ để “xem có đủ quorum hay không”, đặc biệt trên production. Dùng `SENTINEL CKQUORUM`, các lệnh đọc, log và lab. Failover thực tế chỉ trong staging có kịch bản và sự cho phép phù hợp.

## 11. Từ nhận định lỗi tới hoàn tất failover

### 11.1. Các giai đoạn khái niệm

Một quy trình failover điển hình trải qua:

1. Sentinel phát hiện primary không phản hồi → local `SDOWN`.
2. Những Sentinel cùng giám sát phối hợp đánh giá → có thể xác lập `ODOWN` theo quorum.
3. Sentinel mở epoch và bầu một leader được đa số ủy quyền.
4. Leader chọn replica phù hợp.
5. Yêu cầu replica bỏ replication với old primary và trở thành primary mới.
6. Chờ quá trình promotion được xác nhận.
7. Cấu hình các replica còn lại theo primary mới, theo `parallel-syncs` và khả năng mạng.
8. Công bố/lan truyền địa chỉ primary mới và configuration epoch.
9. Client reconnect hoặc refresh master discovery, chuyển hoạt động sang primary mới.

Các giai đoạn có timeout và failure mode riêng. Không giả định toàn bộ xảy ra nguyên tử đối với các request client.

### 11.2. Log/event hữu ích khi điều tra

Khi được logging theo cấu hình Sentinel, có thể thấy những nhãn sự kiện mang ý nghĩa:

~~~text
+sdown
+odown
+new-epoch
+try-failover
+elected-leader
+selected-slave
+promoted-slave
+switch-master
-sdown
-odown
~~~

Tên event chính xác và cách gọi `slave`/`replica` có thể khác theo phiên bản. Đây là **từ khóa minh họa**, không phải log từ một lần failover đã chạy. Một số event có thể không xuất hiện trong mọi sự cố.

Cách phân tích timeline:

| Mốc | Cần hỏi |
|---|---|
| `+sdown` | Sentinel nào thấy primary down, sau bao lâu? |
| `+odown` | Quorum nào và những Sentinel nào đồng ý? |
| `+new-epoch` | Có epoch nào được mở, trùng/race hay không? |
| `+elected-leader` | Sentinel nào được đa số ủy quyền? |
| `+selected-slave` | Replica nào và vì sao được chọn? |
| `+promoted-slave` | Promotion có được xác nhận? |
| `+switch-master` | Cấu hình primary đã đổi sang địa chỉ nào? |
| `-sdown` / `-odown` | Những đánh giá down được gỡ khi nào? |

Một log `+odown` mà không có `+switch-master` không nhất thiết là bug; có thể không đủ đa số leader, không có replica phù hợp, timeout hoặc lỗi ACL/network.

### 11.3. Configuration epoch và thông tin cũ

Redis Sentinel trao đổi cấu hình theo epoch. Trong quá trình partition/failover, một node có thể giữ thông tin primary cũ trong một khoảng thời gian. Khi nhận một cấu hình mới hơn hợp lệ, Sentinel có thể cập nhật cấu hình của mình.

Tuy nhiên, client có thể đang giữ một **connection TCP cũ tới old primary**. Dù Sentinel trả địa chỉ mới, client không tự bảo đảm mỗi request cũ được chuyển đúng, và có thể gặp timeout, MOVED không phải cơ chế Sentinel, READONLY hoặc kết quả không rõ.

Phải dùng Sentinel-aware Redis client và có chính sách xử lý connection failover, thay vì hardcode IP:6379 của primary ban đầu.

## 12. Điều kiện “đủ phiếu” nhưng failover vẫn không thể dùng được

### 12.1. Không có replica có thể nâng cấp

N=3, Q=2, leader election thành công nhưng cả hai replica đều offline: **không có đích promotion**. Cần phục hồi ít nhất một replica hoặc chọn phương án recovery theo runbook.

### 12.2. Replica không đủ điều kiện do priority/staleness

Replica vẫn online nhưng `replica-priority 0` hoặc đã tách khỏi primary quá lâu: nó có thể bị loại khỏi selection. Phải phân biệt lỗi election với lỗi replica eligibility.

### 12.3. ACL cho phép quan sát nhưng không cho thao tác promotion

Sentinel có thể vẫn PING/INFO Redis nhưng thiếu quyền cần thiết để đổi vai trò/cấu hình khi failover. Khi đó ODOWN/leader thành công không đồng nghĩa promotion thành công. Cấu hình ACL, authentication và khả năng điều khiển replica phải được test.

### 12.4. Failover hoàn tất nhưng client không reconnect

`+switch-master` cho biết cấu hình được Sentinel thay đổi. Nếu ứng dụng vẫn giữ endpoint primary cũ, có thể tiếp tục lỗi write hoặc lệch state. Cần refresh discovery, invalidate/replace pool connection và quan sát request errors.

### 12.5. Replica promote nhưng thiếu write gần nhất

Nếu primary trước đó ACK một write chưa nhân bản, một replica mới có thể có dữ liệu cũ hơn. Failover về availability đạt nhưng data correctness có thể cần reconciliation với event log/database.

### 12.6. Mạng lại phân vùng sau khi bầu xong

Một lần bầu leader thành công không giữ cho mạng thông suốt trong suốt quá trình promotion/reconfigure. Nếu leader hoặc replica đích mất kết nối, timeout/failover state machine có thể cần thử tiếp theo chính sách của Sentinel.

### 12.7. Tổng hợp theo ba lớp thành công

| Lớp | Câu hỏi | Điều kiện kiểm tra |
|---|---|---|
| **Decision** | Có được phép bắt đầu failover? | ODOWN theo quorum + leader đa số |
| **Control plane** | Có primary mới và cấu hình lan truyền? | Replica hợp lệ, promotion, reconfigure, config epoch |
| **Data/application** | Client hoạt động và dữ liệu đúng? | Discovery/reconnect, replication/persistence, invariant |

Không gọi `CKQUORUM PASS` là `END_TO_END_FAILOVER_PASS`.

## 13. Thiết kế placement và failure domain cho nhóm Sentinel

### 13.1. Ba Sentinel cần nằm ở ba miền lỗi thực sự khác nhau

Một ví dụ triển khai có thể là:

~~~text
Host/AZ A              Host/AZ B               Host/AZ C
Sentinel S1            Sentinel S2             Sentinel S3
Redis P                Redis R1                Redis R2
       \                  |                   /
        \-------- network & replication ------/
~~~

Đây là bố trí minh họa, không phải khuyến nghị cứng gắn một Sentinel với mỗi Redis server. Sentinel có thể chạy riêng nếu cần; điều chính là **lỗi một host/AZ không đồng thời loại bỏ đa số voter**.

Nếu ba Sentinel cùng chạy trên một VM, mất VM sẽ loại bỏ tất cả phiếu. Nếu đặt trên ba host nhưng cùng một power domain, mất điện vẫn đánh sập cả nhóm. Quorum/majority chỉ có ý nghĩa khi topology thực đáp ứng giả định failure domain.

### 13.2. Nên dùng ba hay năm Sentinel?

| Tiêu chí | Ba Sentinel | Năm Sentinel |
|---|---|---|
| Majority | 2 | 3 |
| Có thể mất tối đa bao nhiêu voter mà vẫn còn majority? | 1 | 2 |
| Quorum phổ biến để thử nghiệm | 2 | 2 hoặc 3, tùy rủi ro |
| Độ phức tạp mạng, ACL, giám sát | Ít hơn | Nhiều hơn |
| Khả năng chịu lỗi khi đặt đúng failure domain | Phù hợp nhiều hệ thống | Phù hợp yêu cầu fault-tolerance cao hơn |
| Rủi ro nếu tất cả cùng một host | Rất cao | Vẫn rất cao |

Con số “chịu mất một/hai Sentinel” là **năng lực majority voting** với voter set ổn định, không phải lời hứa rằng failover luôn thành công bất chấp replica và mạng.

### 13.3. Không nhầm quorum Sentinel với quorum Redis Cluster

Redis Cluster dùng các cơ chế riêng để xác định quyền sở hữu hash slots, bầu master/replica và khả năng hoạt động khi mất đa số masters. Redis Sentinel quản lý **một hoặc nhiều nhóm primary–replica không sharding theo Sentinel**.

Đừng lấy các nguyên tắc số phiếu của Sentinel rồi áp trực tiếp vào Redis Cluster slot migration, và không chạy Sentinel để tự quản trị Redis Cluster như một hệ thay thế cho các cơ chế failover native của Cluster.

### 13.4. Giám sát cả lỗi bất đối xứng

Có những trường hợp:

- Sentinel thấy primary lỗi nhưng client vẫn truy cập primary.
- Client thấy Redis down nhưng Sentinel còn truy cập được.
- Primary còn sống, replica mất replication và không có ứng viên promote.
- Sentinel kết nối được với nhau nhưng không liên hệ được với Redis data nodes.
- Một phần Sentinel chưa khám phá đủ peers hoặc giữ cấu hình cũ.

Cần đo **từ nhiều hướng**, không đặt một máy giám sát duy nhất thay cho toàn bộ quan sát hệ thống.


## 14. Client Java: Sentinel-aware discovery và xử lý failover

### 14.1. Vì sao hardcode địa chỉ primary là lỗi thiết kế HA?

Nếu Java service luôn dùng:

~~~java
// Không phù hợp nếu primary có thể thay đổi qua Sentinel failover.
Jedis jedis = new Jedis("10.0.10.11", 6379);
~~~

thì sau khi Sentinel promote R1 thành primary mới, ứng dụng có thể tiếp tục kết nối địa chỉ P cũ. Nếu P đã trở thành replica, lệnh write có thể bị từ chối; nếu P bị phân vùng và vẫn nhận write, client còn có thể ghi vào nhánh cũ và phát sinh bất nhất.

Thay vì mặc định IP primary cố định, ứng dụng cần **Sentinel-aware client**, truyền **tên logical master** và tập endpoint Sentinel.

### 14.2. Ví dụ dùng JedisSentinelPool

Một hình thức API thường gặp của Jedis:

~~~java
import java.util.Set;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisSentinelPool;

public final class SentinelClientDemo {
    public static void main(String[] args) {
        String masterName = "mymaster";
        Set<String> sentinelAddresses = Set.of(
            "10.0.20.11:26379",
            "10.0.20.12:26379",
            "10.0.20.13:26379"
        );

        JedisSentinelPool pool =
            new JedisSentinelPool(masterName, sentinelAddresses);

        try {
            // Mỗi lượt nghiệp vụ lấy một resource phù hợp từ pool.
            try (Jedis jedis = pool.getResource()) {
                String current = jedis.get("app:lab:course:redis101");
                System.out.println("Current value = " + current);
            }
        } finally {
            pool.close();
        }
    }
}
~~~

Đây là ví dụ khái niệm trên API Jedis có `JedisSentinelPool`; constructor/config cụ thể có thể khác theo phiên bản Jedis, TLS, ACL và Redis topology. Trong môi trường thực cần dùng connection pool configuration, timeouts, username/password và certificates phù hợp, **không nhúng thông tin bí mật trong source**.

Một Sentinel-aware pool có thể khám phá primary mới và thay đổi mục tiêu kết nối, nhưng **không bảo đảm request đang bay khi failover sẽ được tự phát lại an toàn**. Vẫn cần xử lý connection failures và semantics của business operation.

### 14.3. Không retry write thiếu idempotency

Ví dụ:

~~~text
Client gửi INCR order:counter tới P
P đã tăng counter, nhưng TCP reply bị mất
Sentinel phát hiện sự cố và R1 được promote
Client không biết INCR đã được áp dụng/replicate hay chưa
~~~

Tự gọi lại `INCR` trên R1 có thể làm tăng lần hai nếu R1 đã nhận write trước đó; không gọi lại có thể bỏ event nếu R1 chưa nhận. **Không thể quyết định exactly-once chỉ từ exception timeout**.

Nếu mỗi event phải xử lý đúng một lần, dùng requestId/idempotency record, transaction ở nguồn có thẩm quyền hoặc một protocol nghiệp vụ có khả năng đối soát. Quorum và đa số Sentinel không cung cấp message-level acknowledgement cho từng lệnh write.

### 14.4. Client discovery là quá trình lặp lại

Client có thể:

1. Liên lạc một Sentinel endpoint còn sống.
2. Hỏi master name bằng `SENTINEL GET-MASTER-ADDR-BY-NAME` hoặc dùng API library tương đương.
3. Kết nối đến primary mà Sentinel hiện biết.
4. Khi gặp failover hoặc thông báo topology thay đổi, refresh thông tin/pool.
5. Xử lý lỗi tạm thời, retry có giới hạn và re-evaluate kết quả nghiệp vụ.

Không hardcode một Sentinel duy nhất, vì mất endpoint đó có thể khiến ứng dụng không tìm được primary mới dù nhóm còn đa số. Cũng không để ứng dụng kết nối trực tiếp mọi Redis replica rồi coi chúng đều được phép ghi.

### 14.5. Thứ tự hiện diện của primary khác tính mới nhất của dữ liệu

Nếu query địa chỉ primary mới thành công, điều đó chỉ là **discovery**. Một read trên primary mới có thể trả giá trị cũ hơn so với write đã từng được primary cũ ACK nhưng chưa replicate.

Khi API có yêu cầu “read-your-writes” hoặc transaction quan trọng, phải định nghĩa khả năng retry/reconcile và xử lý tình huống state lùi sau failover. Không tự chuyển hướng các nghiệp vụ nhạy cảm sang replica read mà không đánh giá staleness.

## 15. Các chỉ số và cảnh báo cần giám sát

### 15.1. Theo dõi cả control plane và data plane

| Lớp | Chỉ số/lệnh | Cần phát hiện |
|---|---|---|
| Sentinel reachability | TCP/health tới từng Sentinel | Voter bị cách ly |
| Quorum/majority | `SENTINEL CKQUORUM mymaster` | Không đủ khả năng quyết định failover |
| Discovery | `SENTINEL SENTINELS mymaster` | Thiếu peer hoặc cấu hình không đồng nhất |
| Primary status | `SENTINEL MASTER mymaster` | `s_down`, `o_down`, epoch, địa chỉ cũ |
| Replica status | `SENTINEL REPLICAS mymaster` | Không có ứng viên hợp lệ |
| Failover log/events | `+odown`, `+elected-leader`, `+switch-master` | Đứt giai đoạn bầu/chuyển đổi |
| Redis replication | `INFO replication` trên data nodes | Lag, disconnect, role khác kỳ vọng |
| Redis persistence | `INFO persistence` | RDB/AOF lỗi hoặc không đạt RPO |
| Application | Pool errors, reconnect, retry, p95/p99 | Ứng dụng không theo primary mới |
| Data correctness | Counter/Set/Stream invariant | Mất/đúp write sau failover |

### 15.2. Alert thiếu đa số khác alert primary down

Có ít nhất ba cảnh báo riêng:

- **Primary down/ODOWN:** nhóm Sentinel xác lập lỗi đối với primary.
- **Sentinel group lacks quorum or majority:** có thể không tự động điều phối failover khi cần.
- **No eligible replica:** có thể bầu leader nhưng không có primary mới.

Gộp cả ba vào một chỉ số “Sentinel unhealthy” sẽ làm root cause analysis khó khăn. Tương tự, application write error có thể xảy ra do pool vẫn trỏ old primary, dù Sentinel đã báo `+switch-master`.

### 15.3. Kiểm tra từ nhiều Sentinel

Một checklist read-only trên các node Sentinel lab:

~~~redis
SENTINEL CKQUORUM mymaster
SENTINEL MASTER mymaster
SENTINEL SENTINELS mymaster
SENTINEL REPLICAS mymaster
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
~~~

So sánh:

1. Số peer được biết đến và những địa chỉ thực tế reachable.
2. Quorum cấu hình trên từng node có đồng nhất không.
3. Trạng thái `s_down`/`o_down`.
4. Epoch và primary address có hội tụ không.
5. Danh sách replica còn có thể promote không.
6. Sau failover, các Redis nodes nhận đúng role/replication link không.

Đừng dựa vào một lần chạy `CKQUORUM` trước sự cố để chứng minh sau đó mạng vẫn đủ điều kiện.

### 15.4. Latency và failover duration

Một mục tiêu HA phải được đo bằng:

- **Time to SDOWN:** từ lúc mất khả năng truy cập đến khi node cục bộ phát hiện.
- **Time to ODOWN:** tới lúc các quan sát đạt quorum.
- **Time to leader authorization:** từ ODOWN tới khi leader được đa số bầu.
- **Time to promote:** tới khi primary mới trả lời theo vai trò mới.
- **Time to client recovery:** tới khi ứng dụng Java thực sự đọc/ghi lại thành công.
- **Potential data loss:** những write có thể bị mất do replication bất đồng bộ.

Tổng thời gian downtime ở ứng dụng có thể **dài hơn** thời gian Sentinel đổi primary. Cần test pool reconnect, TLS/auth, DNS/network và application timeout.

## 16. Bảo mật và giới hạn vận hành

### 16.1. Chỉ mở cổng và quyền cần thiết

Trong ví dụ, Sentinel dùng cổng `26379` và Redis data node dùng `6379`. Hai cổng này là **mặc định/thông dụng**, không phải bắt buộc ở mọi môi trường.

Cần:

- Network segmentation cho Sentinel ↔ Sentinel, Sentinel ↔ Redis data nodes và client ↔ Sentinel.
- ACL/authentication cho lệnh Sentinel và thao tác quản lý replication theo Redis version.
- TLS khi môi trường yêu cầu, kiểm tra certificate và hostname.
- Giới hạn lệnh can thiệp như `SENTINEL FAILOVER`, `SENTINEL SET` hoặc reset cấu hình cho tài khoản runtime.
- Log và audit các thay đổi quorum, timeout, master configuration.
- Không truyền credential qua nội dung bài học, commit hoặc log.

Nếu service có quyền hỏi master address nhưng không thể xem chi tiết danh sách Sentinel, đó có thể là thiết kế phân quyền có chủ đích. Không tự nâng quyền chỉ để tiện quan sát.

### 16.2. Sentinel configuration là state cần quản trị

Sentinel có thể tự cập nhật tệp cấu hình khi topology/epoch thay đổi. Việc triển khai container với root filesystem hoặc config file read-only phải được thiết kế cẩn thận, để Sentinel không mất khả năng lưu cấu hình theo cơ chế cần thiết.

Không ghi đè file cấu hình đã được Sentinel cập nhật bằng một bản cũ trỏ primary đã thất bại, đặc biệt khi nhiều instance được restart đồng loạt.

### 16.3. DNS, NAT và địa chỉ được công bố

Sentinel có thể không khám phá hoặc liên lạc được peer do:

- Địa chỉ IP/port được Redis hoặc Sentinel công bố không truy cập được từ host khác.
- NAT/container mapping không khớp port bên trong/bên ngoài.
- Firewall chỉ cho phép client tới primary nhưng chặn Sentinel↔Sentinel.
- DNS không ổn định hoặc dùng hostname không phù hợp với cách version Redis resolve.
- Cluster manager thay IP sau restart mà không cập nhật hệ thống.

Chỉ một port `26379` mở với application chưa đủ để đảm bảo Sentinel voters trao đổi được với nhau. Kiểm tra **đường mạng theo cả hai chiều** giữa các failure domain.

### 16.4. Không dùng manual failover thay cho bài thử quorum

`SENTINEL FAILOVER mymaster` là lệnh điều khiển, **không phải truy vấn kiểm tra số phiếu**. Nó có semantics khác tình huống automatic failover sau ODOWN và có thể thay đổi primary hiện hành.

Nếu muốn học quorum/đa số, ưu tiên các lệnh chỉ đọc, mô phỏng có kiểm soát và quan sát event. Chỉ dùng manual failover trên lab khi kế hoạch thực hành yêu cầu, được phép và đã có dữ liệu backup/snapshot phù hợp.

## 17. Tình huống chẩn đoán thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý ban đầu |
|---|---|---|
| Sentinel báo `s_down` nhưng không `o_down` | Không đủ đánh giá down theo quorum | Kiểm tra peer visibility, down-after, network |
| Có `+odown` nhưng không `+elected-leader` | Không đủ đa số hoặc election fail/timeout | `CKQUORUM`, danh sách voters, log epoch |
| `CKQUORUM` fail khi P còn sống | Sentinel group thiếu quorum/đa số, không nhất thiết Redis data lỗi | Khôi phục Sentinel connectivity |
| Có leader nhưng không chọn replica | Replica offline, stale hoặc `replica-priority 0` | `SENTINEL REPLICAS`, `INFO replication` |
| Có replica đủ nhưng promotion timeout | Network/ACL/Redis lỗi hoặc node đích bất ổn | Kiểm tra log promotion, quyền và tải |
| `+switch-master` nhưng Java vẫn lỗi write | Pool/connection chưa chuyển sang primary mới | Refresh discovery, xem app timeout |
| Sentinel mỗi node báo primary khác nhau | Config epoch chưa hội tụ, partition/lag | So sánh epoch, peer connectivity |
| Quorum 2/5 vẫn không failover với 2 node còn sống | 2 chưa đạt majority 3 | Phục hồi ít nhất một voter phù hợp |
| Quorum 4/5, còn 3 Sentinel đồng ý down | Chưa đạt Q4 dù có majority | Rà soát quorum theo SLA |
| P cũ vẫn nhận write sau khi failover | Network partition, old primary chưa bị fencing | Kiểm soát replica-to-write, clients, reconcile |
| Counter giảm sau failover | Write chưa replicate tới replica mới | Phân tích RPO/replication lag |
| Một Sentinel không thấy peer | Firewall, bind/announce IP, discovery hoặc ACL | Kiểm tra network hai chiều, config |
| Sentinel restart rồi quên primary mới | Tệp cấu hình không ghi được/rollback config cũ | Xác minh config persistence và epoch |
| Redis replica ở cluster slot khác | Nhầm Sentinel với Redis Cluster | Thiết kế đúng HA vs sharding |
| Failover rất chậm | Timeout/promotion/replication/client reconnect | Đo từng pha thay vì chỉ tổng downtime |
| Retry tăng gấp đôi counter | Client timeout rồi retry non-idempotent | Idempotency key và đối soát |

## 18. Bài thực hành

**Phạm vi:** chỉ thực hiện trên Redis lab/staging, không dừng primary production hoặc thay quorum của hệ thống đang phục vụ. Dùng dữ liệu kiểm thử và snapshot/backup phù hợp trước fault injection.

### Bài 1 — Phân biệt node dữ liệu và voter

Vẽ 1 primary, 2 replica và 3 Sentinel. Đánh dấu node nào chứa dữ liệu, node nào bỏ phiếu leader, node nào được promote.

**Yêu cầu:** giải thích vì sao 2 replica dữ liệu không được tính là 2 phiếu Sentinel, và `WAIT` không tương đương `SENTINEL CKQUORUM`.

### Bài 2 — Tính majority

Tính majority với `N=1,2,3,4,5,7` bằng công thức `floor(N/2)+1`.

**Yêu cầu:** xác định số voter còn cần reachable nếu mất 1 hoặc 2 Sentinel, giải thích vì sao N=4 phải có 3 phiếu trong khi N=3 chỉ cần 2.

### Bài 3 — Ba Sentinel và quorum 2

~~~text
N=3, Q=2
S1: P SDOWN
S2: P SDOWN
S3: P reachable
~~~

**Yêu cầu:** giải thích điều kiện ODOWN, leader election và tình huống S1/S2 bị mất kết nối với S3. Trường hợp nào hai Sentinel có thể được ủy quyền failover? Khi nào vẫn không có replica để promote?

### Bài 4 — Năm Sentinel, quorum 2 và partition 2–3

~~~text
Partition A: S1, S2 thấy P down, không tới S3–S5
Partition B: S3, S4, S5 còn liên lạc nhau
N=5, Q=2
~~~

**Yêu cầu:** giải thích tại sao A có thể đủ ODOWN nhưng thiếu majority 3. Nếu B thấy primary khỏe thì có nên failover không?

### Bài 5 — Quorum lớn hơn đa số

~~~text
N=5, Q=4
Chỉ S1,S2,S3 thấy P down; S4,S5 vẫn thấy P.
~~~

**Yêu cầu:** tại sao ba Sentinel là majority nhưng chưa đủ ODOWN? Điều gì thay đổi khi S4 cũng đánh giá P down?

### Bài 6 — Kiểm tra CKQUORUM và discovery

Tại từng Sentinel lab có quyền đọc:

~~~redis
SENTINEL CKQUORUM mymaster
SENTINEL MASTER mymaster
SENTINEL SENTINELS mymaster
SENTINEL REPLICAS mymaster
~~~

**Yêu cầu:** đối chiếu quorum, số peer, flags, replica status. `CKQUORUM` báo OK có chứng minh Redis vừa thực hiện failover hay không?

### Bài 7 — Lỗi replica-priority 0

Giả sử cả hai replica đều `replica-priority 0`.

**Yêu cầu:** mô tả hệ quả dù N=3 Q=2, ODOWN và election đều đạt. Tại sao Sentinel không thể promote một node chỉ dựa vào đa số phiếu?

### Bài 8 — Quan sát failover ở môi trường staging

Dùng nhóm Sentinel lab và Redis primary/replicas đã có backup. Theo runbook được phép, mô phỏng primary không truy cập được; quan sát log `+sdown`, `+odown`, `+elected-leader`, `+switch-master` và trạng thái role của Redis nodes.

**Yêu cầu:** đo time to SDOWN, ODOWN, promotion và time to client recovery. Không kết luận chỉ bằng thời gian `+switch-master`.

### Bài 9 — Java/JedisSentinelPool

Dùng ví dụ `SentinelClientDemo` với ba endpoint Sentinel trên lab.

**Yêu cầu:** ứng dụng có thể tiếp tục lấy resource sau failover như thế nào? Vì sao một `INCR` bị timeout không được retry mù? Lập kế hoạch requestId/đối soát.

### Bài 10 — Kịch bản mất write

Primary ACK `INCR counter` nhưng chưa replicate đến replica được promote.

**Yêu cầu:** mô tả trạng thái trước và sau failover, ý nghĩa RPO, tại sao quorum/đa số thành công không bảo đảm counter giữ nguyên giá trị mới nhất.

### Bài 11 — Cấu hình bị stale

Một Sentinel restart từ file cấu hình cũ trỏ primary đã bị thay thế.

**Yêu cầu:** liệt kê các chỉ số/điều kiện cần xác minh: config epoch, discovery, quyền ghi cấu hình và khả năng hội tụ lại. Tại sao không được ghi đè mọi sentinel.conf bằng một bản cũ?

### Bài 12 — Thiết kế cảnh báo

Thiết kế alert riêng cho (a) primary SDOWN/ODOWN, (b) CKQUORUM fail, (c) không có eligible replica, (d) client write failure sau switch-master, (e) replication lag và (f) data invariant mismatch.

**Yêu cầu:** nêu chủ thể phải phản ứng và rủi ro nếu chỉ có một alert “Redis down”.

## 19. Câu hỏi tự kiểm tra

1. Sentinel là data node, Redis Cluster hay control plane cho primary–replica?
2. Có bao nhiêu Sentinel voter nếu có một primary, hai replica, ba Sentinel?
3. `SDOWN` là nhận định cục bộ của ai và có thể sai theo network partition không?
4. `ODOWN` đối với primary được xác lập theo ngưỡng nào?
5. Quorum trong `sentinel monitor mymaster host port 2` là gì?
6. Quorum 2 có nghĩa được mất hai Sentinel mà vẫn failover không?
7. Đa số trong nhóm N=3, N=5 được tính như thế nào?
8. Vì sao Q=2 ở N=5 không có nghĩa hai Sentinel đủ quyền bầu leader?
9. Nếu Q=4 ở N=5 và chỉ ba Sentinel thấy primary down, có ODOWN không?
10. Một nhóm ba Sentinel đạt majority nhưng không thấy primary down có nên failover không?
11. `SENTINEL CKQUORUM mymaster` kiểm tra điều gì và **không** chứng minh gì?
12. Vì sao `SENTINEL SENTINELS mymaster` trên một node có thể khác ở node khác?
13. Configuration epoch giải quyết vấn đề gì trong điều phối failover?
14. Một leader được bầu có tự động bảo đảm promotion thành công không?
15. `replica-priority 0` ảnh hưởng việc chọn primary mới ra sao?
16. Những yếu tố nào khiến replica bị loại khỏi danh sách ứng viên?
17. Vì sao một replica có replication offset lớn hơn vẫn có thể không được chọn?
18. Sentinel failover có bảo đảm mọi write được primary ACK đều tồn tại sau promotion không?
19. Redis replication bất đồng bộ tạo rủi ro nào khi failover?
20. Làm thế nào old primary có thể còn nhận write trong lúc phân vùng?
21. Tại sao client Java không nên hardcode địa chỉ Redis primary?
22. `JedisSentinelPool` giúp gì và không giúp gì về exactly-once?
23. `SENTINEL FAILOVER` có phải lệnh kiểm tra quorum chỉ đọc không?
24. `down-after-milliseconds` có bảo đảm thời gian failover tổng cộng không?
25. `parallel-syncs` có phải số phiếu bầu cần thiết không?
26. Tại sao cần phân bố Sentinel qua failure domain độc lập?
27. Sentinel và Redis Cluster khác nhau thế nào về sharding?
28. Có những nguyên nhân nào khiến `+odown` xuất hiện mà `+switch-master` không xuất hiện?
29. Sau failover, tại sao phải đo thời gian client phục hồi và đối soát dữ liệu?
30. Hãy nêu ba điều kiện quan trọng: phát hiện lỗi, ủy quyền leader, promotion thành công.

## 20. Tổng kết: quorum không phải đa số và không phải bảo đảm dữ liệu

| Điều cần trả lời | Thành phần/cơ chế liên quan | Kết luận |
|---|---|---|
| Một Sentinel tự thấy primary hỏng? | `SDOWN`, `down-after-milliseconds` | Nhận định cục bộ |
| Đủ Sentinel đồng ý primary hỏng? | **Quorum Q**, `ODOWN` | Điều kiện phát hiện lỗi |
| Ai được phép điều phối? | **Majority** của nhóm Sentinel đã biết, leader election, epoch | Điều kiện ủy quyền |
| Có thể tạo primary mới? | Replica eligibility, promotion, timeouts | Điều kiện hoàn tất |
| Client biết primary mới? | Sentinel discovery, client reconnect | Điều kiện phía ứng dụng |
| Dữ liệu đã đầy đủ và bền vững? | Redis replication, RDB/AOF, backup, business invariant | **Không suy từ quorum** |
| Bài thử kiểm tra đủ quyền bầu? | `SENTINEL CKQUORUM` | Hữu ích nhưng chưa chứng minh failover |
| Bài thử kiểm tra kết quả cuối? | Fault injection trên lab + app/data validation | Đánh giá end-to-end |

**Ghi nhớ:** Trong Redis Sentinel, **quorum** là ngưỡng các Sentinel đồng ý primary bị lỗi để xác lập `ODOWN`; **đa số** là điều kiện bầu leader được ủy quyền thực hiện failover. Cả hai phải phù hợp với nhau, nhưng **không thay thế được replica đủ điều kiện** hoặc mạng/ACL cho promotion. Sau khi đổi primary, client còn phải khám phá địa chỉ mới và ứng dụng cần kiểm tra dữ liệu; **quorum Sentinel không phải quorum xác nhận write và không bảo đảm zero data loss**. Hãy kiểm tra `CKQUORUM`, peer discovery, replica health, config epoch, client recovery và đối soát sau failover, không chỉ đếm số Sentinel đang chạy.
