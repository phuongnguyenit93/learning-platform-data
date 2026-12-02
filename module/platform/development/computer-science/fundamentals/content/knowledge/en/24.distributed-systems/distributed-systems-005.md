# Nhất quán mạnh, nhất quán cuối cùng và trải nghiệm quan sát dữ liệu

Một học viên vừa hoàn thành bài **«Đệ quy và ngăn xếp lời gọi»** trên điện thoại. Giao diện báo **«Đã lưu»**, nhưng khi mở bảng tiến độ trên laptop, thanh hoàn thành vẫn ở **60%** thay vì **70%**. Vài giây sau, bảng tiến độ tự cập nhật thành 70%. Đó có phải lỗi? Câu trả lời phụ thuộc vào **hợp đồng nhất quán dữ liệu** mà hệ thống đã chọn và vào cách giao diện giải thích trạng thái cho người dùng.

Trong một hệ thống phân tán, nhiều tiến trình hoặc máy chủ có thể duy trì các **bản sao (replica)** của cùng một dữ liệu. Những bản sao không thể trao đổi tức thời: mạng có độ trễ, gói tin có thể mất, tiến trình có thể crash, đồng hồ không hoàn toàn đồng bộ, và một vùng dữ liệu có thể vẫn phục vụ request khi vùng khác đang mất kết nối. Vì vậy, câu hỏi «một lần ghi đã xong thì lần đọc nào sẽ thấy nó?» phải được định nghĩa thành **mô hình nhất quán**, thay vì để người dùng tự đoán.

Bài này tập trung vào **nhất quán mạnh (strong consistency)**, đặc biệt mô hình **linearizability**, và **nhất quán cuối cùng (eventual consistency)**, rồi mở rộng sang các bảo đảm trung gian, thời gian dữ liệu cũ (*staleness*), giải quyết xung đột, CAP, giao dịch, cache và thiết kế **trải nghiệm quan sát dữ liệu**. Đây là một phần của chương **Hệ thống phân tán** trong học phần **COMPUTER_SCIENCE_FUNDAMENTALS**: những nguyên lý về thứ tự, logic, trạng thái, thông điệp, thuật toán và bộ nhớ được kết nối với mạng, hệ điều hành, cơ sở dữ liệu và ứng dụng học tập thực tế.

Các dữ liệu, mốc thời gian và máy chủ trong bài đều là **ví dụ minh họa**, không phải quan sát một hệ thống đang vận hành. Các mô hình được phân biệt theo **hợp đồng chính xác**, vì nhãn «strong», «eventual», «quorum» hoặc «đã lưu» không tự mang cùng nghĩa ở mọi sản phẩm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao nhiều bản sao cần một **mô hình nhất quán**, và phân biệt nó với **tính bền vững, khả dụng và tính chính xác của nghiệp vụ**.
2. Dùng lịch sử **đọc/ghi có thời điểm bắt đầu và kết thúc** để kiểm tra trực giác về **linearizability**.
3. Phát biểu đúng điều kiện của **eventual consistency**: nếu không có cập nhật mới và hệ thống có điều kiện truyền/áp dụng các cập nhật, các replica cuối cùng hội tụ.
4. Phân biệt **linearizability, sequential consistency, causal consistency, session guarantees, snapshot/serializability và strict serializability** ở mức cơ bản.
5. Phân tích trải nghiệm **read-your-writes**, **monotonic reads**, dữ liệu cũ sau failover, đồng bộ giữa thiết bị và cache CDN.
6. Giải thích vai trò của **leader replication, quorum, log thứ tự, version, retry, read repair** mà không đồng nhất chúng với một bảo đảm nhất quán duy nhất.
7. Hiểu giới hạn **CAP khi có network partition**, và lý do một hệ thống không thể hứa vừa phản hồi thành công cho mọi phía vừa giữ linearizability ở cùng một đối tượng.
8. Phân biệt **xung đột đồng thời** với việc replica chưa nhận cập nhật; hiểu **last-write-wins, version vector, merge và CRDT**.
9. Thiết kế hợp đồng **đã nhận / đã commit / đang đồng bộ / đã hiển thị** và cách phản hồi cho người dùng khi dữ liệu chưa mới.
10. Chọn mô hình phù hợp cho **điểm số chính thức, tiến độ học tập, số lượt xem, thông báo và dashboard**, có tính đến chi phí, độ trễ và lỗi.
11. Kiểm thử các lịch sử đọc–ghi, mô phỏng phân vùng, kiểm tra dữ liệu cũ theo phiên và đặt chỉ số vận hành có ý nghĩa.

## 1. Vì sao dữ liệu phân tán có nhiều «sự thật» quan sát được?

Giả sử nền tảng học tập có hai cụm máy chủ ở hai khu vực:

```text
Học viên trên điện thoại                   Học viên trên laptop
           │                                         │
           ▼                                         ▼
    API khu vực A                             API khu vực B
           │                                         │
           ▼                                         ▼
     Replica A ───────── mạng ─────────────► Replica B
     progress=70%                             progress=60%
```

Tại một thời điểm, **replica A** đã áp dụng lần ghi mới còn **replica B** chưa nhận hoặc chưa áp dụng. Hai request đọc từ hai nơi khác nhau có thể trả **hai giá trị khác nhau**, dù mỗi bên đều trả đúng trạng thái cục bộ.

### 1.1. Bản sao tồn tại để phục vụ nhiều mục tiêu

Replication có thể hỗ trợ:

- **Tính sẵn sàng** khi máy chủ hoặc khu vực gặp lỗi.
- **Tăng khả năng phục vụ đọc** và giảm độ trễ cho người dùng ở xa.
- **Khôi phục** một số sự cố hạ tầng hoặc duy trì dữ liệu theo mô hình lưu trữ.
- **Đọc gần vị trí người dùng** hoặc cô lập những workload khác nhau.

Nhưng replication thêm một câu hỏi: **khi nào các bản sao bắt buộc đồng ý về kết quả trước khi phản hồi?**

### 1.2. Tốc độ ánh sáng và mạng không tức thời

Một cập nhật cần thời gian để:

1. Được ứng dụng tiếp nhận và kiểm tra.
2. Được ghi vào một hoặc nhiều nơi.
3. Đi qua mạng dưới dạng thông điệp hoặc bản ghi log.
4. Được replica còn lại xử lý theo thứ tự.
5. Có thể được ghi xuống kho bền vững theo hợp đồng.

Một số bước có thể chồng lấp hoặc được thực hiện bất đồng bộ. **Không có giả định chung rằng tất cả hoàn tất trước khi client nhận HTTP 200**.

### 1.3. Trạng thái cục bộ và dữ liệu có thẩm quyền

Một replica **biết** giá trị 60% không chứng minh giá trị đó **mới nhất trên toàn hệ thống**. Một máy chủ trả 70% cũng chưa tự chứng minh nó là lần cập nhật được chấp nhận cuối cùng nếu có **hai thiết bị ghi đồng thời**.

Để nói dữ liệu nào «đúng», cần biết ít nhất **mô hình ghi, thứ tự phiên bản và tiêu chí chấp nhận/commit**.

## 2. Các khái niệm phải tách biệt trước khi so sánh

| Khái niệm | Câu hỏi cần trả lời | Điều không được suy ra |
| --- | --- | --- |
| **Consistency model** | Các lần đọc được phép thấy giá trị nào so với lịch sử ghi? | Không tự cam kết dữ liệu đã được lưu bền |
| **Durability** | Dữ liệu đã commit có tồn tại qua kiểu lỗi được mô hình hóa? | Không tự làm mọi replica thấy ngay dữ liệu |
| **Availability** | Một request tới thành phần không lỗi có thể nhận response thành công theo giả định nào? | Không tự bảo đảm response chứa bản mới nhất |
| **Latency** | Request mất bao lâu để trả lời? | Không quyết định đơn độc tính đúng |
| **Isolation** | Các giao dịch đồng thời được phép tương tác/nhìn thấy nhau thế nào? | Không nhất thiết là một bảo đảm đọc mới nhất xuyên replica |
| **Replication** | Dữ liệu được sao chép ở đâu, đồng bộ bằng cách nào? | Không có một mô hình nhất quán cố định |
| **Business invariant** | Quy tắc như «không chấm điểm hai lần» có được giữ? | Không tự đúng chỉ vì mỗi key có tính nhất quán mạnh |

### 2.1. Nhất quán không phải luôn «giống nhau từng mili giây»

Một định nghĩa nghiêm ngặt có thể cho phép một thao tác **đang đồng thời** với thao tác đọc được nhìn thấy hoặc chưa được nhìn thấy, miễn lịch sử quan sát khớp với một thứ tự hợp lệ. Ngược lại, một hệ thống chỉ cam kết eventual consistency vẫn có thể trả dữ liệu mới ngay trong phần lớn request.

**Mô hình nhất quán quy định những lịch sử được phép**, không phải dự đoán mỗi lần request thực tế sẽ mất bao nhiêu mili giây.

### 2.2. «ACID consistency» là nghĩa khác

Trong ACID, **Consistency** thường nói về việc giao dịch chuyển dữ liệu từ một trạng thái **thỏa những ràng buộc/invariant được định nghĩa** sang trạng thái khác cũng thỏa ràng buộc. Còn «strong vs eventual consistency» chủ yếu đề cập **thứ tự và khả năng quan sát cập nhật giữa những thành phần phân tán**.

Hai cách dùng cùng chữ «consistency» nhưng **không được đánh đồng**. Ví dụ một hệ thống có linearizable counter vẫn có thể tạo hai email giống nhau nếu retry nghiệp vụ không idempotent.

## 3. Lịch sử đọc–ghi: ngôn ngữ chung để tranh luận

Xét một đối tượng `progress` ban đầu có giá trị `60`, với hai thao tác:

- `W(70)`: ghi giá trị 70.
- `R() → v`: đọc và nhận giá trị v.

Một thao tác từ lúc **gọi** đến khi **trả lời** tạo một khoảng thời gian thực:

```text
Thời gian ─────────────────────────────────────────────────►

Client A:   |---- W(70) ----|  đã nhận ACK
Client B:                           |--- R() → 70 ---|
```

Ở đây, lần đọc **bắt đầu sau khi** lần ghi đã hoàn tất. Một mô hình có bảo đảm đọc theo thời gian thực mạnh như linearizability không cho phép lần đọc ấy trả **60** nếu không có một cập nhật thích hợp khác xen vào và nếu đối tượng tuân thủ đúng đặc tả của nó.

### 3.1. Thứ tự thực và thứ tự quan sát

Ta viết `op1 ≺ op2` nếu `op1` **hoàn tất trước khi `op2` được gọi**. Đây là một quan hệ thứ tự theo thời gian thực giữa các thao tác không chồng lấn.

Nếu hai thao tác **chồng lấn thời gian**, quan hệ thời gian thực này không tự buộc thứ tự giữa chúng:

```text
Client A:     |------- W(70) --------|
Client B:          |--- R() → ? ---|
```

Trong nhiều đặc tả thanh ghi thông thường, một lần đọc chồng lấn với ghi có thể quan sát giá trị cũ hoặc mới, tùy lịch hợp lệ của các thao tác và các ghi khác. **Đừng dùng chỉ một lần đọc đồng thời để kết luận hệ thống không nhất quán mạnh**.

### 3.2. Một lịch sử gồm nhiều client

Để kiểm tra một hợp đồng, cần lưu:

1. Client nào phát thao tác?
2. Loại thao tác và key nào?
3. Thời điểm gọi và thời điểm phản hồi?
4. Giá trị ghi/đọc được trả?
5. Thao tác thành công, thất bại hay không rõ kết quả?

Chỉ chụp hai hàng trong DB ở hai thời điểm mà không biết **trạng thái commit và quan hệ thời gian của các request** thường chưa đủ để kết luận linearizability.

## 4. Linearizability: một mô hình nhất quán mạnh điển hình

**Linearizability** yêu cầu lịch sử các thao tác đồng thời lên đối tượng có thể được giải thích như thể mỗi thao tác **có hiệu lực tại một thời điểm duy nhất** nằm trong khoảng từ lúc gọi tới lúc phản hồi, và thứ tự giải thích phải:

1. Tôn trọng **thứ tự thời gian thực** của các thao tác không chồng lấn.
2. Tôn trọng **đặc tả tuần tự** của đối tượng (ví dụ đọc trả giá trị của lần ghi thích hợp cuối cùng trong thứ tự đó).

Thời điểm có hiệu lực ấy gọi là **linearization point** về mặt suy luận. Nó không bắt buộc là một câu lệnh vật lý đơn lẻ hay đồng hồ trung tâm được mọi máy quan sát trực tiếp.

### 4.1. Ví dụ lịch sử hợp lệ

```text
Ban đầu progress=60

time →
Writer:    [ W(70) ----- ACK ]
Reader:                           [ R() → 70 ]

Thứ tự giải thích: W(70) rồi R()→70.
```

Nếu không có ghi khác thích hợp, lần đọc sau ACK thấy 70 đúng với mô hình.

### 4.2. Ví dụ lịch sử vi phạm

```text
Ban đầu progress=60

time →
Writer:    [ W(70) ----- ACK ]
Reader:                           [ R() → 60 ]

Không có ghi khác.
```

Không thể đặt `R()` trước `W(70)` vì read chỉ bắt đầu **sau** khi write hoàn tất. Nếu phản hồi đọc là 60, lịch sử ấy vi phạm linearizability của một thanh ghi đọc–ghi theo đặc tả này.

### 4.3. Ví dụ lịch sử có thể hợp lệ dù hai client thấy khác

```text
Ban đầu progress=60

Writer:    [-------- W(70) --------- ACK ]
Reader 1:      [ R() → 60 ]
Reader 2:                     [ R() → 70 ]
```

Nếu các khoảng chồng lấn cho phép đặt điểm đọc 1 trước điểm ghi và điểm đọc 2 sau điểm ghi mà không vi phạm các quan hệ khác, lịch sử **có thể linearizable**. Không thể kết luận sai chỉ vì hai lần đọc chồng lấn với ghi trả hai giá trị khác nhau.

### 4.4. Linearizability thường được phát biểu theo đối tượng

Một kho key–value có thể cam kết **linearizable operations đối với từng key**. Điều đó **chưa tự cam kết transaction nhiều key là nguyên tử hoặc có isolation mạnh**.

Ví dụ cập nhật `completed_lessons` và `completion_percent` ở **hai key khác nhau** có thể bị quan sát không khớp nếu ứng dụng không có giao dịch/thiết kế cập nhật nhất quán nhiều đối tượng.

### 4.5. Linearizability và thứ tự thời gian thực

Nếu client B bắt đầu đọc **sau khi nhìn thấy ACK thành công** của client A, quan hệ `W ≺ R` được hình thành trong lịch sử thực. Muốn B thấy dữ liệu mới, hệ thống cần giữ hợp đồng **đối với đường đọc thực tế**; chỉ có primary database mạnh nhưng cache phía trước trả kết quả cũ thì **toàn đường API không còn đáp ứng hợp đồng đọc linearizable**.

### 4.6. «Strong consistency» không có một nghĩa thống nhất

Trong tài liệu kỹ thuật và tài liệu sản phẩm, «strong consistency» có thể chỉ linearizability, đọc mới nhất tại một phạm vi nhất định, hoặc một mô hình khác với các giới hạn riêng. **Luôn yêu cầu tên mô hình, phạm vi key/giao dịch, điểm được coi là commit và cách đọc qua replica** thay vì suy ra chỉ từ chữ «strong».

## 5. Sequential consistency và linearizability không giống nhau

**Sequential consistency** yêu cầu tồn tại một thứ tự tuần tự của các thao tác phù hợp với **thứ tự chương trình của từng client/process** và đặc tả đối tượng, nhưng **không bắt buộc tôn trọng toàn bộ quan hệ thời gian thực giữa các client** như linearizability.

### 5.1. Lịch sử minh họa

```text
Ban đầu x=0

Client A:  W(x=1) → ACK
                                  (A đã xong)
Client B:                         R(x) → 0
```

