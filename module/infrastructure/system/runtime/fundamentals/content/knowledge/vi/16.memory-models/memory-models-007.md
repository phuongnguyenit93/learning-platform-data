# Ngữ nghĩa acquire, release và hàng rào bộ nhớ ở mức khái niệm

Khi nhiều luồng cùng truy cập bộ nhớ, điều quan trọng không chỉ là mỗi thao tác đọc hoặc ghi có hoàn tất hay không. Ta còn cần biết **các thao tác được quan sát theo thứ tự nào**. Một luồng có thể đã ghi dữ liệu rồi đặt cờ báo sẵn sàng, nhưng luồng khác nhìn thấy cờ mà vẫn chưa quan sát được dữ liệu tương ứng nếu giao thức đồng bộ không tạo ra quan hệ thứ tự cần thiết.

Các mô hình bộ nhớ hiện đại cung cấp những quy tắc để mô tả điều này. Hai ngữ nghĩa thường gặp là **release** và **acquire**:

- **Release** công bố các thao tác bộ nhớ xảy ra trước nó theo một quan hệ thứ tự mà luồng khác có thể đồng bộ với.
- **Acquire** tiếp nhận sự công bố đó và bảo đảm các thao tác bộ nhớ xảy ra sau nó được sắp xếp sau điểm đồng bộ.

Khi một thao tác acquire quan sát đúng giá trị được công bố bởi một thao tác release theo quy tắc của mô hình bộ nhớ, hai thao tác có thể tạo quan hệ **synchronizes-with**; từ đó hình thành quan hệ **happens-before** giữa các thao tác liên quan.

**Memory fence (hàng rào bộ nhớ)** là một cơ chế đặt ranh giới thứ tự cho các thao tác bộ nhớ. Fence có thể được dùng cùng thao tác atomic để tạo đồng bộ hoặc ngăn một số kiểu sắp xếp lại. Một fence đứng riêng không tự động làm dữ liệu trở nên an toàn khi chia sẻ.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime trong bài là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Acquire, release và fence được trình bày như các khái niệm của mô hình bộ nhớ đồng thời; tên API, điều kiện đồng bộ và bảo đảm chính xác phải được đối chiếu với mô hình của runtime, thư viện, hệ điều hành hoặc nền tảng đang sử dụng.

## 1. Vì sao cần thứ tự bộ nhớ?

Một chương trình nhiều luồng có thể có các thao tác đọc và ghi trên nhiều vị trí bộ nhớ. Người viết thường suy nghĩ theo thứ tự câu lệnh, nhưng compiler và CPU có thể thay đổi cách thực hiện nội bộ nếu vẫn bảo toàn kết quả theo hợp đồng của môi trường thực thi.

Ví dụ, luồng A chuẩn bị dữ liệu rồi đặt cờ:

~~~text
payload = 42
ready = true
~~~

Luồng B chờ cờ rồi đọc dữ liệu:

~~~text
if ready:
    use(payload)
~~~

Ý định là: nếu B thấy ready bằng true, B phải thấy payload bằng 42. Nhưng chỉ nhìn thứ tự dòng lệnh trong từng luồng chưa đủ để chứng minh điều đó. Cần một quy tắc đồng bộ nối thao tác ghi của A với thao tác đọc của B.

~~~mermaid
sequenceDiagram
    participant A as Luồng A
    participant M as Bộ nhớ dùng chung
    participant B as Luồng B
    A->>M: Ghi payload = 42
    A->>M: Công bố ready = true
    B->>M: Đọc ready
    B->>M: Đọc payload
    Note over A,B: Cần quan hệ đồng bộ để bảo đảm thứ tự quan sát
~~~

Nếu không có quan hệ đồng bộ, luồng B có thể quan sát trạng thái không như ý định, tùy mô hình bộ nhớ và cách truy cập. Đây là lý do các hệ thống đồng thời cần xác định rõ ordering, không chỉ dựa vào thứ tự mã nguồn.

## 2. Mô hình bộ nhớ là hợp đồng về những gì có thể quan sát

**Memory model** mô tả các quy tắc mà chương trình đồng thời phải tuân theo: thao tác nào là atomic, thứ tự nào được bảo đảm, những quan hệ nào tạo đồng bộ, và những kết quả quan sát nào được phép hoặc bị cấm.

Mô hình bộ nhớ không phải bản đồ trực tiếp của cache CPU. Nó là hợp đồng trừu tượng giữa chương trình, compiler, runtime và nền tảng thực thi.

Một mô hình có thể quy định:

