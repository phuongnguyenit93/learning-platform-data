# Cân bằng tải giữa các luồng hoặc bộ xử lý

## 1. Vì sao cần cân bằng tải?

Một chương trình có thể tạo nhiều công việc và thực hiện chúng đồng thời trên nhiều luồng hoặc bộ xử lý. Nếu một luồng phải xử lý quá nhiều việc trong khi luồng khác gần như nhàn rỗi, tổng thời gian hoàn tất có thể bị quyết định bởi luồng bận nhất. Tài nguyên tính toán còn trống ở nơi khác không được sử dụng hiệu quả.

**Cân bằng tải (load balancing)** là việc phân phối hoặc điều chỉnh công việc giữa các đơn vị thực thi để sử dụng năng lực sẵn có hiệu quả hơn. Đơn vị thực thi có thể là luồng, worker, lõi CPU, bộ xử lý logic hoặc một tài nguyên tính toán khác tùy phạm vi hệ thống.

Ví dụ, một dịch vụ nhận 1.000 yêu cầu. Nếu tất cả yêu cầu đều được đưa vào một worker, các worker còn lại có thể nhàn rỗi trong khi hàng đợi của worker đầu tiên tiếp tục dài ra. Nếu công việc được phân phối hợp lý, nhiều worker có thể xử lý song song và giảm thời gian chờ.

Tuy nhiên, cân bằng tải không đơn giản là chia đều số lượng công việc. Một tác vụ có thể mất vài mili giây, trong khi tác vụ khác cần vài giây; một lõi xử lý có thể nhanh hơn lõi khác; việc di chuyển tác vụ có thể làm mất dữ liệu trong cache; và nhiều worker cùng làm việc có thể tranh chấp khóa hoặc băng thông bộ nhớ. Vì vậy, mục tiêu là **cải thiện hiệu quả tổng thể mà vẫn giữ đúng kết quả, giới hạn tài nguyên và yêu cầu phản hồi**.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là các cơ chế và dịch vụ phục vụ việc thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài này mô tả các nguyên tắc cân bằng tải ở mức runtime, hệ điều hành và hệ thống đa xử lý; thuật toán cụ thể phụ thuộc kiến trúc và workload.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lập lịch (scheduling) với cân bằng tải (load balancing).
2. Giải thích cách phân phối công việc tĩnh, động và kết hợp.
3. Mô tả work sharing, work stealing, worker pool và hàng đợi công việc.
4. Nhận biết ảnh hưởng của affinity, cache, NUMA và bộ xử lý không đồng nhất.
5. Phân biệt workload CPU-bound, I/O-bound và tác động của oversubscription.
6. Chọn chỉ số đo và chiến lược cân bằng phù hợp với throughput, latency, fairness và chi phí điều phối.

## 2. Phân biệt lập lịch và cân bằng tải

Hai khái niệm liên quan nhưng giải quyết hai câu hỏi khác nhau:

- **Scheduling (lập lịch):** quyết định công việc hoặc luồng nào được thực thi, khi nào và trên tài nguyên nào.
- **Load balancing (cân bằng tải):** phân phối công việc sao cho tải giữa các đơn vị thực thi phù hợp với năng lực và mục tiêu của hệ thống.

Một scheduler có thể lập lịch đúng thứ tự ưu tiên nhưng vẫn để tải mất cân đối. Ngược lại, một cơ chế cân bằng có thể phân phối công việc tương đối đều nhưng vẫn cần scheduler quyết định thời điểm mỗi luồng được chạy trên CPU.

### 2.1. Hai tầng điều phối thường gặp

Trong một ứng dụng đa luồng, có thể tồn tại ít nhất hai tầng:

1. **Runtime hoặc ứng dụng:** phân phối tác vụ tới worker, luồng xử lý hoặc hàng đợi.
2. **Hệ điều hành:** lập lịch các luồng có thể chạy lên các bộ xử lý logic.

Ví dụ:

~~~text
Các tác vụ của ứng dụng
          |
          v
Runtime phân phối tác vụ
          |
     +----+----+
     v         v
  Worker A  Worker B
     |         |
     +----+----+
          |
          v
Các luồng runnable được hệ điều hành lập lịch
          |
     +----+----+
     v         v
  CPU core 0 CPU core 1
~~~

Runtime có thể quyết định tác vụ nào thuộc worker nào. Hệ điều hành quyết định luồng nào thực sự được chạy trên lõi nào tại từng thời điểm. Một tầng có thể làm thay đổi điều kiện mà tầng kia nhìn thấy.

### 2.2. Tác vụ, luồng và bộ xử lý không phải cùng một thứ

| Khái niệm | Vai trò |
| --- | --- |
| **Task/job** | Đơn vị công việc mà ứng dụng muốn hoàn thành. |
| **Thread/worker** | Ngữ cảnh thực thi có thể nhận và chạy công việc. |
| **Processor/core** | Tài nguyên phần cứng thực thi lệnh; một core có thể hỗ trợ nhiều luồng phần cứng tùy kiến trúc. |
| **Queue** | Nơi lưu các công việc đang chờ được nhận. |
| **Scheduler** | Thành phần quyết định thứ tự hoặc vị trí thực thi. |

Một task không nhất thiết tương ứng một thread. Một worker có thể xử lý nhiều task lần lượt; một task cũng có thể được chia thành nhiều phần chạy trên nhiều worker nếu thuật toán cho phép.

## 3. Cân bằng tải tối ưu điều gì?

Không có một mục tiêu duy nhất phù hợp với mọi hệ thống. Một chiến lược có thể tăng thông lượng nhưng làm độ trễ của một số yêu cầu tăng; chiến lược khác có thể công bằng hơn nhưng giảm mức sử dụng cache.

Các mục tiêu thường gặp:

- **Throughput:** số công việc hoàn tất trong một đơn vị thời gian.
- **Latency:** thời gian từ khi công việc được nhận tới khi hoàn tất.
- **Tail latency:** độ trễ ở nhóm yêu cầu chậm, thường theo dõi p95, p99 hoặc percentile khác.
- **Utilization:** mức sử dụng tài nguyên tính toán.
- **Fairness:** mức độ công bằng giữa worker, tác vụ, người dùng hoặc nhóm công việc.
- **Responsiveness:** khả năng phản hồi nhanh với công việc tương tác hoặc có ưu tiên.
- **Predictability:** khả năng dự đoán thời gian hoàn tất và đáp ứng deadline.
- **Efficiency:** phần công việc hữu ích so với chi phí điều phối, đồng bộ và di chuyển dữ liệu.

### 3.1. Chia đều số lượng không đồng nghĩa chia đều tải

Giả sử có hai worker và bốn tác vụ:

| Tác vụ | Thời gian ước tính |
| --- | ---: |
| A | 1 giây |
| B | 1 giây |
| C | 8 giây |
| D | 8 giây |

Nếu chia A, B cho worker thứ nhất và C, D cho worker thứ hai, số tác vụ mỗi worker đều bằng hai nhưng tải thời gian khác nhau. Worker thứ nhất hoàn tất sau khoảng 2 giây, worker thứ hai cần khoảng 16 giây nếu xử lý tuần tự. Tổng thời gian của nhóm bị chi phối bởi worker thứ hai.

Một cách phân phối tốt hơn là mỗi worker nhận một tác vụ dài và một tác vụ ngắn. Tuy nhiên, thời gian thực tế có thể không biết trước; khi đó cần phân phối động hoặc điều chỉnh trong lúc chạy.

### 3.2. Không phải lúc nào cũng cần tải bằng nhau

Nếu một bộ xử lý nhanh gấp đôi bộ xử lý khác, giao cho chúng số công việc bằng nhau có thể làm bộ xử lý chậm trở thành nút thắt. Mục tiêu thường là tải tương xứng với **năng lực xử lý**, không phải số lượng tuyệt đối bằng nhau.

## 4. Những nguyên nhân làm tải mất cân đối

Tải có thể mất cân đối do nhiều nguyên nhân:

1. **Thời gian tác vụ khác nhau:** một số đầu vào khó xử lý hơn hoặc có kích thước lớn hơn.
2. **Tải đến theo đợt:** một worker nhận nhiều yêu cầu liên tiếp trong khi worker khác ít việc.
3. **Phân vùng dữ liệu lệch:** một partition chứa nhiều bản ghi hoặc khóa nóng hơn các partition khác.
4. **Blocking:** worker bị chặn khi chờ I/O, khóa hoặc dịch vụ ngoài.
5. **Tài nguyên không đồng nhất:** các lõi hoặc máy có năng lực khác nhau.
6. **Tranh chấp tài nguyên dùng chung:** khóa, cache line, băng thông bộ nhớ hoặc thiết bị I/O.
7. **Phụ thuộc giữa các tác vụ:** một số công việc phải chờ kết quả từ công việc khác.
8. **Ưu tiên và deadline khác nhau:** công việc quan trọng có thể cần được phục vụ trước.
9. **Affinity và locality:** một worker có lợi thế khi tiếp tục xử lý dữ liệu đang ở cache hoặc vùng NUMA gần nó.
10. **Tác vụ không thể chia nhỏ:** một công việc dài không thể dễ dàng phân phối lại giữa chừng.

Trước khi chọn thuật toán, cần xác định nguồn mất cân đối nằm ở phân phối tác vụ, năng lực bộ xử lý, thời gian chờ I/O hay tranh chấp tài nguyên.

## 5. Phân phối tĩnh

**Static scheduling (lập lịch/phân phối tĩnh)** chia công việc cho các worker hoặc bộ xử lý trước khi bắt đầu, dựa trên số lượng, vị trí hoặc quy tắc phân vùng đã biết.

Ví dụ, một tập dữ liệu gồm 12 phần tử được chia thành ba nhóm cố định:

~~~text
Worker A: 1, 2, 3, 4
Worker B: 5, 6, 7, 8
Worker C: 9, 10, 11, 12
~~~

### 5.1. Ưu điểm

- Chi phí điều phối thấp sau khi phân chia.
- Dễ dự đoán worker nào xử lý phần dữ liệu nào.
- Có thể giữ locality tốt nếu dữ liệu được đặt gần worker.
- Phù hợp với tác vụ đồng đều và số lượng công việc biết trước.
- Dễ kiểm thử tính đúng đắn của phân vùng.

### 5.2. Hạn chế

- Nếu thời gian xử lý khác nhau, worker hoàn tất sớm có thể phải chờ.
- Nếu tải đầu vào thay đổi, phân chia ban đầu có thể nhanh chóng mất cân đối.
- Partition lệch có thể tạo worker nóng kéo dài.
- Việc thay đổi số worker có thể yêu cầu chia lại công việc.

### 5.3. Khi nào phù hợp?

Phân phối tĩnh phù hợp khi các đơn vị công việc có chi phí gần nhau, số lượng biết trước và dữ liệu có thể chia đều theo một tiêu chí đáng tin cậy. Ví dụ là xử lý từng khối ảnh cùng kích thước với phép biến đổi tương tự hoặc tính toán trên các phần tử có chi phí gần đồng nhất.

## 6. Phân phối động

**Dynamic scheduling (phân phối động)** quyết định worker nào nhận công việc tiếp theo trong lúc hệ thống đang chạy. Công việc thường được đưa vào hàng đợi chung hoặc hàng đợi cục bộ; worker nhận việc khi sẵn sàng.