Nếu không có quan hệ thứ tự chương trình kết nối A và B trong mô hình được xét, một thứ tự toàn cục giả định `R(x)` trước `W(x=1)` có thể phù hợp **sequential consistency** nhưng vi phạm **linearizability** do thời gian thực đã đặt write xong trước read bắt đầu.

### 5.2. Tại sao khác biệt quan trọng?

Người dùng ở hai thiết bị có thể **nhìn thấy một hành động đã được xác nhận**, rồi mở thiết bị còn lại và mong đọc được kết quả đó. Kỳ vọng về **thời gian thực** làm linearizability mạnh hơn so với chỉ có một thứ tự tuần tự tôn trọng các chương trình riêng lẻ.

### 5.3. Sequential consistency cũng không phải sự hỗn loạn

Nó vẫn yêu cầu các thao tác có thể được giải thích bằng **một thứ tự tuần tự chung** bảo toàn thứ tự cục bộ của mỗi client. Không nên hiểu thiếu quan hệ thời gian thực là hệ thống có thể trả bất kỳ kết quả không theo logic nào.

## 6. Eventual consistency: các bản sao cuối cùng hội tụ

**Eventual consistency** là một mô hình trong đó, với những giả định phù hợp, **nếu ngừng cập nhật** một đối tượng và những thay đổi còn tồn đọng có thể được truyền/áp dụng, các bản sao **cuối cùng sẽ hội tụ** về một trạng thái phù hợp với cơ chế giải quyết xung đột của hệ thống.

### 6.1. Một timeline hợp lệ

```text
Thời gian ─────────────────────────────────────────────────►

Replica A: 60 ── W(70) ─────────────────────────────── 70
Replica B: 60 ───────── R()→60 ─── nhận cập nhật ──── 70
                           ▲                         ▲
                      đọc dữ liệu cũ           đã hội tụ
```

Nếu write đã được chấp nhận trên A trong khi B chưa áp dụng, **B có thể trả 60 sau ACK của A**. Việc này có thể phù hợp với eventual consistency, nhưng không phù hợp linearizability cho cùng một đối tượng/đường đọc dưới những giả định ở mục 4.

### 6.2. «Cuối cùng» không có nghĩa «sau đúng 1 giây»

Eventual consistency **không mặc nhiên** cam kết một giới hạn thời gian hội tụ như 100 ms, 5 giây hay 1 phút. Một hệ thống cụ thể có thể công bố SLO về replication lag hoặc bounded staleness, nhưng đó là **bảo đảm bổ sung** phải đo và kiểm thử.

### 6.3. Nếu mạng bị chia cắt mãi thì sao?

Không thể hứa hội tụ nếu một replica **không bao giờ nhận được cập nhật** do mạng bị chia cắt vĩnh viễn hoặc cơ chế phân phối bị hỏng không thể khôi phục. Phát biểu eventual consistency luôn cần những giả định về **truyền thông, thành phần còn sống, và khả năng xử lý xung đột**.

### 6.4. Eventual không có nghĩa dữ liệu ngẫu nhiên

Hệ thống có thể quy định:

- Các cập nhật nào được nhận?
- Thứ tự nhân bản và xử lý là gì?
- Nếu có nhiều ghi đồng thời, ai thắng hoặc trạng thái được merge ra sao?
- Khi nào replica đồng bộ lại?

Một eventual system tốt vẫn có **quy tắc xác định và đo lường**, dù không buộc mọi lần đọc trả bản mới nhất.

### 6.5. Eventual không tự giải thích xung đột

Nếu A và B **cùng nhận hai lần ghi khác nhau trong lúc mất kết nối**, việc «truyền tất cả cập nhật» chưa đủ để nói giá trị cuối là bao nhiêu. Hệ thống cần **conflict-resolution policy** hoặc mô hình dữ liệu cho phép **merge** mà các replica cuối cùng đi tới cùng kết quả.

## 7. Khác biệt bằng bảng đọc–ghi và UX

| Tình huống | Linearizability trên đối tượng đang xét | Eventual consistency thuần túy |
| --- | --- | --- |
| Write W đã ACK, read R bắt đầu sau W, không có ghi khác | R phải thấy W hoặc trạng thái mới hơn hợp lệ | R có thể thấy bản cũ nếu replica chưa cập nhật |
| Read chồng lấn với write | Có thể thấy cũ/mới nếu lịch sử có thứ tự hợp lệ | Có thể thấy cũ/mới theo trạng thái replica |
| Replica mất mạng với nguồn cập nhật | Có thể phải chờ, chuyển đường hoặc trả lỗi để giữ hợp đồng | Có thể phục vụ bản cũ nếu policy cho phép |
| Nhiều lần đọc trong một phiên | Theo lịch sử hợp lệ, không bị quay về phiên bản cũ nếu không có ghi hợp lệ khác | Có thể thấy mới rồi cũ khi đổi replica nếu không có session guarantee |
| Viết đồng thời ở nhiều vị trí | Cần giao thức thứ tự hiệu lực hợp lệ | Có thể nhận cập nhật ở nhiều nơi và giải xung đột sau |
| Chi phí điển hình | Thường thêm phối hợp để bảo đảm thứ tự | Có thể giảm phối hợp trên đường ghi/đọc |
| UX thích hợp | Xác nhận rõ và hiển thị dữ liệu đã commit | Hiển thị trạng thái đồng bộ, làm mới và chính sách chống lùi |

Không phải một hệ thống eventually consistent **luôn nhanh hơn** hệ thống linearizable trong mọi workload. Network topology, kích thước dữ liệu, cache, batching, replication, quorum và cài đặt cụ thể quyết định chi phí thực.

## 8. «Đã lưu» phải là một hợp đồng quan sát được

Giao diện báo «Đã lưu» có thể mang những nghĩa rất khác:

1. **Đã ghi trong bộ nhớ của trình duyệt:** dữ liệu chỉ có ở client.
2. **Đã ghi vào local storage hoặc hàng đợi offline:** chưa chắc server nhận.
3. **Server đã nhận request:** chưa chắc transaction đã commit.
4. **Đã commit tại nguồn ghi chính:** chưa chắc mọi read replica đã bắt kịp.
5. **Đã được các replica cần thiết xác nhận theo giao thức:** vẫn cần biết phạm vi/quorum và hợp đồng đọc.
6. **Đã hiển thị trong dashboard khác:** có thể còn cache/aggregation ở đường khác.

### 8.1. Đặt tên trạng thái theo nghĩa thật

Thay vì một nhãn `saved=true` không rõ nghĩa, một API/UX có thể định nghĩa:

```text
LOCAL_PENDING  → ghi trong thiết bị, chưa được server xác nhận
SYNCING        → đang gửi và chờ phản hồi
COMMITTED      → server xác nhận ghi bền theo hợp đồng
PROPAGATING    → một số màn hình/replica chưa cập nhật
SYNCED         → những điều kiện đồng bộ đã định nghĩa được thỏa
FAILED         → cần xử lý, retry hoặc can thiệp người dùng
```

Không phải hệ thống nào cũng phải có sáu trạng thái này; đây là **một mẫu hợp đồng minh họa**. Đặc biệt, `SYNCED` phải có tiêu chí **đo được**: «mọi replica trên toàn Internet» thường không phải một điều kiện khả thi để xác nhận tức thì.

### 8.2. Phản hồi thành công không thể chứng minh mọi màn hình sẽ cùng nhìn thấy dữ liệu

Một API trả HTTP 200 sau DB commit, nhưng dashboard đọc từ cache có TTL 30 giây. Nếu toàn hệ thống **không có cơ chế invalidation/consistent read**, một lần đọc dashboard ngay sau đó vẫn có thể cũ. Đây là khác biệt giữa **hợp đồng lưu** và **hợp đồng quan sát**.

### 8.3. Hãy xác định «mới nhất so với điều gì?»

«Mới nhất» có thể là:

- Ít nhất chứa **lần ghi của chính phiên hiện tại**.
- Ít nhất chứa **một version ID đã được trả ở response**.
- Chứa mọi write hoàn tất trước read theo thời gian thực.
- Cập nhật trong **N giây** nếu đường đồng bộ bình thường.
- Tương đương với một **snapshot giao dịch** ở một thời điểm.

Mỗi định nghĩa yêu cầu cơ chế khác nhau. Gắn từ «real-time» vào nhãn dashboard mà không nêu giới hạn staleness hoặc thời điểm commit là dễ gây hiểu lầm.

## 9. Read-your-writes: thấy dữ liệu vừa ghi của chính mình

**Read-your-writes (RYW)** là một **bảo đảm phiên**: sau khi một client đã thực hiện thành công một lần ghi, những lần đọc tiếp theo của **cùng phiên logic** phải phản ánh ít nhất những lần ghi trước của phiên đó, theo quy tắc đối tượng/cập nhật được định nghĩa.

### 9.1. Ví dụ thiếu RYW

```text
Điện thoại → Replica A: W(progress=70) → ACK
Điện thoại → Replica B: R(progress) → 60
```

Nếu hệ thống chỉ có eventual consistency và cho client chuyển replica tự do, lịch sử trên có thể xảy ra. Với yêu cầu người dùng **vừa bấm «Hoàn thành» và xem lại màn hình tiến độ**, việc lùi về 60% dễ gây lo ngại «bài đã mất».

### 9.2. Cách cung cấp RYW trên nền replication bất đồng bộ

Một số hướng thiết kế:

- **Sticky session:** tiếp tục đọc từ replica đã nhận/áp dụng ghi, nhưng phải xử lý failover.
- **Read from leader/source:** chuyển các lần đọc cần RYW tới thành phần có bảo đảm theo giao thức.
- **Version token/session token:** response ghi kèm version tối thiểu, client gửi token khi đọc; server chỉ trả khi nguồn đọc đạt version cần thiết hoặc chuyển hướng/chờ/trả lỗi.
- **Client-side pending state:** hiển thị nội dung vừa ghi tạm thời, đồng thời xác nhận lại từ server; cần phân biệt UI tạm và dữ liệu đã commit.

### 9.3. Ví dụ token quan sát

```json
{
  "status": "COMMITTED",
  "submission_id": "sub-9381",
  "version": 42
}
```

Sau đó:

```text
GET /submissions/sub-9381?min_version=42
```

Server có thể chờ replica đạt version 42, điều hướng sang nguồn đọc đủ mới, hoặc trả một lỗi/hướng dẫn retry có ngữ nghĩa rõ. **Token `42` chỉ là ví dụ**: trong hệ phân mảnh nhiều partition, một số duy nhất có thể **không đủ diễn đạt một snapshot toàn cục**.

### 9.4. RYW không phải linearizability toàn hệ thống

RYW bảo vệ quan sát **của một phiên**; một người dùng khác ở phiên khác vẫn có thể nhận dữ liệu cũ nếu không có bảo đảm mạnh hơn. Hơn nữa, phiên của người dùng trên điện thoại và laptop có thể cần cơ chế **gắn phiên liên thiết bị** hoặc đồng bộ thông tin version qua tài khoản.

### 9.5. Nếu người khác ghi sau đó?

RYW không có nghĩa mọi lần đọc sau đó phải trả **chính xác giá trị bạn vừa ghi** mãi mãi. Nếu một cập nhật hợp lệ khác đã thay đổi đối tượng, lần đọc có thể trả **trạng thái mới hơn** theo hợp đồng nhất quán và giải quyết xung đột.

## 10. Monotonic reads: dữ liệu quan sát không bị «quay ngược»

**Monotonic reads** bảo đảm trong cùng một phiên, sau khi client đã quan sát một version, các lần đọc tiếp theo không được trở lại một version **cũ hơn theo quan hệ phiên bản mà hệ thống định nghĩa**.

### 10.1. Một timeline gây mất niềm tin

```text
09:00:05  Màn hình tiến độ qua Replica A: 70% (version 42)
09:00:07  App chuyển vùng sang Replica B: 60% (version 41)
09:00:11  B bắt kịp: 70% (version 42)
```

Người dùng thấy thanh tiến độ **đi lùi rồi tiến lên** dù không có ai cố ý sửa điểm. Eventual consistency đơn thuần có thể cho phép điều đó. Monotonic reads trong cùng phiên có thể ngăn **đọc version 41 sau khi đã thấy version 42**.

### 10.2. Cách thực hiện

Client có thể giữ `max_observed_version`. Với mỗi lần đọc:

```text
Nếu replica có version >= max_observed_version:
    trả dữ liệu, cập nhật max_observed_version
Nếu replica đang ở version thấp hơn:
    chờ, đọc nguồn mới hơn hoặc phản hồi tạm chưa sẵn sàng
```

Trong thực tế, **version cần có quan hệ so sánh hợp lệ**. Hai ghi đồng thời ở hai replica có thể **không so sánh được bằng một số nguyên cục bộ**, nên không thể tự lấy `max(version)` khi version chỉ có ý nghĩa trong mỗi node.

### 10.3. Không đồng nhất version với giá trị nghiệp vụ

Nếu tiến độ từ 70% giảm thành 60% vì học viên **chủ động bỏ đánh dấu hoàn thành**, dữ liệu 60% có thể là **version mới hợp lệ**. Monotonic reads nói về **không quay về version cũ**, chứ không hứa mọi chỉ số số học chỉ tăng.

### 10.4. Monotonic reads cũng hữu ích cho thông báo

Một người dùng đã thấy «Bài đã chấm» không nên nhận lại «Đang chờ chấm» chỉ vì API đọc một replica cũ. Version hoặc ràng buộc trạng thái giúp phân biệt **trạng thái mới thật** và **quan sát cũ do replication lag**.

## 11. Monotonic writes và writes-follow-reads

Hai bảo đảm phiên khác liên quan trực tiếp tới ứng dụng nhiều thiết bị:

### 11.1. Monotonic writes

Nếu một client phát `W1` rồi `W2`, hệ thống phải áp dụng các ghi của phiên **theo thứ tự của phiên đó** theo hợp đồng. Ví dụ:

```text
W1: đổi tên khóa thành "SQL căn bản"
W2: đổi tên khóa thành "SQL căn bản nâng cao"
```

Nếu replica B nhận W2 rồi sau đó áp dụng W1 theo kiểu ghi đè, tên cuối cùng có thể **quay về giá trị cũ**. Duy trì thứ tự phiên hoặc version precondition phù hợp giúp ngăn.

### 11.2. Writes-follow-reads

Nếu client đã đọc trạng thái chứa cập nhật X rồi phát một lần ghi dựa trên trạng thái đó, một bảo đảm writes-follow-reads yêu cầu lần ghi mới được đặt **sau những cập nhật mà client đã quan sát**, trong quan hệ phụ thuộc tương ứng.

Ví dụ học viên đọc câu hỏi version 5, rồi nộp lời giải dựa trên version 5. Backend nên biết **lời giải có phụ thuộc vào phiên bản câu hỏi nào**, tránh xử lý dựa trên nội dung cũ mà âm thầm áp cho câu hỏi version 6.

### 11.3. Một nhóm session guarantees

| Bảo đảm | Đòi hỏi trong phạm vi phiên | Trải nghiệm muốn ngăn |
| --- | --- | --- |
| Read-your-writes | Đọc sau ghi của mình thấy ghi đó hoặc trạng thái phù hợp mới hơn | «Vừa lưu mà mất dữ liệu» |
| Monotonic reads | Không đọc lại version cũ hơn version đã quan sát | «Thanh tiến độ nhảy lùi» |
| Monotonic writes | Các lần ghi của mình được áp dụng đúng thứ tự | «Sửa lần hai nhưng bị lần một ghi đè» |
| Writes-follow-reads | Ghi mới tôn trọng những cập nhật đã thấy | «Ghi dựa trên đề bài cũ mà không cảnh báo» |

Một hệ thống có thể cung cấp các bảo đảm này mà **không hứa linearizability cho mọi client và mọi key**. Ngược lại, nếu storage bên dưới mạnh nhưng client cache sai, đường ứng dụng có thể vẫn vi phạm trải nghiệm phiên mong muốn.

## 12. Causal consistency: giữ thứ tự những điều có quan hệ nhân quả

