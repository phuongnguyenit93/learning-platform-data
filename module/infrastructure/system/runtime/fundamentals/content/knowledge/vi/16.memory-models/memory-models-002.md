# Tính nguyên tử, tính hiển thị và thứ tự truy cập

## 1. Vì sao chương trình đồng thời cần mô hình bộ nhớ?

Khi nhiều luồng thực thi cùng truy cập dữ liệu dùng chung, câu hỏi không chỉ là luồng nào chạy trước. Cần biết một thao tác đọc có thể quan sát được thao tác ghi nào, một phép cập nhật có bị xen giữa bởi luồng khác hay không, và thứ tự các thao tác bộ nhớ được phép quan sát có giống thứ tự trong mã nguồn hay không.

Ba thuộc tính nền tảng thường được nhắc đến là:

- **Tính nguyên tử (atomicity):** một thao tác được quan sát như một đơn vị không bị chia cắt bởi các thao tác cạnh tranh.
- **Tính hiển thị (visibility):** khi một luồng ghi dữ liệu, điều kiện nào bảo đảm luồng khác có thể quan sát giá trị đó.
- **Thứ tự truy cập (ordering):** những ràng buộc nào quyết định thứ tự các thao tác đọc/ghi mà các luồng có thể quan sát.

Những vấn đề này xuất hiện vì CPU có cache, buffer ghi, pipeline và cơ chế thực thi ngoài thứ tự; trình biên dịch cũng có thể thay đổi thứ tự lệnh khi việc đó vẫn phù hợp với các bảo đảm của môi trường. Nếu không có quy tắc phối hợp, hai luồng có thể quan sát kết quả khác với trực giác đọc mã tuần tự.

Bài thuộc chương **Mô hình bộ nhớ** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Mô hình bộ nhớ là hợp đồng về hành vi quan sát được giữa các luồng và thành phần thực thi; chi tiết cụ thể phụ thuộc kiến trúc CPU, hệ điều hành, runtime, ABI và môi trường lập trình.

Sau bài này, người học có thể phân biệt atomicity, visibility và ordering; hiểu quan hệ happens-before; giải thích acquire/release, read-modify-write và memory fence; nhận diện data race, false sharing và những khác biệt giữa bộ nhớ RAM dùng chung với thiết bị/DMA.

## 2. Mô hình bộ nhớ là hợp đồng về điều gì?

**Memory model (mô hình bộ nhớ)** quy định những kết quả nào một chương trình đồng thời được phép quan sát khi nhiều luồng đọc và ghi bộ nhớ. Nó xác định các bảo đảm về thao tác nguyên tử, thứ tự, đồng bộ và quan hệ giữa thao tác của những luồng khác nhau.

Mô hình bộ nhớ có thể được định nghĩa ở nhiều lớp:

| Lớp | Mô tả |
| --- | --- |
| **Kiến trúc CPU** | Quy định phần cứng bảo đảm thứ tự và tính nguyên tử cho những loại truy cập nào. |
| **Hệ điều hành/runtime** | Cung cấp primitive đồng bộ, thread, process, atomic API và quy tắc tương tác với CPU. |
| **Ngôn ngữ/ABI/thư viện** | Định nghĩa semantics của thao tác bộ nhớ, khóa, atomic và cách biên dịch mã đồng thời. |
| **Giao thức ứng dụng** | Quy định các luồng phối hợp để công bố dữ liệu, chuyển trạng thái và tránh truy cập xung đột. |

Một chương trình phải tuân thủ tất cả các lớp liên quan. Ví dụ, một atomic API có thể bảo đảm thao tác ở cấp runtime, nhưng thao tác với thanh ghi thiết bị vẫn cần API và quy tắc riêng của nền tảng. Tương tự, CPU có thể hỗ trợ lệnh atomic nhưng mã ứng dụng vẫn dùng sai giao thức đồng bộ.

Mô hình bộ nhớ không có nghĩa mọi thao tác đều được thực hiện đúng theo thứ tự văn bản trong mã nguồn. Nó mô tả **những thứ tự và kết quả được phép quan sát**, đồng thời xác định cách lập trình viên yêu cầu các ràng buộc cần thiết.

## 3. Vì sao thứ tự trong mã có thể khác thứ tự quan sát?

Trong một luồng, chương trình thường được viết theo thứ tự các câu lệnh. Tuy nhiên, để tăng hiệu năng, trình biên dịch và CPU có thể thay đổi cách thực thi nội bộ:

- Trình biên dịch có thể giữ giá trị trong thanh ghi, loại bỏ lần đọc/ghi không cần thiết hoặc sắp xếp lại thao tác nếu vẫn bảo toàn semantics được cam kết.
- CPU có thể thực thi lệnh độc lập trước lệnh khác để tận dụng pipeline.
- Store buffer có thể giữ các thao tác ghi trước khi chúng được quan sát ở những lõi khác.
- Cache và cơ chế dịch địa chỉ có thể làm thời điểm dữ liệu sẵn sàng khác nhau giữa các lõi.