~~~text
              Hàng đợi công việc
            +--------------------+
            | Task A, B, C, D... |
            +---------+----------+
                      |
          +-----------+-----------+
          |           |           |
          v           v           v
       Worker A   Worker B    Worker C
       nhận việc   nhận việc    nhận việc
~~~

### 6.1. Ưu điểm

- Worker rảnh có thể nhận việc tiếp theo mà không phải chờ một phân vùng cố định.
- Thích ứng tốt hơn khi thời gian tác vụ không đồng đều.
- Có thể hấp thụ tải đến theo đợt nếu hàng đợi có giới hạn phù hợp.
- Dễ kết hợp với worker pool và số lượng worker thay đổi.

### 6.2. Chi phí

- Cần quản lý hàng đợi và đồng bộ việc lấy công việc.
- Nhiều worker tranh cùng hàng đợi có thể gây contention.
- Tác vụ có thể chạy trên worker khác nơi dữ liệu đang nằm, làm giảm locality.
- Công việc nhỏ có thể tốn chi phí điều phối lớn so với thời gian xử lý.

### 6.3. Kích thước công việc (chunk size)

Nếu chia công việc thành các chunk quá nhỏ, worker phải lấy việc liên tục và chi phí quản lý tăng. Nếu chunk quá lớn, một worker có thể giữ phần việc dài trong khi worker khác đã hết việc.

Kích thước chunk nên cân bằng:

- Thời gian xử lý mỗi chunk.
- Chi phí lấy việc và đồng bộ.
- Độ lệch giữa các chunk.
- Dung lượng dữ liệu và locality.
- Khả năng hủy hoặc điều chỉnh công việc.

Với workload khó dự đoán, chunk nhỏ hơn có thể giúp cân bằng tốt hơn, nhưng vẫn phải đủ lớn để chi phí điều phối không chiếm phần đáng kể.

## 7. Work sharing và work stealing

Hai chiến lược phổ biến cho runtime có nhiều worker là **work sharing** và **work stealing**.

### 7.1. Work sharing

Trong work sharing, worker hoặc bộ điều phối chủ động chuyển một phần công việc từ nơi đang bận sang nơi ít bận hơn.

~~~text
Worker A: [A1][A2][A3][A4][A5]
Worker B: [B1]

Chuyển A5 sang B:

Worker A: [A1][A2][A3][A4]
Worker B: [B1][A5]
~~~

Ưu điểm là có thể xử lý điểm nóng sớm. Nhược điểm là cần theo dõi tải và quyết định khi nào, chuyển việc nào, chuyển sang đâu. Nếu chuyển quá thường xuyên, chi phí di chuyển có thể lớn hơn lợi ích.

### 7.2. Work stealing

Trong work stealing, mỗi worker thường có hàng đợi công việc riêng. Worker hết việc có thể tìm và lấy một công việc từ hàng đợi của worker khác.

~~~text
Trước khi steal:
Worker A: [A1][A2][A3][A4]
Worker B: []
Worker C: [C1][C2]

Worker B rảnh, lấy một phần việc từ A:

Worker A: [A1][A2]
Worker B: [A3][A4]
Worker C: [C1][C2]
~~~

Các runtime có thể lấy từ đầu hoặc cuối hàng đợi theo cấu trúc dữ liệu và thuật toán. Mục tiêu là để worker rảnh tự tìm việc, giảm nhu cầu một bộ điều phối trung tâm phải phân phối mọi tác vụ.

### 7.3. Ưu điểm và giới hạn

Work stealing thường hữu ích với workload có nhiều tác vụ nhỏ hoặc cây công việc được sinh ra trong lúc chạy. Nó có thể giữ phần lớn thao tác trong hàng đợi cục bộ và chỉ cần tranh chấp khi worker rảnh đi lấy việc nơi khác.

Tuy nhiên:

- Việc steal có thể làm mất locality.
- Một worker có thể đang xử lý dữ liệu liên quan tới các tác vụ còn lại ở hàng đợi của nó.
- Hàng đợi và thao tác steal cần đồng bộ an toàn.
- Nếu công việc không thể tách hoặc di chuyển, hiệu quả steal bị giới hạn.
- Nhiều worker cùng đi tìm việc có thể tạo chi phí thăm dò.

Work stealing là chiến lược phân phối công việc, không phải bảo đảm rằng mọi worker luôn có tải bằng nhau.

## 8. Hàng đợi công việc và worker pool

**Worker pool** là nhóm worker được tạo và tái sử dụng để thực hiện nhiều công việc. Thay vì tạo một luồng mới cho mỗi yêu cầu, ứng dụng đưa công việc vào hàng đợi và worker lấy việc khi sẵn sàng.

~~~text
Yêu cầu mới
    |
    v
Hàng đợi có giới hạn
    |
    +------> Worker 1
    +------> Worker 2
    +------> Worker 3
    |
    v
Kết quả / trạng thái hoàn tất
~~~

### 8.1. Lợi ích của worker pool

- Giảm chi phí tạo và hủy luồng liên tục.
- Giới hạn số lượng worker đồng thời.
- Tách tốc độ nhận việc khỏi tốc độ xử lý.
- Tạo điểm kiểm soát để áp dụng backpressure.
- Có thể quan sát độ dài hàng đợi và thời gian chờ.

### 8.2. Hàng đợi cần có giới hạn

Hàng đợi không giới hạn có thể tích lũy công việc nhanh hơn tốc độ worker xử lý. Mỗi phần tử có thể giữ payload, buffer hoặc tham chiếu tới dữ liệu lớn. Khi hàng đợi tăng mãi, hệ thống có thể cạn bộ nhớ dù số worker không đổi.

Hàng đợi có giới hạn buộc ứng dụng phải chọn chính sách khi đầy:

- Chặn bên gửi trong thời gian hữu hạn.
- Từ chối yêu cầu mới.
- Trả trạng thái bận hoặc yêu cầu thử lại sau.
- Loại bỏ công việc tùy chọn hoặc đã hết hạn nếu hợp đồng cho phép.
- Ghi công việc vào một hàng đợi bền vững bên ngoài nếu phù hợp.

### 8.3. Kích thước pool không nhất thiết bằng số lõi

Với workload CPU-bound, số worker chạy đồng thời thường được đặt gần số bộ xử lý có thể sử dụng, sau đó đo và điều chỉnh. Với workload I/O-bound, một số worker có thể đang chờ I/O nên số worker có thể lớn hơn số lõi. Nhưng tạo quá nhiều worker vẫn gây chi phí stack, bộ nhớ, chuyển ngữ cảnh và tranh chấp.

Không có một con số tối ưu áp dụng cho mọi workload. Cần xét thời gian CPU thực tế, thời gian chờ, quota CPU, số lõi khả dụng và mức đồng thời của ứng dụng.

## 9. CPU-bound và I/O-bound

Loại workload ảnh hưởng trực tiếp tới cách cân bằng:

- **CPU-bound:** phần lớn thời gian dùng CPU để tính toán.
- **I/O-bound:** phần lớn thời gian chờ đọc/ghi tệp, mạng, cơ sở dữ liệu hoặc thiết bị.
- **Mixed workload:** xen kẽ tính toán và chờ tài nguyên.

| Đặc điểm | CPU-bound | I/O-bound |
| --- | --- | --- |
| Nút thắt chính | Năng lực tính toán | Độ trễ hoặc thông lượng I/O |
| Số worker | Thường gần số lõi khả dụng là điểm bắt đầu để đo | Có thể nhiều hơn số lõi do một số worker đang chờ |
| Rủi ro khi tăng worker | Tranh CPU, cache và băng thông bộ nhớ | Tăng kết nối, buffer, hàng đợi và áp lực lên dịch vụ ngoài |
| Cách cải thiện | Chia việc, vector hóa, locality, giảm contention | I/O bất đồng bộ, pipeline, giới hạn đồng thời và backpressure |

### 9.1. Worker bị chặn có thể làm mất cân bằng

Nếu worker pool có số luồng cố định và tất cả worker bị chặn chờ một dịch vụ ngoài, công việc khác có thể không được xử lý dù CPU còn rảnh. Khi đó, vấn đề không nằm ở thiếu lõi CPU mà ở việc worker bị chiếm trong lúc chờ.

Có thể cân nhắc:

- I/O bất đồng bộ để không giữ worker trong suốt thời gian chờ.
- Tách pool cho nhóm công việc có đặc tính khác nhau.
- Đặt timeout và giới hạn số yêu cầu chờ.
- Dùng semaphore hoặc admission control để giới hạn tải tới dịch vụ ngoài.

### 9.2. Không dùng thêm worker để che một nút thắt bên ngoài

Nếu cơ sở dữ liệu đã quá tải, tăng số worker gửi truy vấn có thể làm tình trạng nặng hơn. Cân bằng tải phải xét toàn bộ chuỗi xử lý, không chỉ CPU của tiến trình hiện tại.

## 10. Affinity, locality và chi phí di chuyển

**CPU affinity** là mức độ gắn một luồng hoặc công việc với một bộ xử lý hoặc nhóm bộ xử lý cụ thể. **Data locality** là khả năng tiếp tục xử lý gần nơi dữ liệu đang được lưu trong cache hoặc bộ nhớ.

Một worker vừa xử lý dữ liệu X có thể đã đưa X vào cache. Nếu chuyển worker sang lõi khác, dữ liệu có thể cần được nạp lại hoặc truyền qua cơ chế cache coherence. Việc di chuyển có thể giảm lợi ích của cân bằng tải.

### 10.1. Affinity có lợi khi nào?

- Tác vụ lặp lại trên cùng dữ liệu hoặc trạng thái cục bộ.
- Worker sử dụng cache hoặc buffer riêng.
- Dữ liệu được đặt gần một nhóm lõi hoặc node NUMA.
- Chi phí khởi tạo trạng thái cục bộ lớn.

### 10.2. Affinity có thể gây mất cân bằng khi nào?

Nếu một worker bị gắn chặt với một lõi hoặc một partition, tải có thể dồn vào đó trong khi tài nguyên khác rảnh. Ràng buộc affinity quá mạnh làm scheduler khó di chuyển công việc để xử lý mất cân đối.

Một thiết kế tốt thường cân bằng giữa **giữ locality khi có lợi** và **cho phép di chuyển khi lợi ích cân bằng lớn hơn chi phí**.

### 10.3. NUMA

Trong hệ thống NUMA (Non-Uniform Memory Access), thời gian truy cập bộ nhớ phụ thuộc vị trí bộ xử lý so với node bộ nhớ. Một worker chạy trên node này nhưng liên tục truy cập dữ liệu đặt ở node khác có thể chịu chi phí truy cập từ xa.

Chiến lược có thể gồm:

- Phân vùng dữ liệu theo node.
- Tạo worker gần vùng dữ liệu mà chúng thường xử lý.
- Giữ tác vụ tại node hiện tại khi tải còn chấp nhận được.
- Chuyển việc khi mất cân bằng đủ lớn để bù chi phí truy cập từ xa.

NUMA-aware scheduling cần đo trên phần cứng thực tế; việc pin cứng worker vào một node có thể gây mất cân bằng nếu workload thay đổi.

## 11. Bộ xử lý không đồng nhất

Không phải mọi lõi hoặc bộ xử lý đều có năng lực như nhau. Một hệ thống có thể có:

- Lõi hiệu năng cao và lõi tiết kiệm năng lượng.
- Bộ xử lý có xung nhịp, cache hoặc tập lệnh khác nhau.
- CPU và accelerator như GPU hoặc bộ xử lý chuyên dụng.
- Các máy hoặc node có cấu hình khác nhau trong cụm.