Trong hệ phân tán, một cập nhật có thể **phụ thuộc** vào cập nhật trước đó. **Causal consistency** yêu cầu những cập nhật có quan hệ nhân quả được quan sát theo **thứ tự nhân quả** phù hợp, trong khi cập nhật **đồng thời và độc lập** không nhất thiết phải có một thứ tự toàn cục chung cho mọi replica.

### 12.1. Ví dụ bài học và bình luận

```text
Sự kiện X: Giáo viên xuất bản bài học version 5.
Sự kiện Y: Học viên đọc version 5 rồi bình luận về ví dụ trong đó.

X → Y (Y phụ thuộc vào X).
```

Một hệ thống causal không nên cho một người dùng **thấy bình luận Y mà chưa có các cập nhật nhân quả X cần thiết**, theo phạm vi mô hình; tuy nhiên nó có thể cho các vùng khác quan sát **hai bình luận độc lập** theo các thứ tự khác nhau.

### 12.2. Quan hệ happens-before

Trong mô hình Lamport, quan hệ `a → b` (*happens-before*) bao gồm:

1. `a` xảy ra trước `b` trong cùng tiến trình theo thứ tự chương trình.
2. `a` là sự kiện gửi một thông điệp, `b` là sự kiện nhận tương ứng.
3. Quan hệ có tính **bắc cầu**: nếu `a → b` và `b → c` thì `a → c`.

Nếu không có `a → b` cũng không có `b → a`, hai sự kiện được coi là **concurrent** theo mô hình nhân quả này, dù đồng hồ thực có thể ghi thời điểm khác nhau.

### 12.3. Sơ đồ phụ thuộc

```mermaid
flowchart LR
    X["X: xuất bản bài học v5"] --> Y["Y: bình luận dựa trên v5"]
    Z["Z: cập nhật avatar học viên"] --> T["T: trang cá nhân"]
```

Các nhánh X→Y và Z→T có thể độc lập. Causal consistency quan tâm **bảo toàn phụ thuộc trong từng nhánh**, chứ không bắt mọi máy phải đưa mọi cập nhật độc lập vào cùng một thứ tự toàn cục.

### 12.4. Causal không có nghĩa mọi đọc đều mới nhất

Một client chưa từng quan sát X có thể chưa nhận X hoặc Y; causal consistency **không tự bảo đảm** thời gian thực rằng mọi ghi đã ACK ở nơi khác được thấy ngay trên mọi replica.

### 12.5. Metadata là một chi phí

Để theo dõi quan hệ nhân quả, hệ thống có thể cần **version vectors, dependency metadata hoặc các giao thức tương đương**. Việc quản lý metadata/khả năng cắt bớt phụ thuộc và số replica là một đánh đổi, không phải «bảo đảm miễn phí».

## 13. Lamport clocks, vector clocks và thứ tự cập nhật

**Đồng hồ vật lý** ở các máy không hoàn hảo: độ lệch, đồng bộ thời gian và tần suất điều chỉnh có thể làm cho hai timestamp không phản ánh chính xác thứ tự nhân quả. Hệ phân tán thường dùng thêm **đồng hồ logic**.

### 13.1. Lamport logical clock

Một mô hình Lamport clock:

- Mỗi tiến trình có counter logic.
- Trước một sự kiện cục bộ/gửi, tăng counter.
- Thông điệp mang counter.
- Khi nhận timestamp `t`, cập nhật `local = max(local, t) + 1`.

Nếu `a → b` thì timestamp của a nhỏ hơn của b; **chiều ngược không đúng nói chung**: timestamp nhỏ hơn không chứng minh hai sự kiện có quan hệ nhân quả.

### 13.2. Vector clocks

Trong mô hình có các replica được định danh, vector clock có thể ghi các bộ đếm:

```text
A đã ghi:      V_A = [2, 0]
B đã ghi riêng:V_B = [0, 3]
```

Hai vector trên **không so sánh được theo thứ tự thành phần**: không phải mọi phần tử của A ≤ B, cũng không phải mọi phần tử của B ≤ A. Điều này biểu thị các cập nhật **có thể đồng thời** trong mô hình vector clock.

### 13.3. So sánh vector

Với hai vector `u` và `v`:

```text
u ≤ v khi mọi thành phần u_i ≤ v_i.
u < v khi u ≤ v và u ≠ v.
Nếu không u ≤ v cũng không v ≤ u: concurrent.
```

Khi các bản sao trao đổi thông tin, cơ chế merge vector thường lấy **max theo từng thành phần**, kết hợp với quy tắc tăng counter và gắn version hợp lệ.

### 13.4. Vector không tự giải quyết xung đột

Biết hai cập nhật **concurrent** không nói cập nhật nào phải thắng về nghiệp vụ. Nó chỉ cho phép hệ thống xác định **đang có một xung đột cần quy tắc merge/chọn lựa**.

### 13.5. Timestamp vật lý và last-write-wins

Chọn giá trị có **timestamp lớn nhất** có vẻ đơn giản, nhưng nếu đồng hồ của một node bị lệch tương lai, một cập nhật cũ theo thực tế có thể lấn át dữ liệu mới. Một số hệ thống kết hợp logical/physical clocks và tie-breaker, nhưng **quy tắc sắp thứ tự kỹ thuật không tự thay cho ý nghĩa nghiệp vụ**.

## 14. Bounded staleness: khi dữ liệu cũ có giới hạn

Giữa hai cực «mọi đọc phải mới nhất theo real-time» và «sau một lúc nào đó sẽ hội tụ» có các mô hình cho phép **cũ trong một giới hạn**.

### 14.1. Giới hạn theo thời gian

Một API có thể đưa ra cam kết kiểu: dữ liệu trả về **không cũ hơn 5 giây** theo định nghĩa và giả định đồng hồ/mạng cụ thể, nếu không thì request chờ hoặc trả lỗi.

Đây là một bảo đảm **mạnh hơn eventual consistency thuần túy**, nhưng không tương đương linearizability; một write vừa ACK trong 100 ms gần nhất có thể chưa xuất hiện.

### 14.2. Giới hạn theo phiên bản/số lần ghi

Một hệ thống khác có thể hứa replica đọc **không chậm quá K phiên bản cập nhật** so với nguồn tham chiếu, theo chính sách. Việc so sánh version đòi hỏi có một **thứ tự cập nhật và đơn vị đo hợp lệ** trong phạm vi đó.

### 14.3. Có cam kết hay chỉ có chỉ số SLO?

| Mô tả | Bản chất |
| --- | --- |
| «Eventual consistency» | Mô hình hội tụ nếu đủ giả định, không tự có hạn thời gian |
| «Thường cập nhật trong 2 giây» | Quan sát thực nghiệm/khả năng điển hình |
| «99,9% lần đọc có lag dưới 2 giây» | SLO/phân phối đo trong điều kiện xác định |
| «Read không trả dữ liệu cũ quá 2 giây; nếu không đạt sẽ chờ/trả lỗi» | Một hợp đồng đọc có điều kiện mạnh hơn |

Không được chuyển câu «thường» thành «luôn» khi tài liệu hóa. Trong sự cố mạng, hệ thống có thể phải **hy sinh khả dụng hoặc trả lỗi** để giữ một cam kết staleness chặt.

### 14.4. Tuổi dữ liệu khác độ trễ request

Một phản hồi mất 30 ms để trả không có nghĩa dữ liệu chỉ cũ 30 ms. Nó có thể đọc rất nhanh từ cache chứa dữ liệu **cũ 10 phút**. Cần đo tách:

- `response_latency_ms`: thời gian xử lý request.
- `replication_lag_ms`: độ trễ cập nhật theo định nghĩa.
- `data_age_ms` hoặc version watermark: độ cũ của snapshot/giá trị quan sát.

## 15. Chọn UX nhất quán theo loại thông tin

Không phải mọi thông tin trong nền tảng học tập cần cùng mô hình.

| Dữ liệu | Rủi ro khi đọc cũ | Hợp đồng nên cân nhắc | UX phù hợp |
| --- | --- | --- | --- |
| **Điểm thi đã chốt** | Người học thấy kết quả mâu thuẫn, thao tác quyền sai | Nguồn sự thật có transaction, đọc nhất quán theo yêu cầu | «Đã công bố», thời điểm/phiên bản chính thức |
| **Trạng thái nộp bài** | Người dùng nộp lại gây trùng khi chưa thấy xác nhận | RYW/idempotency và trạng thái commit rõ | «Đang gửi», «Đã nhận», ID xác nhận |
| **Tiến độ học tập** | Thanh tiến độ nhảy lùi giữa thiết bị | RYW + monotonic reads; có thể eventual giữa replica | Hiển thị version, pending sync và làm mới |
| **Số lượt xem bài học** | Thường không ảnh hưởng quyết định quan trọng | Eventual/batch aggregation nếu nghiệp vụ cho phép | «Khoảng N lượt», cập nhật định kỳ |
| **Bảng xếp hạng** | Thứ hạng có thể thay đổi/cũ | Snapshot có thời điểm hoặc bounded staleness | «Cập nhật lúc 10:00» |
| **Thông báo** | Có thể đến chậm/trùng | Eventual delivery + dedup + trạng thái đọc | Hiển thị timestamp, chống thông báo trùng |
| **Quyền truy cập khóa học** | Cấp/thu hồi quyền không đúng thời điểm | Đọc theo nguồn quyền/phiên bản đủ mới, bảo mật mặc định | Tránh dùng cache cũ để cấp quyền |
| **Nội dung bài giảng tĩnh** | Thường chịu được vài phút cache khi có version | CDN/eventual cache có invalidation/version | URL versioned, nút cập nhật |

### 15.1. Đừng trả giá phối hợp mạnh cho dữ liệu không cần

Một bộ đếm lượt xem có thể xử lý bằng event stream và cộng dồn theo lô. Nếu mỗi lượt xem phải đồng bộ một bộ đếm toàn cục qua nhiều vùng trước khi được chấp nhận, chi phí có thể lớn mà không cải thiện trải nghiệm người học tương xứng.

### 15.2. Đừng dùng eventual một cách vô điều kiện cho quyết định quan trọng

Nếu giao diện thanh toán trả «đã thanh toán» nhưng hệ thống quyền truy cập vẫn dựa vào cache cũ, học viên có thể bị từ chối oan. Ngược lại, nếu cache quyền cũ tiếp tục **cho phép truy cập sau khi quyền đã bị thu hồi**, có rủi ro bảo mật.

Cần phân biệt **các hành động có thể chấp nhận stale read** với những quyết định đòi hỏi **kiểm tra nguồn có thẩm quyền** theo policy.

### 15.3. Nhất quán ở tầng dữ liệu không quyết định hoàn toàn UX

Ngay cả khi lưu trữ eventual, ứng dụng có thể tạo UX dễ tin cậy nhờ:

- Làm rõ trạng thái **pending vs committed**.
- Duy trì **min version** của phiên.
- Trả **timestamp/version/watermark** trong API.
- Giữ phiên bản mới đã hiển thị khi một response cũ đến trễ.
- Cho phép **refresh** và mô tả lỗi kết nối/đồng bộ.

Tuy nhiên, **che kết quả cũ trên UI không tự làm dữ liệu backend mạnh hơn**. Các quyết định nghiệp vụ phải dựa vào cơ chế nhất quán phù hợp, không chỉ một phép so sánh ở client.

## 16. Ví dụ giao diện xử lý cập nhật bất đồng bộ

Một học viên nhấn nút «Hoàn thành» trên điện thoại:

```mermaid
sequenceDiagram
    participant U as Người học
    participant UI as Ứng dụng
    participant API as API
    participant DB as Nguồn ghi
    participant RP as Read replica
    U->>UI: Nhấn "Hoàn thành"
    UI->>UI: Hiển thị "Đang lưu..."
    UI->>API: POST /progress với idempotency key
    API->>DB: Transaction ghi tiến độ
    DB-->>API: Commit + version 42
    API-->>UI: COMMITTED, version=42
    UI->>UI: Hiển thị "Đã lưu", min_version=42
    UI->>API: GET /progress?min_version=42
    API->>RP: Đọc, replica đang version=41
    RP-->>API: Chưa đạt min_version
    API->>DB: Đọc nguồn đủ mới hoặc chờ đúng chính sách
    DB-->>API: progress=70, version=42
    API-->>UI: progress=70, version=42
```

### 16.1. Tại sao không hiển thị «thành công» ngay khi người dùng bấm?

Ứng dụng có thể **optimistically render** khi đang chờ, nhưng phải thể hiện trạng thái đó **chưa được xác nhận**. Nếu request thất bại, cần rollback hoặc giữ hàng đợi chờ đồng bộ theo hợp đồng, không lặng lẽ khẳng định đã commit.

### 16.2. Khi mất mạng sau khi server commit

```text
Client gửi POST → server commit → response bị mất.
Client không biết commit đã xảy ra hay chưa.
```

Nếu client gửi lại cùng request, cần một **idempotency key** hoặc cơ chế tra cứu trạng thái theo ID để tránh tác động lặp sai. Bảo đảm RYW và linearizability **không thay thế idempotency** của một thao tác có side effect.

### 16.3. Nếu replica không thể bắt kịp?

API nên có giới hạn thời gian chờ và một phương án đúng hợp đồng: đọc nguồn mới hơn, trả «chưa sẵn sàng, thử lại», hoặc cho phép stale read **khi người dùng chọn xem dữ liệu gần đúng**. Không treo request vô hạn chỉ để duy trì một nhãn «strong».

### 16.4. Cross-device phải truyền được mốc quan sát

Nếu điện thoại biết `version=42` nhưng laptop chưa biết, monotonic reads **chỉ trên từng phiên thiết bị** không tự bảo đảm laptop thấy version 42. Có thể lưu version tối thiểu ở tầng tài khoản, dùng kênh đồng bộ/trạng thái server hoặc buộc một lần đọc từ nguồn có bảo đảm phù hợp sau sự kiện hoàn thành.

### 16.5. «Đã lưu trên thiết bị» cần khác «đã lưu ở server»

Chế độ offline có thể dùng local outbox:

```text
OFFLINE_PENDING (lưu local)
    ↓ có mạng
SENDING
    ↓ server xác nhận commit
COMMITTED
    ↓ những màn hình khác bắt kịp
VISIBLE_ACROSS_SELECTED_VIEWS
```

Ứng dụng không nên gọi `OFFLINE_PENDING` là `COMMITTED` khi học viên cần biết bài nộp đã được hệ thống tiếp nhận trước hạn hay chưa.

## 17. Cache, CDN, materialized view và độ nhất quán đầu-cuối

Nguồn dữ liệu gốc có thể tuân thủ một mô hình mạnh, trong khi một API tổng hợp hoặc CDN vẫn phục vụ dữ liệu cũ.

```text
DB chính có version 42 (đã commit)
        │
        ├── Read replica: version 41
        ├── Redis/application cache: progress=60, TTL còn 20 s
        ├── Materialized dashboard: refresh mỗi 1 phút
        └── Browser cache: bản JSON cũ
```

### 17.1. Mỗi tầng có hợp đồng riêng

Một đường đọc đi qua:

```text
Browser → CDN → API → application cache → read replica → DB
```

Muốn tuyên bố **«GET /progress là linearizable»**, mọi tầng trên đường đọc phải **phù hợp với hợp đồng**, hoặc bypass/kiểm tra version khi cache không đủ mới. Chỉ cấu hình transaction mạnh ở DB **chưa đủ**.

### 17.2. Cache invalidation

Khi write thành công, ứng dụng có thể:

- Xóa cache key liên quan.
- Cập nhật cache kèm version.
- Gửi sự kiện invalidation.
- Dùng TTL ngắn hoặc background refresh.
- Gắn version vào key (ví dụ tài liệu tĩnh có content hash).

Mỗi cách có điều kiện lỗi: sự kiện invalidation có thể đến trễ/mất, request cache cũ có thể hoàn thành sau ghi và **tái nạp giá trị cũ** nếu không dùng kiểm tra version/thứ tự phù hợp.

### 17.3. Stale-while-revalidate