- Thao tác nào phải nguyên tử.
- Những thao tác đọc/ghi nào được sắp thứ tự với nhau.
- Khi nào một thao tác đọc có thể quan sát một thao tác ghi từ luồng khác.
- Quan hệ nào tạo synchronizes-with hoặc happens-before.
- Những tối ưu hóa/reordering nào được phép.
- Cách fence và atomic operation phối hợp.

Mục tiêu là để người phát triển có thể suy luận về tính đúng đắn mà không phải tự mô phỏng mọi chi tiết của cache, pipeline và bộ điều khiển bộ nhớ.

## 3. Phân biệt atomicity và ordering

Hai thuộc tính này liên quan nhưng không đồng nghĩa:

- **Atomicity (tính nguyên tử):** thao tác được quan sát như một đơn vị không bị chia nhỏ theo hợp đồng atomic. Với atomic variable, các thao tác atomic trên biến đó tuân theo quy tắc nhất quán do memory model định nghĩa.
- **Ordering (thứ tự):** quy tắc xác định những thao tác nào phải được quan sát trước hoặc sau những thao tác khác.

Một thao tác có thể atomic nhưng vẫn dùng ordering yếu. Ví dụ, atomic load/store ở chế độ relaxed vẫn bảo đảm tính nguyên tử của chính biến đó, nhưng không tự tạo quan hệ đồng bộ để công bố dữ liệu khác.

| Thuộc tính | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| **Atomicity** | Người đọc có thể thấy một phần cập nhật dở dang của biến atomic không? | Atomic counter. |
| **Ordering** | Nếu thấy một giá trị, những thao tác liên quan nào được bảo đảm đã xảy ra trước? | Release/acquire publication. |
| **Synchronization** | Hai luồng có quan hệ thứ tự liên luồng nào? | Mutex unlock/lock hoặc release/acquire pair. |
| **Lifetime safety** | Object có còn tồn tại trong lúc được truy cập không? | Ownership, reference counting, reclamation protocol. |

Atomicity không tự bảo đảm ordering. Ordering cũng không tự bảo đảm object còn sống, không bị giải phóng hoặc dữ liệu nghiệp vụ luôn hợp lệ.

## 4. Release: công bố những thao tác xảy ra trước

Một thao tác **release** tạo một điểm công bố. Những thao tác bộ nhớ trước điểm release trong cùng luồng được sắp thứ tự trước thao tác release theo mô hình bộ nhớ.

Ví dụ, producer khởi tạo payload rồi công bố trạng thái:

~~~text
producer:
    payload = initialize_payload()
    ready.store(true, release)
~~~

Ý nghĩa khái niệm:

- Việc khởi tạo payload xảy ra trước release.
- Release công bố trạng thái sẵn sàng thông qua biến đồng bộ.
- Một luồng khác có thể dùng acquire để tiếp nhận sự công bố đó.
- Nếu điều kiện đồng bộ được thỏa, các thao tác trước release sẽ happens-before những thao tác sau acquire tương ứng.

Release không có nghĩa là “đẩy toàn bộ dữ liệu từ CPU cache xuống RAM vật lý” theo một cách đơn giản. Nó là một bảo đảm thứ tự trong memory model; compiler và kiến trúc phần cứng chịu trách nhiệm triển khai bảo đảm đó.

## 5. Acquire: tiếp nhận sự công bố

Một thao tác **acquire** tạo điểm tiếp nhận. Các thao tác bộ nhớ sau acquire trong cùng luồng không được phép bị sắp xếp trước acquire theo cách vi phạm hợp đồng.

Ví dụ consumer kiểm tra cờ:

~~~text
consumer:
    if ready.load(acquire) == true:
        use(payload)
~~~

Nếu load acquire đọc được giá trị được công bố bởi store release tương ứng, nó có thể đồng bộ với release. Khi đó, dữ liệu mà producer ghi trước release được bảo đảm xảy ra trước thao tác đọc payload sau acquire.

Acquire không tự bảo đảm load sẽ thấy giá trị mới nhất trong mọi tình huống. Nó chỉ tạo bảo đảm khi điều kiện quan sát/đồng bộ theo mô hình bộ nhớ được đáp ứng. Nếu load đọc giá trị cũ hoặc giá trị không đến từ release operation thích hợp, không thể suy ra quan hệ synchronizes-with chỉ vì thao tác được gắn nhãn acquire.

## 6. Release và acquire kết hợp tạo happens-before

Đây là quan hệ cốt lõi.

~~~mermaid
flowchart LR
    subgraph A["Luồng producer"]
        A1["Ghi payload"]
        A2["Atomic store release"]
        A1 --> A2
    end
    subgraph B["Luồng consumer"]
        B1["Atomic load acquire"]
        B2["Đọc payload"]
        B1 --> B2
    end
    A2 -->|"synchronizes-with<br/>nếu load quan sát đúng release"| B1
    A1 -.->|"happens-before"| B2
