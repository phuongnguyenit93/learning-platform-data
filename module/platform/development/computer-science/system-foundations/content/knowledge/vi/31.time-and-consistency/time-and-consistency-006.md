# Nhất quán nhân quả, nhất quán cuối cùng và các bảo đảm trong một phiên

Trong hệ phân tán, dữ liệu thường được sao chép trên nhiều máy để tăng khả năng chịu lỗi, mở rộng đọc và đặt dịch vụ gần người dùng. Vì các replica cập nhật qua mạng với độ trễ khác nhau, hai người dùng có thể đọc hai phiên bản khác nhau trong cùng một thời điểm. Câu hỏi quan trọng là hệ thống cam kết thứ tự quan sát và mức độ mới của dữ liệu đến đâu.

**Causal consistency** bảo đảm những thao tác có quan hệ nhân quả được mọi tiến trình quan sát theo thứ tự phù hợp. **Eventual consistency** bảo đảm các replica sẽ hội tụ nếu cập nhật dừng lại và việc truyền/giải quyết xung đột cuối cùng hoàn tất. **Session guarantees** bổ sung các bảo đảm theo từng phiên người dùng, chẳng hạn đọc thấy ghi của chính mình hoặc không quay lại phiên bản cũ hơn sau khi đã đọc phiên bản mới.

Ba khái niệm giải quyết các vấn đề khác nhau. Causal consistency giữ thứ tự giữa các sự kiện phụ thuộc nhau; eventual consistency mô tả khả năng hội tụ; session guarantees giữ trải nghiệm nhất quán trong các lần tương tác của cùng một người dùng. Một hệ thống có thể kết hợp cả ba.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao replication tạo ra độ trễ và các bản đọc khác nhau giữa replica.
- Xác định quan hệ nhân quả bằng quan hệ happens-before.
- Phân biệt thao tác có quan hệ nhân quả với thao tác đồng thời (concurrent).
- Mô tả causal consistency và phân biệt nó với linearizability, sequential consistency và eventual consistency.
- Giải thích điều kiện hội tụ của eventual consistency và vai trò của conflict resolution.
- Phân biệt read-your-writes, monotonic reads, monotonic writes và writes-follow-reads.
- Giải thích cách version vector hoặc causal token mang thông tin phụ thuộc giữa các replica.
- Chọn cách thực thi session guarantee khi request được chuyển đến nhiều replica.
- Phân tích ví dụ mạng xã hội, giỏ hàng và hồ sơ người dùng.
- Thiết kế kiểm thử để phát hiện đọc lùi phiên bản, đảo thứ tự nhân quả và replica không hội tụ.

## 1. Vì sao hệ phân tán cần mô hình nhất quán?

Giả sử một dịch vụ lưu hồ sơ người dùng trên ba replica A, B và C. Người dùng cập nhật tên trên A. Hệ thống truyền cập nhật sang B và C qua mạng. Trong khoảng thời gian truyền, một request đọc đến B có thể nhận tên cũ, trong khi request khác đến A nhận tên mới.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Replica A
    participant B as Replica B
    participant C as Replica C
    U->>A: Ghi tên = "Linh"
    A-->>U: Ghi thành công
    Note over A,C: Replication chưa hoàn tất
    U->>B: Đọc hồ sơ
    B-->>U: Tên cũ
    A-->>B: Truyền cập nhật
    A-->>C: Truyền cập nhật
    U->>B: Đọc lại hồ sơ
    B-->>U: Tên = "Linh"
