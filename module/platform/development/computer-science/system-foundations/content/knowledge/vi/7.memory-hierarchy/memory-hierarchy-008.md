# Nhất quán cache giữa các lõi và vai trò của giao thức coherence

Trong bộ xử lý đa lõi, mỗi lõi thường có cache riêng để giữ các cache line mà nó vừa sử dụng. Nếu hai lõi cùng đọc một biến, mỗi lõi có thể giữ một bản sao trong cache. Nhưng khi một lõi ghi biến đó, các bản sao còn lại phải được cập nhật hoặc vô hiệu hóa; nếu không, lõi khác có thể tiếp tục đọc giá trị cũ. Cơ chế phối hợp các bản sao này gọi là **cache coherence** (nhất quán cache).

Các giao thức như **MESI** và **MOESI** theo dõi trạng thái của từng cache line để bảo đảm nhiều lõi không đồng thời sử dụng các bản sao ghi xung đột. Chúng điều phối quyền đọc, quyền ghi, truyền dữ liệu giữa cache và bộ nhớ, đồng thời giảm số lần truy cập RAM. Giao thức coherence là một phần quan trọng giúp hệ thống đa lõi vừa có hiệu năng cao vừa duy trì hành vi bộ nhớ có thể dự đoán.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này kết nối phân cấp bộ nhớ với CPU đa lõi, bus/interconnect, bộ nhớ đệm, đồng bộ luồng và hiệu năng chương trình. Ta sẽ tìm hiểu cache line, các bất biến coherence, MESI/MOESI, snooping và directory, phân biệt coherence với memory consistency, vai trò của atomic/fence, hiện tượng false sharing và cách chẩn đoán tranh chấp cache trong ứng dụng.

## 1. Vì sao nhiều lõi cần cache coherence?

RAM có độ trễ cao hơn cache trên chip. Để giảm thời gian chờ, mỗi lõi thường có cache gần lõi như L1 và có thể có L2 riêng; các lõi có thể cùng chia sẻ L3/LLC. Một dòng dữ liệu từ RAM có thể được sao chép vào nhiều cache cùng lúc.

Giả sử biến x ban đầu bằng 10:

1. Core 0 đọc x và đưa cache line chứa x vào cache riêng.
2. Core 1 cũng đọc x và giữ một bản sao.
3. Core 0 ghi x = 20.
4. Nếu Core 1 tiếp tục đọc bản sao cũ mà không có cơ chế phối hợp, nó có thể thấy 10 trong khi Core 0 đã ghi 20.

Một hệ thống coherent phải bảo đảm các lõi có một cách nhất quán để quan sát các thao tác trên cùng vị trí bộ nhớ. Khi một lõi muốn ghi, nó cần giành quyền sở hữu cache line và làm mất hiệu lực các bản sao xung đột ở lõi khác, hoặc dùng một giao thức cập nhật các bản sao.

Cache coherence không có nghĩa mọi cache luôn chứa dữ liệu giống hệt nhau ở mọi thời điểm. Các cache có thể có bản sao hợp lệ ở những trạng thái khác nhau; giao thức xác định khi nào bản sao được đọc, khi nào cần chuyển dữ liệu và khi nào một bản sao phải bị vô hiệu hóa.

## 2. Đơn vị coherence thường là cache line

CPU không thường phối hợp coherence theo từng byte hoặc từng biến C/C++. Đơn vị trao đổi và theo dõi phổ biến là **cache line** (dòng cache), thường có kích thước 64 byte trên nhiều bộ xử lý hiện đại nhưng không phải mọi kiến trúc đều như vậy.

Ví dụ, hai biến độc lập nằm trong cùng một cache line:

~~~text
Cache line 64 byte (ví dụ trên một số CPU)
+----------------------+----------------------+
| counter_A            | counter_B            |
+----------------------+----------------------+
       Core 0                  Core 1
~~~

Nếu Core 0 thường xuyên ghi counter_A và Core 1 thường xuyên ghi counter_B, cả hai lõi vẫn có thể tranh quyền sở hữu cùng một cache line. Đây là cơ sở của **false sharing**: các luồng không truy cập cùng biến nhưng gây traffic coherence vì dữ liệu nằm chung một dòng cache.

Kích thước cache line, alignment và cách phân chia cache phụ thuộc kiến trúc. Khi tối ưu, hãy kiểm tra thông số phần cứng thay vì mặc định mọi hệ thống đều dùng 64 byte.

## 3. Hai bất biến cốt lõi của coherence

Giao thức coherence thường được mô tả bằng các bất biến. Cách diễn đạt cụ thể thay đổi giữa giao thức, nhưng hai ý tưởng quan trọng là:

### Single-writer, multiple-reader (SWMR)

Với một cache line tại một thời điểm:

- Có thể có nhiều cache giữ bản sao chỉ đọc (shared).
- Hoặc có một cache giữ quyền độc quyền để ghi (exclusive/modified).
- Không được có hai cache độc lập cùng giữ quyền ghi đối với cùng một line.

SWMR ngăn hai lõi cùng ghi trên hai bản sao riêng mà không có cơ chế thống nhất.

### Data-value invariant