~~~mermaid
flowchart TD
    A["Mã nguồn theo thứ tự"]
    B["Trình biên dịch tối ưu"]
    C["Lệnh máy"]
    D["CPU: pipeline, cache, store buffer"]
    E["Các luồng quan sát kết quả"]
    A --> B --> C --> D --> E
    F["Memory model + synchronization"]
    F -.->|"Ràng buộc kết quả được phép"| B
    F -.->|"Ràng buộc thứ tự quan sát"| D
~~~

Các tối ưu này thường có lợi và hợp lệ trong mã không có truy cập đồng thời xung đột. Nhưng nếu chương trình dựa vào thứ tự ngầm giữa các luồng mà không thiết lập đồng bộ, kết quả có thể không như dự kiến.

**Không nên hiểu rằng CPU luôn đảo thứ tự mọi thao tác.** Phần cứng có nhiều cơ chế bảo đảm và giới hạn. Điều quan trọng là chương trình phải dựa vào hợp đồng của memory model thay vì phỏng đoán từ một lần chạy trên một máy.

## 4. Tính nguyên tử (atomicity)

Một thao tác là **nguyên tử** khi các luồng khác quan sát nó như một đơn vị không bị chia cắt. Với thao tác ghi nguyên tử, luồng đọc không nhìn thấy một giá trị trung gian được tạo ra bởi việc ghi từng phần. Với thao tác đọc nguyên tử, kết quả tương ứng với một giá trị hợp lệ theo quy tắc của đối tượng atomic.

Ví dụ khái niệm, một bộ đếm dùng chung được nhiều luồng cập nhật:

~~~text
counter = counter + 1
~~~

Biểu thức này thường bao gồm ba bước logic:

1. Đọc giá trị hiện tại.
2. Tính giá trị mới.
3. Ghi giá trị mới.

Nếu hai luồng cùng đọc giá trị 10, mỗi luồng tính 11 rồi ghi 11, một lần tăng có thể bị mất. Đây là **lost update**. Việc một lần đọc hoặc ghi riêng lẻ không bị xé nhỏ không làm toàn bộ chuỗi đọc-tính-ghi trở thành nguyên tử.

### 4.1. Atomic read/write và atomic read-modify-write

Phải phân biệt:

- **Atomic load:** đọc một giá trị atomic như một thao tác không bị chia cắt.
- **Atomic store:** ghi một giá trị atomic như một thao tác không bị chia cắt.
- **Atomic read-modify-write (RMW):** đọc giá trị hiện tại, tính/áp dụng thay đổi và ghi giá trị mới như một thao tác nguyên tử duy nhất.

Các thao tác tăng nguyên tử, exchange, fetch-add và compare-and-swap là ví dụ về nhóm RMW hoặc thao tác liên quan.

### 4.2. Atomicity có phạm vi và điều kiện

Không thể giả định mọi kích thước đọc/ghi đều nguyên tử trên mọi kiến trúc. Tính nguyên tử có thể phụ thuộc:

- Độ rộng thao tác.
- Căn chỉnh địa chỉ.
- Loại bộ nhớ và thuộc tính vùng ánh xạ.
- Hỗ trợ của CPU, runtime và ABI.
- API được dùng để truy cập.

Một thao tác đọc/ghi tự nhiên của CPU có thể nguyên tử trong một số điều kiện, nhưng điều đó không tự cung cấp ordering hoặc visibility cho các thao tác khác. Khi cần bảo đảm đồng thời, nên dùng primitive atomic/synchronization được nền tảng quy định.

## 5. Read-modify-write và compare-and-swap

### 5.1. Read-modify-write

RMW thực hiện một cập nhật trên giá trị hiện tại mà không để một cập nhật cạnh tranh chen vào giữa phần đọc và phần ghi. Ví dụ:

~~~text
atomic_fetch_add(counter, 1)
~~~

Nếu hai luồng cùng gọi thao tác này, mỗi thao tác được sắp xếp như một lần cập nhật nguyên tử trên cùng đối tượng. Với counter ban đầu bằng 10, hai lần tăng thành công sẽ tạo giá trị cuối bằng 12.

### 5.2. Compare-and-swap (CAS)

CAS so sánh giá trị hiện tại với một giá trị kỳ vọng. Nếu chúng bằng nhau, nó thay giá trị hiện tại bằng giá trị mới; nếu khác, nó báo thất bại và thường trả lại giá trị quan sát được để bên gọi thử lại.

~~~text
expected = 10
desired  = 11

thành_công = compare_exchange(atomic_value, expected, desired)
~~~

Nếu atomic_value vẫn bằng 10 tại thời điểm CAS, giá trị được thay thành 11. Nếu một luồng khác đã thay nó thành 12, CAS thất bại; bên gọi phải quyết định đọc lại và thử lại hay xử lý nhánh khác.

CAS thường được dùng để xây dựng cấu trúc dữ liệu không khóa, bộ đếm và trạng thái chuyển tiếp. Nhưng CAS không tự giải quyết mọi vấn đề đồng thời: thuật toán vẫn cần xử lý retry, ABA, lifetime của node và ordering phù hợp.

### 5.3. ABA problem

Một thuật toán CAS có thể đọc giá trị A, bị gián đoạn, rồi khi tiếp tục lại thấy A. Tuy nhiên, giá trị đã có thể đổi A → B → A trong thời gian đó. Phép so sánh chỉ thấy A nên không phát hiện lịch sử trung gian. Đây là **ABA problem**.

