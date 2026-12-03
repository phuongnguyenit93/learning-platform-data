# Sắp xếp lại bởi bộ xử lý hoặc bộ tối ưu trong giới hạn cho phép

> **Chương:** Mô hình bộ nhớ
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài học giải thích vì sao thứ tự thao tác trong mã có thể khác thứ tự tối ưu hoặc thực thi bên trong hệ thống, và các giới hạn do memory model đặt ra.

## 1. Vì sao thứ tự thao tác có thể thay đổi?

Khi đọc mã nguồn, ta thường hình dung chương trình thực hiện từng câu lệnh theo đúng thứ tự từ trên xuống. Nhưng hệ thống thực tế có nhiều tầng xử lý:

- **Compiler hoặc JIT optimizer** phân tích mã và biến đổi cách thực hiện để giảm công việc, tận dụng thanh ghi, sắp xếp lệnh hoặc loại bỏ thao tác dư thừa.
- **CPU** có thể thực thi các thao tác độc lập ngoài thứ tự để tận dụng các đơn vị xử lý, che độ trễ bộ nhớ và tăng thông lượng.
- **Hệ thống bộ nhớ** có cache, buffer và cơ chế truyền dữ liệu giữa các lõi; thời điểm một lõi nhìn thấy thay đổi từ lõi khác có thể khác thời điểm lệnh ghi được thực hiện ở lõi phát.

Những cơ chế này giúp phần mềm chạy nhanh hơn. Tuy nhiên, chúng chỉ được phép hoạt động trong giới hạn mà hợp đồng thực thi quy định. Chương trình vẫn phải giữ được hành vi được bảo đảm đối với những quan sát hợp lệ.

Vấn đề trở nên quan trọng khi nhiều luồng hoặc thành phần cùng đọc/ghi dữ liệu. Nếu chương trình dựa vào một thứ tự mà memory model không bảo đảm, kết quả có thể khác điều người viết dự đoán.

Sau bài học, bạn cần có khả năng:

1. Phân biệt thứ tự trong mã nguồn, thứ tự tối ưu và thứ tự thực thi của CPU.
2. Giải thích vì sao optimizer có thể đổi thứ tự trong khi vẫn bảo toàn hành vi được quan sát.
3. Hiểu memory model quy định visibility, ordering và atomicity ra sao.
4. Phân tích happens-before, data race, atomic operations và memory barriers.
5. Đọc các ví dụ concurrent execution để nhận diện kết quả được phép hoặc bị ngăn cấm.
6. Tránh dựa vào giả định phần cứng hoặc compiler sẽ luôn thực hiện đúng thứ tự văn bản.

## 2. Ba loại thứ tự cần phân biệt

| Loại thứ tự | Mô tả | Ví dụ |
|---|---|---|
| **Source/program order** | Thứ tự các thao tác được mô tả trong mã hoặc trong một luồng thực thi trừu tượng | Ghi dữ liệu A rồi cập nhật cờ B |
| **Optimization/execution plan order** | Thứ tự compiler/JIT sắp xếp hoặc tạo ra trong mã máy | Tính trước một biểu thức độc lập để che độ trễ |
| **Observed/memory order** | Thứ tự mà các thao tác có thể được quan sát bởi luồng khác hoặc thành phần bên ngoài theo memory model | Luồng khác nhìn thấy cờ trước khi nhìn thấy dữ liệu |

Ba thứ tự này liên quan nhưng không đồng nhất. Một CPU có thể thực thi một lệnh tải trước một lệnh tải khác, nhưng kết quả cuối cùng vẫn phải tuân theo các quy tắc kiến trúc và memory model. Một compiler có thể di chuyển phép tính nhưng không được làm thay đổi hành vi mà chương trình hợp lệ có quyền quan sát.

~~~mermaid
flowchart TD
    A["Mã nguồn / thao tác trừu tượng"] --> B["Compiler hoặc JIT"]
    B --> C["Mã máy / kế hoạch thực thi"]
    C --> D["CPU và hệ thống bộ nhớ"]
    D --> E["Các quan sát của luồng khác"]
    A -. "Hợp đồng ngữ nghĩa" .-> E
    E --> F["Phải nằm trong giới hạn memory model"]
~~~

### 2.1. Không phải mọi thay đổi thứ tự đều nhìn thấy được

Nếu hai phép tính độc lập chỉ tạo ra các giá trị tạm và không có tác dụng phụ quan sát được, đổi thứ tự của chúng thường không làm thay đổi kết quả:

~~~text
a = tính_A()
b = tính_B()
c = kết_hợp(a, b)
~~~

Nếu tính_A và tính_B không phụ thuộc nhau, không có tác dụng phụ cần giữ thứ tự và không có điều kiện lỗi/quan sát khác ràng buộc, optimizer có thể tính B trước A hoặc thực hiện song song.

Nhưng nếu tính_A ghi ra thiết bị, cập nhật trạng thái dùng chung, có thể phát sinh lỗi quan sát được hoặc phụ thuộc vào B, thứ tự có thể bị ràng buộc.

## 3. Compiler/JIT reordering và quy tắc bảo toàn hành vi

Compiler hoặc JIT optimizer có thể biến đổi chương trình trước khi CPU thực thi. Một nguyên tắc thường gặp là **as-if rule**: implementation có thể thay đổi cách thực hiện miễn là hành vi quan sát được vẫn nằm trong những gì hợp đồng của môi trường cho phép.