Khi một lõi đọc một vị trí, giá trị được cung cấp phải phù hợp với thứ tự ghi được giao thức coherence thiết lập cho vị trí đó. Các lõi cần quan sát những lần ghi vào cùng một vị trí theo một thứ tự thống nhất, dù thời điểm một lõi nhìn thấy thay đổi ở các vị trí khác có thể phụ thuộc memory consistency model.

Nói đơn giản: coherence bảo đảm các bản sao của cùng một cache line không tự ý tạo ra những lịch sử ghi mâu thuẫn.

## 4. Coherence khác memory consistency

Hai khái niệm này thường bị nhầm lẫn:

| Khái niệm | Câu hỏi trả lời | Phạm vi |
|---|---|---|
| Cache coherence | Các lõi phối hợp bản sao và thứ tự ghi trên cùng vị trí/cache line thế nào? | Tính nhất quán của một vị trí hoặc line |
| Memory consistency model | Một luồng có thể quan sát thứ tự các thao tác đọc/ghi ở nhiều vị trí như thế nào? | Thứ tự quan sát giữa nhiều thao tác bộ nhớ |

Một CPU có thể duy trì coherence cho từng cache line nhưng vẫn cho phép một lõi quan sát các thao tác ở hai địa chỉ khác nhau theo thứ tự khác với thứ tự trong mã nguồn. Memory model của kiến trúc và ngôn ngữ lập trình quy định những thứ tự nào được phép.

Vì vậy, MESI không tự bảo đảm chương trình đa luồng có hành vi tuần tự nhất quán (sequentially consistent). Lập trình viên vẫn cần dùng atomic, mutex và memory ordering phù hợp.

## 5. Read sharing và write sharing

Hai kiểu truy cập có tác động khác nhau đến coherence:

- **Read sharing:** nhiều lõi đọc cùng một cache line. Các bản sao shared có thể cùng tồn tại; sau lần lấy dữ liệu ban đầu, nhiều lần đọc có thể được phục vụ từ cache cục bộ.
- **Write sharing:** nhiều lõi ghi cùng một cache line. Mỗi lần chuyển quyền ghi có thể yêu cầu vô hiệu hóa bản sao của lõi khác và chuyển quyền sở hữu.

Read sharing thường mở rộng tốt hơn write sharing. Một biến cấu hình chỉ đọc có thể được nhiều lõi dùng hiệu quả. Một bộ đếm chung được nhiều lõi tăng liên tục có thể tạo ra cache line ping-pong giữa các lõi.

## 6. Write-invalidate và write-update

Giao thức coherence cần xử lý khi một lõi ghi vào line mà lõi khác đang giữ.

### Write-invalidate

Lõi ghi yêu cầu quyền sở hữu line và gửi thông điệp invalidate đến các bản sao khác. Các bản sao đó chuyển sang trạng thái invalid. Sau đó, lõi sở hữu có thể ghi nhiều lần vào line mà không cần gửi invalidate cho từng lần ghi tiếp theo.

Ưu điểm:

- Phù hợp khi một lõi thực hiện nhiều lần ghi liên tiếp.
- Giảm lượng dữ liệu cập nhật phải phát đi.
- Cho phép giữ line ở trạng thái có quyền ghi cho đến khi lõi khác yêu cầu.

Nhược điểm:

- Lõi khác đọc lại line sẽ bị miss và cần lấy dữ liệu mới.
- Nhiều writer luân phiên có thể gây invalidate và chuyển quyền liên tục.

### Write-update

Khi một lõi ghi, giao thức gửi giá trị mới đến các cache đang giữ bản sao để cập nhật chúng. Các lõi khác có thể tiếp tục đọc mà không cần miss do invalidate.

Ưu điểm là có thể giảm miss khi nhiều lõi đọc sau mỗi lần cập nhật. Nhược điểm là mỗi lần ghi có thể tạo traffic cập nhật, ngay cả khi các lõi khác chưa cần đọc giá trị mới.

Các giao thức thực tế thường ưu tiên invalidate cho cache đa lõi tổng quát, vì write-update có thể tạo nhiều traffic khi ghi thường xuyên. Một số hệ thống hoặc cấu trúc dữ liệu chuyên biệt có thể dùng chính sách khác.

## 7. MESI: bốn trạng thái của cache line

**MESI** là giao thức coherence phổ biến, tên lấy từ bốn trạng thái:

| Trạng thái | Tên đầy đủ | Ý nghĩa |
|---|---|---|
| M | Modified | Cache line đã bị sửa trong cache này; bản sao ở memory có thể cũ; cache này có quyền ghi |
| E | Exclusive | Chỉ cache này giữ line và line sạch, trùng với bản sao ở cấp bộ nhớ thấp hơn |
| S | Shared | Có thể có nhiều cache giữ bản sao sạch; line chưa bị sửa so với bản sao ở cấp dưới |
| I | Invalid | Bản sao trong cache không hợp lệ và không được dùng để trả lời load |

Các trạng thái mô tả quyền và tính hợp lệ của một line, không phải trạng thái của cả cache hay cả tiến trình.

### M: Modified

Line chỉ có một bản sao cache được phép ghi theo giao thức. Dữ liệu đã thay đổi so với bản sao ở cấp thấp hơn; khi một lõi khác cần dữ liệu hoặc line bị thay thế, chủ sở hữu phải cung cấp hoặc ghi lại dữ liệu theo giao thức.