~~~

Chuỗi suy luận:

1. Producer ghi payload.
2. Producer thực hiện release store trên biến đồng bộ.
3. Consumer thực hiện acquire load trên biến tương ứng.
4. Load acquire quan sát giá trị từ release store hoặc nguồn công bố được mô hình bộ nhớ công nhận.
5. Release và acquire tạo quan hệ synchronizes-with.
6. Các thao tác trước release happens-before các thao tác sau acquire.

Từ đó, consumer có thể đọc payload đã được producer chuẩn bị mà không cần biến payload thành atomic, với điều kiện không có truy cập xung đột khác ngoài giao thức đồng bộ này.

**Điều kiện “load quan sát đúng release” rất quan trọng.** Chỉ dùng acquire ở một biến bất kỳ không tạo quan hệ với release trên biến khác. Quan hệ đọc/ghi và quy tắc của memory model phải khớp.

## 7. Ví dụ publication: gửi dữ liệu qua cờ sẵn sàng

Một ví dụ một lần công bố, với một producer và một consumer:

~~~text
shared:
    payload
    atomic ready = false

producer:
    payload = 42
    ready.store(true, release)

consumer:
    if ready.load(acquire) == true:
        use(payload)
~~~

Giả định của ví dụ:

- ready là biến atomic.
- Producer ghi payload trước khi công bố.
- Consumer chỉ đọc payload sau khi acquire quan sát giá trị true được release store công bố.
- Payload không bị producer hoặc luồng khác sửa đồng thời trong lúc consumer đọc.
- Object chứa payload còn sống trong toàn bộ thời gian sử dụng.

Trong điều kiện đó, release/acquire thiết lập thứ tự cần thiết để consumer thấy dữ liệu đã khởi tạo.

### 7.1. Vì sao payload không cần atomic trong ví dụ này?

Payload được ghi trước release. Consumer chỉ đọc sau acquire đồng bộ với release. Quan hệ happens-before loại bỏ xung đột đọc/ghi không được đồng bộ giữa hai thao tác đó.

Nếu producer tiếp tục sửa payload trong khi consumer đọc, ví dụ đơn giản này không còn đủ. Cần thêm giao thức đồng bộ để bảo vệ các cập nhật tiếp theo, chẳng hạn mutex, double buffering, ownership transfer hoặc một protocol atomic được thiết kế đầy đủ.

## 8. Message passing: một mẫu sử dụng phổ biến

Release/acquire thường được dùng để gửi một thông điệp hoặc công bố một vùng dữ liệu giữa các luồng.

Producer chuẩn bị message trong buffer rồi release-store một trạng thái hoặc sequence number. Consumer acquire-load trạng thái đó; khi thấy message mới, nó đọc buffer.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant F as Buffer dùng chung
    participant S as Atomic state
    participant C as Consumer

    P->>F: Ghi message payload
    P->>S: Store sequence/status (release)
    C->>S: Load sequence/status (acquire)
    S-->>C: Quan sát trạng thái đã công bố
    C->>F: Đọc message payload
~~~

Một giao thức message passing cần quy định thêm:

- Ai sở hữu buffer trước và sau khi gửi?
- Khi nào producer được ghi đè buffer?
- Consumer báo đã đọc xong bằng cách nào?
- Có thể có nhiều producer hoặc consumer không?
- Sequence number có thể quay vòng không?
- Nếu consumer chậm hoặc bị hủy, buffer được xử lý thế nào?

Release/acquire giải quyết ordering giữa các thao tác đã nối bằng synchronization variable. Nó không tự tạo queue, không tự phân phối quyền sở hữu và không giải quyết backpressure.

## 9. Điều gì có thể xảy ra nếu chỉ dùng relaxed atomic?

Giả sử cả payload và flag đều là atomic, nhưng chỉ dùng relaxed ordering:

~~~text
shared:
    atomic payload = 0
    atomic ready = false

producer:
    payload.store(42, relaxed)
    ready.store(true, relaxed)

consumer:
    if ready.load(relaxed):
        observed = payload.load(relaxed)
~~~

Một mô hình bộ nhớ cho phép các thao tác atomic relaxed trên hai biến được quan sát theo những thứ tự khác nhau giữa các luồng. Vì vậy, consumer có thể thấy ready bằng true nhưng vẫn đọc payload bằng 0, nếu các thao tác không có quan hệ ordering liên biến.

Đây là ví dụ minh họa cho việc **atomicity của từng biến không đủ để tạo message-passing guarantee**.

Nếu thay thao tác store/load trên ready thành release/acquire và consumer quan sát đúng release store, mô hình bộ nhớ tạo happens-before từ ghi payload tới đọc payload.