Vì vậy, phân phối cùng số lượng tác vụ cho mọi tài nguyên có thể không tạo ra tải cân bằng.

### 11.1. Cân bằng theo năng lực

Nếu một nhóm lõi có năng lực xử lý cao hơn, có thể giao nhiều công việc hơn cho nhóm đó, nhưng cần xét loại công việc. Một tác vụ có thể tận dụng accelerator rất tốt, trong khi tác vụ khác phụ thuộc độ trễ hoặc dữ liệu không phù hợp để chuyển.

### 11.2. Chi phí chuyển dữ liệu

Chuyển công việc từ CPU sang GPU hoặc từ node này sang node khác có thể yêu cầu sao chép dữ liệu, chuyển trạng thái hoặc đồng bộ. Nếu lượng dữ liệu lớn, chi phí chuyển có thể vượt lợi ích tính toán.

Trước khi di chuyển, cần xét:

- Năng lực tài nguyên đích.
- Dữ liệu đã nằm ở đâu.
- Chi phí truyền và chuyển đổi.
- Thời gian khởi động tác vụ.
- Khả năng hủy hoặc phục hồi nếu tài nguyên đích thất bại.

## 12. Các chính sách phân phối công việc

Có nhiều chính sách đơn giản có thể dùng làm điểm bắt đầu. Chúng khác nhau về chi phí và loại thông tin cần có.

| Chính sách | Cách hoạt động | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Round robin** | Phân công lần lượt theo vòng | Đơn giản, phân phối số lượng tương đối đều | Không xét thời gian xử lý hoặc năng lực khác nhau |
| **Random** | Chọn worker ngẫu nhiên | Chi phí quyết định thấp, tránh một số điểm nóng | Có thể tạo lệch ngắn hạn hoặc dài hạn |
| **Least loaded** | Chọn worker có tải đo được thấp nhất | Phản ứng theo trạng thái hiện tại | Đo tải tốn chi phí và có thể lỗi thời ngay sau khi đo |
| **Shortest queue** | Chọn hàng đợi ít phần tử nhất | Đơn giản khi tác vụ gần đồng đều | Số phần tử không phản ánh thời gian còn lại |
| **Weighted distribution** | Phân phối theo trọng số năng lực | Hỗ trợ tài nguyên không đồng nhất | Cần ước lượng trọng số phù hợp |
| **Work stealing** | Worker rảnh lấy việc từ worker khác | Tự cân bằng khi có hàng đợi cục bộ | Có chi phí tìm việc và mất locality |
| **Feedback-based** | Điều chỉnh theo độ trễ, hàng đợi hoặc tải quan sát | Có thể thích ứng với thay đổi | Cần tránh dao động và phản ứng quá mức |

### 12.1. Least loaded cần một thước đo đúng

Chọn worker có ít phần tử nhất chỉ hữu ích khi các phần tử có chi phí tương tự. Nếu một hàng đợi có một tác vụ kéo dài 30 giây và hàng đợi khác có ba tác vụ mất 1 giây, chọn hàng đợi có ít phần tử hơn có thể là quyết định sai.

Có thể dùng ước lượng thời gian còn lại, tổng trọng số công việc, mức CPU gần đây hoặc số tác vụ đang chờ, tùy mức độ có thể đo và chi phí duy trì.

### 12.2. Weighted scheduling

Với tài nguyên có năng lực khác nhau, hệ thống có thể gán trọng số cho mỗi worker. Ví dụ, worker có năng lực 2 đơn vị có thể nhận lượng công việc mục tiêu gấp đôi worker có năng lực 1 đơn vị, nếu loại tác vụ có thể so sánh theo trọng số đó.

Trọng số nên được đo và điều chỉnh theo workload. Một lõi nhanh hơn trong tính toán số học chưa chắc nhanh hơn tương ứng với tác vụ bị giới hạn bởi bộ nhớ hoặc I/O.

### 12.3. Feedback và tránh dao động

Một bộ điều phối có thể tăng hoặc giảm số worker hoạt động dựa trên độ dài hàng đợi, CPU hoặc latency. Nếu phản ứng quá nhanh, hệ thống có thể liên tục tạo/hủy worker hoặc chuyển tải qua lại giữa các node.

Có thể giảm dao động bằng:

- Ngưỡng bật/tắt khác nhau (hysteresis).
- Thời gian quan sát tối thiểu.
- Giới hạn tốc độ thay đổi.
- Dùng trung bình trượt hoặc nhiều mẫu thay vì một điểm đo.
- Đặt giới hạn trên/dưới cho số worker và lượng công việc di chuyển.

## 13. Oversubscription và số luồng quá lớn

**Oversubscription** xảy ra khi số luồng có thể chạy hoặc số công việc cạnh tranh vượt đáng kể năng lực thực thi sẵn có. Ví dụ, nhiều chục luồng CPU-bound cùng tranh vài lõi CPU.

Hệ điều hành phải luân phiên cho các luồng chạy, tạo context switch và cạnh tranh cache. Thời gian dành cho điều phối có thể tăng, trong khi mỗi luồng nhận được ít thời gian CPU hơn.

Hậu quả có thể gồm:

- Throughput giảm dù số luồng tăng.
- Latency và tail latency tăng.
- Stack và metadata của luồng tiêu thụ nhiều bộ nhớ.
- Cache locality kém và cache miss tăng.
- Khóa và hàng đợi nội bộ bị tranh chấp.
- Hệ thống khó dự đoán thời gian hoàn tất.

### 13.1. Không phải mọi số luồng lớn đều là oversubscription xấu