Một số cách xử lý là gắn version/tag vào giá trị, dùng handle có generation, hazard pointer, epoch reclamation hoặc giao thức khác. Cách phù hợp phụ thuộc kích thước atomic, cấu trúc dữ liệu và mô hình lifetime.

## 6. Tính hiển thị (visibility)

Visibility mô tả điều kiện để một thao tác ghi của luồng này được luồng khác quan sát. Khi một luồng ghi vào biến dùng chung, không nên giả định mọi luồng khác sẽ tự động quan sát giá trị mới theo đúng thời điểm mong muốn nếu không có cơ chế đồng bộ.

Ví dụ:

~~~text
Luồng A:                    Luồng B:
data = 42                   đọc data
ready = true                đọc ready
~~~

Nếu không có giao thức đồng bộ phù hợp, luồng B không thể chỉ dựa vào thứ tự hai dòng mã để kết luận rằng khi thấy ready là true thì chắc chắn thấy data bằng 42. Cần một quan hệ đồng bộ bảo đảm dữ liệu được công bố trước khi tín hiệu sẵn sàng được quan sát.

### 6.1. Visibility không phải là “cache luôn lỗi thời”

CPU hiện đại thường duy trì cache coherence cho các vùng bộ nhớ thông thường. Tuy nhiên, coherence cho một vị trí nhớ không đồng nghĩa mọi cập nhật ở nhiều vị trí khác nhau đều được quan sát theo cùng thứ tự. Visibility là kết quả của memory model, đồng bộ và các cơ chế phần cứng/runtime phối hợp.

Một thao tác đồng bộ phù hợp có thể thiết lập quan hệ để những ghi trước đó của luồng phát hành trở nên quan sát được đối với luồng nhận. Nếu không có quan hệ đó, chương trình có thể thiếu bảo đảm ngay cả khi một lần chạy tình cờ thấy giá trị mong muốn.

## 7. Cache coherence và memory consistency

Hai khái niệm này có liên quan nhưng khác nhau:

| Khái niệm | Câu hỏi chính | Phạm vi |
| --- | --- | --- |
| **Cache coherence** | Các lõi phối hợp thế nào để những lần đọc/ghi cùng một vị trí nhớ không mâu thuẫn theo giao thức coherence? | Chủ yếu xét thứ tự và giá trị của một vị trí/đường cache cụ thể. |
| **Memory consistency** | Các thao tác trên nhiều vị trí nhớ có thể được quan sát theo những thứ tự nào? | Xét quan hệ giữa nhiều lần đọc/ghi trong chương trình đồng thời. |

Ví dụ, coherence có thể bảo đảm các lõi thống nhất một thứ tự ghi cho biến X. Nhưng điều đó chưa đủ để bảo đảm một luồng thấy cập nhật X đồng thời cũng thấy cập nhật Y được thực hiện trước X trong mã nguồn. Muốn có bảo đảm giữa nhiều vị trí, cần memory ordering/synchronization.

Vì vậy, “cache coherent” không đồng nghĩa “mọi thao tác bộ nhớ đều tuần tự nhất quán”.

## 8. Thứ tự truy cập và các loại ordering

**Ordering** quy định quan hệ thứ tự mà các thao tác bộ nhớ phải tuân theo khi được quan sát bởi luồng khác hoặc bởi chính chương trình theo memory model.

Có thể phân biệt:

- **Program order:** thứ tự thao tác trong luồng theo mô hình của môi trường.
- **Observed order:** thứ tự mà một luồng khác có thể suy ra từ kết quả đọc.
- **Synchronization order:** thứ tự được thiết lập bởi các thao tác đồng bộ như lock, atomic hoặc barrier.
- **Total order:** một thứ tự tổng thể áp dụng cho một nhóm thao tác theo bảo đảm cụ thể, nếu memory model cung cấp.

Thứ tự văn bản trong mã không phải lúc nào cũng tạo ra một quan hệ ordering giữa các luồng. Muốn bảo đảm điều đó, chương trình cần dùng cơ chế đồng bộ có semantics rõ.

## 9. Happens-before: quan hệ thứ tự giữa các thao tác

**Happens-before** là quan hệ thứ tự logic giữa các thao tác trong mô hình bộ nhớ. Nếu thao tác A happens-before thao tác B, các bảo đảm của memory model yêu cầu B không được quan sát như thể xảy ra trước A theo quan hệ đó.

Quan hệ này thường được hình thành từ:

- Thứ tự được bảo đảm trong cùng một luồng.
- Quan hệ synchronizes-with giữa thao tác phát hành và thao tác tiếp nhận.
- Tính bắc cầu: nếu A happens-before B và B happens-before C thì A happens-before C.

~~~mermaid
flowchart LR
    A["Luồng A: ghi dữ liệu"]
    B["Release / unlock"]
    C["Acquire / lock"]
    D["Luồng B: đọc dữ liệu"]
    A -->|"program order"| B
    B -->|"synchronizes-with"| C
    C -->|"program order"| D
    A -.->|"happens-before"| D
~~~

Happens-before là công cụ tư duy quan trọng để chứng minh rằng một luồng có thể đọc dữ liệu được luồng khác chuẩn bị. Nó không phải timestamp vật lý và không nhất thiết nói thao tác A kết thúc trước thao tác B theo đồng hồ thực.