Một cache có thể trả ngay dữ liệu cũ và chủ động làm mới ở nền. Cách này có thể tốt cho **nội dung ít nhạy với độ tươi**, nhưng không nên áp dụng vô điều kiện cho **quyền truy cập, xác nhận bài nộp hoặc quyết định tài chính**.

### 17.4. Materialized view là bản sao của kết quả tổng hợp

Một dashboard tính trước «tổng điểm theo khóa» có thể chỉ refresh theo sự kiện hoặc lịch. Nó có thể phục vụ rất nhanh, nhưng dữ liệu của nó có **thời điểm chụp/độ trễ riêng**. Hiển thị `updated_at` hoặc `source_version` giúp người dùng hiểu vì sao số liệu chưa khớp ngay với màn hình chi tiết.

### 17.5. Không đánh đồng TTL với bounded staleness tuyệt đối

TTL cho phép một lớp cache giữ bản ghi trong một khoảng theo chính sách, nhưng **thời điểm dữ liệu được tạo trước khi vào cache** và các tầng upstream có thể khiến độ cũ thực tế lớn hơn TTL cục bộ. Nếu cần cam kết «không cũ quá 5 giây», phải xét **toàn đường đọc và nguồn thời gian/version**, không chỉ đặt cache TTL bằng 5.

## 18. Replication: sao chép dữ liệu nhưng không tự chọn mô hình nhất quán

Các hệ thống thường sử dụng một trong nhiều cách tổ chức bản sao:

| Mô hình | Đường ghi khái niệm | Điểm cần cân nhắc |
| --- | --- | --- |
| **Single-leader** | Một leader nhận/sắp thứ tự ghi, follower nhận cập nhật | Failover, leader election, follower lag |
| **Multi-leader** | Nhiều node có thể chấp nhận ghi | Xung đột, thứ tự ghi liên vùng, merge |
| **Leaderless** | Client/coordinator giao tiếp nhiều replica | Quorum, version, read repair, tranh chấp |
| **State machine replication** | Các node áp dụng cùng chuỗi lệnh đã thống nhất | Consensus, log ordering, failover và cách phục vụ đọc |
| **Cache/derived replica** | Bản sao được tạo từ nguồn hoặc event stream | Độ trễ cập nhật, invalidation, freshness watermark |

Nhãn **single-leader** không đồng nghĩa tự động linearizable: hệ thống có thể ACK ghi ở leader nhưng phục vụ đọc từ follower đang trễ. Nhanh hay chậm phụ thuộc workload và triển khai.

### 18.1. Leader và follower

```mermaid
flowchart LR
    A["Client write"] --> L["Leader: sắp thứ tự ghi"]
    L --> F1["Follower 1"]
    L --> F2["Follower 2"]
    R["Client read"] --> F2
```

Nếu follower 2 chưa nhận write mới, lần đọc trên follower có thể cũ. Để bảo đảm đọc mạnh, cần **quy tắc chọn nguồn đọc** hoặc **giao thức xác nhận mức cập nhật**, không chỉ việc tồn tại leader.

### 18.2. Đồng bộ và bất đồng bộ không chỉ là một công tắc

Replication có thể chờ một số replica xác nhận trước khi ACK write, hoặc đưa cập nhật vào hàng đợi nền. Nhưng phải biết:

- Xác nhận ở mức **đã nhận thông điệp**, **đã ghi log**, **đã flush bền**, hay **đã áp dụng cho truy vấn**?
- Cần bao nhiêu replica xác nhận?
- Nếu một replica không sẵn sàng, request ghi **chờ, báo lỗi hay tiếp tục**?
- Read path có áp dụng cùng thứ tự commit và bảo đảm leader còn hợp lệ không?

Không nên tuyên bố «synchronous replication = linearizability» nếu chưa xác minh cả các quy tắc đọc, election, split-brain và hoàn tất ghi.

### 18.3. Failover có thể làm lộ dữ liệu cũ

```text
Leader A nhận W(v42) và ACK sớm.
Follower B mới nhận đến v41.
A chết; B trở thành leader.
Client đọc → v41.
```

Nếu W(v42) thực sự được hệ thống xác nhận **đã hoàn tất** theo hợp đồng strong nhưng failover làm mất nó, mô hình tuyến tính đã bị vi phạm. Những giao thức mạnh cần quy tắc **commit, quorum/election và không cho leader mới bỏ qua committed entries** theo thuật toán.

### 18.4. Split-brain

Hai node tự coi mình là leader và cùng nhận cập nhật xung đột mà không có cơ chế phân xử hợp lệ có thể tạo **split-brain**. Những hệ thống cần một chuỗi ghi thống nhất phải dùng cơ chế như term/epoch, quorum leadership, fencing hoặc hợp đồng khác để ngăn **leader cũ tiếp tục ghi thành công** sau khi mất quyền.

Một **health check** báo node còn sống không tự chứng minh nó còn **quyền làm leader**.

## 19. Quorum đọc–ghi: điều kiện giao nhau và các giới hạn

Trong một mô hình đơn giản, có `N` replica. Một lần ghi cần được `W` replica xác nhận; một lần đọc hỏi `R` replica.

Điều kiện quen thuộc:

\[
R + W > N
\]

giúp bảo đảm **hai tập quorum bất kỳ có giao nhau** khi chúng được chọn trong **cùng một tập N replica cố định**, với đúng cách đếm và không dùng quorum thay thế làm phá giao nhau.

### 19.1. Ví dụ N = 3

Chọn `N=3`, `W=2`, `R=2`:

```text
Replica: A, B, C
Write quorum: A, B
Read quorum:  B, C
Giao nhau tại B.
```

Điều kiện `2+2>3` bảo đảm hai tập bất kỳ có **ít nhất một replica chung** trong mô hình đó.

### 19.2. Giao nhau chưa tự là linearizability

Để trả lời **giá trị mới nhất hợp lệ**, client/coordinator còn phải xử lý:

- Cách đánh số phiên bản và so sánh ghi.
- Ghi đồng thời và xung đột.
- Replica có thể phản hồi cũ do chưa áp dụng.
- **Read repair**, write-back, validation của lần đọc.
- Các write chưa hoàn tất/ghi từng phần.
- Leader election và membership thay đổi.

Vì vậy **`R+W>N` là một điều kiện cấu trúc hữu ích nhưng không phải bằng chứng đủ của linearizability** cho một hệ thống thực tế.

### 19.3. Sloppy quorum và hinted handoff

Một số thiết kế có thể ghi sang **replica thay thế** khi owner bình thường không truy cập được (*sloppy quorum*), rồi chuyển dữ liệu về sau. Nếu tập tham gia write/read không còn là một hệ N cố định, lập luận `R+W>N` ngây thơ có thể **không đảm bảo giao nhau với bản cập nhật mới nhất**.

Đây là một lựa chọn nghiêng về tính sẵn sàng trong các điều kiện lỗi, với hệ quả đối với freshness mà tài liệu sản phẩm phải nêu rõ.

### 19.4. Quorum có thể vẫn phục vụ dữ liệu cũ trong một hệ eventual

Ngay cả khi dùng R/W theo tỷ lệ «quorum», một hệ thống có cơ chế version/conflict repair khác có thể vẫn chỉ cam kết eventual hoặc một mức yếu hơn linearizability. **Tên API `QUORUM` không thay cho việc đọc đặc tả consistency level**.

### 19.5. Viết vào 3 replica chưa chắc an toàn khi cả 3 chết

Durability phụ thuộc **đã ghi bền hay chỉ nhận trong RAM**, loại lỗi và cơ chế khôi phục. Số ACK replication không tự chứng minh đã có fsync, cũng không nói hết dữ liệu có sống qua mất điện toàn vùng hay không.

## 20. Consensus, leader election và một log đã thống nhất

Các thuật toán consensus như **Raft** hoặc **Paxos** giải quyết những bài toán về **thống nhất lựa chọn/giá trị hoặc thứ tự các quyết định** giữa nhiều node theo mô hình lỗi giả định.

### 20.1. Phác họa replicated log

```text
Leader log:
  [index 7: set progress 60]
  [index 8: set progress 70]  ← committed theo giao thức

Follower A:
  [index 7] [index 8]

Follower B:
  [index 7]             ← chưa áp dụng index 8
```

Một hệ thống replicated state machine có thể sắp các lệnh trong một **log thứ tự chung**. Nếu follower B phục vụ read ngay từ state cũ, nó vẫn có thể trả 60 dù index 8 đã commit — **đọc linearizable cần thêm quy trình bảo đảm freshness**.

### 20.2. Consensus thường dùng quorum nhưng không đồng nghĩa mọi đọc phải qua quorum

Một triển khai có thể dùng leader read, read-index, lease hoặc cách khác tùy giao thức để phục vụ đọc với bảo đảm phù hợp. Những cách này đều có điều kiện về **leader hiện tại, quorum, đồng hồ hoặc xác minh quyền**; không nên khẳng định chỉ cần đọc leader bất kỳ là luôn linearizable.

### 20.3. Majority và fault tolerance

Với 3 node và giao thức majority quorum, một số thao tác có thể tiếp tục nếu **2 node hợp lệ vẫn giao tiếp được**. Nhưng nếu mạng chia thành nhóm 1 và 2, nhóm không có quorum thường không thể hoàn thành những thao tác yêu cầu quorum.

Điều này liên quan tới **đánh đổi tính sẵn sàng khi partition**, không có nghĩa nhóm 1 đã mất mọi dữ liệu hay CPU của nó bị lỗi.

### 20.4. Consensus không tự cho giao dịch nhiều object

Một log ghi lệnh theo thứ tự có thể hỗ trợ strong consistency trong một phạm vi. Nhưng transaction nhiều shard/key còn cần hợp đồng **atomic commit, isolation và phối hợp giữa nhóm** thích hợp; chỉ có Raft cho từng shard **chưa chứng minh** một transaction xuyên shard là strict serializable.

### 20.5. Không mặc định «consensus luôn cần 3 node»

Ba node là một cấu hình minh họa dễ hiểu để chịu một lỗi theo đa số trong một số mô hình. Các thuật toán/nhóm thành viên có thể dùng số node khác, cấu hình thay đổi và những trade-off riêng. Điều quan trọng là **phân tích quorum/intersection và giả định lỗi**, không ghi nhớ một con số như định luật tổng quát.

## 21. CAP: nhất quán và khả dụng khi mạng bị phân vùng

Định lý **CAP** liên quan tới ba khái niệm thường viết:

- **C – Consistency:** trong phát biểu CAP thường hiểu theo nghĩa **linearizability** của đối tượng dữ liệu, không phải mọi nghĩa «nhất quán» trong SQL hay business rules.
- **A – Availability:** theo mô hình CAP, các request tới node không lỗi phải nhận một phản hồi không lỗi theo định nghĩa được xét, kể cả trong partition; không đơn giản là «uptime cao».
- **P – Partition tolerance:** hệ thống tiếp tục đối diện tình huống **thông điệp giữa những nhóm node bị mất hoặc trễ vô hạn**, khiến chúng không thể liên lạc trong một khoảng.

### 21.1. Tình huống hai vùng mất kết nối

```mermaid
flowchart LR
    C1["Client vùng A"] --> A["Replica A"]
    C2["Client vùng B"] --> B["Replica B"]
    A -. "NETWORK PARTITION: không trao đổi được" .- B
```

Giả sử:

1. Hai replica ban đầu có `x=0`.
2. A nhận yêu cầu ghi `x=1`.
3. B, không liên lạc được với A, nhận yêu cầu đọc `x`.

Nếu A **xác nhận ghi thành công** và sau đó B vẫn **phải trả kết quả đọc thành công ngay mà không biết W**, B có nguy cơ trả 0, vi phạm linearizability đối với lịch sử này.

### 21.2. Hai lựa chọn theo yêu cầu của mô hình

Để giữ **linearizability**, hệ thống có thể buộc một nhóm **không hoàn thành thành công** những thao tác mà nó không thể bảo đảm (ví dụ chờ, lỗi, điều hướng không khả dụng). Khi đó nó **không đáp ứng A theo nghĩa CAP** ở nhóm ấy.

Để các nhóm **tiếp tục nhận và trả lời thành công độc lập**, hệ thống có thể phục vụ dữ liệu cũ hoặc nhận các ghi xung đột, rồi hòa giải sau. Khi ấy nó **không đáp ứng C/linearizability** cho toàn bộ lịch sử tương ứng.

### 21.3. Không phải bài toán chọn «hai trong ba» mọi lúc

Nói «một hệ thống chọn C và P nên không bao giờ available» là sai cách hiểu thực tế. Khi **không có partition**, nhiều hệ thống vẫn có thể vừa phục vụ request vừa có consistency mạnh. CAP nêu **giới hạn trong điều kiện partition theo mô hình**, không phải một công thức xếp hạng toàn bộ chất lượng hệ thống.

### 21.4. «P» không phải tùy chọn bỏ qua Internet

Nếu các node ở nhiều máy, mạng có thể gặp partition. Không thể loại bỏ tính chất mạng có thể hỏng chỉ bằng việc «chọn CA» trong bảng marketing. Thiết kế phải quy định hệ thống sẽ làm gì **khi partition thực sự xảy ra**.

### 21.5. CAP không giải thích mọi đánh đổi

Ngay cả lúc mạng bình thường, bảo đảm mạnh hơn thường liên quan chi phí phối hợp và độ trễ nhất định. Khung **PACELC** thường được dùng để nhắc rằng có **trade-off khi partition (P)** và **trade-off giữa latency với consistency khi Else (E)**, nhưng nó là cách tư duy bổ trợ, không phải công thức khẳng định mọi hệ C chậm hơn mọi hệ E.

### 21.6. Trải nghiệm người dùng khi phân vùng

| Chính sách | Hành vi với yêu cầu tiến độ | Thông báo UX nên cân nhắc |
| --- | --- | --- |
| Giữ strong read/write, không đủ quorum | Một số thao tác không thể hoàn tất | «Tạm thời không xác nhận được, thử lại» |
| Chấp nhận ghi local, đồng bộ sau | Thao tác được lưu cục bộ, chưa xác nhận toàn hệ | «Đã lưu trên thiết bị; đang chờ đồng bộ» |
| Đọc eventual từ replica còn sống | Có thể trả dữ liệu cũ | «Số liệu cập nhật đến phiên bản/thời điểm... » |

Không gọi một ghi chưa được hệ thống chấp nhận theo hợp đồng là **«đã nộp bài thành công»** chỉ để UI trông khả dụng.

## 22. Độ trễ, thời gian chờ và hiệu năng trong các mô hình

### 22.1. Một mô hình thời gian đơn giản

Giả sử read local cache mất `L_local`, còn một thao tác cần xác nhận bởi remote quorum mất `L_quorum` trong điều kiện bình thường. Có thể có:

\[
L_{\text{local}} < L_{\text{quorum}}
\]

trong một môi trường cụ thể, nhưng đây **không phải bất đẳng thức phổ quát**. Một cache miss lớn, endpoint xa hoặc contention có thể làm kết quả thực tế đảo ngược.

### 22.2. Tail latency quan trọng

Khi một request phải chờ **nhiều replica/phản hồi**, độ trễ p95/p99 có thể chịu ảnh hưởng của node chậm, retransmission và timeout. Batching và quorum chọn lựa có thể làm giảm một phần chi phí, nhưng cũng có thể tăng staleness hoặc làm thay đổi phạm vi rủi ro.

### 22.3. Backpressure và availability

Nhận vô hạn write vào hàng đợi local để «luôn phản hồi OK» có thể làm **backlog vượt bộ nhớ/đĩa**, cuối cùng mất dữ liệu hoặc dịch vụ ngừng phản hồi. Một chiến lược eventual cần:

- Queue hữu hạn hoặc hạn mức lưu.
- Theo dõi tuổi cập nhật chưa truyền.
- Retry/backoff và phân biệt lỗi vĩnh viễn.
- Cảnh báo khi chạm giới hạn.
- Chính sách về những request **không thể nhận thêm**.

Đảm bảo một service vẫn phản hồi không thể đạt bằng cách che giấu vô hạn các cập nhật chưa đồng bộ.

### 22.4. Replication lag là biến vận hành, không phải định luật cố định