## 10. Acquire/release không có nghĩa “đọc giá trị mới nhất”

Acquire không phải một yêu cầu chung buộc CPU phải lấy giá trị mới nhất từ RAM vật lý. Nó không phải lệnh “flush mọi cache” hoặc “đọc từ DRAM”.

Một thao tác acquire chỉ có ý nghĩa trong quan hệ với thao tác công bố phù hợp theo memory model. Nếu nó đọc giá trị không tạo synchronizes-with, các thao tác trước đó của luồng khác không tự động được sắp thứ tự trước các thao tác sau acquire.

Vì vậy, khi debug, cần hỏi:

- Atomic load đọc giá trị nào?
- Giá trị đó được ghi bởi thao tác nào?
- Thao tác ghi đó có semantics release không?
- Mô hình có xem nó là release sequence hoặc nguồn đồng bộ hợp lệ không?
- Có thao tác ghi xen giữa làm thay đổi quan hệ không?
- Consumer có đọc dữ liệu sau acquire hay đã đọc trước đó?

Chỉ nhìn thấy cờ true trong debugger chưa đủ chứng minh mọi dữ liệu liên quan đã được công bố đúng cách.

## 11. Release sequence và các chuỗi cập nhật atomic

Một số memory model định nghĩa **release sequence**: một chuỗi thao tác sửa đổi trên cùng atomic object có thể tiếp nối một release operation theo những điều kiện cụ thể. Acquire load đọc giá trị thuộc chuỗi được công nhận có thể đồng bộ với release ban đầu.

Khái niệm này hữu ích khi nhiều luồng cập nhật cùng một atomic variable bằng thao tác read-modify-write. Tuy nhiên, chi tiết định nghĩa release sequence có thể khác giữa các mô hình và phiên bản đặc tả.

Ở mức thiết kế, không nên tự suy luận rằng mọi lần ghi atomic tiếp theo đều giữ nguyên ý nghĩa release. Nếu correctness phụ thuộc vào chuỗi cập nhật, phải kiểm tra chính xác quy tắc của API/memory model và viết kiểm thử hoặc chứng minh tương ứng.

## 12. Memory fence là gì?

**Memory fence** là thao tác đặt ranh giới ordering cho các thao tác bộ nhớ xung quanh nó. Fence có thể hạn chế compiler hoặc CPU sắp xếp lại một số thao tác qua ranh giới đó, theo loại fence và mô hình bộ nhớ.

Một số loại khái niệm:

- **Acquire fence:** đặt thứ tự cho các thao tác đọc/ghi sau fence.
- **Release fence:** đặt thứ tự cho các thao tác đọc/ghi trước fence.
- **Full fence:** đặt ranh giới mạnh hơn giữa các thao tác trước và sau theo đặc tả nền tảng.
- **Compiler barrier:** hạn chế compiler di chuyển thao tác qua một điểm, nhưng chưa chắc tạo hardware ordering.
- **Hardware memory barrier:** yêu cầu kiến trúc CPU tuân theo những ràng buộc thứ tự được chỉ định.

Tên gọi và ngữ nghĩa cụ thể khác nhau giữa API. Không nên suy ra hai fence cùng tên ở hai nền tảng có semantics hoàn toàn giống nhau nếu chưa xem đặc tả.

## 13. Fence không tự tạo quan hệ đồng bộ

Một lỗi suy luận thường gặp là đặt một fence ở mỗi luồng rồi cho rằng dữ liệu đã được truyền an toàn:

~~~text
producer:
    payload = 42
    release_fence()

consumer:
    acquire_fence()
    use(payload)
~~~

Chỉ có hai fence như vậy chưa đủ để xác định chúng đồng bộ với nhau. Cần một cơ chế giao tiếp hoặc atomic operation tạo quan hệ liên kết giữa hai luồng theo memory model.

Fence thường phối hợp với atomic load/store hoặc thao tác đồng bộ khác. Mô hình có thể quy định một fence đồng bộ với fence khác thông qua thao tác atomic nằm giữa chúng, nhưng điều kiện cụ thể phụ thuộc đặc tả.

**Fence là công cụ đặt thứ tự, không phải tín hiệu gửi/nhận.** Nó không tự cho consumer biết producer đã hoàn thành dữ liệu nào, cũng không tự xác định ownership của buffer.

## 14. Acquire/release fence và atomic operation

Có thể hình dung một mẫu khái niệm trong đó producer dùng release fence trước một atomic store, consumer dùng atomic load để nhận trạng thái rồi thực hiện acquire fence. Atomic operation là điểm liên kết để memory model xác định quan hệ đồng bộ.