### 9.1. Quan hệ bắc cầu

Giả sử luồng A ghi dữ liệu rồi release một trạng thái; luồng B acquire trạng thái đó rồi ghi tiếp một kết quả; luồng C acquire kết quả. Nếu các quan hệ đồng bộ được thiết lập đúng, các thao tác chuẩn bị trước đó có thể được truyền qua chuỗi happens-before.

Điều này cho phép xây dựng giao thức nhiều giai đoạn mà không cần mọi luồng khóa toàn bộ hệ thống, nhưng từng cạnh đồng bộ phải được định nghĩa chính xác.

## 10. Acquire và release

Acquire/release là cặp ngữ nghĩa ordering phổ biến cho việc công bố dữ liệu giữa các luồng.

- **Release operation:** công bố các thao tác trước nó trong luồng phát hành.
- **Acquire operation:** khi quan sát đúng thao tác release hoặc giá trị thuộc quan hệ release tương ứng, nó thiết lập đồng bộ để các thao tác sau acquire có thể thấy những ghi đã được công bố.

### 10.1. Ví dụ công bố dữ liệu

~~~text
Luồng A (producer):          Luồng B (consumer):
data = 42                    nếu load_acquire(ready) == true:
store_release(ready, true)       đọc data
~~~

Nếu thao tác load-acquire đọc giá trị được công bố bởi store-release theo hợp đồng atomic của nền tảng, thao tác ghi data trước release happens-before thao tác đọc data sau acquire. Khi đó, consumer có thể dựa vào giao thức để quan sát dữ liệu đã được chuẩn bị.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant M as Bộ nhớ dùng chung
    participant C as Consumer
    P->>M: Ghi data = 42
    P->>M: Store ready = true (release)
    C->>M: Load ready (acquire)
    M-->>C: Quan sát true từ release
    C->>M: Đọc data
    M-->>C: Giá trị đã được công bố
~~~

Ví dụ giả định ready là một biến atomic và consumer chỉ đọc data sau khi acquire xác nhận trạng thái đã công bố. Nếu ready là biến thường hoặc consumer không có thao tác acquire phù hợp, ví dụ không còn bảo đảm như trên.

### 10.2. Release/acquire không phải khóa toàn bộ bộ nhớ

Release/acquire thiết lập quan hệ có hướng giữa các thao tác liên quan. Nó không tự làm mọi thao tác trong mọi luồng trở thành tuần tự toàn cục, cũng không tự bảo vệ những lần cập nhật cạnh tranh khác. Chỉ những quan hệ mà memory model định nghĩa mới được bảo đảm.

## 11. Relaxed ordering

Một thao tác atomic có thể chỉ yêu cầu **atomicity** và thứ tự nhất quán của những thao tác trên cùng đối tượng atomic, mà không yêu cầu ordering cho các thao tác bộ nhớ khác. Cách này thường được gọi là relaxed ordering trong những memory model có hỗ trợ.

Ví dụ, một bộ đếm thống kê độc lập có thể chỉ cần cập nhật nguyên tử:

~~~text
atomic_fetch_add_relaxed(request_count, 1)
~~~

Nếu mục đích chỉ là không mất lần tăng và không dùng counter để công bố dữ liệu khác, relaxed có thể đủ theo hợp đồng của API. Nhưng nếu counter được dùng làm tín hiệu rằng dữ liệu khác đã sẵn sàng, relaxed đơn thuần không cung cấp quan hệ visibility/order cần thiết.

Relaxed không có nghĩa thao tác không nguyên tử hoặc được phép đọc một giá trị tùy ý. Nó chỉ bỏ bớt những ràng buộc ordering giữa đối tượng atomic đó với các thao tác bộ nhớ khác.

## 12. Sequential consistency

**Sequential consistency (SC)** là một mức ordering mạnh trong đó các thao tác được chỉ định SC có thể được xem như nằm trong một thứ tự tổng thể duy nhất, phù hợp với thứ tự chương trình của từng luồng theo quy tắc memory model.

Mức này thường dễ suy luận hơn acquire/release hoặc relaxed vì có một thứ tự toàn cục cho nhóm thao tác SC. Tuy nhiên:

- SC có thể yêu cầu nhiều ràng buộc hơn và có chi phí hiệu năng.
- Nó không tự biến các thao tác không atomic hoặc ngoài phạm vi SC thành an toàn.
- Không phải mọi thao tác trong chương trình đều mặc định SC.
- Mô hình cụ thể quy định chính xác những thao tác nào tham gia thứ tự tổng thể.

Có thể bắt đầu bằng ordering mạnh để ưu tiên tính đúng đắn, sau đó chỉ tối ưu xuống mức yếu hơn khi đã chứng minh giao thức và đo được lợi ích. Không nên chọn relaxed chỉ vì nghe nói nhanh hơn.

## 13. Memory fence/barrier

**Memory fence** hoặc **memory barrier** là thao tác tạo ràng buộc thứ tự đối với những truy cập bộ nhớ xung quanh nó theo semantics của nền tảng. Fence có thể được dùng để ngăn một số thao tác trước/sau bị quan sát sai thứ tự.