### E: Exclusive

Line sạch và chỉ cache này giữ bản sao hợp lệ. Vì không có cache khác đang chia sẻ line, lõi có thể chuyển E sang M khi ghi mà không cần yêu cầu invalidate các lõi khác.

### S: Shared

Nhiều cache có thể giữ bản sao sạch. Một lõi muốn ghi phải lấy quyền độc quyền và làm mất hiệu lực các bản sao khác.

### I: Invalid

Cache không có bản sao hợp lệ cho line. Một load hoặc store cần lấy line từ tầng cache khác, memory hoặc nguồn sở hữu hiện tại.

## 8. Các chuyển trạng thái MESI thường gặp

Bảng dưới đây mô tả hành vi khái quát trong giao thức snooping đơn giản. Tên bus message và chi tiết trạng thái trung gian thay đổi theo vi kiến trúc.

| Trạng thái hiện tại | Sự kiện | Hành động/chuyển trạng thái thường gặp |
|---|---|---|
| I | Local read miss, không có cache khác giữ line | Lấy line và có thể vào E |
| I | Local read miss, cache khác đang giữ bản sao | Lấy line và vào S |
| I | Local write miss | Yêu cầu quyền ghi/read-for-ownership, invalidate bản sao khác, vào M |
| S | Local read | Giữ S |
| S | Local write | Gửi yêu cầu upgrade/invalidate, chờ quyền ghi, vào M |
| E | Local read | Giữ E |
| E | Local write | Chuyển E sang M, thường không cần invalidate cache khác |
| M | Local read/write | Giữ M |
| E | Cache khác đọc line | Có thể chuyển E sang S và chia sẻ dữ liệu |
| M | Cache khác đọc line | Chủ sở hữu cung cấp/ghi dữ liệu theo giao thức; có thể chuyển M sang S |
| S/E/M | Cache khác yêu cầu quyền ghi | Bản sao bị invalidate; chuyển sang I |

Một số giao thức có trạng thái trung gian như IS, IM, SM hoặc các trạng thái pending để biểu diễn request đang chờ phản hồi. Bảng trên lược giản các trạng thái trung gian để tập trung vào ý nghĩa của bốn trạng thái chính.

## 9. Ví dụ: hai lõi cùng đọc rồi một lõi ghi

Giả sử line X ban đầu nằm trong memory và chưa có cache nào giữ:

1. Core 0 đọc X. Line được nạp vào cache Core 0 ở trạng thái E nếu không có sharer khác.
2. Core 1 đọc X. Core 0 nhận biết yêu cầu đọc từ Core 1; line được chia sẻ và hai cache có thể ở S.
3. Core 0 muốn ghi X. Nó yêu cầu quyền độc quyền và gửi invalidate.
4. Core 1 chuyển bản sao của X sang I.
5. Khi Core 0 đã có quyền ghi, nó chuyển line sang M và thực hiện store.
6. Nếu Core 1 đọc X sau đó, nó phải lấy dữ liệu mới từ Core 0 hoặc từ tầng lưu trữ được cập nhật theo giao thức.

~~~mermaid
sequenceDiagram
    participant C0 as Core 0 cache
    participant I as Coherence interconnect
    participant C1 as Core 1 cache
    C0->>I: Read X
    I-->>C0: Data X, state E
    C1->>I: Read X
    I->>C0: Snoop read X
    C0-->>I: Supply/indicate shared
    I-->>C1: Data X, state S
    Note over C0,C1: Hai bản sao ở trạng thái Shared
    C0->>I: Upgrade / invalidate X
    I->>C1: Invalidate X
    C1-->>I: Invalidate acknowledgement
    I-->>C0: Ownership granted
    Note over C0: Core 0 ghi X ở trạng thái Modified
~~~

Thông điệp cụ thể có thể là BusRd, BusRdX, BusUpgr, RFO hoặc tên nội bộ khác. Chúng biểu diễn các yêu cầu đọc, lấy quyền ghi và invalidate; không phải mọi CPU đều công khai cùng tên tín hiệu.

## 10. Read-for-ownership và quyền ghi độc quyền

Khi một lõi muốn ghi vào line chưa có trong cache hoặc đang ở trạng thái Shared, nó thường cần một yêu cầu tương đương **Read For Ownership (RFO)** hoặc upgrade request.

RFO có hai mục tiêu:

1. Lấy nội dung line để thực hiện thao tác ghi.
2. Đảm bảo các bản sao khác không còn quyền đọc hợp lệ theo trạng thái trước đó nếu giao thức dùng write-invalidate.

Sau khi sở hữu line ở trạng thái phù hợp, lõi có thể thực hiện nhiều store cục bộ mà không cần xin quyền lại cho từng store. Khi lõi khác muốn đọc hoặc ghi, coherence sẽ điều phối việc chuyển dữ liệu/quyền sở hữu.

Một store miss do cần RFO có thể tốn nhiều thời gian hơn store vào line đã ở M. Đây là lý do write-sharing giữa nhiều lõi có thể làm giảm throughput dù dữ liệu chỉ là một biến nhỏ.

## 11. MOESI: thêm trạng thái Owned

**MOESI** mở rộng MESI bằng trạng thái O (Owned). O cho phép một cache giữ bản sao dirty có trách nhiệm cung cấp dữ liệu cho các cache khác, trong khi nhiều cache có thể giữ bản sao shared của cùng line.