~~~mermaid
flowchart LR
    subgraph P["Producer"]
        P1["Ghi payload"]
        P2["Release fence"]
        P3["Atomic store trạng thái"]
        P1 --> P2 --> P3
    end
    subgraph C["Consumer"]
        C1["Atomic load trạng thái"]
        C2["Acquire fence"]
        C3["Đọc payload"]
        C1 --> C2 --> C3
    end
    P3 -->|"Quan hệ đọc/ghi atomic<br/>theo điều kiện của mô hình"| C1
    P2 -.->|"Ordering được mô hình xác lập"| C2
~~~

Sơ đồ chỉ mô tả ý tưởng. Không phải mọi cặp fence và atomic operation đều tạo đồng bộ. Phải kiểm tra các điều kiện về giá trị được đọc, modification order, quan hệ release sequence và loại atomic operation theo mô hình đang dùng.

Nếu có thể dùng trực tiếp release store và acquire load trên cùng biến đồng bộ, cách đó thường dễ đọc và dễ chứng minh hơn việc tự ghép fence.

## 15. Acquire/release khác sequential consistency thế nào?

Một số memory model cung cấp ordering mạnh hơn như **sequential consistency (SC)**. Các thao tác SC được đặt trong một thứ tự tổng thể duy nhất theo quy tắc của mô hình, phù hợp với quan hệ happens-before và thứ tự chương trình được yêu cầu.

| Đặc điểm | Relaxed | Acquire/Release | Sequentially consistent |
| --- | --- | --- | --- |
| Atomicity của atomic operation | Có | Có | Có |
| Ordering nội bộ của thao tác | Tối thiểu theo hợp đồng | Có hướng acquire hoặc release | Mạnh hơn theo thứ tự SC |
| Synchronizes-with | Không tự tạo chỉ vì relaxed | Có khi cặp thao tác thỏa điều kiện | Có theo quy tắc SC và quan hệ đồng bộ |
| Cross-variable ordering | Không tự bảo đảm | Có qua quan hệ đồng bộ | Có thứ tự tổng thể SC cho các thao tác SC |
| Dễ suy luận | Thấp hơn | Cần hiểu quan hệ release/acquire | Thường dễ suy luận hơn |
| Chi phí | Có thể thấp | Thường có thể nhẹ hơn SC trên một số kiến trúc | Có thể cần ràng buộc mạnh hơn |

SC thường là lựa chọn dễ hiểu khi correctness quan trọng và hiệu năng chưa phải nút thắt. Acquire/release hữu ích khi muốn thể hiện chính xác điểm công bố và tiếp nhận dữ liệu. Relaxed phù hợp với counter hoặc thống kê độc lập khi chỉ cần atomicity, không cần công bố dữ liệu khác.

Không nên mặc định SC luôn đắt hơn trên mọi kiến trúc, hoặc acquire/release luôn rẻ hơn. Compiler và CPU có thể triển khai các ordering khác nhau với cùng instruction hoặc thêm barrier tùy nền tảng.

## 16. Reordering: compiler và CPU có thể thay đổi thứ tự ra sao?

Có hai nguồn sắp xếp lại cần phân biệt:

- **Compiler reordering:** compiler thay đổi thứ tự, gộp hoặc loại bỏ thao tác dựa trên giả định và quy tắc của memory model.
- **CPU/memory-system reordering:** CPU thực hiện, phát hành hoặc làm các thao tác trở nên quan sát được theo thứ tự khác với thứ tự mã nguồn, trong giới hạn kiến trúc.

~~~mermaid
flowchart TD
    S["Thứ tự trong mã nguồn"]
    C["Compiler optimization"]
    I["Instruction stream"]
    H["CPU execution / memory system"]
    O["Các quan sát giữa nhiều core"]
    S --> C --> I --> H --> O
    B["Memory model / synchronization"]
    B -.->|"Giới hạn các kết quả được phép"| C
    B -.->|"Giới hạn thứ tự quan sát"| H
~~~

Memory ordering không nhất thiết cấm mọi reordering. Nó chỉ cấm những cách sắp xếp làm vi phạm các bảo đảm đã chọn. Compiler có thể tạo mã khác nhau trên kiến trúc mạnh và yếu nhưng vẫn phải bảo toàn semantics của chương trình.

### 16.1. Không suy luận từ một CPU duy nhất

Một chương trình có thể tình cờ hoạt động trên kiến trúc có memory ordering tương đối mạnh, nhưng thất bại trên kiến trúc yếu hơn hoặc khi compiler tối ưu khác. Kiểm thử trên một máy không chứng minh giao thức đồng bộ đúng.

Hãy dựa trên memory model và API contract, không dựa trên giả định “CPU của tôi luôn làm theo thứ tự dòng lệnh”.

## 17. Mutex thường cung cấp acquire/release semantics