Ví dụ, compiler có thể:

- Loại bỏ phép tính không ảnh hưởng kết quả.
- Gộp các lần đọc cùng dữ liệu khi không có thay đổi có thể quan sát xen giữa.
- Đưa phép tính độc lập lên trước để tránh chờ.
- Giữ giá trị trong thanh ghi thay vì đọc lại bộ nhớ.
- Di chuyển thao tác ra ngoài vòng lặp nếu điều kiện hợp lệ.
- Sắp xếp lại các thao tác đọc/ghi độc lập nếu không vi phạm ràng buộc.

~~~text
x = a + b
y = c + d
z = x * y
~~~

Vì hai phép cộng độc lập, implementation có thể tính chúng theo thứ tự khác hoặc song song.

### 3.1. Compiler không được tùy ý đổi mọi thứ

Các ràng buộc có thể đến từ:

- Phụ thuộc dữ liệu: thao tác sau cần kết quả của thao tác trước.
- Phụ thuộc địa chỉ: cần biết địa chỉ trước khi truy cập.
- Phụ thuộc bộ nhớ/aliasing: hai thao tác có thể tác động cùng một vùng.
- Tác dụng phụ quan sát được: I/O, đồng bộ, truy cập thiết bị hoặc API có hợp đồng thứ tự.
- Exception/fault và quy tắc xử lý lỗi của môi trường.
- Atomic operation, synchronization và memory order.
- Quy tắc của runtime, ABI, debugger hoặc cơ chế instrumentation khi chúng là một phần hợp đồng.

Một phép tối ưu chỉ hợp lệ nếu vẫn giữ được các bảo đảm áp dụng cho chương trình đó. Không thể kết luận một phép đọc luôn được phép di chuyển chỉ vì nó nằm trên một dòng mã khác.

### 3.2. JIT có thể tối ưu trong lúc chương trình chạy

JIT optimizer có thể quan sát hành vi thực tế, biên dịch một đường chạy chuyên biệt và giả định một số điều kiện thường đúng. Nếu giả định không còn đúng, runtime phải có cơ chế kiểm tra, deoptimization hoặc quay về đường thực thi tổng quát.

Điều này không làm thay đổi nguyên tắc: các tối ưu động cũng phải tôn trọng memory model và ngữ nghĩa của runtime. Mã máy được sinh ra không được tạo ra hành vi concurrent nằm ngoài hợp đồng chỉ vì một đường chạy từng phổ biến.

## 4. CPU thực thi ngoài thứ tự

Nhiều CPU hiện đại có thể thực thi lệnh ngoài thứ tự để tận dụng các đơn vị tính toán. CPU có thể bắt đầu một thao tác độc lập trong khi thao tác trước đang chờ dữ liệu từ cache hoặc bộ nhớ.

Ví dụ khái niệm:

~~~text
1. Đọc dữ liệu từ vùng nhớ chậm
2. Tính một biểu thức chỉ dùng thanh ghi
3. Đọc một vùng nhớ độc lập khác
~~~

Nếu bước 1 đang chờ, CPU có thể thực hiện bước 2 hoặc bắt đầu bước 3 thay vì để toàn bộ đơn vị xử lý rảnh.

### 4.1. Thực thi nội bộ khác với kết quả được công bố

Trong một thiết kế CPU ngoài thứ tự phổ biến, lệnh có thể được thực thi và hoàn tất nội bộ không theo thứ tự, nhưng kết quả kiến trúc thường được commit/retire theo thứ tự chương trình để duy trì trạng thái chính xác khi có exception hoặc nhánh dự đoán sai.

Tuy nhiên, **thứ tự retire trong một lõi không tự bảo đảm thứ tự visibility của mọi thao tác bộ nhớ giữa nhiều lõi**. Store buffer, cache hierarchy và memory ordering của kiến trúc có thể ảnh hưởng đến thời điểm các lõi khác quan sát được các lần ghi.

### 4.2. Store buffer và visibility

CPU có thể tạm giữ các lần ghi trong store buffer trước khi chúng được quan sát theo cách mà các lõi khác có thể thấy. Lõi ghi có thể tiếp tục thực thi, còn lõi khác chưa nhất thiết nhìn thấy tất cả các lần ghi theo cùng thời điểm hoặc thứ tự.

Điều này không có nghĩa dữ liệu bị mất. Nó có nghĩa **thời điểm và thứ tự quan sát giữa các lõi được điều chỉnh bởi memory model**, không chỉ bởi thứ tự dòng lệnh.

### 4.3. Speculation

CPU có thể dự đoán nhánh và thực hiện tạm các lệnh trên đường dự đoán. Nếu dự đoán sai, trạng thái kiến trúc của đường sai thường bị loại bỏ. Nhưng thực thi suy đoán có thể để lại ảnh hưởng vi kiến trúc như trạng thái cache; đây là chủ đề riêng liên quan đến side-channel.

Đối với mô hình bộ nhớ thông thường, cần phân biệt kết quả kiến trúc được commit với hoạt động nội bộ/suy đoán. Không nên suy luận rằng chương trình có thể quan sát mọi lệnh trên đường dự đoán.

## 5. Memory model là hợp đồng nào?

**Memory model (mô hình bộ nhớ)** mô tả các quy tắc mà chương trình có thể dựa vào khi nhiều luồng hoặc tác nhân cùng truy cập bộ nhớ. Nó xác định những quan hệ thứ tự nào được bảo đảm, thao tác nào là atomic, khi nào thay đổi của một luồng có thể được nhìn thấy bởi luồng khác và những kết quả nào được phép xảy ra.