Trong một tình huống điển hình:

- Core 0 có line đã sửa, memory vẫn có thể giữ dữ liệu cũ.
- Core 1 yêu cầu đọc line.
- Thay vì buộc Core 0 ghi dữ liệu về memory ngay lập tức, giao thức cho phép Core 0 chuyển từ M sang O và cung cấp dữ liệu cho Core 1.
- Core 1 nhận bản sao S.
- Core 0 giữ trách nhiệm owner của phiên bản dirty cho đến khi dữ liệu được ghi lại hoặc quyền sở hữu chuyển tiếp theo giao thức.

Lợi ích là có thể truyền dữ liệu trực tiếp giữa các cache mà chưa cần writeback về memory. Điều này giảm traffic đến memory và tận dụng cache-to-cache transfer.

### Phân biệt O với S

S thường biểu thị bản sao sạch, trùng với tầng memory theo mô hình giao thức. O biểu thị bản sao shared nhưng có một cache đang giữ trách nhiệm đối với dữ liệu mới hơn memory. Do đó, O là một trạng thái owner dirty.

## 12. MOESIF và trạng thái Forward

Một số giao thức bổ sung trạng thái F (Forward) để chọn một cache trong nhóm Shared làm responder ưu tiên cho yêu cầu đọc tiếp theo.

F giúp tránh việc nhiều cache cùng phản hồi một yêu cầu dữ liệu. Cache ở trạng thái F có thể được chỉ định làm nguồn cung cấp line, trong khi các cache S khác giữ bản sao chỉ đọc.

MESIF thường được mô tả bằng các trạng thái Modified, Exclusive, Shared, Invalid và Forward. MOESIF kết hợp thêm Owned. Đây là các biến thể theo thiết kế nền tảng; tên trạng thái không bảo đảm mọi CPU dùng cùng chính sách hoặc cùng đường truyền vật lý.

## 13. Snooping protocol: các cache nghe thông điệp coherence

Trong **snooping-based coherence**, các cache theo dõi thông điệp trên bus hoặc interconnect. Khi một lõi phát request, các cache khác kiểm tra line của mình và phản hồi nếu đang giữ bản sao liên quan.

Ví dụ:

- BusRd: một lõi yêu cầu đọc line.
- BusRdX/RFO: một lõi yêu cầu line cùng quyền ghi độc quyền.
- BusUpgr: một lõi đang có line shared yêu cầu nâng quyền để ghi.
- Invalidate: thông báo các cache khác loại bỏ bản sao.
- Writeback/Flush: chủ sở hữu cung cấp hoặc ghi dữ liệu đã sửa theo quy tắc giao thức.

### Ưu điểm và hạn chế

Ưu điểm:

- Cơ chế khái niệm tương đối trực tiếp.
- Các cache có thể phản ứng nhanh với request broadcast.
- Phù hợp với hệ thống có số lượng lõi và topology interconnect phù hợp.

Hạn chế:

- Broadcast/snoop traffic có thể tăng khi số lõi tăng.
- Mọi cache snoop có thể phải kiểm tra request dù không giữ line.
- Interconnect và snoop filter cần được thiết kế để tránh traffic quá lớn.

Trong CPU hiện đại, interconnect thường phức tạp hơn bus chia sẻ cổ điển. Các hệ thống có thể dùng point-to-point fabric, snoop filter hoặc nhiều tầng để giảm phạm vi snoop.

## 14. Directory-based coherence

Với hệ thống nhiều lõi hoặc nhiều socket, broadcast mọi yêu cầu đến mọi cache có thể không mở rộng tốt. **Directory-based coherence** dùng một directory để theo dõi cache nào đang giữ line và cache nào đang có quyền sở hữu.

Directory có thể lưu:

- Trạng thái coherence của line.
- Owner hiện tại nếu có.
- Danh sách hoặc vector các sharer.
- Thông tin cần để gửi invalidate và thu thập acknowledgement.

Khi Core 0 muốn ghi một line đang được Core 1, Core 2 và Core 3 chia sẻ:

1. Core 0 gửi yêu cầu đến home node/directory của line.
2. Directory xác định các sharer.
3. Directory gửi invalidate đến Core 1, Core 2 và Core 3.
4. Các cache loại bỏ bản sao và phản hồi acknowledgement.
5. Khi đủ điều kiện, directory cấp quyền ghi cho Core 0.

~~~mermaid
flowchart TD
    A["Core 0 yêu cầu quyền ghi line X"] --> B["Home node / directory tra trạng thái X"]
    B --> C["Tìm các sharer: Core 1, 2, 3"]
    C --> D["Gửi invalidate đến các sharer"]
    D --> E["Các cache chuyển X sang Invalid"]
    E --> F["Nhận acknowledgement"]
    F --> G["Cấp quyền sở hữu ghi cho Core 0"]
~~~

### Ưu điểm và chi phí

Directory gửi thông điệp đến đúng sharer thay vì broadcast đến mọi cache. Điều này có thể mở rộng tốt hơn khi số lõi lớn.