Với workload I/O-bound, nhiều luồng có thể hữu ích vì một số đang chờ. Tuy nhiên, nếu tất cả cùng thức dậy và tranh CPU hoặc dịch vụ ngoài, hệ thống vẫn có thể quá tải.

Nên phân biệt:

- Số luồng tồn tại.
- Số luồng runnable đang cạnh tranh CPU.
- Số worker đang thực hiện tính toán.
- Số tác vụ đang chờ I/O.

Chỉ nhìn tổng số luồng không đủ để đánh giá oversubscription.

### 13.2. Giới hạn đồng thời

Worker pool, semaphore, bounded queue và admission control giúp giới hạn số công việc đang hoạt động. Giới hạn phù hợp cần dựa trên ngân sách CPU, bộ nhớ, kết nối và khả năng của dịch vụ phụ thuộc.

## 14. Công bằng, ưu tiên và deadline

Cân bằng tải cần xét không chỉ lượng việc mà còn quyền được phục vụ của từng nhóm công việc.

- **Fairness:** tránh để một nhóm liên tục chiếm tài nguyên khiến nhóm khác bị đói.
- **Priority:** công việc quan trọng có thể được phục vụ sớm hơn.
- **Deadline:** một số công việc cần hoàn tất trước thời điểm xác định.
- **Isolation:** một nhóm tải không được làm cạn tài nguyên của nhóm khác.

### 14.1. Starvation

Nếu worker hoặc scheduler luôn ưu tiên công việc mới có độ ưu tiên cao, công việc ưu tiên thấp có thể chờ mãi. Đây là **starvation**. Cơ chế aging, giới hạn thời gian chờ hoặc phân bổ ngân sách theo nhóm có thể giúp giảm tình trạng này.

### 14.2. Priority inversion

Một tác vụ ưu tiên cao có thể phải chờ khóa do tác vụ ưu tiên thấp đang giữ. Nếu scheduler chỉ nhìn ưu tiên mà không xét quan hệ khóa, tác vụ trung gian có thể tiếp tục chạy và trì hoãn tác vụ quan trọng. Priority inheritance hoặc giao thức khóa phù hợp có thể giảm một số trường hợp priority inversion.

### 14.3. Deadline và cân bằng tải

Đưa một tác vụ tới worker đang ít việc nhất không bảo đảm nó hoàn tất trước deadline. Cần xét thời gian xử lý ước lượng, thời gian chờ, phụ thuộc, độ trễ truyền dữ liệu và tài nguyên cần thiết.

Với hệ thống thời gian thực, lập lịch và phân tích khả năng đáp ứng deadline là bài toán riêng; cân bằng tải chỉ là một phần trong đó.

## 15. Phụ thuộc giữa các tác vụ và critical path

Không phải mọi công việc đều có thể chạy song song. Một số tác vụ phải chờ dữ liệu hoặc kết quả từ tác vụ trước.

~~~text
          Task A
         /      \
        v        v
     Task B    Task C
        \        /
         v      v
          Task D
~~~

Task B và C có thể chạy song song sau A, nhưng D phải chờ cả hai. Đường dài nhất của chuỗi phụ thuộc thường được gọi là **critical path**. Nếu một tác vụ trên critical path bị chậm, thêm worker ở nhánh khác có thể không rút ngắn tổng thời gian.

### 15.1. Cân bằng trong task graph

Runtime có thể ưu tiên tác vụ nằm trên critical path hoặc tác vụ mở khóa nhiều công việc tiếp theo. Chỉ chọn tác vụ có thời gian nhỏ nhất hoặc hàng đợi ngắn nhất có thể làm chậm tiến trình tổng thể.

Một số thuật toán ưu tiên công việc lớn trước để giảm phần đuôi còn lại; thuật toán khác ưu tiên công việc mở rộng được nhiều nhánh song song. Cách phù hợp phụ thuộc cấu trúc đồ thị và mục tiêu.

### 15.2. Granularity và parallelism

Chia một công việc thành quá nhiều task nhỏ làm tăng chi phí lập lịch, truyền dữ liệu và đồng bộ. Chia quá ít làm giảm mức song song và có thể tạo một tác vụ lớn không cân bằng. Cần chọn granularity đủ nhỏ để phân phối nhưng đủ lớn để chi phí điều phối hợp lý.

## 16. Ví dụ tổng hợp: xử lý một tập ảnh

Giả sử một chương trình cần áp dụng bộ lọc lên 1.000 ảnh. Kích thước ảnh và thời gian xử lý có thể khác nhau.

### 16.1. Phân phối tĩnh

Chia 1.000 ảnh thành bốn nhóm, mỗi worker nhận 250 ảnh. Cách này đơn giản nhưng nếu một nhóm chứa nhiều ảnh độ phân giải cao, worker đó có thể hoàn tất muộn hơn.

### 16.2. Phân phối động theo hàng đợi

Đưa từng ảnh hoặc nhóm ảnh nhỏ vào hàng đợi. Worker lấy việc tiếp theo khi hoàn tất ảnh hiện tại. Cách này thích ứng tốt hơn với thời gian xử lý khác nhau, nhưng cần giới hạn hàng đợi và chi phí lấy việc.

### 16.3. Work stealing

Mỗi worker có hàng đợi cục bộ. Worker rảnh có thể lấy một phần công việc từ worker đang có nhiều việc. Cách này giảm nhu cầu điều phối trung tâm nhưng cần cân nhắc ảnh đang nằm trong cache hoặc dữ liệu đã được nạp ở node nào.

### 16.4. Một quy trình lựa chọn

1. Đo thời gian xử lý ảnh theo kích thước và loại bộ lọc.
2. Nếu chi phí gần đồng đều, thử phân phối tĩnh theo khối.
3. Nếu chi phí lệch đáng kể, dùng hàng đợi động hoặc work stealing.
4. Đặt giới hạn số worker theo số lõi và ngân sách bộ nhớ.
5. Giữ buffer tái sử dụng để tránh mỗi ảnh tạo nhiều vùng cấp phát mới.
6. Đo throughput, p95/p99 latency, CPU, hàng đợi và cache miss.
7. Thử các kích thước chunk khác nhau và chọn theo kết quả đo.