Một memory model thường trả lời:

- Một lần ghi có được bảo đảm nhìn thấy trước một lần đọc khác không?
- Thứ tự hai lần ghi ở một luồng có được giữ khi luồng khác quan sát không?
- Hai thao tác atomic có thứ tự toàn cục hay chỉ theo từng vị trí?
- Khóa, barrier hoặc thao tác đồng bộ tạo quan hệ gì?
- Khi có data race, chương trình còn được bảo đảm những gì?

Memory model là hợp đồng ở cấp ngôn ngữ/runtime, API đồng bộ và/hoặc kiến trúc phần cứng. Các lớp này phải tương thích với nhau. Compiler không thể dùng một giả định yếu hơn hợp đồng chương trình; CPU cũng không thể làm lộ kết quả nằm ngoài memory model mà kiến trúc cam kết.

### 5.1. Memory model không chỉ là cache

Cache là một phần của cơ chế lưu trữ và truyền dữ liệu. Memory model là quy tắc về kết quả có thể quan sát. Cache coherence, store buffer, compiler optimization, atomic operations và memory barriers có thể tham gia hiện thực hóa memory model, nhưng không yếu tố đơn lẻ nào thay thế toàn bộ hợp đồng.

## 6. Visibility, ordering và atomicity

Ba khái niệm thường cần tách riêng:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Visibility** | Luồng khác có nhìn thấy giá trị đã ghi không? | T2 có đọc được cờ mà T1 vừa cập nhật không? |
| **Ordering** | Một thao tác có được bảo đảm xảy ra trước thao tác khác khi quan sát không? | Dữ liệu có được công bố trước cờ báo sẵn sàng không? |
| **Atomicity** | Thao tác có được quan sát như một đơn vị không bị xé nhỏ không? | Hai luồng tăng cùng bộ đếm có bị mất cập nhật không? |

Một thao tác có thể atomic nhưng không tạo đủ ordering cho dữ liệu khác. Một thao tác có thể được sắp thứ tự nhưng không atomic nếu nhiều luồng cùng cập nhật. Visibility cũng không tự động kéo theo thứ tự mong muốn giữa nhiều vị trí bộ nhớ.

### 6.1. Atomicity

Một thao tác atomic được quan sát như một đơn vị theo hợp đồng: các luồng khác không nhìn thấy trạng thái trung gian bị xé nhỏ của chính thao tác đó. Với phép read-modify-write atomic, việc đọc và cập nhật được thực hiện như một thao tác phối hợp duy nhất theo semantics được chọn.

Atomicity không tự động có nghĩa:

- Mọi thao tác khác trong chương trình cũng atomic.
- Các lần ghi vào vị trí khác được sắp thứ tự theo mong muốn.
- Mọi luồng đều thấy dữ liệu liên quan ngay lập tức.
- Một chuỗi nhiều thao tác trở thành transaction.

## 7. Thứ tự trong một luồng và thứ tự giữa nhiều luồng

Trong một luồng, runtime thường phải bảo toàn các phụ thuộc và hành vi quan sát được theo ngữ nghĩa thực thi. Nhưng khi có nhiều luồng, mỗi luồng có thứ tự riêng; cần một quy tắc để xác định các thao tác của chúng có quan hệ với nhau như thế nào.

~~~mermaid
flowchart LR
    subgraph T1[Luồng 1]
        A[A1] --> B[A2] --> C[A3]
    end
    subgraph T2[Luồng 2]
        D[B1] --> E[B2] --> F[B3]
    end
    C -. Chỉ có nếu có đồng bộ .-> D
~~~

Thứ tự bên trong T1 và T2 không tự tạo ra thứ tự giữa T1 và T2. Một quan hệ liên luồng cần được thiết lập bằng synchronization hoặc cơ chế mà memory model công nhận.

### 7.1. Program order không đủ để đồng bộ

Giả sử T1 thực hiện:

~~~text
data = 42
ready = true
~~~

T2 thực hiện:

~~~text
if ready:
    dùng(data)
~~~

Nếu data và ready là các truy cập bộ nhớ thông thường không có synchronization phù hợp, T2 không nhất thiết được bảo đảm rằng khi thấy ready là true thì cũng thấy data bằng 42. Compiler hoặc CPU có thể cho phép kết quả quan sát không theo giả định của người viết, tùy memory model.

Muốn dùng ready làm tín hiệu công bố dữ liệu, cần một cơ chế release/acquire, khóa, message passing hoặc primitive đồng bộ tương đương.

## 8. Happens-before và quan hệ đồng bộ

**Happens-before** là quan hệ thứ tự logic được memory model công nhận. Nếu thao tác A happens-before thao tác B, hệ thống phải bảo đảm B quan sát các hiệu ứng của A theo các quy tắc tương ứng.

Quan hệ này thường được hình thành từ:

- Thứ tự được bảo đảm trong cùng một luồng.
- Một thao tác đồng bộ release kết hợp với acquire tương ứng.
- Unlock và lock trên cùng cơ chế khóa theo hợp đồng.
- Gửi/nhận thông điệp có semantics đồng bộ.
- Join/wait hoàn tất một luồng hoặc task.
- Barrier hoặc primitive đồng bộ khác.