Thời gian replica bắt kịp phụ thuộc thông lượng ghi, băng thông, latency mạng, cách apply log, contention, I/O, kích thước bản ghi và sự cố. Khi write rate vượt apply rate lâu dài, **lag có thể tăng không giới hạn** cho tới khi giảm tải/khôi phục.

### 22.5. Chi phí phối hợp phải đối chiếu với giá trị sản phẩm

Đối với **điểm thi chính thức**, chi phí đọc/ghi được xác nhận mạnh có thể hợp lý. Với **tổng lượt xem trong 30 phút**, trả một số liệu gần đúng và cập nhật theo lô có thể hợp lý hơn. Chọn mô hình theo **rủi ro của dữ liệu sai/cũ**, không theo danh xưng công nghệ.

## 23. Ghi đồng thời và xung đột không phải là replication lag

Một trường hợp **lag**:

```text
A nhận W1=70; B vẫn 60.
B nhận W1; cả A và B thành 70.
```

Một trường hợp **conflict**:

```text
A và B bị partition, cùng bắt đầu từ 60.
A nhận W1=70 của điện thoại.
B nhận W2=65 của laptop.
Hai ghi không biết nhau.
Sau khi nối lại: cần chính sách xử lý W1 và W2.
```

Nếu chỉ «đợi replication», hai phiên bản có thể vẫn **không có một kết quả đúng duy nhất** theo nghiệp vụ. Phải xác định **hợp đồng hòa giải xung đột**.

### 23.1. Last-write-wins (LWW)

Hệ thống có thể chọn bản ghi có version/timestamp «lớn nhất» theo quy tắc. Ưu điểm: dễ tự động đạt một giá trị chung nếu tất cả bên áp dụng cùng quy tắc. Nhược điểm:

- Một cập nhật đồng thời có thể bị **bỏ mất**.
- Đồng hồ vật lý lệch có thể tạo lựa chọn bất ngờ.
- «Ghi sau» theo timestamp không nhất thiết là **ý định nghiệp vụ quan trọng hơn**.

### 23.2. Optimistic concurrency control

Một API có thể yêu cầu client gửi `expected_version`:

```text
Client đọc version=41.
Client yêu cầu: update progress=70 IF version=41.
Server chỉ cho commit nếu version hiện tại vẫn là 41.
Nếu đã là 42 → từ chối có xung đột, trả trạng thái mới.
```

Cơ chế này giúp ngăn **lost update im lặng** khi hai client ghi đè cùng một đối tượng. Nó có thể triển khai qua transaction/compare-and-swap với những bảo đảm thích hợp, nhưng không tự giải quyết mọi xung đột semantic nếu người dùng muốn merge.

### 23.3. Version có thể không hoàn toàn có thứ tự

Trong multi-leader bất đồng bộ, hai cập nhật đồng thời có thể có **version vector không so sánh được**. Một số version dạng số tăng đơn giản trên từng replica không đủ để quyết định cập nhật nào mới hơn theo quan hệ nhân quả.

### 23.4. Merge theo ý nghĩa nghiệp vụ

Nếu hai thiết bị **đánh dấu hoàn thành hai bài khác nhau**, một chính sách thích hợp có thể là **hợp nhất tập ID bài đã hoàn thành**, thay vì chọn toàn bộ bản trạng thái từ một thiết bị và làm mất cập nhật bên kia.

Nhưng nếu người học **bỏ đánh dấu một bài đã hoàn thành**, phép hợp tập thuần túy có thể **không thể biểu diễn thao tác xóa**. Thiết kế dữ liệu phải biết trạng thái có **đơn điệu** hay không và các sự kiện hủy/sửa có ý nghĩa gì.

## 24. CRDT: giải xung đột nhờ cấu trúc dữ liệu có quy tắc merge

**Conflict-free Replicated Data Types (CRDTs)** là họ cấu trúc dữ liệu/giao thức được thiết kế để các bản sao có thể **hội tụ dưới những giả định thích hợp** khi nhận cập nhật theo nhiều thứ tự hoặc merge trạng thái.

### 24.1. Ba tính chất merge hữu ích

Trong nhiều **state-based CRDT**, phép merge trên trạng thái được thiết kế:

- **Commutative:** `merge(a,b) = merge(b,a)`.
- **Associative:** `merge(merge(a,b),c) = merge(a,merge(b,c))`.
- **Idempotent:** `merge(a,a) = a`.

Những tính chất này giúp một trạng thái được truyền **trùng, đảo thứ tự hoặc nhóm lại** mà vẫn đạt cùng kết quả merge theo cấu trúc đó.

### 24.2. Ví dụ G-counter: chỉ tăng

Giả sử 3 replica A, B, C; mỗi replica giữ một vector số lượt tăng:

```text
Ban đầu:   [0,0,0]
A tăng 2:  [2,0,0]
B tăng 3:  [0,3,0]

Merge theo max từng thành phần:
            [max(2,0),max(0,3),max(0,0)]
          = [2,3,0]
Giá trị tổng = 2+3+0 = 5.
```

### 24.3. Python minh họa merge G-counter

```python
from typing import Sequence


def merge_gcounter(left: Sequence[int], right: Sequence[int]) -> tuple[int, ...]:
    if len(left) != len(right):
        raise ValueError("Các replica phải thống nhất số thành phần")
    if any(x < 0 for x in left) or any(x < 0 for x in right):
        raise ValueError("Bộ đếm G-counter không âm")
    return tuple(max(a, b) for a, b in zip(left, right))


def value(counter: Sequence[int]) -> int:
    return sum(counter)


a = (2, 0, 0)
b = (0, 3, 0)
merged = merge_gcounter(a, b)
print(merged, value(merged))  # (2, 3, 0) 5
```

Ví dụ chỉ mô tả **merge trạng thái đã có**. Trong G-counter thực, mỗi thành phần được một replica được chỉ định tăng theo quy tắc, và việc quản lý membership/identity cũng cần hợp đồng; không cho nhiều replica tùy ý thay một thành phần như một counter toàn cục chung.

### 24.4. G-counter không có thao tác giảm

Muốn đếm sự kiện có hoàn tác/giảm, có thể nghiên cứu **PN-counter**, thường kết hợp hai G-counter (tăng và giảm) theo mô hình được hỗ trợ. Nhưng không phải mọi bài toán điểm số có thể an toàn bằng phép cộng/trừ tự do: còn các ràng buộc như **không âm, tối đa, quyền thay đổi**.

### 24.5. Set CRDT và xóa phần tử

Với tập ID bài hoàn thành, một mô hình **grow-only set** có thể merge bằng phép hợp khi chỉ có **thêm**. Nếu cần **bỏ hoàn thành**, cần kiểu cấu trúc hỗ trợ remove với quy tắc rõ (ví dụ những biến thể observed-remove set hoặc add-wins/remove-wins).

Các quy tắc khác nhau có thể cho **kết quả khác nhau khi add và remove xảy ra đồng thời**. Không có «CRDT set» duy nhất luôn đúng mọi nghiệp vụ.

### 24.6. CRDT không tự bảo đảm invariant xuyên nhiều đối tượng

Một G-counter hội tụ không chứng minh một giao dịch «chỉ còn đúng 1 suất thi cuối cùng» an toàn trước hai người ghi danh đồng thời ở hai replica. Ràng buộc **số lượng tối đa, tính duy nhất, ngân sách hữu hạn** có thể đòi hỏi phối hợp hoặc mô hình phân quyền/quota được thiết kế cẩn thận.

### 24.7. Khi nào CRDT có lợi?

CRDT hữu ích khi:

- Cần ghi/tiến triển cục bộ trong môi trường có thể mất kết nối.
- Dữ liệu có **phép merge đúng ngữ nghĩa**.
- Có thể chấp nhận độ trễ trước khi mọi nơi thấy cập nhật.
- Khả năng hội tụ sau đồng bộ quan trọng hơn thứ tự toàn cục ngay lập tức.

Chúng không phải lý do bỏ qua **xác thực, phân quyền, kiểm soát kích thước metadata, giới hạn bộ nhớ hoặc xử lý các side effect ngoài trạng thái CRDT**.

## 25. Nhất quán từng key khác giao dịch nhiều key

Một yêu cầu của nền tảng học tập có thể sửa đồng thời:

```text
submission.status = "GRADED"
submission.points = 9
course_progress.completed_count = 5
course_progress.percentage = 100
notification_event = "RESULT_READY"
```

Những trường này có thể nằm ở **nhiều hàng, bảng, key hoặc service**. Một hợp đồng **linearizable read/write cho từng key** không tự bảo đảm người đọc thấy **toàn bộ các cập nhật như một khối nguyên tử**.

### 25.1. Atomicity và isolation

- **Atomicity của transaction:** một tập thao tác được commit toàn bộ hoặc không commit theo hợp đồng.
- **Isolation:** quy định kết quả có thể quan sát từ các transaction đồng thời.
- **Linearizability:** quy định thứ tự quan sát các thao tác có tương quan với thời gian thực.

Nếu hệ thống có **strict serializability** cho transaction, lịch sử transaction được giải thích như một thứ tự tuần tự hợp lệ **tôn trọng thứ tự thời gian thực của các transaction không chồng lấn**.

### 25.2. Serializability chưa chắc có thời gian thực

**Serializability** đảm bảo các transaction có thể được sắp thành **một lịch tuần tự tương đương** theo mô hình, nhưng riêng nó **không buộc thứ tự đó trùng với mọi quan hệ thời gian thực** giữa các transaction trên các client.

**Strict serializability** thêm ràng buộc thời gian thực tương tự linearizability cho cấp transaction.

### 25.3. Snapshot isolation khác serializability

Một số DBMS hỗ trợ **snapshot isolation** để transaction đọc từ một snapshot nhất quán và có quy tắc xử lý xung đột ghi. Tuy vậy, snapshot isolation **không đồng nghĩa serializability trong mọi trường hợp**.

Một ví dụ là **write skew**: hai transaction cùng đọc một điều kiện chung, rồi ghi **hai hàng khác nhau** sao cho trạng thái cuối vi phạm một invariant xuyên hàng.

### 25.4. Ví dụ write skew

Một hệ thống có hai người trực coi thi A và B; yêu cầu nghiệp vụ là **luôn còn ít nhất một người trực**:

```text
Ban đầu: A.on_duty=true, B.on_duty=true

T1 đọc: đang có A và B → cho A nghỉ.
T2 đọc: đang có A và B → cho B nghỉ.

T1 ghi A.on_duty=false.
T2 ghi B.on_duty=false.

Cuối cùng: cả A và B đều nghỉ → invariant bị phá.
```

Hai transaction ghi **hai hàng khác nhau**, nên một số chiến lược phát hiện ghi-ghi đơn giản có thể không bắt được xung đột logic này. Muốn bảo vệ invariant cần **transaction isolation phù hợp, khóa/constraint/serialization logic** theo DBMS và thiết kế thực.

### 25.5. Phân biệt với nhất quán cuối cùng giữa replica

Một transaction có thể hoàn toàn đúng trên primary theo isolation của DB, nhưng một **read replica bất đồng bộ** trả snapshot cũ. Ngược lại, một hệ linearizable từng key có thể vẫn cần **giao dịch nhiều key** để bảo vệ invariant. Đó là **hai trục thiết kế khác nhau**.

### 25.6. 2PC không phải consensus và cũng không phải 2PL

- **Two-phase commit (2PC):** giao thức phối hợp commit/abort nguyên tử giữa các participant theo mô hình tương ứng; một số thiết kế có thể bị chặn khi coordinator hỏng.
- **Two-phase locking (2PL):** giao thức quản lý **việc lấy và nhả khóa** để cung cấp những tính chất isolation theo quy tắc của nó.
- **Consensus:** giao thức thống nhất quyết định/thứ tự dưới mô hình lỗi xác định.

Tên đều có «two-phase» hoặc liên quan phối hợp nhưng **giải quyết vấn đề không đồng nhất**. Có thể dùng phối hợp giữa chúng, nhưng chỉ thêm 2PC không tự làm mọi transaction strict serializable và không tự giải quyết side effect ở hệ thống ngoài giao dịch.

## 26. Retry, ACK và «một lần» là ba hợp đồng khác nhau

Trong mạng, client có thể không biết chắc request đã được xử lý hay chưa khi response biến mất.

```text
Client: POST /submissions/sub-9381/finalize
    ↓
Server: commit thành công
    ↓
Network: mất response
    ↓
Client: timeout; không biết kết quả
```

### 26.1. Tại sao retry có thể gây trùng?

Nếu retry tạo một lần «nộp bài» mới hoặc cộng số điểm thêm lần nữa, hệ thống sẽ sai nghiệp vụ dù dữ liệu của mỗi lần ghi được nhất quán mạnh.

### 26.2. Idempotency key

Một API có thể nhận:

```json
{
  "idempotency_key": "submit-9381-unique-request",
  "submission_id": "sub-9381",
  "action": "finalize"
}
```

Trong phạm vi giao dịch, server lưu một bản ghi xác nhận key đã được xử lý, kiểm tra nếu key xuất hiện lại, và trả kết quả phù hợp thay vì lặp side effect.

**Idempotency còn cần chính sách**: khóa tồn tại bao lâu, ai được phép dùng, việc cùng khóa nhưng payload khác có bị từ chối, và liệu tất cả side effect đã được bảo vệ cùng transaction hay chưa.

### 26.3. At-most-once, at-least-once và exactly-once

| Cách mô tả | Hệ quả trong một phạm vi cụ thể | Điều cần cảnh giác |
| --- | --- | --- |
| At-most-once | Có thể mất thực hiện nếu không retry | Không phù hợp cho công việc bắt buộc hoàn tất |
| At-least-once | Có thể giao lại để tránh mất theo cơ chế | Consumer cần chống xử lý trùng |
| Exactly-once | Một bảo đảm theo phạm vi và điều kiện hệ thống xác định | Không tự bảo đảm mọi side effect ở DB/email ngoài hệ giao dịch chỉ xảy ra một lần |

**Delivery guarantee** của message broker và **consistency guarantee** của database là hai hợp đồng khác nhau. Cần xem phần giao nhau khi message đến, DB commit, ACK và worker crash.

### 26.4. Transactional outbox

Nếu DB cần vừa ghi điểm vừa phát sự kiện «đã chấm», có thể ghi **kết quả và outbox event trong cùng transaction**, rồi một publisher gửi event từ outbox. Nó giúp tránh mất **ý định phát sự kiện** sau commit, nhưng publisher có thể gửi trùng trước khi đánh dấu đã gửi; consumer vẫn cần idempotency.

### 26.5. Version và idempotency không thay thế nhau

- **Version precondition** giúp phát hiện client đang dựa trên trạng thái cũ và ngăn ghi đè ngoài ý muốn.
- **Idempotency key** giúp nhận ra **cùng một request nghiệp vụ được gửi lại**.

Một hệ thống nộp bài có thể cần **cả hai**.

## 27. Mô hình dữ liệu ảnh hưởng tới khả năng merge

Thiết kế nên bắt đầu từ **ý nghĩa nghiệp vụ của cập nhật**, không phải chọn LWW rồi cố gắng diễn giải mọi mất dữ liệu là hợp lệ.

### 27.1. Ghi đè toàn bộ snapshot

```json
{
  "student_id": 1,
  "completed_lessons": [101, 102]
}
```

Nếu laptop đọc snapshot cũ có `[101]` rồi ghi đè toàn bộ list sau khi điện thoại thêm 102, nó có thể **làm mất 102**. Đây là nguy cơ lost update nếu không có version/merge.

### 27.2. Gửi thao tác có ý nghĩa

Thay vì gửi «đây là toàn bộ danh sách», client có thể gửi:

```json
{
  "request_id": "evt-9381",
  "operation": "mark_lesson_completed",
  "lesson_id": 102
}
```

Nếu hoàn thành bài là **sự kiện đơn điệu chỉ thêm**, server có thể triển khai tập các ID hoàn thành và loại trùng theo `request_id`/khóa logic. Điều này **không tự đủ** nếu học viên có quyền bỏ hoàn thành hoặc nếu hoàn thành phụ thuộc trạng thái kiểm tra điểm.