Một mutex là ví dụ quen thuộc về đồng bộ có ordering:

- Khi một luồng mở khóa (unlock) sau khi cập nhật dữ liệu, thao tác unlock thường có semantics release.
- Khi luồng khác khóa thành công (lock), thao tác lock thường có semantics acquire.
- Quan hệ đồng bộ giúp luồng nhận thấy các cập nhật được thực hiện trước unlock.

~~~mermaid
sequenceDiagram
    participant A as Luồng A
    participant L as Mutex
    participant D as Dữ liệu dùng chung
    participant B as Luồng B

    A->>L: Lock
    A->>D: Cập nhật dữ liệu
    A->>L: Unlock (release)
    B->>L: Lock thành công (acquire)
    B->>D: Đọc dữ liệu đã cập nhật
~~~

Đây là semantics thường gặp của mutex đúng chuẩn, nhưng phải theo tài liệu của primitive cụ thể. Một mutex cũng cung cấp mutual exclusion; atomic acquire/release trên một biến đơn thuần không tự tạo mutual exclusion cho một vùng critical section.

Không nên thay mutex bằng cờ atomic release/acquire nếu cần bảo vệ nhiều thao tác phức tạp, trừ khi đã thiết kế và chứng minh một lock-free protocol đầy đủ.

## 18. Publication an toàn của pointer hoặc object

Một mẫu phổ biến là khởi tạo object rồi công bố pointer/reference tới object đó:

~~~text
producer:
    object = allocate()
    initialize_all_fields(object)
    published_pointer.store(object, release)

consumer:
    p = published_pointer.load(acquire)

    if p is not null:
        use_initialized_fields(p)
~~~

Nếu acquire load đọc được pointer được release store công bố, các thao tác khởi tạo trước release happens-before các thao tác đọc field sau acquire.

Nhưng ordering không giải quyết **lifetime**. Nếu producer hoặc một luồng khác có thể giải phóng object ngay sau khi consumer lấy pointer, consumer vẫn có thể truy cập vùng nhớ đã bị thu hồi.

Cần thêm ownership hoặc reclamation protocol như:

- Reference counting với thao tác lấy reference an toàn.
- Hazard pointer.
- Epoch-based reclamation.
- Read-copy-update (RCU) hoặc cơ chế grace period.
- Mutex hoặc ownership transfer.

Acquire/release giúp công bố dữ liệu; nó không tự giữ object sống.

## 19. Các biến thể thao tác atomic

Ngoài load và store, nhiều mô hình có thao tác read-modify-write (RMW) như exchange, compare-and-swap hoặc fetch-add. Những thao tác này vừa đọc vừa cập nhật một atomic object theo quy tắc nguyên tử.

Một thao tác RMW có thể mang ordering acquire, release, acquire-release hoặc relaxed tùy API. Ví dụ:

- Acquire-release RMW có thể tiếp nhận công bố từ thao tác trước và đồng thời công bố thay đổi mới.
- Release RMW công bố các thao tác trước nó.
- Acquire RMW tiếp nhận đồng bộ từ thao tác mà nó quan sát.
- Relaxed RMW bảo đảm atomic update nhưng không tự tạo ordering liên biến.

Không nên chọn ordering theo tên thao tác đơn thuần. Cần xác định RMW là điểm nhận, điểm gửi hay cả hai trong giao thức.

## 20. Anti-pattern khi dùng acquire, release và fence

### 20.1. Dùng acquire/release trên hai biến không liên kết

Producer release-store biến A, consumer acquire-load biến B. Nếu không có quan hệ đọc/ghi hoặc cơ chế đồng bộ được mô hình công nhận giữa chúng, không thể suy ra synchronizes-with.

### 20.2. Dùng atomic flag nhưng payload vẫn bị ghi đồng thời

Flag có thể đồng bộ lần công bố ban đầu, nhưng nếu producer sửa payload sau đó trong khi consumer đọc, vẫn có thể có data race hoặc vi phạm protocol.

### 20.3. Dùng fence mà không có atomic communication

Fence đứng riêng không cho biết luồng kia đã phát tín hiệu. Cần atomic variable, mutex, event hoặc primitive tạo quan hệ liên luồng.

### 20.4. Cho rằng volatile thay thế atomic

Một thuộc tính volatile thường phục vụ mục đích quan sát truy cập hoặc tương tác với môi trường đặc biệt; nó không tự cung cấp atomicity và inter-thread ordering tương đương acquire/release. Ngữ nghĩa volatile phụ thuộc hệ thống.

### 20.5. Hạ ordering xuống relaxed để tối ưu khi chưa chứng minh