```

Kết quả đọc cũ ngay sau khi ghi có thể là hành vi được mô hình nhất quán cho phép, nhưng có thể gây bất ngờ cho người dùng. Một ứng dụng cần quyết định mức bảo đảm nào là đủ:

- Dữ liệu tài khoản hoặc số dư có thể cần thứ tự mạnh và tránh đọc lùi.
- Bảng tin xã hội có thể chấp nhận cập nhật đến trễ, nhưng không nên hiển thị câu trả lời trước bài đăng mà nó trả lời.
- Bộ đếm lượt xem có thể chấp nhận hội tụ sau một khoảng thời gian.
- Một người dùng vừa sửa hồ sơ thường mong lần đọc tiếp theo trong phiên thấy thay đổi của mình.

Không có một mô hình duy nhất phù hợp cho mọi dữ liệu. Mô hình nhất quán là hợp đồng giữa hệ thống lưu trữ và ứng dụng về những gì người đọc có thể quan sát.

## 2. Thứ tự nhân quả và happens-before

Hai thao tác có quan hệ nhân quả khi thao tác sau phụ thuộc thông tin hoặc kết quả của thao tác trước. Một cách hình thức hóa phổ biến là quan hệ **happens-before**, ký hiệu \(\rightarrow\).

Các quy tắc cơ bản:

1. Nếu hai thao tác diễn ra theo thứ tự trong cùng một tiến trình, thao tác trước happens-before thao tác sau.
2. Nếu một tiến trình đọc được kết quả của thao tác ghi từ tiến trình khác, thao tác ghi happens-before thao tác đọc.
3. Quan hệ có tính bắc cầu: nếu \(a\rightarrow b\) và \(b\rightarrow c\), thì \(a\rightarrow c\).

Nếu không có quan hệ happens-before theo hai chiều, hai thao tác được xem là **concurrent** trong mô hình này. Concurrent không nhất thiết có nghĩa chúng xảy ra đúng cùng một thời điểm; nó có nghĩa không có quan hệ nhân quả được xác định giữa chúng.

### Ví dụ bài đăng và bình luận

Alice đăng một bài viết P. Bob đọc P rồi viết bình luận C để phản hồi. Vì Bob chỉ tạo C sau khi đọc P, ta có:

\[
P \rightarrow Read_B(P) \rightarrow C
\]

Do đó P có quan hệ nhân quả trước C. Nếu một người dùng khác nhìn thấy C nhưng chưa thấy P, giao diện sẽ khó hiểu. Causal consistency yêu cầu mọi replica hiển thị cả hai phải tôn trọng thứ tự P trước C.

### Ví dụ hai cập nhật độc lập

Alice đổi ảnh đại diện, trong khi Bob cập nhật trạng thái của riêng mình mà không đọc hay phụ thuộc thay đổi của Alice. Hai cập nhật có thể concurrent. Causal consistency không bắt buộc mọi replica phải quan sát chúng theo cùng một thứ tự toàn cục; replica A có thể thấy ảnh đại diện trước, replica B thấy trạng thái trước, miễn là mọi quan hệ nhân quả được giữ.

```mermaid
flowchart TD
    P[Đăng bài P] --> R[Bob đọc P]
    R --> C[Bob viết bình luận C]
    X[Đổi ảnh đại diện X] -. độc lập .- P
    Y[Cập nhật trạng thái Y] -. độc lập .- C