### 27.3. State vs event

- **State:** «tiến độ hiện là 70%».
- **Event:** «bài 102 được đánh dấu hoàn thành tại version/timestamp X».

Một event log có thể giúp tái tạo derived state, audit và phân phối bất đồng bộ; nhưng **log tồn tại không tự bảo đảm mọi consumer đồng bộ ngay**, và việc phát trùng/lệch thứ tự cần xử lý.

### 27.4. Thứ tự nghiệp vụ

```text
SUBMITTED → GRADED → PUBLISHED
```

Nếu consumer thấy `PUBLISHED` trước `GRADED` trong mô hình không có thứ tự/nhân quả phù hợp, UI có thể hiển thị sai. Một cách thiết kế là mang `version/sequence`, bảo toàn order trong phạm vi đối tượng hoặc giữ trạng thái chờ cho tới khi các dependency cần thiết đã có.

### 27.5. Event sourcing không tự giải quyết mọi xung đột

Nếu hai nơi sinh sự kiện thay đổi cùng đối tượng trong partition, vẫn cần **quy tắc chọn thứ tự hợp lệ, tính idempotent và giải quyết những sự kiện cạnh tranh**. Log của mỗi nơi không tự trở thành một total order đáng tin cho cả hệ thống.

## 28. Thiết kế hai vùng: nơi nào phục vụ ghi và đọc?

Giả sử nền tảng có khu vực **A** và **B**. Ta so sánh ba chiến lược khái niệm.

### 28.1. Chiến lược 1 — Ghi và đọc nhất quán qua một nguồn có thẩm quyền

```text
Client A ─────┐
              ├──► API/transaction nguồn chính ──► DB/log có hợp đồng mạnh
Client B ─────┘
```

Ưu điểm: dễ giải thích nơi chấp nhận và sắp thứ tự ghi. Đánh đổi: người dùng xa có thể chịu **latency cao**, cần thiết kế failover và khả dụng của nguồn.

Nếu API cho phép đọc từ cache/replica riêng, phải **giữ hợp đồng freshness** như đã phân tích.

### 28.2. Chiến lược 2 — Multi-region asynchronous replication

```text
Client vùng A → API A → Replica A ─────┐
                                      │ đồng bộ bất đồng bộ/merge
Client vùng B → API B → Replica B ─────┘
```

Ưu điểm: nhận request gần người dùng, có thể tiếp tục công việc cục bộ trong một số partition. Đánh đổi: **xung đột, lag, stale read và logic merge** phức tạp hơn.

Không nên tuyên bố mọi thao tác đã commit **toàn cục** nếu thực tế mới chỉ lưu local.

### 28.3. Chiến lược 3 — Tách dữ liệu theo yêu cầu

Một kiến trúc thường hợp lý:

```mermaid
flowchart LR
    UI["Web/Mobile client"] --> API["API có auth và idempotency"]
    API --> C["Store có strong transaction: nộp bài, điểm, quyền"]
    C --> O["Outbox / event stream"]
    O --> V["Derived views: progress, thông báo, dashboard"]
    API --> V
    V --> CDN["Cache cho nội dung/metric phù hợp"]
```

Trong chiến lược này:

- **Dữ liệu quyết định quan trọng** dùng nguồn có bảo đảm mạnh phù hợp.
- **Derived views** chấp nhận độ trễ được công bố.
- Những read cần bảo đảm `min_version` có đường đến nguồn đủ mới.
- Hệ thống ghi rõ khi nào trạng thái UI là **local pending**, **committed** hay **derived/stale**.

### 28.4. Một nghiệp vụ có thể dùng nhiều mức nhất quán

Không nhất thiết phải «chọn strong cho cả công ty» hoặc «chọn eventual cho mọi thứ». Cần xét **mỗi dữ liệu, thao tác và đường quan sát** với rủi ro cụ thể.

### 28.5. Mô hình giao dịch và quyền không thể bỏ qua

Một thiết kế eventual cho dashboard không có nghĩa API được phép trả điểm của học viên khác vì cache key dùng sai tenant. **Authorization và data isolation** phải được thực thi ở nơi có dữ liệu/quyết định đúng, không chỉ theo tốc độ đồng bộ.

## 29. Case study A — Điểm chấm đã công bố nhưng có hai giá trị

**Tình huống:** giáo viên chấm bài được 9 điểm trên primary database. Một học viên mở trang kết quả ở vùng khác và thấy 7 điểm, sau đó refresh thì thấy 9.

### 29.1. Những câu hỏi chẩn đoán

1. API trả **ACK commit** cho thao tác chỉnh điểm lúc nào?
2. Lần đọc 7 điểm bắt đầu **trước hay sau** lần commit?
3. Đường đọc đi qua read replica/cache/materialized view nào?
4. Có **một lần sửa điểm khác** hợp lệ xen giữa hay không?
5. Version 7 điểm và 9 điểm là gì?
6. Trang có hứa hiển thị **điểm chính thức đã công bố mới nhất** hay chỉ snapshot trễ?

### 29.2. Nếu hợp đồng là linearizable read

Nếu ghi 9 đã hoàn tất trước khi đọc 7 bắt đầu, không có ghi khác và toàn endpoint được quảng bá linearizable, thì **đọc 7 là vi phạm hợp đồng** theo mô hình đơn giản. Cần sửa đường đọc, không chỉ yêu cầu người học «refresh thêm vài lần».

### 29.3. Nếu hợp đồng là derived view eventual

Nếu trang được thiết kế là một bảng thống kê chậm vài giây, đọc 7 có thể phù hợp hợp đồng **nếu người dùng biết dữ liệu có độ trễ**. Nhưng khi đó không nên gọi con số ấy là **điểm chính thức dùng để xét đậu/rớt ngay tại thời điểm quyết định** nếu nghiệp vụ yêu cầu dữ liệu mới.

### 29.4. Cách thiết kế

- Quyết định công bố điểm theo transaction.
- Gắn `grade_version` hoặc `published_at` có nghĩa rõ.
- Đọc điểm quyết định từ nguồn có bảo đảm đủ mạnh.
- Cập nhật cache/event-derived views theo version.
- Cung cấp dấu «số liệu cập nhật lúc...» cho báo cáo không thời gian thực.

## 30. Case study B — Học offline và đồng bộ sau

**Tình huống:** học viên làm bài trên hai thiết bị khi mạng không ổn định. Điện thoại đánh dấu bài 101 hoàn thành; laptop đánh dấu bài 102 hoàn thành khi đang offline.

### 30.1. Cách làm dễ gây mất dữ liệu

Mỗi thiết bị lưu toàn bộ list:

```text
Điện thoại: [101]
Laptop:     [102]
Khi kết nối lại, LWW chọn list điện thoại → mất 102.
```

### 30.2. Nếu thao tác chỉ thêm hoàn thành

Có thể biểu diễn sự kiện:

```text
mark_completed(student=1, lesson=101, request=a)
mark_completed(student=1, lesson=102, request=b)
```

Sau đồng bộ, tập kết quả là **{101,102}** nếu các sự kiện hợp lệ, được xử lý đầy đủ và merge theo phép hợp/idempotency đúng.

### 30.3. Nếu cho phép bỏ hoàn thành hoặc sửa điểm

Phép hợp tập không đủ vì nó không biểu diễn ý định **remove**. Cần chọn:

- Quy tắc ưu tiên remove/add khi concurrent.
- Version precondition và thông báo conflict cho người dùng.
- Cấu trúc dữ liệu có phép merge phù hợp.
- Quyền của server làm nguồn quyết định cuối cho những trạng thái cần xác nhận.

### 30.4. Trải nghiệm cần minh bạch

Một giao diện offline nên ghi:

```text
✓ Đã lưu trên thiết bị
↻ Chờ đồng bộ (2 thay đổi)
✓ Đã đồng bộ với tài khoản lúc 10:24
! Có xung đột ở bài 102, cần chọn phiên bản
```

Các mốc trên chỉ mang tính ví dụ. Không nên dùng một biểu tượng ✓ chung cho cả **local pending** và **server committed** nếu điều đó làm người dùng hiểu sai việc nộp bài trước hạn.

## 31. Case study C — Bảng xếp hạng và bộ đếm lượt xem

**Tình huống:** nền tảng hiển thị «2.480 lượt xem» ở trang bài học, nhưng một hệ thống phân tích đã ghi nhận 2.520 event.

### 31.1. Điều đó có tự là lỗi không?

Chưa chắc. Một bảng thống kê có thể chỉ cập nhật theo lô mỗi phút. Cần hỏi:

- Bộ đếm có tính **mọi event** hay chỉ event hợp lệ sau khi chống trùng?
- Event đã được ingest/ACK ở đâu?
- Có replica/consumer nào đang lag?
- Trang công bố **snapshot time** không?
- Có một thao tác đọc cần giá trị tuyệt đối mới nhất để quyết định quyền/điểm không?

### 31.2. Derived metric và nguồn sự thật

Một event store có thể là nguồn sự kiện; dashboard là **derived view**. Chúng có thể có độ trễ khác nhau mà vẫn **đúng với hợp đồng đã công bố**, nhưng cần giám sát lag và sai lệch.

### 31.3. Counter dưới retry

Nếu event xem bài được giao lại, một consumer cộng 1 lần nữa có thể đếm trùng. **Eventual consistency không giải quyết duplicate delivery**. Cần dedup theo event ID, hoặc dùng mô hình counter/sự kiện có semantics đáp ứng KPI.

### 31.4. UX thích hợp

Một bảng xếp hạng nên hiển thị rõ **được cập nhật lúc nào**, có thể gắn version/snapshot, và hạn chế tuyên bố «thứ hạng thời gian thực» nếu thực tế refresh theo lô.

## 32. Chẩn đoán số liệu không khớp giữa các vùng

Không nên bắt đầu bằng câu «xóa cache» khi chưa biết hệ thống đang ở mô hình nào.

### 32.1. Thu thập một cặp lịch sử có thể đối chiếu

Mỗi lần đọc/ghi quan trọng nên có:

```json
{
  "request_id": "req-9381",
  "object_id": "student-1/progress",
  "operation": "read",
  "region": "B",
  "returned_version": 41,
  "required_min_version": 42,
  "timestamp": "2026-11-29T10:24:00Z"
}
```

Đây chỉ là **dạng log đề xuất**, cần tránh ghi thông tin học viên/PII không cần thiết hoặc công bố log ngoài quyền. Một timestamp server đơn lẻ không tự tạo quan hệ thời gian thực chính xác nếu các đồng hồ lệch.

### 32.2. Xác định write đã commit hay chưa

- Client đã nhận loại ACK nào?
- Có ID giao dịch/log index hoặc version?
- Primary/leader biết trạng thái nào?
- Replica nào đã apply cập nhật?
- Có transaction rollback hoặc failover?

### 32.3. Lần theo read path

```text
Client → browser cache → CDN → API → cache → replica → primary
```

Xác định **điểm đầu tiên trả version thấp hơn mốc yêu cầu**. Một hệ thống có primary version 42 nhưng Redis cache version 41 không phải lỗi của cùng một loại với write bị mất ở leader.

### 32.4. Phân biệt bốn tình huống

| Triệu chứng | Gợi ý nguyên nhân | Bằng chứng cần |
| --- | --- | --- |
| A 42, B 41 rồi sau thành 42 | Replication lag | Apply position/lag và trạng thái queue |
| A 42, B 43 với ghi đồng thời | Conflict/version order | Lịch ghi, vector/epoch, merge policy |
| Write đã ACK, failover về 41 | Lost acknowledged write hoặc contract ACK không như tưởng | Commit index/election/persistence |
| DB 42, UI vẫn 41 | Cache/derived view/client stale | Cache key/version/TTL, response headers |

### 32.5. Đừng xóa bằng chứng khi xử lý sự cố

Restart mọi node hoặc flush mọi cache ngay có thể làm mất **log replication, trạng thái phiên bản và hàng đợi chưa áp dụng**. Nếu an toàn và được phép, nên ghi lại snapshot các chỉ số cần thiết trước khi can thiệp; đồng thời ưu tiên bảo vệ dữ liệu và khôi phục dịch vụ.

## 33. Quan sát và đo độ cũ dữ liệu

Chỉ ghi «request thành công 99,9%» là chưa đủ để biết người dùng đã thấy gì. Một hệ thống eventually consistent có thể có tỷ lệ HTTP 200 rất cao nhưng thường xuyên phục vụ **bản sao quá cũ**.

### 33.1. Những chỉ số quan trọng

| Chỉ số | Ý nghĩa | Cần phân đoạn theo |
| --- | --- | --- |
| `write_ack_latency_ms` | Thời gian một write được xác nhận theo hợp đồng | Loại ghi, vùng, consistency level |
| `read_latency_ms` | Thời gian trả read | Nguồn đọc, region, key/endpoint |
| `replica_apply_lag_ms` | Độ trễ apply dữ liệu so với nguồn được định nghĩa | Replica, partition/shard |
| `replication_queue_depth` | Số cập nhật tồn đọng | Node, link, loại dữ liệu |
| `oldest_unapplied_age_ms` | Tuổi cập nhật chưa áp dụng cũ nhất | Region và hàng đợi |
| `read_version_gap` | Khoảng version giữa dữ liệu đọc và mốc tham chiếu | Key/partition và consistency level |
| `ryw_violation_count` | Số lần đọc dưới mốc phiên đã cam kết, nếu hợp đồng RYW áp dụng | Client/session, endpoint |
| `monotonic_read_regression` | Phiên đã thấy version mới rồi nhận bản cũ | Session, chuyển vùng, cache |
| `conflict_rate` | Tần suất hai ghi cạnh tranh cần hòa giải | Object type, region |
| `failed_min_version_reads` | Lần đọc không đủ mới và phải chờ/điều hướng/trả lỗi | Region, deadline |
| `cache_stale_hit_ratio` | Tỷ lệ cache trả bản cũ theo tiêu chí đã xác định | Cache layer, TTL |
| `commit_to_visible_ms` | Từ commit tới lúc một màn hình/nhóm replica có thể thấy | View, region, SLO |

### 33.2. Đo đúng định nghĩa version gap

Với **một shard có log index tăng đơn điệu**, một metric có thể là:

\[
\operatorname{version\_gap} =
\operatorname{committed\_index} -
\operatorname{applied\_index}.
\]

Nếu replica có applied index 41 và source đã commit 44, gap là 3 **log entries**. Nó **không có nghĩa** dữ liệu cũ đúng 3 giây hoặc 3 thao tác cùng một key, vì log còn có thể chứa nhiều object và entry có chi phí khác nhau.

### 33.3. Không dựa duy nhất vào wall clock

Đo thời gian từ các timestamp trên hai máy đòi hỏi xem **đồng bộ đồng hồ, nguồn thời gian, độ lệch và cách sinh timestamp**. Một lag âm do clock skew không chứng minh replica đến từ tương lai.

Nếu hệ thống có **log position/version/watermark**, chúng thường hữu ích để đo mức tiến triển theo thứ tự logic. Khi cần thời gian tuyệt đối, phải ghi rõ giả định về đồng hồ.

### 33.4. Phân phối quan trọng hơn trung bình

Một replication lag trung bình 200 ms có thể che một replica bị kẹt 20 phút. Hãy xem p95/p99, max, **age của cập nhật tồn lâu nhất**, tỷ lệ vi phạm freshness SLO và phân bố theo region.

### 33.5. Các loại dashboard nên hiển thị freshness

Ví dụ:

```text
Điểm chính thức:        version 42 (đã commit)
Thống kê theo khóa:     snapshot lúc 10:24 UTC
Số lượt xem gần đúng:   tổng hợp tới event offset 93810
Trạng thái đồng bộ:     replica vùng B còn chậm 3 phiên bản
```

Không nhất thiết lộ **offset nội bộ** cho người dùng phổ thông; có thể chuyển thành ngôn ngữ như **«Cập nhật đến 10:24»** hoặc **«Đang đồng bộ»**. Nhưng nội bộ vận hành cần có metadata đủ để điều tra.