Đổi lại, directory cần lưu metadata, xử lý request đồng thời và có thể trở thành điểm tranh chấp hoặc nút cổ chai. Đường đi qua home node cũng tạo độ trễ. Một số hệ thống dùng directory phân tán theo địa chỉ vật lý hoặc kết hợp snooping với directory.

## 15. Snooping và directory: so sánh

| Tiêu chí | Snooping | Directory |
|---|---|---|
| Theo dõi sharer | Cache quan sát request broadcast | Directory lưu metadata sharer/owner |
| Cách gửi invalidate | Thường broadcast trong phạm vi snoop domain | Gửi có mục tiêu đến các sharer |
| Chi phí metadata | Ít hoặc không cần danh sách sharer trung tâm | Cần lưu trạng thái directory |
| Khả năng mở rộng | Broadcast có thể tốn kém khi nhiều lõi | Có thể mở rộng tốt hơn với topology phù hợp |
| Độ trễ | Có thể thấp trong hệ nhỏ | Có thể thêm bước tra directory và phản hồi |
| Nút cổ chai | Interconnect/broadcast domain | Home node, directory và metadata traffic |

Không có lựa chọn nào luôn nhanh hơn. Thiết kế phụ thuộc số lõi, số socket, topology, workload, kích thước cache và cách triển khai.

## 16. Cache-to-cache transfer và vai trò của memory

Khi một cache giữ line ở trạng thái dirty, memory có thể chưa chứa phiên bản mới nhất. Nếu lõi khác yêu cầu line, dữ liệu có thể được chuyển trực tiếp từ cache đang sở hữu sang cache yêu cầu qua interconnect.

Điều này thường được gọi là **cache-to-cache transfer** hoặc cache intervention. Nó giúp tránh phải ghi line về RAM rồi đọc lại từ RAM.

Trong các giao thức có trạng thái Owned, owner dirty có thể tiếp tục chịu trách nhiệm cung cấp dữ liệu cho sharer. Ở các giao thức khác, việc chuyển trạng thái có thể yêu cầu writeback hoặc chuyển ownership tùy trường hợp.

Vì vậy, memory không nhất thiết là nơi có bản sao mới nhất của mọi cache line ở mọi thời điểm. Giao thức coherence xác định cache nào đang sở hữu phiên bản có thẩm quyền và cách các yêu cầu khác lấy dữ liệu.

## 17. Trạng thái trung gian và yêu cầu đồng thời

Các bảng MESI đơn giản chỉ thể hiện trạng thái ổn định. Phần cứng thực tế cần xử lý nhiều request đồng thời:

- Một lõi đang gửi RFO thì lõi khác cũng yêu cầu đọc.
- Invalidate đang được gửi nhưng acknowledgement chưa về.
- Một line bị thay thế trong lúc có request đến.
- Owner dirty nhận yêu cầu từ một lõi khác trong khi writeback đang diễn ra.
- Nhiều request cùng đến home node/directory.

Để quản lý các tình huống đó, giao thức có thể dùng transient state, transaction ID, queue, retry hoặc serialization tại một điểm điều phối. Cache line chưa chắc chuyển trực tiếp từ I sang M trong một chu kỳ; nó có thể trải qua các trạng thái đang chờ dữ liệu hoặc chờ invalidate hoàn tất.

Chi tiết transient state khác nhau giữa CPU và thường không được lập trình viên điều khiển trực tiếp. Tuy nhiên, chúng giải thích vì sao một store miss hoặc cache line ping-pong có độ trễ đáng kể.

## 18. Coherence và atomic operations

Atomic read-modify-write như compare-and-swap, fetch-add hoặc exchange cần được thực hiện như một thao tác nguyên tử đối với các lõi khác. CPU thường phối hợp coherence để lấy quyền phù hợp trên cache line và thực hiện thao tác mà không cho một lõi khác xen vào giữa phần đọc và phần ghi của thao tác đó.

Ví dụ C++:

~~~cpp
#include <atomic>

std::atomic<int> counter{0};

void increment() {
    counter.fetch_add(1, std::memory_order_relaxed);
}
~~~

Atomic bảo đảm phép tăng là một thao tác nguyên tử theo semantics của C++. Dùng memory_order_relaxed vẫn yêu cầu tính nguyên tử và modification order cho chính atomic object, nhưng không tạo các ràng buộc ordering mạnh hơn đối với những thao tác bộ nhớ khác.

Nếu nhiều lõi liên tục tăng cùng một atomic counter, cache line chứa counter có thể phải chuyển quyền sở hữu giữa các lõi. Phép toán đúng về mặt đồng bộ nhưng vẫn có thể là điểm nghẽn hiệu năng.

## 19. Memory fence không phải lệnh flush mọi cache

Memory fence/barrier điều khiển thứ tự quan sát của các thao tác bộ nhớ theo memory model của kiến trúc hoặc ngôn ngữ. Nó không đồng nghĩa với việc ghi mọi cache line về RAM.

Phân biệt:

- **Coherence operation:** xử lý quyền và bản sao của cache line.
- **Memory ordering/fence:** giới hạn thứ tự mà các thao tác load/store được phép quan sát.
- **Cache flush/persist operation:** một số lệnh đặc biệt có thể ghi hoặc invalidate cache line cho mục đích như DMA hoặc persistent memory, theo kiến trúc.