```

Các đường nét đứt minh họa những thao tác không có quan hệ nhân quả được giả định trong ví dụ. Không nên suy ra quan hệ nhân quả chỉ từ timestamp gần nhau.

## 3. Causal consistency là gì?

Một hệ thống có **causal consistency** khi mọi replica hoặc tiến trình quan sát các thao tác có quan hệ nhân quả theo cùng thứ tự nhân quả. Nếu thao tác B phụ thuộc A, không tiến trình nào được quan sát B như thể A chưa xảy ra.

Các thao tác concurrent có thể được quan sát theo thứ tự khác nhau ở những replica khác nhau. Vì vậy causal consistency yếu hơn linearizability: nó không áp đặt một thứ tự toàn cục duy nhất cho mọi thao tác độc lập.

### Điều causal consistency bảo đảm

- Nếu một ghi phụ thuộc vào một ghi khác, người đọc không thấy ghi phụ thuộc trước ghi nền tảng của nó.
- Một thông điệp hoặc bình luận không xuất hiện trước nội dung mà nó tham chiếu nếu quan hệ phụ thuộc được hệ thống ghi nhận.
- Nếu một client đã đọc phiên bản A rồi dựa trên A để ghi B, hệ thống giữ A trước B khi các replica quan sát.

### Điều causal consistency không tự bảo đảm

- Không nhất thiết mọi client đọc cùng một giá trị tại cùng thời điểm.
- Không nhất thiết mọi ghi concurrent có một thứ tự toàn cục giống nhau.
- Không nhất thiết client luôn đọc được ghi mới nhất.
- Không tự động bảo đảm read-your-writes hoặc monotonic reads nếu ứng dụng chuyển phiên sang replica không giữ được lịch sử đã quan sát.
- Không thay thế quy tắc giải quyết xung đột giữa các ghi concurrent.

Một triển khai causal consistency thường cần metadata biểu diễn phụ thuộc, hàng đợi ghi chưa đủ điều kiện áp dụng hoặc cơ chế trì hoãn công bố cho đến khi các phụ thuộc đã có.

## 4. Eventual consistency là gì?

**Eventual consistency** là một bảo đảm hội tụ: nếu hệ thống ngừng nhận cập nhật mới, các cập nhật đã chấp nhận cuối cùng được truyền đến các replica và xung đột được giải quyết, các replica cuối cùng sẽ hội tụ về cùng một trạng thái logic.

Điều kiện “cuối cùng” phụ thuộc giả định về mạng, tiến trình và cơ chế replication. Nếu replica bị mất vĩnh viễn, thông điệp không được truyền lại hoặc xung đột không có quy tắc hội tụ, hệ thống không thể tự bảo đảm hội tụ chỉ nhờ gọi tên mô hình là eventual consistency.

### Ví dụ bộ đếm lượt thích

Giả sử hai replica nhận thao tác tăng bộ đếm độc lập:

```text
Replica A: likes = 10 -> 11
Replica B: likes = 10 -> 11
```

Nếu hệ thống chỉ sao chép giá trị tuyệt đối và dùng last-write-wins, một cập nhật có thể ghi đè cập nhật còn lại, dẫn đến kết quả 11 dù có hai lượt thích mới. Nếu dùng bộ đếm CRDT phù hợp, các phần tăng có thể được hợp nhất để hội tụ về 12.

Eventual consistency không tự nói hệ thống sẽ chọn kết quả 11 hay 12. Cần biết kiểu dữ liệu, quy tắc merge và ý nghĩa nghiệp vụ của thao tác.

### Hội tụ không đồng nghĩa đọc luôn tăng

Một client có thể đọc từ replica A nhận phiên bản mới, rồi request tiếp theo đến replica B đang chậm và nhận phiên bản cũ hơn. Các replica vẫn có thể hội tụ sau đó. Do đó eventual consistency đơn thuần không đảm bảo monotonic reads hoặc read-your-writes.

## 5. So sánh các mô hình nhất quán

| Mô hình | Bảo đảm chính | Điều có thể vẫn xảy ra |
|---|---|---|
| Linearizability | Mỗi thao tác có thể được xem như xảy ra tại một thời điểm giữa gọi và trả kết quả, phù hợp một thứ tự toàn cục tôn trọng thời gian thực | Hệ thống có thể phải chờ quorum/leader hoặc từ chối request khi mất kết nối cần thiết |
| Sequential consistency | Mọi tiến trình thấy cùng một thứ tự tuần tự các thao tác, giữ thứ tự chương trình của từng tiến trình | Thứ tự toàn cục không nhất thiết tôn trọng thời gian thực |
| Causal consistency | Mọi quan hệ nhân quả được giữ thứ tự; concurrent operations có thể được sắp khác nhau | Các replica có thể tạm thời thấy các thứ tự khác nhau cho thao tác concurrent |
| Eventual consistency | Khi cập nhật dừng và replication/merge hoàn tất, replica hội tụ | Có thể đọc dữ liệu cũ hoặc thấy trạng thái khác nhau trong thời gian hội tụ |
| Session guarantees | Giữ một số tính chất đọc/ghi trong phạm vi phiên người dùng | Không nhất thiết tạo một thứ tự toàn cục giữa các phiên |

Các mô hình này không phải lúc nào cũng xếp thành một chuỗi đơn giản cho mọi hệ thống. Một hệ thống có thể cung cấp causal consistency và eventual convergence, đồng thời thêm một số session guarantees. Linearizability mạnh hơn causal consistency ở việc áp đặt thứ tự toàn cục tôn trọng thời gian thực.

## 6. Các bảo đảm trong một phiên

Một **session** là chuỗi thao tác của một client hoặc người dùng trong một khoảng tương tác. Session có thể kéo dài qua nhiều HTTP request, nhiều kết nối TCP hoặc nhiều replica; cách nhận diện session là quyết định của ứng dụng.

Session guarantees giúp trải nghiệm nhất quán ngay cả khi hệ thống phía sau có replication lag.

### Read-your-writes (RYW)

Sau khi một session ghi giá trị x thành công, các lần đọc tiếp theo trong cùng session phải thấy giá trị đó hoặc một phiên bản mới hơn theo thứ tự dữ liệu.

Ví dụ: người dùng đổi tên hiển thị thành “Mai”. Khi mở lại trang hồ sơ ngay sau đó, hệ thống không nên trả tên cũ chỉ vì request đọc được gửi đến replica chưa nhận cập nhật.

RYW có thể được thực hiện bằng cách:

- Định tuyến các lần đọc của session đến leader hoặc replica đã nhận ghi.
- Trả về một version token sau khi ghi và yêu cầu replica đọc đạt ít nhất version đó.
- Chờ replica bắt kịp trước khi phục vụ lần đọc.
- Đọc từ một nguồn nhất quán mạnh hơn cho dữ liệu vừa ghi.

### Monotonic reads

Nếu một session đã đọc được phiên bản v, các lần đọc tiếp theo trong session không được trả về phiên bản cũ hơn v.

Ví dụ: người dùng thấy trạng thái đơn hàng là “Đang giao”. Khi tải lại trang, họ không nên thấy “Đã xác nhận” nếu đó là trạng thái cũ hơn trong cùng lịch sử cập nhật.

Monotonic reads không nhất thiết bảo đảm lần đọc tiếp theo thấy cập nhật mới nhất; nó chỉ ngăn lùi về trạng thái đã cũ hơn những gì session từng quan sát.

### Monotonic writes

Các thao tác ghi của cùng một session phải được áp dụng theo thứ tự session phát ra. Nếu session gửi W1 rồi W2, hệ thống không được áp dụng W2 trước W1 theo cách làm sai ý nghĩa dữ liệu.

Ví dụ: người dùng tạo một tài liệu rồi cập nhật tiêu đề của tài liệu đó. Cập nhật tiêu đề cần được xử lý sau thao tác tạo tài liệu.

### Writes-follow-reads (WFR)

Một thao tác ghi được tạo sau khi session đọc phiên bản v phải được áp dụng sau các thao tác mà phiên bản v phụ thuộc vào. Nói cách khác, ghi mới phải giữ quan hệ nhân quả với dữ liệu mà session đã đọc.

Ví dụ: Bob đọc bài đăng P rồi viết bình luận C. WFR yêu cầu C được đặt sau P trong thứ tự nhân quả, tránh để một replica công bố bình luận trước khi bài đăng nền tảng có mặt.

### Bảng tổng hợp session guarantees

| Bảo đảm | Điều được giữ trong một session | Câu hỏi kiểm tra |
|---|---|---|
| Read-your-writes | Đọc sau ghi thấy ghi của chính session hoặc bản mới hơn | Tôi có thấy thay đổi vừa lưu không? |
| Monotonic reads | Lần đọc sau không cũ hơn dữ liệu session đã thấy | Trang có quay lùi trạng thái không? |
| Monotonic writes | Ghi của session được áp dụng theo thứ tự phát ra | Cập nhật có chạy trước thao tác tạo không? |
| Writes-follow-reads | Ghi sau một lần đọc giữ phụ thuộc nhân quả vào dữ liệu đã đọc | Bình luận có đứng sau bài viết mà nó tham chiếu không? |

Các bảo đảm có thể được triển khai riêng hoặc kết hợp. RYW và monotonic reads thường gắn với trải nghiệm đọc; monotonic writes và WFR giữ thứ tự các thao tác ghi và phụ thuộc.

## 7. Session guarantee không phải một transaction

Session guarantees thường áp dụng cho chuỗi thao tác của một client, không tự tạo giao dịch nguyên tử trên nhiều bản ghi hoặc nhiều dịch vụ.

Ví dụ, RYW có thể bảo đảm người dùng thấy thay đổi tên của chính mình, nhưng không bảo đảm hai cập nhật ở hai dịch vụ khác nhau cùng commit hoặc cùng rollback. Muốn có atomicity, ứng dụng cần transaction phù hợp, distributed transaction, saga hoặc quy trình bù trừ theo nghiệp vụ.

Session guarantees cũng không tự giải quyết xung đột giữa hai người dùng cùng chỉnh sửa một tài liệu. Chúng chỉ giữ các quan hệ được xác định trong từng session; quy tắc merge và conflict resolution vẫn cần được thiết kế riêng.

## 8. Metadata nhân quả: version vector

Hệ phân tán không thể dựa hoàn toàn vào đồng hồ tường để xác định thứ tự nhân quả. Đồng hồ có thể lệch, cập nhật NTP có thể làm thời gian nhảy và hai thao tác concurrent vẫn có timestamp khác nhau.

Một cách biểu diễn quan hệ nhân quả là **vector clock** hoặc **version vector**. Với ba replica A, B và C, metadata có thể là vector:

\[
V=[v_A,v_B,v_C]
\]

Mỗi thành phần ghi nhận số phiên bản/hoạt động đã biết từ replica tương ứng theo quy tắc triển khai. Nếu vector X nhỏ hơn hoặc bằng Y ở mọi thành phần và nhỏ hơn nghiêm ngặt ở ít nhất một thành phần, X có thể được xem là có trước Y:

\[
X\leq Y \iff \forall i, X_i\leq Y_i
\]

Nếu X không nhỏ hơn hoặc bằng Y và Y cũng không nhỏ hơn hoặc bằng X, hai version có thể concurrent.

### Ví dụ

```text
Replica A tạo version X: [1, 0, 0]
Replica B nhận X rồi tạo Y: [1, 1, 0]