~~~mermaid
flowchart TD
    A[T1: ghi dữ liệu] --> B[T1: release / publish]
    B --> C[T2: acquire / observe]
    C --> D[T2: đọc dữ liệu]
    A -. Happens-before qua synchronization .-> D
~~~

Hình minh họa cho quan hệ công bố dữ liệu. Chi tiết chính xác phụ thuộc API: release và acquire phải liên kết theo quy tắc của primitive hoặc cùng biến đồng bộ; chỉ dùng hai từ khóa ở hai vị trí bất kỳ không tự tạo happens-before.

### 8.1. Sequenced-before và synchronizes-with

Một số memory model phân tích quan hệ bằng các khái niệm:

- **Sequenced-before:** quan hệ thứ tự trong cùng một luồng theo ngữ nghĩa chương trình.
- **Synchronizes-with:** quan hệ giữa các thao tác đồng bộ ở những luồng khác nhau.
- **Happens-before:** quan hệ được suy ra từ các quan hệ thứ tự và đồng bộ phù hợp, thường có tính bắc cầu.

Tên gọi có thể khác giữa các nền tảng, nhưng ý tưởng chung là cần một bằng chứng đồng bộ rõ ràng để thiết lập thứ tự liên luồng.

### 8.2. Happens-before không phải thời gian đồng hồ

Happens-before không nhất thiết nói thao tác A xảy ra sớm hơn theo đồng hồ treo tường. Nó mô tả quan hệ logic mà chương trình được phép dựa vào. Hai thao tác có thể không có quan hệ happens-before theo cả hai chiều; khi đó chúng thường được xem là concurrent hoặc unordered theo mô hình đang xét.

## 9. Data race và hành vi không được bảo đảm

**Data race** thường chỉ tình huống nhiều luồng truy cập cùng một vị trí bộ nhớ, có ít nhất một truy cập ghi, và các truy cập không được phối hợp theo quy tắc đồng bộ cần thiết của memory model.

Hệ quả không chỉ là một luồng có thể đọc giá trị cũ. Tùy môi trường, data race có thể làm mất cập nhật, đọc trạng thái không nhất quán hoặc khiến compiler dựa vào giả định rằng những race như vậy không xảy ra.

~~~mermaid
flowchart TD
    A[T1 ghi biến dùng chung] --> C[Cùng vị trí bộ nhớ]
    B[T2 đọc/ghi biến đó] --> C
    C --> D{Có synchronization hợp lệ?}
    D -->|Không| E[Data race / không có bảo đảm cần thiết]
    D -->|Có| F[Đánh giá theo memory order]
~~~

Không phải mọi runtime đều định nghĩa data race bằng cùng một câu chữ hoặc cùng hậu quả. Một số mô hình coi data race là lỗi nghiêm trọng làm mất các bảo đảm ngữ nghĩa; một số API cho phép truy cập concurrent nhưng yêu cầu dùng atomic hoặc quy tắc riêng.

### 9.1. Không nên dựa vào kết quả tình cờ

Một chương trình có thể chạy đúng nhiều lần trên một máy nhưng vẫn không có bảo đảm. Kết quả quan sát được có thể thay đổi khi:

- Compiler bật tối ưu mạnh hơn.
- JIT biên dịch một đường chạy khác.
- CPU hoặc kiến trúc thay đổi.
- Số lõi hoặc tải hệ thống thay đổi.
- Lịch chạy luồng thay đổi.
- Một thao tác tưởng như vô hại làm thay đổi bố trí mã hoặc thời điểm.

Kiểm thử lặp lại không thay thế được việc thiết lập synchronization đúng.

## 10. Ví dụ: store buffering

Ví dụ này minh họa vì sao thứ tự ghi rồi đọc trong từng luồng không tự bảo đảm kết quả liên luồng. Giả sử X và Y là các biến atomic, ban đầu đều bằng 0, và các thao tác dùng memory order yếu, chẳng hạn relaxed trong mô hình có khái niệm này:

~~~text
Ban đầu: X = 0, Y = 0

T1:                                  T2:
X.store(1, relaxed)                  Y.store(1, relaxed)
r1 = Y.load(relaxed)                 r2 = X.load(relaxed)
~~~

Một kết quả có thể làm người mới ngạc nhiên là:

~~~text
r1 = 0
r2 = 0
~~~

Mỗi luồng đã thực hiện store trước load theo thứ tự chương trình, nhưng các store có thể chưa được quan sát bởi luồng kia khi load diễn ra. Memory order yếu không thiết lập thứ tự toàn cục buộc một bên phải thấy store của bên kia.

Điểm cần nhớ:

- Ví dụ dùng atomic để tránh nhầm với data race của truy cập thường.
- Atomicity của từng thao tác không đồng nghĩa với ordering mạnh giữa các thao tác.
- Kết quả được phép hay không phụ thuộc chính xác memory model và primitive đang dùng.

Nếu thay bằng cơ chế đồng bộ mạnh hơn, có thể loại bỏ một số kết quả; không nên tự suy luận chỉ từ thứ tự văn bản.

## 11. Ví dụ: công bố dữ liệu bằng release/acquire

Một mẫu phổ biến là một luồng chuẩn bị dữ liệu rồi công bố trạng thái sẵn sàng:

~~~text
T1:
    data = 42
    ready.store(true, RELEASE)

T2:
    if ready.load(ACQUIRE):
        dùng(data)
~~~