~~~text
Luồng A:
ghi dữ liệu
memory fence / release barrier
ghi tín hiệu công bố

Luồng B:
đọc tín hiệu công bố
memory fence / acquire barrier
đọc dữ liệu
~~~

Sơ đồ trên chỉ mô tả ý tưởng. Fence không phải một “lệnh làm mới toàn bộ cache” và cũng không tự tạo synchronization nếu không có giao thức phù hợp giữa các bên. Fence thường cần phối hợp với atomic, lock hoặc primitive hệ thống để tạo một quan hệ có ý nghĩa.

### 13.1. Compiler barrier và hardware fence

Một số nền tảng phân biệt:

- **Compiler barrier:** hạn chế trình biên dịch sắp xếp lại các thao tác qua một điểm trong mã được biên dịch.
- **Hardware memory fence:** tạo ràng buộc ordering ở mức CPU/hệ thống bộ nhớ.
- **I/O barrier:** áp dụng cho thứ tự thao tác với thiết bị hoặc bus I/O theo nền tảng.

Một compiler barrier không nhất thiết phát lệnh fence cho CPU. Một hardware fence không tự thay thế mọi quy tắc đồng bộ ở cấp ngôn ngữ/runtime. Phải dùng API đúng cho mục tiêu và nền tảng.

## 14. Lock và mutex tạo visibility như thế nào?

Mutex vừa bảo vệ vùng tới hạn khỏi nhiều luồng truy cập đồng thời, vừa thường tạo quan hệ ordering:

- Luồng A lấy lock, cập nhật dữ liệu rồi nhả lock.
- Luồng B lấy cùng lock sau đó.
- Thao tác unlock thường có semantics release; lock thành công tiếp theo thường có semantics acquire.
- Vì vậy, các ghi trước unlock có thể được quan sát sau lock tương ứng.

~~~mermaid
sequenceDiagram
    participant A as Luồng A
    participant L as Mutex
    participant B as Luồng B
    A->>L: Lock
    A->>A: Cập nhật dữ liệu dùng chung
    A->>L: Unlock (release)
    B->>L: Lock (acquire)
    L-->>B: Cấp quyền vào vùng tới hạn
    B->>B: Đọc dữ liệu đã cập nhật
    B->>L: Unlock
~~~

Bảo đảm này áp dụng khi các luồng phối hợp trên cùng mutex hoặc primitive đồng bộ theo hợp đồng. Một mutex khác không tự tạo quan hệ đồng bộ với mutex đang bảo vệ dữ liệu.

### 14.1. Atomic không thay thế mọi nhu cầu dùng lock

Atomic phù hợp cho trạng thái hoặc phép cập nhật có thể biểu diễn bằng thao tác atomic. Khi cần cập nhật nhiều trường sao cho tất cả cùng nhất quán, mutex hoặc transaction có thể đơn giản và an toàn hơn.

Ví dụ, cập nhật hai biến balance và transaction_count phải giữ bất biến giữa chúng. Làm từng biến atomic riêng lẻ không tự bảo đảm người đọc quan sát một cặp giá trị thuộc cùng một trạng thái giao dịch. Cần khóa, versioning/seqlock hoặc giao thức đồng bộ phù hợp.

## 15. Data race và race condition

**Race condition** là lỗi logic mà kết quả phụ thuộc vào cách các thao tác đồng thời xen kẽ. **Data race** thường chỉ trường hợp các luồng truy cập cùng vị trí bộ nhớ mà không có đồng bộ phù hợp, trong đó có ít nhất một thao tác ghi.

Hai khái niệm liên quan nhưng không đồng nghĩa:

- Một data race có thể dẫn đến race condition.
- Race condition cũng có thể xảy ra ở cấp logic ngay cả khi từng truy cập bộ nhớ là atomic.
- Hai thao tác cùng đọc một dữ liệu bất biến thường không tạo xung đột ghi.
- Hai atomic operation có thể tránh data race trên một biến nhưng vẫn tạo logic sai nếu giao thức nhiều biến không đúng.

### 15.1. Kết quả lost update

~~~text
counter ban đầu = 0

Luồng A: đọc 0
Luồng B: đọc 0
Luồng A: ghi 1
Luồng B: ghi 1

Kết quả quan sát: 1
Số lần tăng mong muốn: 2
~~~

Đây là ví dụ race condition điển hình. Dùng atomic increment hoặc bảo vệ chuỗi đọc-tính-ghi bằng mutex sẽ tránh mất lần cập nhật.

### 15.2. Hậu quả phụ thuộc memory model

Không nên khẳng định mọi hệ thống đều xử lý data race giống nhau. Một số mô hình lập trình định nghĩa data race là lỗi nghiêm trọng với hành vi không được đảm bảo; hệ thống khác có semantics cụ thể hơn cho một số kiểu truy cập. Dù vậy, dựa vào truy cập xung đột không đồng bộ vẫn là thiết kế nguy hiểm vì kết quả có thể phụ thuộc CPU, compiler, runtime và tải thực tế.

## 16. Công bố đối tượng an toàn (safe publication)

Một đối tượng có thể được tạo và khởi tạo bởi một luồng rồi được chuyển cho luồng khác. Nếu tham chiếu được công bố trước khi các trường của đối tượng được thiết lập hoặc không có ordering phù hợp, luồng nhận có thể quan sát trạng thái chưa hoàn chỉnh theo memory model.