X <= Y  => X có trước Y
```

Nếu A và B tạo cập nhật độc lập khi chưa thấy nhau:

```text
Update A: [2, 0, 0]
Update B: [1, 1, 0]
```

Hai vector không so sánh được theo quan hệ thành phần; đây là dấu hiệu các cập nhật concurrent trong mô hình vector tương ứng.

Vector clock giúp phát hiện quan hệ trước-sau và concurrency, nhưng metadata tăng theo số replica/actor được theo dõi. Hệ thống lớn có thể dùng dotted version vector, actor compaction hoặc cấu trúc metadata khác để kiểm soát kích thước.

## 9. Causal token và phục vụ request qua nhiều replica

Một hệ thống có thể trả về **causal token** hoặc version token để client mang theo giữa các request. Token mô tả phiên bản mà client đã ghi hoặc đã quan sát.

Luồng khái quát:

```mermaid
sequenceDiagram
    participant C as Client session
    participant A as Replica A
    participant B as Replica B
    C->>A: Write profile
    A-->>C: Success + token v7
    C->>B: Read profile, minimum version v7
    alt B đã áp dụng đến v7
        B-->>C: Trả dữ liệu >= v7
    else B còn chậm
        B->>B: Chờ replication hoặc chuyển sang replica đủ mới
        B-->>C: Trả dữ liệu >= v7
    end