Nếu correctness phụ thuộc dữ liệu được công bố, relaxed có thể làm mất happens-before. Tối ưu ordering chỉ nên thực hiện sau khi đã mô tả invariant và kiểm tra mọi quan hệ đọc/ghi.

### 20.6. Dùng memory barrier như cách sửa race tùy tiện

Barrier không thay thế ownership, mutual exclusion hoặc atomic access. Nó không làm hai thao tác ghi xung đột trở nên hợp lệ nếu memory model vẫn xem chúng là data race.

## 21. Một quy trình suy luận ordering

Khi thiết kế một giao thức đồng thời, hãy đi theo các bước:

1. Liệt kê dữ liệu được chia sẻ và những luồng đọc/ghi.
2. Xác định biến nào cần atomicity.
3. Xác định dữ liệu nào được công bố và dữ liệu nào được cập nhật liên tục.
4. Chọn atomic variable hoặc primitive làm điểm giao tiếp.
5. Đánh dấu thao tác công bố bằng release nếu cần.
6. Đánh dấu thao tác tiếp nhận bằng acquire nếu cần.
7. Kiểm tra load acquire có thể quan sát đúng release operation hoặc chuỗi được công nhận không.
8. Suy ra synchronizes-with và happens-before.
9. Kiểm tra không còn truy cập xung đột ngoài quan hệ đó.
10. Xác minh lifetime, cancellation và reclamation riêng.
11. Chỉ dùng fence khi ordering cần thiết không thể biểu diễn rõ bằng primitive trực tiếp hoặc khi API/thuật toán yêu cầu.
12. Đối chiếu với đặc tả memory model và kiểm thử trên nhiều kiến trúc/workload.

### 21.1. Bảng chứng minh ngắn

| Câu hỏi | Câu trả lời cần có |
| --- | --- |
| Biến đồng bộ là gì? | Atomic flag, sequence, state hoặc primitive xác định. |
| Ai thực hiện release? | Luồng nào và sau những thao tác nào? |
| Ai thực hiện acquire? | Luồng nào và trước những thao tác nào? |
| Acquire quan sát điều gì? | Giá trị từ release nào hoặc nguồn đồng bộ nào? |
| Quan hệ nào được tạo? | Synchronizes-with và happens-before giữa những thao tác nào? |
| Truy cập nào vẫn đồng thời? | Có field nào còn bị ghi/đọc không đồng bộ? |
| Object sống bao lâu? | Ai giữ ownership và ai thu hồi? |
| Điều gì xảy ra khi retry/reset? | Cờ, sequence và buffer được tái sử dụng thế nào? |

## 22. Litmus test: kiểm tra một kết quả có được phép hay không

Một **litmus test** là ví dụ nhỏ dùng để kiểm tra kết quả quan sát nào được memory model cho phép.

Ví dụ store buffering đơn giản, tất cả biến đều atomic relaxed:

~~~text
initial:
    x = 0
    y = 0

Thread A:
    x.store(1, relaxed)
    r1 = y.load(relaxed)

Thread B:
    y.store(1, relaxed)
    r2 = x.load(relaxed)
~~~

Một kết quả đáng chú ý là r1 bằng 0 và r2 bằng 0. Trên một số memory model yếu, kết quả này có thể được cho phép vì hai luồng không tạo quan hệ ordering đủ mạnh giữa các thao tác trên hai biến.

Nếu đổi các thao tác store/load thành sequentially consistent, mô hình SC áp đặt một thứ tự tổng thể khiến kết quả cả hai load đều thấy 0 không phù hợp với thứ tự SC. Các kết quả chính xác phụ thuộc mô hình và loại thao tác.

Litmus test giúp làm rõ khác biệt giữa relaxed, acquire/release và SC. Nó không thay thế việc chứng minh giao thức thực tế, vì chương trình thật có thể có nhiều biến, nhiều thread, vòng đời object và thao tác khác.

## 23. Hiệu năng và lựa chọn ordering

Ordering mạnh hơn có thể yêu cầu ràng buộc thực thi bổ sung trên một số kiến trúc. Nhưng không thể khẳng định một mức ordering luôn chậm hơn mức khác trong mọi trường hợp.

Hiệu năng phụ thuộc:

- Kiến trúc CPU và instruction set.
- Compiler và cách ánh xạ atomic operation.
- Tần suất truy cập atomic variable.
- Mức tranh chấp giữa các core.
- Cache line sharing và false sharing.
- Số lượng barrier/buffer cần xử lý.
- Tần suất fence và vị trí trong đường nóng.
- Cách scheduler phân phối thread.

Một quy trình hợp lý:

1. Viết giao thức với semantics dễ chứng minh.
2. Đo workload đại diện.
3. Xác định atomic/fence nào nằm trên đường nóng.
4. Kiểm tra assembly/performance counter khi cần và khi có kiến thức nền tảng.
5. Chỉ thay ordering nếu có bằng chứng lợi ích.
6. Viết lại lập luận happens-before sau khi tối ưu.
7. Kiểm tra trên các kiến trúc và cấu hình hỗ trợ.

Không nên giảm ordering chỉ để tránh một fence được nhìn thấy trong assembly nếu chưa hiểu bảo đảm mà fence đang cung cấp.

## 24. Giới hạn của acquire/release

Acquire/release rất hữu ích nhưng không giải quyết mọi vấn đề đồng thời:

- Không tự bảo đảm mutual exclusion.
- Không tự ngăn deadlock hoặc starvation.
- Không tự giữ object sống.
- Không tự bảo đảm fairness hoặc thread scheduling.
- Không tự làm thao tác nhiều biến trở thành transaction.
- Không tự giải quyết memory reclamation.
- Không bảo đảm mọi thao tác I/O bên ngoài đã hoàn tất.
- Không tạo hard real-time guarantee.
- Không thay thế validation hoặc invariant nghiệp vụ.

Nó chỉ cung cấp các quan hệ ordering và synchronization được định nghĩa bởi memory model. Thiết kế phải kết hợp với ownership, locking, atomic protocol, lifecycle và error handling.

## 25. Những nhầm lẫn cần tránh

**“Release đẩy dữ liệu xuống RAM vật lý.”** Không. Release là bảo đảm thứ tự trừu tượng; implementation có thể dùng compiler constraint, CPU ordering hoặc cơ chế khác.

**“Acquire luôn đọc giá trị mới nhất.”** Không. Nó chỉ tạo quan hệ đồng bộ khi quan sát đúng thao tác công bố theo memory model.

**“Atomic nghĩa là mọi thao tác xung quanh đều được sắp thứ tự.”** Không. Atomicity và ordering là hai thuộc tính riêng.

**“Relaxed atomic không an toàn.”** Không hẳn. Nó phù hợp khi chỉ cần atomicity của biến và không cần công bố dữ liệu khác.

**“Cứ có một release và một acquire là đồng bộ.”** Không. Cần quan hệ đọc/ghi phù hợp trên atomic object hoặc cơ chế mà mô hình công nhận.

**“Fence đứng một mình làm dữ liệu được truyền.”** Không. Fence cần được phối hợp với giao tiếp atomic/primitive phù hợp.

**“Acquire/release bảo vệ object khỏi bị giải phóng.”** Không. Lifetime và memory reclamation cần giao thức riêng.

**“Parallel execution và memory ordering là cùng một vấn đề.”** Không. Parallel nói về thực thi đồng thời; ordering nói về kết quả quan sát và quan hệ giữa các thao tác.

**“Chạy đúng trên máy hiện tại chứng minh memory ordering đúng.”** Không. Compiler hoặc kiến trúc khác có thể cho phép cách quan sát khác nếu giao thức dựa trên giả định không được bảo đảm.

## 26. Ghi nhớ

**Release** công bố những thao tác bộ nhớ xảy ra trước nó. **Acquire** tiếp nhận sự công bố đó và đặt các thao tác sau nó ở phía sau điểm đồng bộ. Khi acquire quan sát đúng release operation hoặc nguồn đồng bộ được memory model công nhận, hai thao tác có thể tạo synchronizes-with; từ đó hình thành happens-before.

**Memory fence** đặt ranh giới ordering nhưng không tự gửi tín hiệu, không tự tạo ownership và không tự làm dữ liệu an toàn. Fence cần phối hợp với atomic operation hoặc primitive đồng bộ theo đúng quy tắc của mô hình.

Khi thiết kế, hãy nhớ:

1. **Tách atomicity khỏi ordering:** atomic variable có thể dùng relaxed mà không công bố dữ liệu khác.
2. **Nối đúng release với acquire:** xác định atomic communication và chứng minh synchronizes-with/happens-before.
3. **Dùng fence có chủ đích:** chỉ dùng khi hiểu điểm liên kết và quy tắc của memory model.
4. **Kiểm tra phần còn lại:** data race, object lifetime, ownership, reclamation và protocol reset vẫn cần được giải quyết.
5. **Tối ưu sau khi chứng minh:** correctness đến từ hợp đồng memory model, không phải quan sát tình cờ trên một CPU.

Những khái niệm này giúp giải thích cách nhiều luồng phối hợp qua bộ nhớ dùng chung trong runtime và phần mềm nói chung. Chúng độc lập với cú pháp của một ngôn ngữ cụ thể, nhưng semantics chính xác luôn phải theo mô hình bộ nhớ và API của môi trường thực thi đang sử dụng.