Không nên dùng một memory fence thay cho mutex/atomic khi chương trình có data race. Cũng không nên giả định volatile trong C/C++ tạo đồng bộ giữa các thread; volatile chủ yếu ảnh hưởng cách compiler xử lý truy cập volatile, không thay thế atomic hoặc lock.

## 20. False sharing: tranh chấp trên cùng cache line dù biến khác nhau

**False sharing** xảy ra khi các lõi truy cập các biến độc lập nhưng những biến đó nằm trên cùng cache line. Giao thức coherence làm việc ở mức line nên một lõi ghi có thể invalidate line mà lõi khác đang dùng, dù hai luồng không chia sẻ cùng biến logic.

Ví dụ:

~~~cpp
#include <atomic>
#include <thread>

struct CountersPacked {
    std::atomic<unsigned long long> a{0};
    std::atomic<unsigned long long> b{0};
};

// Minh họa giả định cache line 64 byte trên nền tảng phù hợp.
struct alignas(64) PaddedCounter {
    std::atomic<unsigned long long> value{0};
};

PaddedCounter separate[2];
~~~

Trong cấu trúc CountersPacked, a và b có thể nằm cùng cache line. Nếu hai thread tăng a và b liên tục, line có thể ping-pong giữa các core. PaddedCounter minh họa cách đặt các bộ đếm cách nhau theo alignment; 64 byte chỉ là giá trị thường gặp, cần xác minh trên nền tảng mục tiêu.

### Cách giảm false sharing

- Đặt các biến ghi độc lập trên các cache line khác nhau bằng alignment/padding phù hợp.
- Dùng bộ đếm cục bộ theo thread rồi gộp định kỳ.
- Partition dữ liệu để mỗi lõi chủ yếu ghi vào vùng riêng.
- Tránh đặt cờ nóng và dữ liệu đọc nhiều vào cùng line với bộ đếm bị ghi liên tục.
- Đo trước và sau tối ưu vì padding làm tăng footprint bộ nhớ và có thể gây tác động khác.

Padding không phải lúc nào cũng tốt. Nếu các trường thường được đọc cùng nhau và ít ghi, đặt gần nhau có thể tận dụng spatial locality tốt hơn.

## 21. Cache line ping-pong và chi phí write sharing

Giả sử Core 0 và Core 1 luân phiên ghi cùng một biến:

1. Core 0 sở hữu line ở M.
2. Core 1 cần ghi, gửi RFO/invalidate.
3. Core 0 mất quyền sở hữu và line chuyển sang Core 1.
4. Core 0 lại ghi, cần lấy ownership từ Core 1.
5. Quá trình lặp lại.

Mỗi lần chuyển quyền có thể cần thông điệp interconnect, phản hồi invalidate và chuyển dữ liệu. Nếu hai lõi nằm ở hai socket, chi phí có thể lớn hơn do đi qua liên kết giữa socket.

Đây là lý do một biến nhỏ có thể giới hạn throughput của chương trình đa luồng. Chi phí không đến từ phép cộng hay phép gán, mà từ việc đồng bộ quyền sở hữu cache line.

## 22. NUMA và coherence giữa các socket

Trong hệ thống NUMA (Non-Uniform Memory Access), mỗi socket có bộ điều khiển memory và vùng RAM gần socket. Một lõi truy cập RAM local thường có độ trễ/băng thông khác với RAM remote.

Coherence vẫn cần phối hợp bản sao cache giữa các lõi, kể cả khi chúng ở các socket khác nhau. Đường truyền coherence liên socket có thể làm tăng độ trễ và tiêu thụ băng thông.

Một số nguyên tắc tối ưu:

- Đặt thread gần vùng memory mà nó thường truy cập.
- Phân vùng dữ liệu để giảm ghi chéo socket.
- Tránh một cache line nóng bị nhiều socket tranh ownership.
- Dùng first-touch placement và NUMA policy phù hợp với workload.
- Đo local/remote memory access và inter-socket traffic khi tối ưu.

NUMA placement và cache coherence liên quan nhưng không đồng nhất: NUMA nói về chi phí truy cập các vùng memory; coherence nói về tính nhất quán của các bản sao cache.

## 23. Coherence với DMA và thiết bị I/O

Không phải mọi thiết bị DMA đều tự động tham gia cùng coherence domain với CPU. Trên nền tảng **I/O-coherent**, thiết bị hoặc interconnect có thể phối hợp với cache CPU để duy trì nhất quán. Trên nền tảng không coherent, driver có thể cần thực hiện cache clean/invalidate hoặc dùng DMA mapping API phù hợp.

Ví dụ, CPU ghi buffer trong cache rồi thiết bị DMA đọc RAM. Nếu dữ liệu dirty chưa được ghi xuống nơi thiết bị nhìn thấy, thiết bị có thể đọc dữ liệu cũ. Ở chiều ngược lại, thiết bị DMA ghi vào RAM nhưng CPU vẫn giữ cache line cũ; CPU cần invalidate hoặc đồng bộ theo API của nền tảng.

Driver không nên tự phỏng đoán lệnh cache maintenance. Hãy dùng DMA API của hệ điều hành và kiến trúc vì API này xử lý cả mapping, alignment, ownership và yêu cầu đồng bộ.

## 24. Coherence không thay thế synchronization ở cấp chương trình