Điều quan trọng là không chỉ đo tổng thời gian. Nếu một worker hoàn tất sớm và một worker còn bận lâu, cần tìm nguyên nhân: ảnh nặng, phân vùng lệch, dữ liệu xa NUMA hay tranh chấp tài nguyên.

## 17. Ví dụ tổng hợp: dịch vụ nhận yêu cầu mạng

Một dịch vụ nhận yêu cầu từ mạng, truy vấn cơ sở dữ liệu và tạo phản hồi. Workload có cả thời gian CPU và thời gian chờ I/O.

Nếu dùng một worker pool CPU-bound với số worker gần số lõi nhưng mỗi worker bị chặn trong lúc chờ cơ sở dữ liệu, các worker có thể bị chiếm hết. Yêu cầu mới phải chờ dù CPU còn rảnh.

Một thiết kế có thể:

- Dùng I/O bất đồng bộ để không giữ worker chỉ để chờ phản hồi.
- Giới hạn số truy vấn đồng thời để bảo vệ cơ sở dữ liệu.
- Dùng pool riêng cho tác vụ CPU nặng.
- Dùng hàng đợi có giới hạn và trả trạng thái bận khi quá tải.
- Theo dõi latency của từng giai đoạn để tìm nút thắt thực sự.

~~~text
Yêu cầu mạng
     |
     v
Kiểm tra tải và giới hạn đầu vào
     |
     v
Xử lý I/O bất đồng bộ
     |
     v
Kết quả truy vấn sẵn sàng
     |
     v
Hàng đợi tác vụ CPU có giới hạn
     |
     v
Worker pool xử lý
     |
     v
Gửi phản hồi
~~~

Nếu cơ sở dữ liệu chậm, tăng worker CPU không giải quyết được nút thắt. Nếu tác vụ CPU nặng chiếm hết worker dùng chung, tách pool hoặc giới hạn thời gian xử lý có thể cải thiện khả năng đáp ứng của yêu cầu nhẹ.

## 18. Đo lường và điều chỉnh cân bằng tải

Không nên chọn chiến lược chỉ dựa trên trực giác. Cần quan sát cả công việc, worker, bộ xử lý và tài nguyên phụ thuộc.

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Queue depth** | Số công việc đang chờ ở từng hàng đợi |
| **Queue wait time** | Thời gian công việc chờ trước khi được xử lý |
| **Task duration** | Thời gian thực hiện từng loại tác vụ |
| **Worker utilization** | Tỷ lệ thời gian worker đang xử lý, chờ hoặc nhàn rỗi |
| **CPU utilization** | Mức sử dụng CPU của tiến trình hoặc hệ thống |
| **Throughput** | Số tác vụ hoàn tất trong một đơn vị thời gian |
| **Latency percentiles** | Độ trễ p50, p95, p99 hoặc percentile cần theo dõi |
| **Context switches** | Mức chuyển đổi ngữ cảnh |
| **Migration/steal count** | Số lần chuyển việc hoặc lấy việc từ worker khác |
| **Lock contention** | Mức tranh chấp khóa hoặc cấu trúc dùng chung |
| **Cache/NUMA metrics** | Cache miss, truy cập bộ nhớ từ xa hoặc chỉ số locality nếu có |
| **Resource saturation** | Mức sử dụng bộ nhớ, băng thông, I/O và dịch vụ phụ thuộc |

### 18.1. Đo phân phối, không chỉ trung bình

Hai worker có mức sử dụng trung bình 70% vẫn có thể có hành vi rất khác: một worker luôn ở 70%, worker kia lúc nhàn rỗi lúc bận tối đa. Tương tự, latency trung bình tốt có thể che giấu một nhóm nhỏ yêu cầu chậm nghiêm trọng.

Nên xem phân phối thời gian tác vụ, queue wait, latency percentile và tải theo từng worker hoặc nhóm tài nguyên.

### 18.2. Tìm nút thắt trước khi thêm worker

Nếu CPU đã bão hòa, thêm worker CPU-bound thường làm tăng cạnh tranh. Nếu CPU còn rảnh nhưng queue wait cao, cần xem worker có bị chặn I/O, khóa hoặc giới hạn kết nối không. Nếu worker chạy nhưng throughput không tăng, có thể nút thắt là bộ nhớ, cache coherence hoặc dịch vụ ngoài.

### 18.3. Thử nghiệm có kiểm soát

Khi điều chỉnh số worker, chunk size hoặc chính sách phân phối:

1. Giữ workload đại diện và điều kiện đo ổn định.
2. Thay đổi một nhóm tham số tại một thời điểm.
3. Đo throughput, latency và tài nguyên cùng lúc.
4. Kiểm tra tải thấp, tải cao và đợt tăng đột biến.
5. Xác nhận không làm giảm fairness hoặc vi phạm deadline.
6. Theo dõi sau khi triển khai vì workload thực tế có thể thay đổi.

## 19. Các nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Cân bằng tải nghĩa là chia đều số lượng task.”**  
Thời gian và tài nguyên mỗi task có thể khác nhau. Cần cân bằng theo chi phí hoặc năng lực, không chỉ số lượng.

**Nhầm lẫn 2 — “Scheduling và load balancing là một.”**  
Scheduling quyết định công việc nào chạy khi nào; load balancing điều chỉnh phân phối để sử dụng tài nguyên phù hợp.

**Nhầm lẫn 3 — “Số worker càng nhiều thì chương trình càng nhanh.”**  
Oversubscription, contention, context switch và bộ nhớ phụ trội có thể làm throughput giảm.