Quy trình an toàn thường có các bước:

1. Cấp vùng và khởi tạo đầy đủ đối tượng.
2. Dùng thao tác release hoặc primitive đồng bộ để công bố tham chiếu/trạng thái.
3. Luồng nhận dùng acquire/lock tương ứng trước khi đọc đối tượng.
4. Duy trì lifetime của đối tượng trong toàn bộ thời gian người nhận sử dụng.

~~~text
Producer:
object.field_a = 10
object.field_b = 20
store_release(shared_ref, object)

Consumer:
obj = load_acquire(shared_ref)
nếu obj khác null:
    đọc obj.field_a và obj.field_b
~~~

Ví dụ giả định shared_ref là atomic và load-acquire đọc giá trị được công bố bởi store-release. Hai trường được ghi trước release có thể được quan sát sau acquire. Nếu chỉ ghi con trỏ bằng thao tác thường rồi đọc ở luồng khác không đồng bộ, chưa có bảo đảm tương ứng.

### 16.1. Bất biến sau khi công bố

Một cách đơn giản để giảm rủi ro là khởi tạo xong rồi xem đối tượng là immutable (không thay đổi) sau khi công bố. Nếu cần sửa tiếp, các thay đổi sau đó cũng phải có cơ chế đồng bộ. Safe publication chỉ bảo vệ việc nhìn thấy trạng thái khởi tạo; nó không tự làm mọi cập nhật tương lai an toàn.

## 17. False sharing: ảnh hưởng hiệu năng dù biến khác nhau

**False sharing** xảy ra khi các luồng cập nhật những biến độc lập nhưng các biến nằm trên cùng cache line. Giao thức coherence phải phối hợp quyền sở hữu cache line giữa các lõi, khiến thao tác ghi của các luồng làm cache line qua lại dù chúng không sửa cùng biến logic.

~~~text
Một cache line:
+----------------------+----------------------+
| counter của luồng A  | counter của luồng B  |
+----------------------+----------------------+
        cùng cache line

Hai luồng ghi biến khác nhau,
nhưng cache line vẫn phải phối hợp giữa các lõi.
~~~

False sharing thường là vấn đề hiệu năng, không nhất thiết là data race nếu các biến thật sự độc lập và được truy cập đúng. Có thể giảm bằng cách padding/alignment, phân vùng dữ liệu theo luồng hoặc gom cập nhật rồi hợp nhất. Padding làm tăng bộ nhớ và chỉ nên áp dụng khi đo đạc xác nhận đây là nút thắt.

## 18. Lock-free, wait-free và atomic không khóa

Một thao tác atomic có thể được triển khai bằng lệnh phần cứng trực tiếp hoặc bằng cơ chế khóa nội bộ tùy kích thước và kiến trúc. Vì vậy, “atomic” không luôn đồng nghĩa “lock-free”.

Các khái niệm tiến triển thường gặp:

| Thuộc tính | Ý nghĩa khái quát |
| --- | --- |
| **Blocking** | Một luồng có thể phải chờ luồng khác nhả khóa hoặc hoàn tất thao tác. |
| **Lock-free** | Hệ thống bảo đảm toàn cục rằng luôn có ít nhất một luồng tiến triển trong những điều kiện thuật toán quy định; một luồng riêng lẻ vẫn có thể bị đói. |
| **Wait-free** | Mỗi thao tác hoàn tất trong số bước hữu hạn được giới hạn, không phụ thuộc việc luồng khác có tiến triển hay không. |
| **Obstruction-free** | Một luồng có thể hoàn tất nếu được chạy một mình đủ lâu mà không bị xung đột. |

Một cấu trúc dữ liệu lock-free vẫn có thể tốn CPU do retry, cache contention hoặc ABA. Wait-free thường khó thiết kế hơn. Chỉ nên dùng thuật toán không khóa khi có lý do và có cách kiểm chứng đúng đắn.

## 19. Bộ nhớ chia sẻ giữa tiến trình và tài nguyên thiết bị

Các nguyên tắc atomicity, visibility và ordering không chỉ áp dụng giữa thread trong một tiến trình. Chúng còn có thể xuất hiện trong:

- Shared memory giữa nhiều tiến trình.
- Bộ điều khiển thiết bị và CPU.
- DMA giữa thiết bị và RAM.
- Vùng nhớ được ánh xạ qua bus hoặc thiết bị khác.

Tuy nhiên, các miền này có thể có quy tắc riêng. Atomic primitive dành cho thread trong một tiến trình không tự động bảo đảm mọi thao tác shared memory giữa tiến trình, thiết bị hay CPU khác kiến trúc đều được đồng bộ đúng.

### 19.1. DMA và cache maintenance

Trên hệ thống có DMA, thiết bị có thể đọc/ghi RAM mà không đi qua cùng đường cache coherence của CPU. Nếu cache không coherent, CPU và thiết bị có thể nhìn thấy nội dung khác nhau cho đến khi phần mềm thực hiện cache clean/invalidate hoặc thao tác đồng bộ theo tài liệu nền tảng.