## 34. Kiểm thử nhất quán bằng lịch sử và lỗi có kiểm soát

Để kiểm tra linearizability, không đủ chạy một request ghi rồi một request đọc **trên cùng một node khi mạng bình thường**. Cần xét lịch sử xen kẽ từ nhiều client, nhiều node và những đường lỗi.

### 34.1. Lưu lịch sử thao tác

Một test harness có thể thu:

```json
[
  {
    "client": "A",
    "op": "write",
    "value": 70,
    "invoke_monotonic_ns": 100,
    "complete_monotonic_ns": 200,
    "result": "OK"
  },
  {
    "client": "B",
    "op": "read",
    "invoke_monotonic_ns": 250,
    "complete_monotonic_ns": 300,
    "result": 60
  }
]
```

Trong một mô phỏng có **cùng trục thời gian quan sát đáng tin cậy**, history này là bằng chứng **không linearizable** cho thanh ghi ban đầu 60, write 70 duy nhất đã hoàn tất trước read.

Trong hệ đo từ **đồng hồ khác nhau**, cần một cách xác định quan hệ thời gian thực đáng tin hơn là so sánh trực tiếp số nanosecond cục bộ: ví dụ harness điều phối/ghi nhận các request hoàn tất trước khi phát request kế tiếp.

### 34.2. Linearizability checker

Một checker có thể thử tìm một **thứ tự tuần tự** phù hợp với:

- Thứ tự thực của các thao tác không chồng lấn.
- Đặc tả thanh ghi/counter/queue được kiểm tra.
- Giá trị của các lần đọc đã hoàn tất.

Nếu **không tồn tại** thứ tự như vậy, history vi phạm mô hình đối tượng. Với thao tác **timeout hoặc không rõ có commit hay không**, bộ kiểm tra phải xử lý lịch sử chưa hoàn tất theo mô hình phù hợp, không tùy tiện xem mọi timeout là «không ghi».

### 34.3. Kiểm thử eventual consistency

Một thử nghiệm có kiểm soát:

1. Tạo nhiều replica với dữ liệu ban đầu.
2. Chặn liên lạc giữa hai nhóm trong một khoảng.
3. Tạo những cập nhật hợp lệ theo mô hình.
4. Khôi phục liên lạc và **ngừng tạo cập nhật mới**.
5. Quan sát các replica có hội tụ không, hội tụ tới trạng thái nào và sau bao lâu.
6. Kiểm tra xung đột concurrent được xử lý **đúng theo rule**, không chỉ mọi bản sao có cùng byte.

Một lần hội tụ thành công **chưa chứng minh** hệ thống luôn hội tụ trong mọi schedule và loại lỗi.

### 34.4. Kiểm thử session guarantees

**RYW:**

```text
Client A write v42 → ACK
Client A read qua vùng khác với min_version=42
Kỳ vọng: trả v42 hoặc version sau hợp lệ; nếu không thể, phản hồi theo hợp đồng.
```

**Monotonic reads:**

```text
Client B đọc version 42.
Đổi đường đọc sang cache/region có version 41.
Kỳ vọng: không hiển thị 41 như một dữ liệu mới của cùng phiên.
```

**Monotonic writes:**

```text
Một phiên gửi W1 rồi W2 với version phụ thuộc.
Kiểm tra hệ thống không áp W1 làm ghi đè W2 ngoài hợp đồng.
```

### 34.5. Fault injection cần phạm vi an toàn

Các lỗi nên mô phỏng trong môi trường thử nghiệm được kiểm soát:

- Tăng độ trễ hoặc mất gói giữa replica.
- Ngắt kết nối một leader khỏi quorum.
- Restart một follower trước và sau khi apply log.
- Mất response sau khi server commit.
- Hai client gửi ghi đồng thời trong partition.
- Cache giữ bản cũ khi write vừa commit.
- Một consumer event bị chậm nhiều phút.

Không triển khai thử nghiệm gây phân vùng hoặc chặn quorum trực tiếp trên production nếu không có quy trình và thẩm quyền thích hợp.

### 34.6. Model-based testing

Một mô hình trạng thái đơn giản của đối tượng có thể giúp sinh các lịch thao tác và kiểm tra:

```text
State: value, version
Write(expected_version, new_value):
    nếu version đúng: commit version+1
    nếu sai: conflict
Read(min_version):
    trả một state phù hợp hoặc trạng thái chưa đáp ứng freshness
```

Điều quan trọng là mô hình phải định nghĩa **kết quả hợp lệ** của timeout, concurrency và conflict, chứ không chỉ viết «request trả HTTP 200».

## 35. Ví dụ Python: mô phỏng stale read và bảo vệ version

Đoạn mã sau **không tạo hệ phân tán thật**. Nó mô phỏng hai replica trong một tiến trình để minh họa **sự khác nhau giữa bản ghi đã commit ở một nơi và khả năng đọc ở nơi khác**. Nó có thể chạy như một file Python độc lập, không cần mạng.

```python
from dataclasses import dataclass


@dataclass
class Replica:
    name: str
    version: int
    progress: int

    def read(self) -> tuple[int, int]:
        return self.version, self.progress

    def apply_snapshot(self, version: int, progress: int) -> None:
        if version >= self.version:
            self.version = version
            self.progress = progress


primary = Replica(name="A", version=41, progress=60)
secondary = Replica(name="B", version=41, progress=60)

# Giả sử thao tác này đã đáp ứng hợp đồng commit của A.
primary.apply_snapshot(version=42, progress=70)
ack_version = primary.version
print("Write ACK version:", ack_version)

# Đọc từ replica B chưa được cập nhật.
print("Stale read:", secondary.read())  # (41, 60)

# Một API yêu cầu version tối thiểu phải kiểm tra trước khi trả.
def read_at_least(replica: Replica, min_version: int):
    if replica.version < min_version:
        return None  # Cần chờ, chuyển nguồn đọc hoặc trả lỗi có nghĩa.
    return replica.read()


print(read_at_least(secondary, ack_version))  # None

# Đồng bộ giả lập sau khi có liên lạc.
secondary.apply_snapshot(*primary.read())
print(read_at_least(secondary, ack_version))  # (42, 70)
```

### 35.1. Bài học từ mô phỏng

- **ACK ở A** không đồng nghĩa B đã cập nhật.
- **Read B** có thể trả version 41 nếu endpoint cho phép stale read.
- **Min version check** ngăn endpoint âm thầm coi 41 là một response đáp ứng yêu cầu version 42.
- Sau đồng bộ, B có thể phục vụ version 42.

### 35.2. Điều mô phỏng không chứng minh

Ví dụ **không có network partition thật, crash, ghi đồng thời, transaction, leader election, consensus, durability hoặc giải quyết xung đột**. Nó không phải một triển khai linearizable database. `apply_snapshot` với phép `version >= self.version` cũng chưa xử lý đúng những version bằng nhau nhưng nội dung khác nhau hoặc version không so sánh được trong multi-leader.

### 35.3. Vì sao mô hình giản lược vẫn hữu ích?

Nó cho thấy cốt lõi của **hợp đồng quan sát** có thể diễn đạt bằng một bất biến nhỏ:

\[
\operatorname{returned\_version} \geq
\operatorname{required\_min\_version}
\]

Đây chỉ có ý nghĩa khi hai version được định nghĩa trong **cùng thứ tự có thể so sánh**. Với dữ liệu nhiều partition hoặc causal version vector, cần một mô hình so sánh/chờ phức tạp hơn.

## 36. Bảng quyết định chọn mức nhất quán

Khi thiết kế một luồng dữ liệu, hãy trả lời các câu sau trước:

1. **Đối tượng gì?** Một key, một bản ghi, một giao dịch nhiều hàng hay một derived view?
2. **Ai quan sát?** Cùng phiên, nhiều thiết bị, người dùng khác, báo cáo quản trị?
3. **Stale có hại gì?** Chỉ hơi chậm hay làm quyết định nghiệp vụ/ủy quyền sai?
4. **Có ghi đồng thời?** Một leader hay nhiều thiết bị offline/multi-leader?
5. **Nếu partition?** Chờ/trả lỗi hay chấp nhận local pending và merge sau?
6. **Khi retry?** Có idempotency/version precondition không?
7. **Freshness cần bao nhiêu?** Không cũ hơn version đã thấy, hay SLO vài giây?
8. **Phạm vi transaction?** Invariant có nằm trên nhiều key/hệ thống không?

### 36.1. Ma trận lựa chọn minh họa

| Trường hợp | Bảo đảm tối thiểu nên cân nhắc | Dữ liệu/UX |
| --- | --- | --- |
| Nộp bài trước hạn | Commit bền, idempotent, mốc xác nhận rõ | ID biên nhận, trạng thái chưa chắc chắn khi timeout |
| Xem kết quả chấm chính thức | Đọc nguồn có bảo đảm mới phù hợp, transaction nhất quán | Version/thời điểm công bố |
| Thanh tiến độ ngay sau «Hoàn thành» | RYW và monotonic reads trong phiên | Không nhảy lùi do cache cũ |
| Đồng bộ hai thiết bị offline | Eventual + merge/conflict policy hợp lệ | Hàng đợi offline, trạng thái xung đột |
| Đếm lượt xem | Eventual/batch nếu nghiệp vụ cho phép | «Cập nhật định kỳ», chống trùng sự kiện |
| Dashboard quản trị | Snapshot có thời điểm, bounded staleness hoặc query mạnh theo nhu cầu | Timestamp/watermark rõ |
| Thu hồi quyền truy cập | Quyết định authorization đọc dữ liệu đủ mới | Không cho phép theo cache cũ vô điều kiện |
| Nội dung bài học tĩnh | Cache lâu theo version/hash | Bản cập nhật được gắn version |

### 36.2. Các lựa chọn không loại trừ lẫn nhau

Một hệ thống có thể dùng **strong transaction cho nguồn ghi**, **causal/session guarantees cho người dùng**, và **eventual analytics cho dashboard**. Điều quan trọng là **các tầng phải công bố trung thực sự khác biệt**, không lấy một chỉ số tổng hợp «nhất quán mạnh» áp cho mọi endpoint.

### 36.3. Chi phí tính theo rủi ro tổng thể

Mô hình mạnh có thể tăng chi phí phối hợp khi mất kết nối; mô hình eventual có thể giảm ràng buộc tức thời nhưng đẩy chi phí sang **conflict resolution, UI, observability và khôi phục**. Đánh giá tổng chi phí cần gồm cả lỗi dữ liệu ảnh hưởng người học, không chỉ throughput benchmark.

### 36.4. Thiết kế đường đọc quan trọng bằng hợp đồng

Ví dụ hợp đồng `GET /results/{submission_id}`:

```text
Nguồn dữ liệu: kết quả công bố đã commit.
Quyền: chỉ chủ bài nộp/người được phân quyền.
Freshness: không trả version thấp hơn version được cung cấp.
Timeout: sau deadline trả lỗi có thể thử lại, không âm thầm trả điểm cũ.
Response: submission_id, grade_version, published_at, score.
Đọc fallback: chỉ tới nguồn thỏa cùng hợp đồng.
```

Hợp đồng rõ như vậy giúp frontend, backend, cache và đội vận hành kiểm tra được **cùng một tiêu chí**, thay vì mỗi bên tự hiểu chữ «real-time».

## 37. Bài tập tự luyện kèm đáp án gợi ý

Mỗi bài dùng **mô hình đã nêu trong đề**, không mặc nhiên gán cùng bảo đảm cho mọi DBMS hoặc cache. Hãy tự giải thích thứ tự thời gian và phạm vi đối tượng trước khi xem đáp án.

### Bài 1 — Hai bản sao

Replica A đã áp dụng `progress=70` còn replica B vẫn giữ 60. Lần đọc từ B thấy 60 có tự chứng minh A đã mất dữ liệu không?

**Đáp án:** không. Có thể A đã nhận và B **chưa bắt kịp**. Phải kiểm tra tình trạng commit, replication lag và đường đọc.

### Bài 2 — Strong vs durability

Một kho cho đọc linearizable nhưng chỉ lưu các ACK trong RAM trước khi mất điện. Linearizability có tự bảo đảm dữ liệu sống qua mất điện không?

**Đáp án:** không. **Durability** là một hợp đồng riêng với mô hình lỗi/lưu trữ của hệ thống; không được suy ra từ consistency.

### Bài 3 — Lịch sử tuyến tính hóa

Ban đầu x=0. `W(x=1)` đã ACK hoàn tất. Sau đó một `R(x)` bắt đầu và trả 0, không có ghi khác. Lịch sử này có linearizable không?

**Đáp án:** **không**. Lần đọc bắt đầu sau write hoàn tất nên phải tôn trọng thứ tự thực; không thể giải thích read 0 bằng một thứ tự tuần tự hợp lệ.

### Bài 4 — Read chồng lấn write

Ban đầu x=0. `R(x)` bắt đầu khi `W(x=1)` đang diễn ra. Read trả 0. Có đủ bằng chứng vi phạm linearizability chưa?

**Đáp án:** chưa. Nếu hai thao tác chồng lấn, có thể đặt linearization point của read **trước** write trong một lịch hợp lệ. Cần xem toàn bộ lịch sử và đặc tả đối tượng.

### Bài 5 — Sequential consistency

Một write của client A đã xong trước khi client B bắt đầu read, nhưng B thấy giá trị cũ. Điều đó liên quan tới khác biệt nào giữa linearizability và sequential consistency?

**Đáp án:** linearizability buộc **thứ tự thời gian thực**; sequential consistency chỉ buộc một thứ tự tuần tự tôn trọng thứ tự chương trình từng client, nên trong một mô hình phù hợp có thể cho lịch B đọc trước A ghi trong thứ tự giả định.

### Bài 6 — Eventual có thời hạn không?

Một hệ thống quảng bá eventual consistency. Có thể cam kết mọi read thấy write mới trong tối đa 2 giây chỉ dựa vào nhãn đó không?

**Đáp án:** không. Eventual consistency thuần túy không tự có giới hạn thời gian hội tụ. Một cam kết 2 giây là **bảo đảm/SLO bổ sung** với điều kiện và cách đo cụ thể.

### Bài 7 — Điều kiện hội tụ

Hai replica bị cách ly vĩnh viễn và không có kênh chuyển cập nhật. Có thể yêu cầu eventual consistency tự làm cả hai hội tụ không?

**Đáp án:** không thể suy ra; hội tụ cần giả định các cập nhật có thể **được truyền và áp dụng cuối cùng** hoặc có một cơ chế tương đương được mô hình hóa.

### Bài 8 — Read-your-writes

Học viên bấm hoàn thành trên điện thoại, nhận ACK từ server rồi đọc màn hình tiến độ từ follower chưa cập nhật. Vì sao đó là vấn đề UX?

**Đáp án:** người dùng vừa được xác nhận ghi nhưng thấy dữ liệu cũ, vi phạm kỳ vọng **RYW** nếu endpoint đã hứa bảo đảm ấy. Cần phiên bản tối thiểu, đọc nguồn đủ mới hoặc trạng thái UI minh bạch.

### Bài 9 — Monotonic reads

Lần đọc đầu của phiên thấy version 42, lần sau thấy 41. Chỉ số tiến độ giảm từ 70 xuống 60. Đây là dấu hiệu vi phạm bảo đảm nào nếu không có ghi mới hợp lệ?

**Đáp án:** **monotonic reads**. Phiên không nên quay về version đã quan sát là cũ hơn; cần kiểm tra version và chuyển nguồn/chờ phù hợp.

### Bài 10 — Giá trị giảm nhưng version tăng

Học viên chủ động bỏ hoàn thành bài học: version 43 có tiến độ 60%, version 42 có 70%. Hệ thống trả version 43 sau 42 có vi phạm monotonic reads không?

**Đáp án:** **không nhất thiết**. Monotonic reads liên quan **thứ tự version đã quan sát**, không đòi mọi giá trị số học tăng.

### Bài 11 — Monotonic writes

Client gửi đổi tên khóa W1 rồi W2. Replica áp dụng W2, sau đó W1 ghi đè làm quay lại tên cũ. Thiếu bảo đảm gì?