```

Replica B có một số lựa chọn:

- Chờ đến khi đã áp dụng mọi dependency trong token.
- Chuyển request đến replica đã bắt kịp.
- Đọc từ leader hoặc quorum theo cơ chế của hệ thống.
- Trả lỗi/timeout nếu không thể đáp ứng guarantee trong thời hạn cho phép.

Nếu B trả dữ liệu cũ hơn token, RYW hoặc monotonic reads có thể bị vi phạm. Token cần được xác thực và gắn đúng tenant/session; không nên cho client tự tùy ý nâng version token vì có thể gây chờ vô hạn hoặc truy cập sai phạm vi dữ liệu.

## 10. Phân biệt vector clock với timestamp và last-write-wins

Một cách giải quyết xung đột đơn giản là **last-write-wins (LWW)**: chọn giá trị có timestamp lớn nhất. Cách này dễ triển khai nhưng có giới hạn:

- Đồng hồ các máy có thể lệch.
- Cập nhật concurrent có thể bị một cập nhật ghi đè dù cả hai đều có ý nghĩa.
- Timestamp không chứng minh quan hệ nhân quả.
- Nếu hai cập nhật có timestamp bằng nhau, hệ thống cần quy tắc tie-break.

Vector clock lưu thông tin nhân quả tốt hơn: nó có thể phân biệt cập nhật nào đi sau cập nhật khác và cập nhật nào concurrent. Nhưng vector clock không tự quyết định giá trị nghiệp vụ cuối cùng; ứng dụng vẫn cần merge hoặc hỏi người dùng khi xung đột.

Không nên dùng timestamp lớn nhất như bằng chứng duy nhất rằng một cập nhật là hậu duệ nhân quả của cập nhật khác.

## 11. Conflict resolution và CRDT

Khi hai replica nhận cập nhật concurrent, hệ thống cần quyết định cách hợp nhất.

Các chiến lược thường gặp:

- **Last-write-wins:** chọn một cập nhật theo timestamp và tie-breaker.
- **Application merge:** áp dụng quy tắc nghiệp vụ, ví dụ giữ cả hai chỉnh sửa hoặc yêu cầu người dùng giải quyết.
- **Set union:** hợp nhất các phần tử của tập nếu ngữ nghĩa dữ liệu cho phép.
- **CRDT (Conflict-free Replicated Data Type):** kiểu dữ liệu được thiết kế với phép merge bảo đảm hội tụ khi các cập nhật được truyền đầy đủ.

CRDT có thể hỗ trợ eventual convergence mà không cần một leader duy nhất cho mọi thao tác. Tuy nhiên, phải chọn đúng kiểu dữ liệu và ngữ nghĩa: G-Counter phù hợp với bộ đếm chỉ tăng; OR-Set hỗ trợ thêm/xóa phần tử với metadata; không thể tùy tiện dùng phép union cho mọi dữ liệu.

Một CRDT hội tụ không tự động tạo linearizability hoặc mọi session guarantee. Ứng dụng vẫn cần xác định cách đọc và thứ tự quan sát.

## 12. Ví dụ tổng hợp: bảng tin mạng xã hội

Giả sử Alice đăng bài P. Bob đọc P rồi bình luận C. Charlie đăng một bài độc lập Q trong cùng thời gian.

Các quan hệ:

\[
P\rightarrow Read_B(P)\rightarrow C
\]

Q có thể concurrent với P và C nếu Charlie không đọc hay phụ thuộc các thao tác đó.

Một hệ thống causal consistency cần giữ P trước C ở mọi replica. Hệ thống không cần bắt buộc Q đứng trước hay sau P/C trên tất cả replica nếu Q thực sự độc lập.

Eventual consistency yêu cầu các replica cuối cùng nhận đủ P, C và Q, rồi hội tụ theo quy tắc merge. Trong lúc replication lag, một replica có thể chưa thấy Q hoặc C.

Session guarantees bổ sung trải nghiệm:

- Bob đọc P rồi tạo C: WFR giữ C sau P.
- Bob tải lại bảng tin: monotonic reads tránh quay về snapshot cũ hơn mà Bob đã thấy.
- Alice đăng P rồi mở trang cá nhân: RYW giúp Alice thấy P ngay sau khi đăng.
- Nếu Alice đăng P rồi sửa nội dung P2, monotonic writes giữ thứ tự P trước P2.

```mermaid
flowchart TD
    P[Alice đăng P] --> R[Bob đọc P]
    R --> C[Bob bình luận C]
    P --> TOKEN[Token mang dependency của P]
    TOKEN --> REPLICA[Replica chỉ công bố C sau khi có P]
    Q[Charlie đăng Q độc lập] -. concurrent .- P
    REPLICA --> FEED[Bảng tin hiển thị theo causal order]
    Q --> MERGE[Replication và merge]
    FEED --> MERGE