Memory barrier có thể cần thiết để đảm bảo thứ tự ghi descriptor trước khi báo thiết bị bắt đầu DMA, hoặc đảm bảo dữ liệu được quan sát sau khi thiết bị hoàn tất. Nhưng barrier không nhất thiết thay thế cache maintenance.

### 19.2. MMIO và thứ tự I/O

Thanh ghi thiết bị được ánh xạ bộ nhớ (MMIO) có semantics khác bộ nhớ RAM thông thường. Một số vùng MMIO cần kiểu truy cập volatile hoặc API I/O chuyên dụng, barrier và thứ tự thao tác theo tài liệu CPU/OS/driver. Không được dùng memory model của biến RAM thông thường để suy ra đầy đủ thứ tự thiết bị.

## 20. Volatile không phải cơ chế đồng bộ tổng quát

Một thuộc tính hoặc từ khóa thường gặp trong một số môi trường là **volatile**. Nó có thể yêu cầu trình biên dịch thực hiện những lần truy cập quan sát được theo quy tắc cụ thể, chẳng hạn khi làm việc với thanh ghi thiết bị hoặc vùng nhớ thay đổi ngoài luồng thực thi thông thường.

Nhưng không nên mặc định volatile:

- Làm thao tác trở thành atomic.
- Thiết lập happens-before giữa hai luồng.
- Cung cấp acquire/release ordering.
- Bảo vệ chuỗi đọc-tính-ghi khỏi lost update.
- Thay thế mutex, atomic API hoặc I/O barrier.

Ý nghĩa volatile khác nhau giữa ngôn ngữ, compiler và nền tảng. Với dữ liệu chia sẻ giữa các luồng, hãy dùng primitive đồng bộ được memory model quy định. Với MMIO hoặc thiết bị, hãy dùng API/qualifier được tài liệu nền tảng yêu cầu.

## 21. Chọn cơ chế phù hợp

| Nhu cầu | Cơ chế thường cân nhắc | Lý do |
| --- | --- | --- |
| Đọc/ghi một trạng thái độc lập, không cần công bố dữ liệu khác | Atomic với ordering tối thiểu đủ dùng | Đảm bảo truy cập nguyên tử mà không thêm ràng buộc không cần thiết. |
| Cập nhật bộ đếm dùng chung | Atomic RMW hoặc mutex | Tránh lost update. |
| Công bố một đối tượng đã khởi tạo | Release/acquire hoặc lock | Tạo visibility và ordering giữa producer/consumer. |
| Cập nhật nhiều trường như một đơn vị | Mutex hoặc giao thức đồng bộ nhiều trường | Giữ bất biến của cả trạng thái. |
| Đọc nhiều dữ liệu nhất quán trong khi có writer | Lock, seqlock/versioning hoặc snapshot protocol | Tránh trộn dữ liệu từ nhiều trạng thái. |
| Chia sẻ bộ nhớ giữa tiến trình | Primitive interprocess và ABI phù hợp | Đảm bảo đồng bộ trong đúng phạm vi tiến trình. |
| Giao tiếp với DMA/MMIO | API driver, barrier và cache maintenance theo nền tảng | Thiết bị có semantics bộ nhớ riêng. |

Không nên chọn primitive chỉ dựa trên tên gọi hoặc kỳ vọng hiệu năng. Cần đọc semantics của API, phạm vi đồng bộ, điều kiện lifetime và các ràng buộc của kiến trúc.

## 22. Chẩn đoán lỗi visibility và ordering

Các lỗi liên quan memory model thường khó tái hiện vì phụ thuộc thời điểm, CPU, compiler, tải và cách lập lịch. Khi điều tra, hãy hỏi:

1. Những luồng nào đọc/ghi cùng vị trí bộ nhớ?
2. Thao tác nào atomic, thao tác nào ordinary/non-atomic?
3. Có xung đột ghi hoặc read-modify-write không được bảo vệ không?
4. Primitive đồng bộ nào tạo quan hệ happens-before?
5. Acquire có thực sự quan sát release tương ứng không?
6. Có giả định sai rằng cache coherence đồng nghĩa ordering toàn cục không?
7. Dữ liệu có được công bố sau khi khởi tạo đầy đủ không?
8. Có tham chiếu hoặc vùng nhớ hết lifetime trong lúc luồng khác sử dụng không?
9. Đây là RAM thông thường, shared memory, MMIO hay DMA buffer?
10. Có false sharing hoặc lock contention gây vấn đề hiệu năng không?

### Chỉ số và công cụ hỗ trợ

- Thread/race detector để tìm truy cập xung đột nếu nền tảng hỗ trợ.
- Trace sự kiện lock, atomic, thread scheduling và context switch.
- Bộ đếm cache miss, cache-line invalidation hoặc coherence traffic nếu có.
- Kiểm tra assembly/compiler output khi cần hiểu ordering được phát sinh.
- Stress test trên nhiều lõi và nhiều mức tải.
- Kiểm tra trên các kiến trúc có memory ordering khác nhau.

Một test chạy thành công nhiều lần không chứng minh chương trình không có data race. Công cụ phát hiện cũng có giới hạn; cần kết hợp reasoning theo memory model với kiểm thử và phân tích.

## 23. Những nhầm lẫn thường gặp

**“Một lần ghi xong thì mọi luồng lập tức thấy giá trị mới.”** Không. Cần xét visibility và quan hệ đồng bộ theo memory model.