Nếu acquire đọc được giá trị được publish bằng release tương ứng theo hợp đồng atomic, quan hệ đồng bộ có thể tạo happens-before từ các thao tác trước release đến các thao tác sau acquire. Khi đó T2 có cơ sở để đọc dữ liệu đã được chuẩn bị trước khi publish.

~~~mermaid
sequenceDiagram
    participant T1 as Luồng T1
    participant M as Biến ready
    participant T2 as Luồng T2
    T1->>T1: Ghi data = 42
    T1->>M: store(true, release)
    T2->>M: load(acquire)
    M-->>T2: true
    T2->>T2: Đọc data
    Note over T1,T2: Release/acquire tạo quan hệ công bố khi acquire đọc từ release phù hợp
~~~

Đây là mẫu khái niệm. Với API thực tế, cần kiểm tra điều kiện liên kết release/acquire, tính atomic của cờ, vòng đời data và việc có writer/reader khác hay không.

### 11.1. Acquire/release làm gì?

- **Release:** bảo đảm các thao tác trước điểm publish được sắp thứ tự phù hợp trước thao tác release theo memory model.
- **Acquire:** bảo đảm các thao tác sau điểm acquire không được quan sát như thể xảy ra trước acquire; nếu acquire đồng bộ với release phù hợp, nó nhận được hiệu ứng công bố.

Acquire/release không nhất thiết tạo một thứ tự toàn cục cho mọi atomic operation trong hệ thống. Nó chủ yếu tạo quan hệ cần thiết giữa bên công bố và bên nhận.

## 12. Sequential consistency và memory order yếu hơn

Một số API atomic cung cấp nhiều mức ordering. Tên gọi và chi tiết phụ thuộc nền tảng, nhưng các ý tưởng thường gặp gồm:

| Mức/ý tưởng | Bảo đảm khái quát | Đánh đổi |
|---|---|---|
| **Relaxed** | Bảo đảm atomicity cho thao tác trên biến atomic theo hợp đồng, nhưng không tạo ordering liên luồng mạnh cho dữ liệu khác | Có thể cho optimizer/CPU nhiều tự do hơn |
| **Acquire** | Đặt ràng buộc thứ tự cho thao tác đọc và các thao tác sau nó | Cần ghép với cơ chế publish phù hợp |
| **Release** | Đặt ràng buộc thứ tự cho thao tác ghi và các thao tác trước nó | Không tự bảo đảm mọi reader đều đã quan sát |
| **Acquire-release** | Kết hợp hai hướng trên cho thao tác phù hợp, thường dùng trong read-modify-write | Có chi phí và semantics cần hiểu rõ |
| **Sequentially consistent (SC)** | Tạo một thứ tự tổng thể cho các thao tác SC, nhất quán với thứ tự chương trình được quy định | Dễ lập luận hơn nhưng có thể hạn chế tối ưu hơn |

Không phải mọi runtime có cùng danh sách memory order hoặc cùng API. Một số môi trường chỉ cung cấp primitive đồng bộ cấp cao như mutex, channel, event hoặc task join.

### 12.1. Sequential consistency

Sequential consistency thường được hiểu là có thể xem các thao tác liên quan như xuất hiện trong một thứ tự toàn cục duy nhất, đồng thời giữ các ràng buộc thứ tự chương trình của từng luồng theo hợp đồng.

Mô hình này dễ suy luận hơn vì người đọc có thể tìm một thứ tự tuần tự hợp lệ để giải thích kết quả. Tuy vậy, SC không biến một chuỗi thao tác nhiều biến thành transaction và không thay thế invariant ứng dụng.

### 12.2. Chọn memory order

Nếu không có lý do đo đạc và chứng minh rõ ràng để dùng ordering yếu, primitive đồng bộ cấp cao hoặc mức ordering mạnh hơn thường dễ kiểm tra hơn. Tối ưu memory order quá sớm có thể làm mã khó hiểu và tạo lỗi hiếm khó tái hiện.

## 13. Memory barrier và fence

**Memory barrier/fence** là primitive đặt ràng buộc thứ tự đối với thao tác bộ nhớ. Nó có thể hạn chế việc compiler hoặc CPU di chuyển một số thao tác qua một điểm nhất định theo hợp đồng.

Các dạng khái niệm:

- **Compiler barrier:** ràng buộc optimizer của compiler; bản thân nó có thể không phát ra lệnh fence phần cứng.
- **CPU/hardware fence:** yêu cầu CPU thực thi quy tắc thứ tự bộ nhớ cụ thể.
- **Combined memory fence/API:** primitive được định nghĩa để ràng buộc cả compiler và phần cứng theo semantics runtime.

~~~mermaid
flowchart TD
    A[Thao tác trước fence] --> B[Memory fence]
    B --> C[Thao tác sau fence]
    B -. Ràng buộc thứ tự theo loại fence .-> D[Compiler / CPU]
~~~

### 13.1. Fence không phải lệnh làm mọi dữ liệu được ghi xuống RAM ngay

Fence chủ yếu thiết lập thứ tự/quan hệ quan sát theo memory model. Nó không nhất thiết:

- Xóa mọi cache.
- Buộc mọi dữ liệu đi thẳng đến chip RAM.
- Chờ mọi thiết bị I/O hoàn tất.
- Làm một chuỗi thao tác trở thành transaction.
- Sửa được data race nếu các thao tác không dùng giao thức đồng bộ phù hợp.

### 13.2. Compiler barrier khác hardware fence