```

## 13. Ví dụ tổng hợp: giỏ hàng và hồ sơ người dùng

### Giỏ hàng

Hai thiết bị cùng thêm sản phẩm vào giỏ hàng. Nếu dữ liệu dùng một giá trị số lượng đơn giản và hai replica ghi đè nhau, một thao tác thêm có thể bị mất. Cần mô hình dữ liệu hỗ trợ merge đúng, hoặc điều phối ghi qua một nguồn có thứ tự.

Nếu người dùng thêm sản phẩm trên điện thoại rồi mở giỏ hàng trên laptop trong cùng session đăng nhập, họ thường mong thấy sản phẩm vừa thêm. RYW yêu cầu lần đọc sau phải thấy ghi đó hoặc phiên bản mới hơn. Session token có thể mang version cần đạt.

### Hồ sơ người dùng

Người dùng đổi tên rồi đọc lại trang hồ sơ. RYW giữ thay đổi mới. Nếu sau đó một thiết bị khác cập nhật địa chỉ, hệ thống cần quy tắc merge hoặc conflict resolution cho hai trường. Causal consistency chỉ giữ thứ tự nếu thao tác sau thực sự phụ thuộc thao tác trước; nó không tự quyết định hai thay đổi độc lập nên ghép như thế nào.

## 14. Availability, partition và độ trễ

Trong hệ phân tán, replica có thể mất kết nối tạm thời. Khi đó hệ thống phải quyết định tiếp tục phục vụ bằng dữ liệu cục bộ, chờ replica khác, hoặc từ chối request.

CAP theorem thường được diễn giải trong bối cảnh network partition: khi partition xảy ra, một hệ thống phân tán không thể đồng thời bảo đảm mọi request đều được phục vụ (availability theo định nghĩa CAP) và một dạng consistency mạnh như linearizability cho cùng dữ liệu. Đây không phải tuyên bố rằng hệ thống luôn phải chọn đúng hai trong ba ở mọi thời điểm bình thường.

Các mô hình causal hoặc eventual có thể cho phép phục vụ nhiều request từ replica gần người dùng hơn trong khi partition, nhưng ứng dụng phải chấp nhận dữ liệu chưa mới nhất và xử lý xung đột. Causal consistency vẫn cần metadata và phụ thuộc; nếu replica chưa có dependency, nó có thể phải chờ hoặc trì hoãn công bố cập nhật.

### Độ trễ của guarantee

Một session guarantee có thể làm tăng latency nếu replica đích chưa đạt version token. Ví dụ RYW có thể yêu cầu chờ replication hoặc route đến leader. Vì vậy, guarantee là một đánh đổi thiết kế giữa trải nghiệm nhất quán, độ sẵn sàng và thời gian phản hồi.

## 15. Thiết kế API và luồng ứng dụng

Một API có thể triển khai session guarantee bằng token rõ ràng:

```text
POST /profile
  body: { "displayName": "Mai" }
  response:
    { "ok": true, "causalToken": "opaque-version-token" }