Phần cứng có thể bảo đảm cache line không tồn tại hai bản sao ghi xung đột, nhưng chương trình vẫn có thể sai nếu các thread truy cập dữ liệu không được đồng bộ theo ngôn ngữ.

Ví dụ, trong C++:

~~~cpp
int shared_value = 0;

// Thread 1
shared_value = 1;

// Thread 2
int x = shared_value;
~~~

Nếu hai thao tác chạy đồng thời mà không có happens-before hoặc atomic/lock phù hợp, chương trình có data race và hành vi là undefined behavior theo C++. Coherence phần cứng không biến data race thành chương trình hợp lệ.

Hãy dùng:

- Mutex hoặc read-write lock cho vùng dữ liệu cần bảo vệ.
- Atomic cho biến đồng bộ và thao tác cần tính nguyên tử.
- Condition variable, semaphore hoặc primitive đồng bộ phù hợp cho phối hợp thread.
- Memory order/fence theo mô hình ngôn ngữ khi xây dựng thuật toán lock-free.

## 25. Đo và chẩn đoán vấn đề coherence

Một chương trình chậm không nhất thiết do cache coherence. Có thể do cache miss dung lượng, cache miss capacity, TLB miss, memory bandwidth, branch misprediction, lock contention hoặc scheduler. Cần dùng nhiều loại bằng chứng.

### Dấu hiệu đáng nghi

- Throughput không tăng dù thêm thread.
- Hiệu năng giảm mạnh khi thread chạy trên nhiều core/socket.
- Một atomic counter hoặc lock được truy cập rất thường xuyên.
- Cache-to-cache transfer hoặc HITM event tăng.
- Hai thread thao tác trên biến độc lập nhưng cùng cache line.
- Latency tăng khi các worker chạy trên các socket khác nhau.

### Công cụ

- Linux perf có thể cung cấp hardware performance counters; lệnh perf c2c trên nền tảng được hỗ trợ giúp tìm cache line có sharing/coherence traffic cao.
- Intel VTune hoặc công cụ tương đương có thể phân tích memory access, false sharing và contention.
- AMD uProf hoặc công cụ vendor có thể cung cấp counter theo kiến trúc.
- Bộ đếm cache miss chung trong perf stat hữu ích nhưng không đủ để xác định false sharing.

Tên event, quyền truy cập counter và độ chính xác phụ thuộc CPU, kernel, hypervisor và phiên bản công cụ. Hãy kiểm tra event được hỗ trợ trên máy thực tế.

### Quy trình điều tra

1. Đo baseline với số thread khác nhau.
2. Xác định thread/core/socket placement.
3. Kiểm tra các atomic, lock và biến được nhiều thread ghi.
4. Dùng profiler/counter để xác định cache line có traffic bất thường.
5. Kiểm tra alignment và offset của các trường.
6. Thử partition hoặc padding trong một nhánh thử nghiệm.
7. Đo lại throughput, latency và footprint bộ nhớ.
8. Chạy kiểm thử tính đúng đắn để chắc rằng thay đổi layout không làm hỏng synchronization.

## 26. Ví dụ thiết kế bộ đếm đa luồng

Một bộ đếm toàn cục đơn giản:

~~~cpp
#include <atomic>
#include <cstdint>

std::atomic<std::uint64_t> total{0};

void record_event() {
    total.fetch_add(1, std::memory_order_relaxed);
}
~~~

Đoạn mã này đơn giản và đúng cho việc đếm atomic, nhưng nhiều thread cập nhật cùng một line có thể tạo contention. Nếu ứng dụng chỉ cần tổng gần đúng theo chu kỳ, có thể dùng counter riêng cho từng worker và gộp khi cần. Nếu cần giá trị chính xác tại mọi thời điểm, thiết kế sharding phải định nghĩa rõ cách đọc tổng và đồng bộ các counter.

Ví dụ khái niệm:

~~~cpp
#include <cstdint>
#include <vector>

struct WorkerStats {
    std::uint64_t events = 0;
    // Có thể thêm alignment/padding theo cache line của nền tảng.
};

std::vector<WorkerStats> stats;
~~~

Mỗi worker cập nhật phần tử của mình. Cách này giảm write sharing nếu các vùng thực sự nằm trên cache line khác nhau. Nếu vector đặt các phần tử sát nhau, false sharing vẫn có thể xảy ra; cần dùng alignment/padding và đo trên nền tảng đích.

## 27. Những hiểu nhầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Coherence có nghĩa mọi cache luôn giống nhau | Cache có thể giữ bản sao ở trạng thái khác nhau; giao thức kiểm soát quyền và dữ liệu hợp lệ |
| MESI bảo đảm sequential consistency | MESI xử lý coherence; memory consistency model còn quy định thứ tự giữa nhiều địa chỉ |
| Cache line luôn bằng 64 byte | 64 byte phổ biến nhưng phụ thuộc kiến trúc |
| Hai biến khác nhau không thể tranh chấp cache | Nếu cùng cache line, chúng có thể false-share |
| Atomic luôn nhanh vì không dùng lock | Atomic vẫn cần coherence và có thể tranh ownership giữa các lõi |
| Memory fence flush mọi cache về RAM | Fence điều khiển thứ tự bộ nhớ; cache flush/persist là thao tác khác |
| volatile thay thế atomic | volatile không tạo đồng bộ thread trong C/C++ |
| Quorum/directory luôn nhanh hơn snooping | Mỗi thiết kế có chi phí metadata, broadcast, lookup và topology riêng |
| Memory luôn chứa phiên bản mới nhất | Cache ở trạng thái dirty có thể giữ phiên bản mới hơn memory |
| Chỉ cần thêm thread để tăng throughput | Write sharing, false sharing và interconnect contention có thể làm hiệu năng giảm |