**Nhầm lẫn 4 — “Số task trong queue phản ánh chính xác tải.”**  
Một task dài có thể nặng hơn nhiều task ngắn. Cần xét thời gian còn lại hoặc trọng số công việc.

**Nhầm lẫn 5 — “Worker rảnh luôn nên lấy việc từ worker khác.”**  
Việc steal có chi phí đồng bộ và locality; đôi khi chờ công việc mới hoặc giữ affinity tốt hơn.

**Nhầm lẫn 6 — “CPU còn rảnh thì tăng worker sẽ giải quyết vấn đề.”**  
Worker có thể bị chặn bởi I/O, khóa hoặc giới hạn dịch vụ phụ thuộc. Phải xác định nút thắt.

**Nhầm lẫn 7 — “Pin worker vào lõi luôn tăng hiệu năng.”**  
Affinity có thể giữ cache locality nhưng cũng làm giảm khả năng cân bằng khi tải thay đổi.

**Nhầm lẫn 8 — “Các lõi xử lý được cùng lượng việc.”**  
Bộ xử lý không đồng nhất có năng lực và đặc tính khác nhau; phân phối nên xét năng lực và loại công việc.

**Nhầm lẫn 9 — “Tải cân bằng nghĩa là mọi worker phải có mức sử dụng bằng nhau.”**  
Mục tiêu là hiệu quả tổng thể và đáp ứng yêu cầu; tài nguyên nhanh hơn có thể nhận nhiều việc hơn.

**Nhầm lẫn 10 — “Thêm worker giải quyết được critical path.”**  
Tác vụ phụ thuộc tuần tự vẫn quyết định thời gian hoàn tất. Cần xem đồ thị phụ thuộc và phần việc thực sự song song.

## 20. Tự kiểm tra kiến thức

### Tình huống A: tác vụ dài và ngắn

Hai worker nhận cùng số lượng tác vụ nhưng một worker hoàn tất sớm hơn nhiều. Điều gì có thể giải thích?

**Gợi ý:** số lượng task bằng nhau không có nghĩa tổng thời gian xử lý bằng nhau. Có thể tác vụ ở worker còn bận có chi phí lớn hơn; cân nhắc phân phối động hoặc chunk nhỏ hơn.

### Tình huống B: worker pool bị đầy

CPU còn rảnh nhưng tất cả worker trong pool đều đang chờ cơ sở dữ liệu. Cần kiểm tra điều gì?

**Gợi ý:** đây có thể là workload I/O-bound và worker bị chặn. Xem xét I/O bất đồng bộ, tách pool và giới hạn truy vấn đồng thời.

### Tình huống C: work stealing

Một worker rảnh lấy task từ hàng đợi của worker khác. Lợi ích và chi phí nào cần cân nhắc?

**Gợi ý:** có thể giảm thời gian nhàn rỗi, nhưng việc lấy và chuyển task có chi phí, có thể làm mất cache locality hoặc tăng tranh chấp hàng đợi.

### Tình huống D: bộ xử lý không đồng nhất

Hai lõi có năng lực khác nhau. Chia đều số task có chắc tạo tải cân bằng không?

**Gợi ý:** không. Có thể cần phân phối theo trọng số năng lực và loại tác vụ.

### Tình huống E: hàng đợi tăng mãi

Worker xử lý chậm hơn tốc độ yêu cầu đến. Điều gì xảy ra nếu hàng đợi không giới hạn?

**Gợi ý:** công việc chờ và payload được giữ lại có thể làm bộ nhớ tăng không giới hạn. Cần bounded queue và backpressure/admission control.

### Tình huống F: affinity

Một worker luôn chạy trên lõi gần vùng dữ liệu của nó, nhưng hàng đợi của worker đó dài hơn nhiều so với các worker khác. Nên làm gì?

**Gợi ý:** cân nhắc chi phí di chuyển và locality. Có thể steal một phần việc khi lợi ích cân bằng vượt chi phí truy cập dữ liệu từ xa.

### Tình huống G: thêm worker nhưng throughput giảm

Một workload CPU-bound chạy chậm hơn sau khi tăng gấp đôi số worker. Nguyên nhân nào có thể xảy ra?

**Gợi ý:** oversubscription, context switch, cache contention, memory bandwidth hoặc khóa dùng chung có thể trở thành nút thắt.

## 21. Ghi nhớ cốt lõi

**Cân bằng tải là phân phối công việc theo năng lực và trạng thái tài nguyên để cải thiện hiệu quả tổng thể.** Nó phối hợp với lập lịch nhưng không đồng nhất với lập lịch.

- Phân phối tĩnh đơn giản và giữ locality tốt khi công việc đồng đều; phân phối động thích ứng tốt hơn khi thời gian tác vụ biến động.
- Work sharing chuyển việc từ nơi bận sang nơi rảnh; work stealing để worker rảnh tự lấy việc từ worker khác.
- Worker pool và hàng đợi có giới hạn giúp kiểm soát số công việc đồng thời và tạo backpressure.
- CPU-bound, I/O-bound, affinity, NUMA và bộ xử lý không đồng nhất cần chiến lược khác nhau.
- Quá nhiều worker có thể gây oversubscription; quá ít worker có thể làm tài nguyên nhàn rỗi hoặc không che được thời gian chờ.
- Fairness, priority, deadline và critical path ảnh hưởng thứ tự và vị trí nên thực hiện công việc.
- Đo queue wait, task duration, throughput, latency percentile, utilization, contention và locality trước khi điều chỉnh.

Không có thuật toán cân bằng tải tốt nhất cho mọi workload. Hãy xác định nút thắt, mục tiêu cần tối ưu và chi phí điều phối, sau đó đo trên tải đại diện. Đây là nguyên tắc của **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