Một compiler barrier có thể ngăn compiler di chuyển thao tác qua ranh giới, nhưng nếu CPU vẫn cho phép thứ tự quan sát yếu hơn thì cần primitive phần cứng hoặc API kết hợp phù hợp.

Ngược lại, một lệnh fence phần cứng được phát ra nhưng không được khai báo đúng cho compiler có thể không ngăn optimizer sắp xếp mã trước khi sinh lệnh. Vì vậy, nên dùng API atomic/synchronization chính thức của runtime hoặc nền tảng, không tự ghép lệnh tùy tiện.
## 14. Cache coherence và memory consistency

Hai khái niệm thường bị nhầm.

- **Cache coherence:** quy tắc phối hợp các bản cache của cùng một vị trí bộ nhớ để các lõi không duy trì những giá trị mâu thuẫn tùy tiện theo hợp đồng coherence.
- **Memory consistency/model:** quy tắc thứ tự mà chương trình có thể quan sát giữa nhiều thao tác, có thể trên nhiều vị trí bộ nhớ.

Một hệ thống có cache coherence vẫn có thể cho phép các thao tác trên hai vị trí khác nhau được quan sát theo thứ tự khác với thứ tự source code nếu memory model cho phép.

### 14.1. Ví dụ hai vị trí

T1 ghi X rồi Y. T2 đọc Y rồi X. Coherence theo từng vị trí có thể bảo đảm các luồng có một quan hệ nhất quán đối với X và đối với Y riêng rẽ, nhưng không nhất thiết tự tạo thứ tự liên vị trí rằng mọi người thấy X trước Y.

Để công bố dữ liệu qua nhiều vị trí, cần synchronization/memory ordering được memory model công nhận.

### 14.2. Không thể suy ra ordering chỉ từ việc cache đã đồng bộ

Cache coherence giải quyết một phần bài toán truyền dữ liệu giữa các lõi. Nó không thay thế release/acquire, lock, fence hoặc các quy tắc khác mà chương trình cần để thiết lập happens-before.

## 15. Khóa và các primitive đồng bộ cấp cao

Không phải lúc nào cũng cần dùng atomic và fence trực tiếp. Các primitive cấp cao thường đóng gói ordering:

| Primitive | Vai trò thường gặp | Điều cần xác nhận |
|---|---|---|
| **Mutex/lock** | Bảo vệ vùng dữ liệu dùng chung | Unlock/lock có tạo synchronization theo hợp đồng không? |
| **Semaphore** | Điều phối quyền truy cập hoặc số lượng tài nguyên | Acquire/release semaphore có bảo đảm visibility nào? |
| **Condition/event** | Đánh thức luồng khi điều kiện thay đổi | Điều kiện có được kiểm tra dưới lock phù hợp không? |
| **Channel/message queue** | Truyền dữ liệu và chuyển quyền giữa các tác vụ | Gửi/nhận có sao chép, chuyển ownership và tạo ordering ra sao? |
| **Thread/task join** | Chờ một đơn vị thực thi kết thúc | Kết quả ghi trước khi kết thúc có được quan sát sau join không? |
| **Barrier** | Chờ một nhóm luồng đến cùng điểm đồng bộ | Các thao tác trước/sau barrier được sắp thứ tự thế nào? |

Các API có thể khác nhau về semantics. Cần đọc hợp đồng cụ thể, nhưng ưu tiên primitive có ngữ nghĩa rõ thay vì tự xây dựng giao thức bằng các biến cờ không đồng bộ.

## 16. Tác dụng phụ quan sát được và giới hạn tối ưu

Một optimizer không thể chỉ nhìn hai dòng mã rồi kết luận chúng luôn độc lập. Nó phải xét các tác dụng phụ và những quan sát mà hợp đồng bảo vệ.

Ví dụ, các thao tác sau có thể tạo ràng buộc:

- Ghi/đọc thiết bị hoặc cổng I/O.
- Gọi API đồng bộ.
- Truy cập vùng nhớ volatile-like theo semantics nền tảng.
- Thao tác atomic.
- Gọi hàm có tác dụng phụ không thể loại bỏ.
- Thực hiện thao tác có thể phát sinh exception/fault với thứ tự quan sát được.

### 16.1. Volatile-like access không phải lúc nào cũng là đồng bộ luồng

Một số môi trường có thuộc tính volatile để yêu cầu đọc/ghi được thực hiện theo semantics đặc biệt, chẳng hạn phục vụ memory-mapped I/O hoặc ngăn loại bỏ truy cập. Nhưng volatile không tự động tương đương atomic operation, mutex hoặc release/acquire.

Không nên dùng một từ khóa/thuộc tính volatile thay cho primitive đồng bộ đa luồng trừ khi tài liệu của runtime nói rõ nó cung cấp đúng các bảo đảm cần thiết.

### 16.2. I/O và thiết bị có hợp đồng riêng

Thao tác với thiết bị, DMA hoặc vùng nhớ chia sẻ với phần cứng có thể cần barrier chuyên biệt, cache maintenance hoặc API đồng bộ của driver. Memory fence thông thường cho CPU không nhất thiết hoàn thành mọi yêu cầu đồng bộ thiết bị.

Khi làm việc với I/O, cần phân biệt:

- Thứ tự CPU đọc/ghi bộ nhớ.
- Thứ tự lệnh được gửi đến thiết bị.
- Thời điểm thiết bị hoàn tất thao tác.
- Thời điểm completion được báo cho runtime.

## 17. Những giả định sai thường gặp