## 28. Bài tập phân tích trạng thái MESI

Giả sử line X ban đầu không nằm trong cache của Core 0 hoặc Core 1:

1. Core 0 đọc X.
2. Core 1 đọc X.
3. Core 0 ghi X.
4. Core 1 đọc X.
5. Core 1 ghi X.

Hãy dự đoán trạng thái ổn định của line trong hai cache sau mỗi bước, với giả định giao thức MESI snooping cơ bản và không có cache thứ ba.

Gợi ý:

- Sau bước 1, Core 0 có thể ở E.
- Sau bước 2, cả hai có thể ở S.
- Sau bước 3, Core 0 phải lấy quyền ghi; Core 1 chuyển I và Core 0 ở M.
- Sau bước 4, Core 1 lấy dữ liệu mới; owner có thể cung cấp dữ liệu và hai cache chuyển sang trạng thái shared phù hợp với giao thức.
- Sau bước 5, Core 1 phải lấy ownership và invalidate bản sao còn lại.

Chi tiết phản hồi và trạng thái trung gian tùy implementation; mục tiêu là xác định khi nào có nhiều reader và khi nào chỉ một writer được phép.

## 29. Bài tập false sharing

Một chương trình có hai thread:

- Thread A tăng biến counter_A trong vòng lặp.
- Thread B tăng biến counter_B trong vòng lặp.
- Hai biến là hai trường liên tiếp trong cùng một struct.

Hãy trả lời:

1. Vì sao hai thread có thể gây cache line ping-pong dù không truy cập cùng biến?
2. Điều gì thay đổi nếu mỗi counter được đặt trên cache line riêng?
3. Padding có thể làm tăng chi phí nào?
4. Làm thế nào xác minh false sharing bằng profiler thay vì chỉ suy đoán?
5. Nếu counter được thay bằng biến cục bộ của thread rồi gộp cuối kỳ, semantics đọc tổng thay đổi thế nào?

Một phương án tối ưu chỉ được chấp nhận khi vừa cải thiện phép đo đại diện vừa giữ đúng yêu cầu đồng bộ và độ chính xác của ứng dụng.

## 30. Checklist thiết kế và tối ưu coherence

- [ ] Đã xác định cache line size và topology của CPU mục tiêu chưa?
- [ ] Dữ liệu nào được nhiều lõi đọc chung, dữ liệu nào được nhiều lõi ghi?
- [ ] Có biến nóng hoặc atomic counter bị nhiều core cập nhật không?
- [ ] Các trường độc lập có vô tình nằm cùng cache line không?
- [ ] Có thể partition dữ liệu theo thread, core hoặc socket không?
- [ ] Có thể gộp cập nhật cục bộ theo batch không?
- [ ] Atomic/mutex và memory order có đúng semantics chương trình không?
- [ ] Có đang nhầm memory fence với cache flush không?
- [ ] DMA buffer có dùng API đồng bộ của hệ điều hành không?
- [ ] Đã đo cache-to-cache traffic, HITM hoặc false sharing bằng công cụ phù hợp chưa?
- [ ] Đã kiểm tra NUMA placement và inter-socket traffic chưa?
- [ ] Sau khi padding/sharding, đã đo lại throughput, latency và memory footprint chưa?
- [ ] Đã chạy kiểm thử data race và kiểm thử tính đúng đắn chưa?

## 31. Kết nối với phân cấp bộ nhớ và lập trình đa lõi

Cache coherence cho phép nhiều lõi dùng cache riêng mà vẫn phối hợp các bản sao của cùng cache line. MESI phân biệt line modified, exclusive, shared và invalid; MOESI bổ sung owner dirty để chia sẻ dữ liệu mà chưa cần ghi ngay về memory; các biến thể như MESIF thêm forwarder để điều phối cache phản hồi. Snooping dùng thông điệp quan sát trong một miền interconnect, còn directory theo dõi sharer/owner để gửi request có mục tiêu.

Coherence bảo vệ tính nhất quán của một vị trí bộ nhớ; memory consistency quy định thứ tự quan sát giữa nhiều thao tác. Atomic và lock dùng các bảo đảm của phần cứng để tạo synchronization ở cấp chương trình, nhưng chúng vẫn chịu chi phí chuyển quyền sở hữu cache line. False sharing và NUMA có thể làm traffic coherence trở thành nút thắt hiệu năng.

Khi thiết kế ứng dụng đa lõi, hãy xem dữ liệu được chia sẻ ở **ranh giới cache line**, xác định ai đọc và ai ghi, giảm write sharing không cần thiết, dùng synchronization đúng mô hình ngôn ngữ và đo trên topology phần cứng thật. Nhờ đó, chương trình vừa duy trì tính đúng đắn giữa các lõi vừa tận dụng tốt phân cấp cache.