GET /profile
  header: X-Min-Version: opaque-version-token
  response:
    dữ liệu có version >= token
```

Token thực tế nên là dữ liệu opaque do server phát hành, có thể mã hóa hoặc ký để ngăn sửa đổi. Không nhất thiết lộ vector clock nội bộ ra API công khai.

Ở phía server:

1. Xác định session và phạm vi dữ liệu.
2. Đọc causal/session token đã gửi kèm request.
3. Chọn replica có thể đáp ứng token hoặc chờ replica bắt kịp.
4. Trả dữ liệu cùng token phiên bản mới.
5. Client giữ token mới nhất cho request tiếp theo trong session.

Nếu client mở nhiều tab hoặc nhiều thiết bị, cần định nghĩa session guarantee áp dụng cho từng tab, thiết bị hay toàn tài khoản. Đồng bộ token giữa các thiết bị có thể tạo thêm chi phí và phải xử lý token đến không theo thứ tự.

## 16. Kiểm thử causal consistency và session guarantees

Kiểm thử nên tạo lịch thao tác có quan hệ nhân quả rõ ràng, rồi đọc từ các replica khác nhau.

### Kiểm thử causal order

1. Client A ghi bài P lên replica 1.
2. Client B đọc P từ replica 2.
3. Client B ghi bình luận C dựa trên P.
4. Đọc từ replica 3.
5. Xác minh replica 3 không công bố C trước khi có P.

### Kiểm thử read-your-writes

1. Session S ghi giá trị V1.
2. Nhận token sau ghi.
3. Gửi GET đến một replica khác cùng token.
4. Xác minh kết quả không cũ hơn V1.

### Kiểm thử monotonic reads

1. Session S đọc phiên bản V5.
2. Request tiếp theo được route sang replica khác.
3. Xác minh kết quả không nhỏ hơn V5 theo thứ tự phiên bản.

### Kiểm thử monotonic writes

1. Session S gửi W1 rồi W2.
2. Tạo điều kiện mạng làm W2 đến replica trước W1.
3. Xác minh hệ thống vẫn áp dụng/hiển thị theo thứ tự W1 trước W2.

### Kiểm thử writes-follow-reads

1. Session S đọc version V.
2. S ghi W dựa trên dữ liệu V.
3. Đọc từ replica khác và xác minh dependency của W được giữ.

Khi kiểm thử, ghi lại request ID, session ID, replica xử lý, version token, thời điểm và kết quả. Không dùng timestamp tường đơn lẻ để khẳng định thứ tự nhân quả.

## 17. Lỗi thường gặp

**Đồng nhất eventual consistency với read-your-writes.** Replica có thể hội tụ sau này nhưng session vẫn có thể đọc lại giá trị cũ trước khi hội tụ.

**Cho rằng causal consistency tạo một thứ tự toàn cục cho mọi ghi.** Nó chỉ bắt buộc giữ thứ tự nhân quả; thao tác concurrent có thể được sắp khác nhau.

**Dùng timestamp để suy ra nhân quả.** Đồng hồ lệch và concurrent update khiến timestamp không đủ để chứng minh happens-before.

**Cho rằng session guarantees là transaction.** Chúng giữ một số quan hệ trong session, không tự cung cấp atomic commit trên nhiều bản ghi/dịch vụ.

**Quên mang token qua lần chuyển replica.** Nếu request tiếp theo không mang version floor hoặc không có session affinity, RYW/monotonic reads có thể bị vi phạm.

**Cho rằng CRDT giải quyết mọi xung đột nghiệp vụ.** CRDT chỉ phù hợp với kiểu dữ liệu và phép merge được thiết kế; ngữ nghĩa nghiệp vụ vẫn cần được xác định.

**Cho rằng causal consistency luôn không cần chờ.** Replica chưa có dependency có thể phải đợi, trì hoãn ghi hoặc chuyển request.

**Cho rằng CAP có nghĩa hệ thống chỉ được chọn hai thuộc tính trong mọi tình huống.** CAP nói về lựa chọn khi network partition xảy ra và định nghĩa availability/consistency cụ thể.

## 18. Quy trình chọn mô hình cho một tính năng

1. **Xác định invariant nghiệp vụ:** điều gì tuyệt đối không được xảy ra, ví dụ số dư âm hoặc bình luận không có bài gốc.
2. **Xác định quan hệ nhân quả:** thao tác nào đọc kết quả thao tác trước và phụ thuộc vào nó?
3. **Chọn phạm vi guarantee:** toàn hệ thống, một đối tượng, một tài khoản hay một session?
4. **Đánh giá độ trễ cho phép:** có thể chờ replica bắt kịp hay phải phục vụ ngay?
5. **Chọn mô hình:** linearizability cho invariant cần thứ tự toàn cục; causal consistency cho dependency; eventual consistency cho dữ liệu có thể hội tụ; session guarantees cho trải nghiệm đọc/ghi trong phiên.
6. **Thiết kế conflict resolution:** xác định merge, versioning, CRDT hoặc quy trình yêu cầu người dùng giải quyết.
7. **Truyền metadata:** version token, vector clock hoặc session context cần đi qua các service nào?
8. **Kiểm thử lịch bất lợi:** đảo thứ tự message, replica lag, retry, duplicate request và network partition.
9. **Quan sát vận hành:** đo replication lag, causal wait time, stale read, conflict rate và số request phải fallback.

## Câu hỏi tự kiểm tra

1. Hai thao tác concurrent có nhất thiết xảy ra cùng thời điểm không?
2. Vì sao bình luận C cần được quan sát sau bài đăng P nếu Bob đọc P trước khi bình luận?
3. Eventual consistency bảo đảm điều gì khi cập nhật mới dừng lại?
4. Vì sao eventual consistency không tự bảo đảm monotonic reads?
5. Phân biệt causal consistency với linearizability.
6. Read-your-writes khác monotonic reads như thế nào?
7. Writes-follow-reads bảo vệ quan hệ nào?
8. Vector clock giúp nhận biết hai cập nhật concurrent ra sao?
9. Vì sao LWW timestamp có thể làm mất một cập nhật có ý nghĩa?
10. Khi replica chưa đạt causal token, hệ thống có thể xử lý request bằng những cách nào?

### Gợi ý trả lời

- Concurrent nghĩa là không có quan hệ happens-before; chúng không nhất thiết cùng thời điểm.
- Causal consistency giữ P trước C vì C được tạo dựa trên việc đọc P.
- Eventual consistency yêu cầu replica hội tụ khi cập nhật dừng và replication/merge hoàn tất.
- Client có thể đọc replica mới rồi chuyển sang replica cũ; eventual convergence không ngăn lần đọc lùi tạm thời.
- Linearizability yêu cầu thứ tự toàn cục tôn trọng thời gian thực; causal consistency chỉ giữ thứ tự giữa thao tác có quan hệ nhân quả.
- RYW giữ ghi của chính session; monotonic reads giữ các lần đọc sau không cũ hơn dữ liệu session đã thấy.
- WFR bảo đảm ghi sau lần đọc giữ dependency với phiên bản được đọc.
- Hai vector không so sánh được theo quan hệ thành phần thường biểu thị các cập nhật concurrent.
- Đồng hồ có thể lệch và timestamp không chứng minh quan hệ nhân quả; LWW có thể ghi đè cập nhật concurrent.
- Replica có thể chờ, chuyển sang replica đủ mới, đọc từ leader/quorum hoặc trả lỗi/timeout theo chính sách.

## Ghi nhớ

Causal consistency bảo đảm mọi thao tác có quan hệ nhân quả được quan sát theo đúng thứ tự; các thao tác concurrent có thể được quan sát theo thứ tự khác nhau. Eventual consistency bảo đảm replica hội tụ khi cập nhật dừng, thông tin được truyền đầy đủ và xung đột được giải quyết; nó không tự ngăn đọc dữ liệu cũ trong lúc hội tụ. Session guarantees giữ trải nghiệm của một client: read-your-writes, monotonic reads, monotonic writes và writes-follow-reads. Version vector hoặc causal token mang metadata để nhận biết dependency và yêu cầu replica đạt một phiên bản tối thiểu. Khi thiết kế, hãy xác định invariant nghiệp vụ, quan hệ nhân quả, phạm vi session, cách merge và đánh đổi giữa độ mới dữ liệu, availability và latency.