| Giả định | Cách hiểu phù hợp |
|---|---|
| CPU luôn thực hiện lệnh đúng thứ tự mã nguồn. | CPU có thể thực thi nội bộ ngoài thứ tự; memory model quy định kết quả quan sát. |
| Compiler chỉ đổi thứ tự khi có một luồng. | Tối ưu compiler/JIT cũng phải xét semantics đồng thời và synchronization. |
| Nếu chạy đúng trên máy hiện tại thì code đã an toàn. | Phần cứng và compiler khác có thể cho kết quả khác trong giới hạn memory model. |
| Atomic nghĩa là mọi thao tác đều được sắp thứ tự. | Atomicity không đồng nghĩa ordering mạnh giữa các vị trí. |
| Cache coherence bảo đảm mọi luồng thấy mọi lần ghi theo source order. | Coherence theo vị trí không tự thiết lập thứ tự liên vị trí. |
| Đọc cờ true thì dữ liệu khác chắc chắn đã sẵn sàng. | Cần release/acquire hoặc primitive đồng bộ tương đương. |
| Một lần ghi biến cờ là đủ để đồng bộ. | Phải xem atomicity, ordering và memory model của truy cập. |
| Fence luôn xóa cache và đẩy dữ liệu xuống RAM. | Fence đặt ràng buộc thứ tự; không nhất thiết flush mọi cache hoặc hoàn tất I/O. |
| Compiler barrier và CPU fence giống nhau. | Chúng ràng buộc các tầng khác nhau; có thể cần API kết hợp. |
| Volatile luôn thay thế được mutex. | Volatile-like semantics thường không cung cấp đầy đủ atomicity và happens-before. |
| Happens-before là thứ tự thời gian đồng hồ. | Đây là quan hệ logic được memory model công nhận. |
| Tăng fence sẽ luôn làm chương trình an toàn. | Fence sai vị trí hoặc thiếu giao thức đồng bộ vẫn không sửa được race và invariant. |

## 18. Cách phân tích một đoạn mã concurrent

Khi thấy hai luồng cùng truy cập dữ liệu, hãy phân tích theo trình tự:

1. Liệt kê các vị trí bộ nhớ được đọc/ghi.
2. Phân loại thao tác thường, atomic, volatile-like hoặc I/O.
3. Xác định có ít nhất một thao tác ghi trên vị trí được chia sẻ không.
4. Tìm primitive đồng bộ và semantics cụ thể của chúng.
5. Dựng các quan hệ sequenced-before, synchronizes-with và happens-before nếu có.
6. Liệt kê các kết quả đọc mà memory model cho phép.
7. Kiểm tra compiler/JIT có thể tối ưu dựa trên giả định nào.
8. Kiểm tra CPU/kiến trúc có ordering yếu nào liên quan.
9. Nếu thiếu quan hệ cần thiết, sửa giao thức bằng lock, atomic ordering hoặc message passing.

### 18.1. Công cụ hỗ trợ

- **Thread sanitizer/race detector:** tìm một số truy cập dữ liệu không đồng bộ trong workload đã chạy.
- **Stress test:** thay đổi lịch chạy, số luồng và tải để tìm lỗi hiếm.
- **Model checker/litmus test:** kiểm tra tập kết quả được phép theo một memory model xác định.
- **Disassembly/compiler output:** xem compiler đã biến đổi mã ra sao.
- **Profiler/tracing:** xác định chi phí lock, fence, cache miss hoặc contention.
- **Architecture documentation:** xác nhận memory ordering mà phần cứng bảo đảm.

Không công cụ đơn lẻ nào chứng minh mọi interleaving đều an toàn. Race detector có thể bỏ sót đường chạy chưa được thực hiện; test chạy nhiều lần không chứng minh ordering; đọc disassembly một bản build không bảo đảm các bản build khác giữ nguyên.
## 19. Tình huống thực tế: publish một cấu trúc dữ liệu

Một luồng tạo cấu trúc cấu hình rồi thông báo cho worker khác rằng cấu hình đã sẵn sàng.

~~~text
T1:
    config.host = service.internal
    config.port = 8080
    ready = true

T2:
    nếu ready:
        kết_nối(config.host, config.port)
~~~

Nếu ready và các trường config là truy cập thường không có synchronization, chương trình có thể không có bảo đảm rằng worker đọc được đầy đủ cấu hình sau khi thấy ready. Tùy memory model, compiler/CPU có thể cho phép thứ tự quan sát không như người viết mong muốn.

### 19.1. Thiết kế bằng release/acquire

~~~text
T1:
    config.host = service.internal
    config.port = 8080
    ready.store(true, RELEASE)

T2:
    nếu ready.load(ACQUIRE):
        kết_nối(config.host, config.port)
~~~

Nếu acquire đọc được giá trị publish tương ứng, release/acquire thiết lập quan hệ công bố theo hợp đồng. Dữ liệu được ghi trước release có thể được đọc an toàn sau acquire nếu không có writer cạnh tranh khác và vòng đời config được bảo đảm.

### 19.2. Thiết kế bằng khóa

~~~text
T1:
    lock(mutex)
    cập_nhật(config)
    ready = true
    unlock(mutex)

T2:
    lock(mutex)
    nếu ready:
        sao_chép(config)
    unlock(mutex)
~~~

Khóa có thể đơn giản hóa reasoning khi nhiều trường phải được đọc như một trạng thái nhất quán. Cần giữ cùng giao thức khóa cho mọi đường đọc/ghi liên quan.