**“Atomic nghĩa là toàn bộ biểu thức dùng atomic biến đều nguyên tử.”** Không. Atomicity áp dụng cho thao tác atomic cụ thể; một chuỗi đọc-tính-ghi riêng lẻ có thể vẫn bị xen kẽ.

**“Atomic đảm bảo ordering cho mọi biến khác.”** Không. Ordering phụ thuộc mức memory order và quan hệ đồng bộ được thiết lập.

**“Cache coherence nghĩa là mọi biến luôn được quan sát cùng thứ tự.”** Không. Coherence thường xét cùng vị trí; consistency/ordering xét quan hệ giữa nhiều thao tác.

**“Thứ tự dòng lệnh trong mã là thứ tự mọi luồng đều nhìn thấy.”** Không. Compiler và CPU có thể tối ưu hoặc thực thi theo cách khác trong giới hạn memory model.

**“Relaxed atomic không an toàn.”** Không hẳn. Nó phù hợp khi chỉ cần atomicity/thứ tự trên chính đối tượng đó và không cần đồng bộ dữ liệu khác. Nhưng dùng sai cho publication sẽ thiếu visibility.

**“Release/acquire là khóa toàn bộ chương trình.”** Không. Nó tạo quan hệ ordering có điều kiện giữa những thao tác liên quan.

**“Volatile thay thế atomic.”** Không. Volatile thường không cung cấp atomicity hoặc happens-before giữa các luồng.

**“Lock-free nghĩa là mọi luồng đều luôn hoàn tất ngay.”** Không. Lock-free bảo đảm tiến triển toàn cục, một luồng riêng vẫn có thể bị retry hoặc starvation.

**“GC hoặc allocator tự giải quyết race.”** Không. Quản lý lifetime bộ nhớ và đồng bộ truy cập đồng thời là hai vấn đề khác nhau.

## 24. Tình huống tự kiểm tra

**Tình huống A — Lost update.** Hai luồng cùng tăng biến thường từ 0 lên 1 bằng chuỗi đọc-cộng-ghi. Kết quả cuối có thể là 1 thay vì 2 không? **Có.** Cả hai có thể đọc cùng giá trị trước khi ghi.

**Tình huống B — Atomic counter.** Hai luồng gọi atomic increment hai lần trên cùng counter. Nếu cả hai thao tác hoàn tất, kết quả tăng tổng cộng bao nhiêu? **Tăng 2**, vì mỗi RMW được thực hiện như một thao tác nguyên tử.

**Tình huống C — Publication.** Producer khởi tạo object rồi store-release con trỏ; consumer load-acquire và nhận đúng giá trị đã công bố. Consumer có thể dựa vào quan hệ nào để đọc các trường khởi tạo? **Happens-before**, được thiết lập qua release/acquire theo hợp đồng memory model.

**Tình huống D — Relaxed counter.** Một bộ đếm chỉ dùng để thống kê số sự kiện, không dùng làm tín hiệu cho dữ liệu khác. Atomic relaxed có thể đủ không? **Có thể**, nếu chỉ cần cập nhật nguyên tử và không yêu cầu ordering bổ sung.

**Tình huống E — Cache coherence.** Hai lõi thống nhất thứ tự cập nhật biến X. Điều đó có bảo đảm mọi luồng thấy biến Y theo đúng thứ tự tương quan với X không? **Không.** Cần xét consistency và synchronization giữa các vị trí.

**Tình huống F — False sharing.** Hai luồng cập nhật hai biến khác nhau nhưng cùng cache line. Có thể chậm dù không có data race không? **Có.** Coherence traffic của cache line có thể gây false sharing.

**Tình huống G — Volatile.** Một biến được đánh dấu volatile và chia sẻ giữa hai luồng. Điều đó tự bảo đảm phép tăng không mất cập nhật không? **Không.** Cần atomic RMW hoặc lock phù hợp.

**Tình huống H — DMA.** CPU ghi descriptor trong cache rồi báo thiết bị DMA đọc. Trên hệ thống không coherent, chỉ dùng memory fence đã chắc thiết bị thấy dữ liệu mới chưa? **Chưa chắc.** Có thể cần cache clean/flush cùng barrier theo tài liệu nền tảng.

## 25. Ghi nhớ

**Atomicity** bảo vệ một thao tác khỏi bị quan sát như nhiều phần; **visibility** xác định khi nào ghi của một luồng có thể được luồng khác quan sát; **ordering** quy định thứ tự các thao tác được phép quan sát. Ba thuộc tính liên quan nhưng không thay thế nhau. Một atomic load/store có thể không đủ để công bố dữ liệu; một cache coherent cũng không đồng nghĩa mọi vị trí nhớ có thứ tự toàn cục.

Hãy dùng **happens-before** để lập luận về quan hệ giữa các luồng. Release/acquire phù hợp cho publication; atomic RMW phù hợp cho cập nhật đơn lẻ; mutex phù hợp khi cần bảo vệ một vùng trạng thái rộng hơn; fence và I/O barrier phải được dùng theo đúng semantics nền tảng. Luôn phân biệt RAM thông thường với shared memory, DMA và MMIO. Đây là những nguyên tắc của runtime và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