**Đáp án:** có thể vi phạm **monotonic writes** trong phiên, hoặc thiếu version/conflict rule đúng để giữ thứ tự cập nhật của client.

### Bài 12 — Writes-follow-reads

Học viên đọc câu hỏi version 5, rồi nộp lời giải dựa trên version 5. Hệ thống nâng đề lên version 6. Cần thông tin nào để tránh áp bài làm nhầm phiên bản?

**Gợi ý:** gửi **expected_question_version=5**, gắn dependency vào submission, kiểm tra/định nghĩa cách xử lý đề được sửa, dùng version precondition hoặc lưu snapshot đề cần thiết.

### Bài 13 — Causal consistency

Y là bình luận dựa trên bài học X vừa được xuất bản. Một replica hiển thị Y nhưng chưa có X theo hợp đồng causal. Điều gì không ổn?

**Đáp án:** người đọc thấy **hệ quả trước nguyên nhân**. Causal consistency giữ thứ tự của những cập nhật có quan hệ nhân quả.

### Bài 14 — Hai cập nhật độc lập

Hai học viên ở hai nơi đồng thời đổi avatar của chính họ, không có phụ thuộc. Causal consistency có buộc mọi replica nhìn hai cập nhật theo cùng một thứ tự toàn cục không?

**Đáp án:** không. Các cập nhật **concurrent/độc lập** không nhất thiết bị áp đặt một total order chung chỉ bởi causal consistency.

### Bài 15 — Lamport clock

Nếu timestamp Lamport của a nhỏ hơn b, có thể kết luận chắc chắn a gây ra b không?

**Đáp án:** không. Quan hệ happens-before **suy ra** thứ tự timestamp, nhưng chiều ngược không đúng nói chung.

### Bài 16 — Vector clocks

So sánh `u=[2,0]` và `v=[0,3]` theo thứ tự thành phần. Bên nào mới hơn theo quan hệ nhân quả?

**Đáp án:** không vector nào ≤ vector kia, nên chúng **không so sánh được**; các cập nhật tương ứng có thể đồng thời trong mô hình.

### Bài 17 — Bounded staleness

Một API hứa không trả dữ liệu cũ quá 5 giây. Khi mất kết nối tới nguồn cập nhật 20 giây, API có thể trả snapshot cũ 20 giây mà vẫn giữ lời hứa không?

**Đáp án:** không. Nếu không thể có dữ liệu đủ mới, nó cần **chờ hoặc trả lỗi/hành vi đã định nghĩa** thay vì trả stale như một response thỏa hợp đồng.

### Bài 18 — Cache TTL

DB chính version 42, cache version 41 và TTL còn 10 giây. Chỉ có linearizability ở DB chính có bảo đảm GET qua cache trả 42 không?

**Đáp án:** không. **Toàn đường đọc** phải tuân thủ freshness hoặc bypass cache không đủ mới.

### Bài 19 — Leader và follower

Single-leader nhận write và ACK; read đi tới follower chưa apply log. Có thể tuyên bố linearizable chỉ vì «hệ thống có leader» không?

**Đáp án:** không. Cần **giao thức phục vụ đọc đủ mới**, cùng quy tắc commit/election.

### Bài 20 — Quorum N=3

Với N=3, R=2, W=2, vì sao hai tập quorum bất kỳ giao nhau?

**Đáp án:** vì `R+W=4>N=3` trên **cùng tập 3 replica cố định**. Không thể chọn hai tập lần lượt có 2 phần tử mà không chia sẻ ít nhất một phần tử.

### Bài 21 — Quorum có tự là linearizable?

Một hệ có `R+W>N` nhưng dùng sloppy quorums, LWW và các replica có version đồng thời. Có thể khẳng định linearizability không?

**Đáp án:** không. Quorum intersection trong mô hình đơn giản chưa giải quyết **membership, đọc bản mới nhất, ghi đồng thời, partial writes và giải quyết xung đột**.

### Bài 22 — Failover mất write đã ACK

Leader ACK version 42 rồi chết; follower mới làm leader chỉ có version 41 và trả cho client đọc sau đó. Điều gì đáng nghi?

**Đáp án:** có nguy cơ **mất acknowledged write hoặc đường đọc vi phạm hợp đồng**, trừ khi ACK ban đầu có nghĩa yếu hơn và đã được công bố khác. Cần kiểm tra log commit, election và quy tắc durability.

### Bài 23 — CAP dưới partition

Hai vùng không liên lạc. A ACK một write mới; B tiếp tục trả bản cũ cho mọi read. Hệ thống có thể giữ cả linearizability và availability theo nghĩa CAP không?

**Đáp án:** không đối với lịch sử phù hợp đã nêu. Để giữ linearizability, một nhóm có thể cần chặn/chờ/lỗi; để hai nhóm tiếp tục trả thành công độc lập, có thể phải chấp nhận đọc cũ hoặc xung đột.

### Bài 24 — «Chọn hai trong ba»

Có đúng rằng một hệ thống «CP» không thể trả request thành công ngay cả khi mạng khỏe không?

**Đáp án:** không. CAP nói về giới hạn **khi có partition theo mô hình**, không phải cấm hệ thống nhất quán mạnh phục vụ tốt trong điều kiện bình thường.

### Bài 25 — Last-write-wins

Hai replica bị partition, mỗi nơi sửa progress và timestamp vật lý lệch nhau 2 phút. LWW theo timestamp lớn nhất có bảo đảm chọn đúng ý định cuối của người học không?

**Đáp án:** không. Timestamp bị lệch và các lần ghi có thể concurrent; «lớn nhất» là **quy tắc xử lý kỹ thuật**, không chắc đúng nghiệp vụ.

### Bài 26 — Merge theo phép hợp

Điện thoại offline hoàn thành bài 101; laptop offline hoàn thành bài 102. Nếu dữ liệu chỉ có thao tác **thêm** phần tử, kết quả merge theo tập là gì?

**Đáp án:** `{101, 102}` khi cả hai cập nhật hợp lệ được nhận; phép hợp tránh mất một cập nhật do ghi đè toàn snapshot.

### Bài 27 — Trạng thái có xóa

Nếu học viên có thể bỏ hoàn thành bài 101, phép hợp tập ID đã hoàn thành có còn đủ không?

**Đáp án:** không. Phép hợp chỉ thêm không mô tả remove. Cần quy tắc remove/concurrent add hoặc mô hình conflict resolution khác.

### Bài 28 — CRDT G-counter

Hai replica giữ vector `[4,0,0]` và `[0,2,0]`. Merge theo max từng thành phần cho gì? Tổng là bao nhiêu?

**Đáp án:** vector `[4,2,0]`, tổng là **6**.

### Bài 29 — CRDT và invariant

Một hệ cho đăng ký tối đa 1 suất học. Hai vùng bị partition, mỗi vùng tự chấp nhận một lượt đăng ký. Một counter eventual hội tụ cuối cùng có tự sửa việc đã cấp 2 suất không?

**Đáp án:** không. **Hội tụ của giá trị đếm** không tự bảo vệ invariant số suất tối đa; cần phối hợp hoặc phân bổ quota/quyền một cách có chứng minh.

### Bài 30 — Transaction nhiều key

Hệ lưu `completed_count` và `completion_percent` ở hai key, mỗi key có linearizable read/write riêng. Có tự bảo đảm một lần đọc sẽ không thấy count mới nhưng percent cũ không?

**Đáp án:** không. Cần **atomic transaction/snapshot nhất quán nhiều key** hoặc lưu/derive dữ liệu theo thiết kế tránh mâu thuẫn.

### Bài 31 — Snapshot isolation và write skew

Hai transaction cùng kiểm tra «còn ít nhất một người trực», rồi mỗi bên cho nghỉ một người khác nhau. Không có xung đột ghi cùng hàng. Vì sao có thể sai?

**Đáp án:** cả hai đọc một snapshot hợp lệ rồi ghi hai hàng khác nhau, tạo **write skew**; cần cơ chế bảo vệ invariant xuyên hàng và isolation/khóa phù hợp.

### Bài 32 — Timeout sau commit

Client gửi nộp bài, server commit nhưng response mất. Client có thể coi timeout là «chắc chắn chưa nộp» và tạo submission thứ hai không?

**Đáp án:** không. Cần **idempotency key** hoặc tra cứu trạng thái để phân biệt chưa xử lý với đã commit nhưng mất ACK.

### Bài 33 — Read replica lag và thông báo UI

Giao diện trả điểm chính thức từ read replica trễ 40 giây, nhưng không hiển thị mốc cập nhật. Vấn đề thiết kế là gì?

**Đáp án:** người học có thể nhầm điểm cũ với kết quả chính thức mới nhất. Cần nguồn đọc phù hợp hợp đồng, version/freshness hoặc nhãn snapshot và cơ chế refresh.

### Bài 34 — Thước đo

Response latency 20 ms, data age 5 phút. Hệ thống có nhanh không? Có mới không?

**Đáp án:** response **nhanh** theo thời gian request, nhưng dữ liệu **cũ 5 phút** theo mốc tham chiếu. Hai thước đo tách biệt.

### Bài 35 — Kiểm thử linearizability

Bạn có log hai thao tác write và read với timestamp từ hai máy có đồng hồ lệch. Chỉ so sánh hai timestamp có chắc chứng minh thứ tự thực không?

**Đáp án:** không. Cần harness/log có **quan hệ thời gian đáng tin**, nhận biết thao tác chồng lấn, timeout/unknown results và đặc tả đối tượng.

### Bài 36 — Thiết kế ứng dụng

Hệ thống học trực tuyến cần vừa hỗ trợ offline tiến độ, vừa công bố điểm thi chính thức không sai. Có nên áp một mô hình duy nhất cho mọi bảng không?

**Gợi ý:** không nhất thiết. Có thể dùng **eventual + merge/session guarantees** cho tiến độ offline, và **transaction + đường đọc đủ mới, idempotency, authorization** cho điểm chính thức; hiển thị rõ trạng thái pending/committed và freshness của dashboard.

## 38. Bảng kiểm thiết kế nhất quán và trải nghiệm dữ liệu

1. **Đối tượng:** một key, nhiều key, bản ghi, transaction, event hay derived view?
2. **Nguồn sự thật:** node/service nào có quyền xác nhận trạng thái chính thức?
3. **Hợp đồng strong:** nếu dùng từ «strong», có nghĩa cụ thể là linearizability hay mức nào?
4. **Phạm vi:** hợp đồng áp dụng trên mỗi key, mỗi partition, mỗi transaction hay toàn API?
5. **Thứ tự thời gian:** write ACK trước read có bắt buộc read thấy write không?
6. **Đồng thời:** hai read/write chồng lấn được phép quan sát kết quả nào?
7. **Phiên:** có cần read-your-writes, monotonic reads, monotonic writes, writes-follow-reads?
8. **Liên thiết bị:** có cần truyền version tối thiểu qua tài khoản hoặc nguồn xác nhận chung?
9. **Causal dependency:** các sự kiện phụ thuộc có phải được quan sát theo thứ tự?
10. **Version:** có thứ tự so sánh hợp lệ cho version hoặc version vectors?
11. **Staleness:** có giới hạn được hứa, SLO được đo hay chỉ lời mô tả «thường nhanh»?
12. **Đường đọc:** browser/CDN/API/cache/replica có cùng hợp đồng freshness không?
13. **Cache invalidation:** có xử lý response cũ đến sau response mới và cache refill race?
14. **Replication:** cơ chế single-/multi-leader/leaderless và mức ACK được định nghĩa?
15. **Failover:** leader mới có bảo toàn các write đã commit theo hợp đồng không?
16. **Quorum:** giao nhau có được chứng minh với membership/quorum thực sự, không chỉ `R+W>N`?
17. **Partition:** mỗi nhóm trả lỗi, chờ, hay tiếp nhận cập nhật local theo chính sách nào?
18. **Xung đột:** concurrent writes được phát hiện và merge/chọn lựa ra sao?
19. **LWW:** có rủi ro đồng hồ lệch hoặc mất ý định người dùng không?
20. **CRDT:** dữ liệu có đủ tính chất merge và đáp ứng các thao tác remove/invariant không?
21. **Transaction:** atomicity, isolation và điều kiện xuyên nhiều key đã được xét?
22. **Durability:** ACK là nhận trong RAM, commit log hay ghi bền theo mô hình lỗi nào?
23. **Retry:** có idempotency key, version precondition và hành vi khi timeout sau commit?
24. **Nghiệp vụ:** điểm, quyền, xác nhận nộp bài có chịu được stale read không?
25. **UX:** phân biệt local pending, syncing, committed, outdated và failed rõ chưa?
26. **Thông báo:** trạng thái đồng bộ/thời điểm snapshot có được diễn đạt dễ hiểu?
27. **Quyền:** cache không bị dùng sai tenant và authorization không dựa vào bản cũ không đủ tin cậy?
28. **Độ trễ:** có đo p95/p99 latency và lag riêng, không đánh đồng «nhanh» với «mới»?
29. **Quan sát:** có log request ID, object ID, version, region, commit marker và read source?
30. **Kiểm thử:** có lịch sử xen kẽ, failover, partition, retry, conflict và đồng bộ liên thiết bị?
31. **Hội tụ:** đã test ngừng ghi/khôi phục mạng rồi các replica hội tụ theo đúng quy tắc?
32. **Vận hành:** có thể rollback/khôi phục mà không mất write đã xác nhận hoặc tạo side effect trùng?

## 39. Tổng kết: nhất quán là hợp đồng về điều người dùng có thể thấy

**Linearizability** là mô hình nhất quán mạnh: thao tác có thể được giải thích như có hiệu lực tại một thời điểm trong khoảng gọi–trả lời, đồng thời tôn trọng thứ tự thời gian thực của các thao tác không chồng lấn. Nó hữu ích khi người dùng cần một **kết quả đã được xác nhận phải hiện ra ở lần đọc sau** theo phạm vi đối tượng được bảo đảm.

**Eventual consistency** cho phép các replica tạm thời khác nhau, nhưng yêu cầu **hội tụ khi không có thêm cập nhật và các điều kiện truyền/áp dụng được đáp ứng**. Nó không mặc nhiên có giới hạn thời gian, và nếu có ghi đồng thời thì hệ thống còn phải có **quy tắc giải quyết xung đột**. Những bảo đảm như **read-your-writes, monotonic reads, causal consistency và bounded staleness** tạo ra những lựa chọn ở giữa, đặc biệt hữu ích cho trải nghiệm nhiều thiết bị.

**Replication, quorum, leader và consensus** là những cơ chế giúp hiện thực các hợp đồng, nhưng không được coi tên công nghệ như một bằng chứng tự động cho tính nhất quán. `R+W>N` hỗ trợ lập luận giao nhau trong mô hình cụ thể chứ không tự chứng minh linearizability. CAP nói về giới hạn **nhất quán–khả dụng khi xảy ra phân vùng mạng**, không phải khẩu hiệu chọn «hai trong ba» cho mọi tình huống bình thường.

Một bài nộp cần **xác nhận commit và idempotency**; điểm thi cần **nguồn kết quả đủ tin cậy và giao dịch phù hợp**; tiến độ offline có thể cần **merge và bảo đảm theo phiên**; bảng thống kê có thể chấp nhận **trễ có gắn thời điểm**. Không có lý do áp một mô hình cho tất cả, nhưng mỗi lựa chọn đều cần **mô tả trung thực những gì người dùng đang quan sát**.

**Ghi nhớ:** **nhất quán mạnh không chỉ là sao chép dữ liệu nhanh; nhất quán cuối cùng không có nghĩa mọi kết quả đều đáng tin vô điều kiện**. Hãy hỏi: **write được ACK ở mức nào, read đi qua nguồn nào, phiên đã thấy version nào, dữ liệu có thể cũ bao lâu, và nếu mạng hỏng hay có ghi đồng thời thì hệ thống làm gì?** Khi câu trả lời rõ ràng và kiểm thử được, trải nghiệm «Đã lưu», «Đang đồng bộ» hay «Kết quả chính thức» mới có ý nghĩa đáng tin cậy.