### 19.3. Những điều vẫn phải kiểm tra

- Cấu trúc config có bị sửa sau publish không?
- Worker có giữ tham chiếu trong suốt lúc sử dụng không?
- Có thể hủy hoặc thay thế config đồng thời không?
- ready có được reset và publish lại không?
- Nhiều writer có thể cạnh tranh không?
- Có cần snapshot bất biến hoặc versioning thay vì sửa tại chỗ không?
## 20. Bài tập vận dụng

### Bài 1 — Phân biệt các lớp thứ tự

Một đoạn mã có hai phép tính độc lập, sau đó ghi kết quả ra log. Hãy nêu:

1. Thứ tự trong mã nguồn.
2. Những thay đổi compiler/JIT có thể thực hiện.
3. Vì sao CPU có thể thực thi hai phép tính ngoài thứ tự.
4. Những điều kiện nào buộc thứ tự quan sát phải được giữ?

### Bài 2 — Store buffering

Cho X = 0, Y = 0 và hai luồng thực hiện:

~~~text
T1: X.store(1, relaxed); r1 = Y.load(relaxed)
T2: Y.store(1, relaxed); r2 = X.load(relaxed)
~~~

Giải thích vì sao kết quả r1 = 0 và r2 = 0 có thể xuất hiện trong một mô hình atomic relaxed cho phép store buffering. Nêu điều gì sẽ thay đổi nếu dùng ordering mạnh hơn theo memory model cụ thể.

### Bài 3 — Publish dữ liệu

Một luồng ghi payload rồi đặt cờ ready; luồng khác đọc ready và payload. Hãy chỉ ra điều kiện để release/acquire tạo happens-before. Vì sao chỉ dùng một biến cờ thông thường không đủ?

### Bài 4 — Atomicity và ordering

Một bộ đếm được cập nhật bằng atomic increment. Hãy giải thích:

- Vì sao atomic increment tránh mất cập nhật theo hợp đồng?
- Vì sao điều đó không tự sắp thứ tự dữ liệu khác được ghi ở vị trí khác?
- Khi nào cần release/acquire thay vì relaxed?

### Bài 5 — Coherence và consistency

Hai luồng ghi hai vị trí X/Y và đọc chéo. Hãy giải thích vì sao cache coherence theo từng vị trí không tự bảo đảm thứ tự liên vị trí. Đề xuất primitive cần dùng để công bố dữ liệu.

### Bài 6 — Fence và compiler barrier

Một nhóm phát triển thêm CPU fence nhưng optimizer vẫn di chuyển thao tác ở mức compiler. Hãy giải thích vì sao có thể xảy ra và vì sao nên dùng API memory-ordering được runtime/platform hỗ trợ.

### Bài 7 — Đánh giá data race

Hai luồng cùng đọc/ghi một biến thường, không dùng lock hay atomic. Hãy xác định vì sao đây là nguy cơ data race theo mô hình phổ biến, và liệt kê những điều cần biết về memory model trước khi kết luận chính xác hậu quả.

## 21. Checklist thiết kế và điều tra memory ordering

Khi thiết kế hoặc điều tra chương trình nhiều luồng, hãy hỏi:

1. **Đang xét thứ tự ở tầng nào?** Source code, compiler/JIT, CPU execution hay visibility giữa các luồng?
2. **Có phụ thuộc dữ liệu/địa chỉ/bộ nhớ nào không?** Hai thao tác có thực sự độc lập?
3. **Hành vi nào được xem là quan sát được?** I/O, exception, atomic, synchronization và thiết bị có hợp đồng gì?
4. **Memory model nào áp dụng?** Runtime, API đồng bộ và kiến trúc có những bảo đảm nào?
5. **Các truy cập có atomic không?** Atomicity có bị nhầm với ordering không?
6. **Có data race không?** Những vị trí nào được nhiều luồng truy cập và có writer nào?
7. **Happens-before được thiết lập bằng gì?** Lock, release/acquire, message passing, join hay barrier?
8. **Có cần ordering toàn cục không?** Hay chỉ cần publish/consume theo một quan hệ cụ thể?
9. **Fence thuộc tầng nào?** Compiler barrier, CPU fence hay API kết hợp?
10. **Cache coherence có đang bị hiểu nhầm thành consistency không?**
11. **Có dùng volatile-like access sai mục đích không?** Nó có thực sự cung cấp synchronization cần thiết?
12. **Kết quả được kiểm chứng bằng gì?** Litmus test, race detector, stress test, disassembly và tài liệu kiến trúc?
13. **Chi phí đồng bộ có được đo không?** Fence, lock contention và cache traffic ảnh hưởng ra sao?
14. **Giao thức có dễ lập luận không?** Có thể thay bằng mutex, immutable snapshot hoặc message passing rõ ràng hơn không?

Bộ tối ưu và CPU có thể thay đổi thứ tự thao tác để tăng hiệu năng, nhưng chỉ trong giới hạn của hợp đồng thực thi. Trong chương trình concurrent, điều quan trọng là thiết lập rõ **visibility, ordering, atomicity và happens-before** thay vì dựa vào thứ tự dòng mã hoặc hành vi tình cờ của một bộ xử lý. Khi phân biệt đúng compiler/JIT reordering, CPU out-of-order execution và memory model, ta có thể viết và phân tích phần mềm an toàn trên nhiều runtime, hệ điều hành và kiến trúc khác nhau.
