# CAP: phân vùng mạng và đánh đổi giữa khả dụng với nhất quán tuyến tính

Một dịch vụ phân tán thường sao chép dữ liệu trên nhiều máy để chịu lỗi, mở rộng tải và phục vụ người dùng ở nhiều vị trí. Khi các máy không thể liên lạc vì mạng bị phân vùng, mỗi nhóm replica có thể chỉ nhìn thấy một phần trạng thái. Nếu một phía tiếp tục nhận ghi trong khi phía còn lại không nhận được cập nhật, hệ thống phải quyết định có tiếp tục trả lời mọi yêu cầu hay chờ đủ thông tin để bảo đảm dữ liệu nhất quán.

Định lý **CAP** mô tả giới hạn này. Trong một hệ thống phân tán có thể xảy ra network partition, khi partition thực sự xuất hiện, hệ thống không thể đồng thời bảo đảm **consistency tuyến tính (linearizability)** và **availability theo định nghĩa CAP** cho mọi yêu cầu. Một thiết kế có thể ưu tiên tính nhất quán bằng cách từ chối hoặc trì hoãn một số yêu cầu ở phía không có quorum; hoặc ưu tiên khả dụng bằng cách tiếp tục phục vụ và chấp nhận dữ liệu tạm thời khác nhau giữa các replica.

CAP không phải quy tắc rằng mọi hệ thống luôn phải chọn đúng hai trong ba thuộc tính ở mọi thời điểm. Điểm đánh đổi xuất hiện khi các node bị chia cắt và không thể trao đổi thông tin cần thiết.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa consistency, availability và partition tolerance trong ngữ cảnh CAP.
- Giải thích vì sao consistency trong CAP thường được hiểu là atomic consistency/linearizability.
- Phân biệt availability theo định nghĩa CAP với uptime hoặc SLA thông thường.
- Mô tả bằng ví dụ hai replica vì sao partition tạo ra xung đột giữa consistency và availability.
- Phân biệt cách hành xử CP và AP trong thời gian partition.
- Giải thích vai trò của quorum, leader và consensus trong hệ thống ưu tiên consistency.
- Hiểu điều kiện giao nhau của read quorum và write quorum cùng giới hạn của công thức quorum đơn giản.
- Phân tích ví dụ ngân hàng, tồn kho, bảng tin và bộ đếm phân tán.
- Nhận diện các cách hiểu sai phổ biến về CAP.
- Thiết kế thử nghiệm partition và chọn consistency model theo invariant nghiệp vụ.

## 1. Vì sao CAP quan trọng?

Một hệ thống lưu dữ liệu trên ba replica A, B và C. Khi mạng hoạt động bình thường, các replica trao đổi cập nhật và có thể phối hợp để trả lời đọc/ghi. Nếu liên kết giữa A và nhóm B/C bị đứt, hệ thống có hai vùng mạng không thể trao đổi dữ liệu trong thời gian partition.

```mermaid
flowchart LR
    subgraph L[Partition trái]
        A[Replica A]
        C1[Client X]
        C1 --> A
    end
    subgraph R[Partition phải]
        B[Replica B]
        C[Replica C]
        C2[Client Y]
        C2 --> B
        B <--> C
    end
    A <-.->|Liên kết bị đứt| B
```

Trong lúc này, mỗi phía có thể vẫn chạy bình thường về CPU và bộ nhớ. Vấn đề là các phía không thể trao đổi thông điệp cần thiết để biết trạng thái của nhau. Một yêu cầu ghi ở phía trái có thể chưa đến phía phải; phía phải không thể tự biết chắc liệu một ghi mới đã hoàn tất ở phía trái hay chưa.

CAP giúp đặt câu hỏi thiết kế: khi mất liên lạc giữa các replica, dịch vụ nên chờ để giữ thứ tự nhất quán hay tiếp tục trả lời bằng dữ liệu cục bộ?

## 2. Ba thành phần của CAP

### 2.1. Consistency — tính nhất quán tuyến tính

Trong cách phát biểu hình thức phổ biến của CAP, **C** là *atomic consistency*, thường được diễn giải bằng **linearizability**.

Một lịch sử thao tác là linearizable nếu mỗi thao tác có thể được xem như xảy ra tức thời tại một thời điểm nằm giữa lúc client gọi và lúc nhận kết quả, đồng thời thứ tự đó tôn trọng thời gian thực: nếu thao tác A hoàn tất trước khi thao tác B bắt đầu, A phải đứng trước B trong thứ tự tuyến tính.

Ví dụ, một client ghi `balance = 80` và nhận thành công. Sau khi lần ghi đó hoàn tất, một client khác bắt đầu đọc số dư. Nếu đọc thành công, nó phải quan sát giá trị mới nhất theo thứ tự tuyến tính, không thể trả về số dư cũ `100` như thể lần ghi chưa xảy ra.

**C trong CAP không đồng nghĩa với mọi khái niệm consistency trong hệ phân tán.** Nó không chỉ có nghĩa “các replica cuối cùng giống nhau”, và cũng không phải consistency theo nghĩa ràng buộc dữ liệu trong ACID. Eventual consistency yếu hơn linearizability.

### 2.2. Availability — khả dụng theo định nghĩa CAP

Availability trong CAP có nghĩa: mọi yêu cầu được gửi đến một node không bị lỗi đều nhận được phản hồi trong thời gian hữu hạn; node không được treo vô hạn vì đang chờ một node khác. Khi đánh giá một API, phản hồi từ chối thao tác vì thiếu quorum (chẳng hạn “unavailable, hãy thử lại”) được xem là thao tác đó không được phục vụ, nên hệ thống đã hy sinh availability cho request ấy.

Định nghĩa này chặt hơn cách nói thông thường “website vẫn mở” hoặc “server có uptime cao”. Một API trả HTTP 503 cho các yêu cầu ghi ở phía mất quorum có thể vẫn có máy chủ đang chạy, nhưng các yêu cầu đó không thỏa availability theo định nghĩa CAP.

Ngược lại, một replica có thể trả về dữ liệu cũ và vẫn đang phản hồi; hệ thống có thể thỏa availability nhưng không thỏa linearizability.

### 2.3. Partition tolerance — khả năng chịu phân vùng mạng

Network partition xảy ra khi một số node không thể trao đổi thông điệp với các node khác trong thời gian đủ dài để hệ thống phải xử lý như hai vùng mạng riêng biệt. Nguyên nhân có thể là:

- Đứt cáp, lỗi switch/router hoặc cấu hình mạng sai.
- Packet bị drop, lọc hoặc trì hoãn kéo dài.
- Firewall hoặc network policy chặn một chiều lưu lượng.
- Lỗi liên kết giữa các availability zone hoặc trung tâm dữ liệu.
- Node vẫn chạy nhưng không thể liên lạc với phần còn lại của cluster.

Partition khác với crash của một node. Một node crash không phản hồi vì bản thân node ngừng hoạt động; trong partition, node có thể vẫn nhận request từ client cục bộ nhưng không liên lạc được với replica khác.

Trong phát biểu CAP, partition tolerance có nghĩa hệ thống vẫn phải xử lý được tình huống thông điệp giữa các nhóm node bị mất hoặc không thể truyền qua partition. Trong hệ thống phân tán thực tế, không thể giả định mạng sẽ luôn kết nối hoàn hảo, nên P thường là điều kiện phải tính đến trong thiết kế. Câu hỏi quan trọng là hệ thống phản ứng ra sao khi partition xảy ra.

## 3. Trực giác của định lý: hai replica và một lần ghi

Xét một khóa dữ liệu `x` được sao chép trên hai node A và B. Ban đầu cả hai đều lưu `x = 0`.

1. Mạng giữa A và B bị partition.
2. Client W gửi `write(x = 1)` đến A.
3. A trả lời thành công cho W.
4. Sau khi W đã nhận thành công, client R gửi `read(x)` đến B.

Theo linearizability, lần ghi đã hoàn tất trước khi lần đọc bắt đầu, nên lần đọc phải trả `1` hoặc giá trị mới hơn theo thứ tự hợp lệ. Nhưng B không nhận được thông điệp ghi từ A và chỉ biết giá trị cũ `0`.

```mermaid
sequenceDiagram
    participant W as Client ghi
    participant A as Replica A
    participant B as Replica B
    participant R as Client đọc
    Note over A,B: Network partition
    W->>A: write(x = 1)
    A-->>W: success
    R->>B: read(x)
    alt B trả lời ngay với dữ liệu cục bộ
        B-->>R: x = 0 (vi phạm linearizability)
    else B chờ thông tin từ A hoặc từ chối
        B--xR: Không có phản hồi hợp lệ trong thời hạn
    end
```

B có hai lựa chọn cơ bản:

- Trả về `0` ngay để tiếp tục phục vụ: request được đáp ứng nhưng thứ tự nhất quán tuyến tính bị vi phạm.
- Chờ A, chờ quorum hoặc từ chối request vì không thể xác minh giá trị mới nhất: giữ được tính nhất quán, nhưng không bảo đảm availability cho request ở phía B.

B không thể biết chắc có lần ghi nào vừa hoàn tất ở A nếu thông tin không thể truyền qua partition. Nếu B luôn đoán `1`, sẽ có những lịch sử khác trong đó A chưa ghi và kết quả đoán sai. Đây là trực giác cốt lõi của CAP.

## 4. CP và AP trong thời gian partition

Các nhãn CP và AP mô tả ưu tiên thiết kế khi partition xảy ra.

### CP — ưu tiên consistency và partition tolerance

Hệ thống CP giữ linearizability bằng cách chỉ cho phép thao tác cần phối hợp được commit khi có đủ điều kiện, thường là quorum hoặc leader hợp lệ. Phía không thể liên lạc với quorum sẽ chờ, timeout hoặc trả lỗi.

Ví dụ cluster có ba replica và yêu cầu majority gồm hai replica:

- Nếu mạng chia thành nhóm 2 node và nhóm 1 node, nhóm 2 có thể tiếp tục commit; node lẻ không có quorum nên không được tự ý commit ghi mới.
- Nếu client chỉ tiếp cận được node lẻ, request có thể không được phục vụ dù node đó vẫn chạy.
- Khi kết nối phục hồi, node lẻ đồng bộ lại lịch sử đã commit.

CP không có nghĩa “toàn hệ thống luôn ngừng hoạt động khi partition”. Phía có quorum vẫn có thể phục vụ. Phía không có đủ thông tin để bảo đảm thứ tự sẽ hy sinh availability.

### AP — ưu tiên availability và partition tolerance

Hệ thống AP tiếp tục phản hồi request ở các phía còn hoạt động, kể cả khi không thể phối hợp với mọi replica. Điều này có thể khiến hai phía chấp nhận các cập nhật khác nhau và tạm thời có trạng thái không đồng nhất.

Ví dụ:

- Replica A nhận `displayName = "An"`.
- Replica B đồng thời nhận `displayName = "Bình"`.
- Khi mạng phục hồi, hệ thống cần quy tắc hợp nhất: chọn một giá trị theo chính sách, giữ lịch sử phiên bản hoặc yêu cầu nghiệp vụ giải quyết.

AP thường đi cùng eventual consistency hoặc một mô hình nhất quán yếu hơn linearizability. Tuy nhiên, chỉ gắn nhãn AP không tự bảo đảm hội tụ; hệ thống vẫn cần replication, versioning và conflict resolution đúng.

### So sánh CP và AP

| Khía cạnh trong lúc partition | CP | AP |
|---|---|---|
| Ưu tiên | Linearizability/consistency mạnh | Phản hồi request ở các replica còn hoạt động |
| Phía không có quorum | Có thể chờ, timeout hoặc từ chối thao tác | Có thể tiếp tục đọc/ghi cục bộ |
| Trạng thái giữa replica | Không cho commit các lịch sử xung đột không thể phối hợp | Có thể tạm thời khác nhau |
| Sau khi mạng phục hồi | Đồng bộ trạng thái đã commit | Cần merge/conflict resolution và hội tụ |
| Rủi ro chính | Request bị gián đoạn ở phía không có quorum | Đọc cũ, ghi xung đột hoặc cần xử lý hợp nhất |

CP và AP là cách tóm tắt đánh đổi, không phải nhãn cố định áp dụng cho mọi thao tác của một sản phẩm. Một hệ thống có thể dùng linearizable write cho số dư, nhưng cho phép đọc cache cũ ở một số màn hình ít quan trọng.

## 5. Vì sao không nên hiểu CAP là “chọn hai trong ba” một cách máy móc?

Cách ghi nhớ “Consistency, Availability, Partition tolerance — chỉ chọn được hai” dễ gây hiểu nhầm. Cách diễn giải chính xác hơn:

- Khi mạng không bị partition, hệ thống có thể cung cấp consistency mạnh và availability đồng thời.
- Khi partition xảy ra, không thể bảo đảm cả linearizability lẫn availability cho mọi request trên các node không lỗi.
- Partition tolerance mô tả cách hệ thống xử lý việc thông điệp không thể truyền giữa các vùng mạng; nó không phải một nút cấu hình có thể tùy ý tắt trong hệ thống phân tán thực tế.

Một hệ thống đơn node không có replica qua mạng có thể tránh một số tình huống partition giữa replica, nhưng đó không phải lựa chọn phù hợp để nói một hệ thống phân tán “chọn CA” trong môi trường mạng có thể bị chia cắt.

### Availability không có nghĩa là mọi tính năng vẫn hoạt động

Một dịch vụ có thể vẫn trả lời health check, phục vụ static content hoặc cho phép đọc dữ liệu cache trong khi từ chối thao tác ghi cần quorum. Do đó, cần xác định availability đang nói đến thao tác nào và đối tượng nào.

Ví dụ, `GET /profile` có thể đọc từ cache cục bộ còn `POST /transfer` cần linearizable commit. Một API tổng thể không thể được gắn nhãn CP/AP mà không mô tả semantics từng thao tác.

## 6. Quorum: phối hợp bằng một tập replica

Nhiều hệ thống sao chép dùng **quorum**: một thao tác chỉ được xem là hoàn tất sau khi nhận xác nhận từ đủ số replica theo giao thức.

Giả sử có N replica. Một read quorum có kích thước R và một write quorum có kích thước W. Nếu:

\[
R + W > N
\]

thì mọi read quorum và write quorum có ít nhất một replica giao nhau, với giả định membership cố định và các quorum được chọn trong cùng tập N replica.

Ví dụ N = 3, R = 2, W = 2:

- Ghi cần xác nhận từ ít nhất hai replica.
- Đọc cần truy vấn ít nhất hai replica.
- Hai tập bất kỳ có kích thước 2 trong tập 3 phải giao nhau ở ít nhất một replica.

```mermaid
flowchart LR
    subgraph W[Write quorum: W = 2]
        A[Replica A]
        B[Replica B]
    end
    subgraph R[Read quorum: R = 2]
        B2[Replica B]
        C[Replica C]
    end
    B -.->|Replica giao nhau| B2
```

Sự giao nhau giúp một lần đọc có cơ hội nhìn thấy dấu vết của lần ghi đã được xác nhận. Nhưng công thức `R + W > N` **không tự nó chứng minh linearizability**. Hệ thống còn cần quy tắc version/order, xử lý ghi đồng thời, lựa chọn giá trị mới nhất và bảo đảm giao thức commit. Một số hệ thống dùng leader hoặc consensus để tạo thứ tự commit duy nhất.

### Write quorum và giao nhau giữa các lần ghi

Để hai write quorum bất kỳ luôn giao nhau trong tập N replica, điều kiện đơn giản là:

\[
2W > N
\]

Đây là quorum đa số (*majority quorum*). Nếu N = 3 thì W = 2; nếu N = 5 thì W = 3.

Sự giao nhau là một thành phần hữu ích để ngăn hai lịch sử ghi độc lập cùng được xem là hợp lệ, nhưng vẫn cần giao thức xác định thứ tự và xử lý replica cũ. Không nên dùng phép tính quorum thay cho đặc tả consistency của hệ thống. Một số hệ thống dùng *sloppy quorum* có thể ghi tạm lên node thay thế khi replica đích không reachable; khi đó không thể áp dụng máy móc phép tính trên tập N replica danh nghĩa mà phải hiểu cách hệ thống định nghĩa quorum và hinted handoff.

## 7. Quorum trong một partition cụ thể

Giả sử cluster có ba replica A, B, C và write quorum là hai.

### Partition 2 + 1

```mermaid
flowchart LR
    subgraph Majority[Nhóm có quorum]
        A[Replica A]
        B[Replica B]
        A <--> B
    end
    subgraph Minority[Nhóm không có quorum]
        C[Replica C]
    end
    A <-.->|Partition| C
    B <-.->|Partition| C
```

Nhóm A/B có thể đạt quorum và tiếp tục commit. C không thể tự commit ghi cần quorum vì không thể xác nhận với replica còn lại. Nếu C vẫn tự nhận ghi thành công, nó có thể tạo một lịch sử xung đột với nhóm majority.

### Partition 1 + 1 + 1

Không nhóm nào có đủ hai replica. Hệ thống dựa trên majority quorum có thể phải dừng các thao tác cần commit ở cả ba phía cho đến khi liên lạc được khôi phục hoặc membership được thay đổi an toàn.

### Partition 2 + 2 trong cluster bốn node

Nếu quorum cần ba trên bốn, cả hai phía đều chỉ có hai node nên không phía nào commit được. Đây là hành vi CP: giữ an toàn của lịch sử bằng cách không cho một phía tự tạo commit khi thiếu quorum.

## 8. Consensus và vai trò của leader

Các thuật toán consensus như **Raft** hoặc **Paxos** giúp nhiều node đồng thuận về một lịch sử thao tác hoặc thứ tự commit, kể cả khi một số node lỗi hoặc mạng bị phân vùng trong giới hạn mô hình.

Trong mô hình leader-based phổ biến:

1. Một node giữ vai trò leader trong một term/epoch.
2. Client gửi ghi đến leader.
3. Leader ghi entry vào log và gửi replication đến follower.
4. Khi đủ quorum xác nhận theo giao thức, entry được commit.
5. Các node áp dụng entry đã commit theo thứ tự log.

Nếu partition chia cluster, chỉ phía có thể duy trì quorum và vai trò leader hợp lệ mới có thể tiếp tục commit. Node ở minority có thể vẫn nhận packet mạng nhưng không được tự coi một ghi là đã commit.

### Leader failover có thể làm giảm availability tạm thời

Khi leader mất liên lạc, các node cần phát hiện lỗi và bầu leader mới. Trong khoảng thời gian bầu cử, một số request có thể timeout hoặc retry. Sau khi leader mới được chọn, hệ thống tiếp tục theo lịch sử đã commit.

Timeout không chứng minh node kia đã chết; nó chỉ cho biết không nhận được phản hồi trong thời hạn. Trong mạng bất đồng bộ, một node chậm và một node lỗi có thể trông giống nhau. Consensus protocol phải dùng term, log matching, quorum và cơ chế fencing để ngăn leader cũ tiếp tục ghi như thể nó vẫn có quyền.

### Linearizable read cũng cần được xác minh

Không phải cứ đọc từ leader là tự động linearizable trong mọi thời điểm. Leader có thể cần xác minh vẫn còn quyền lãnh đạo và đã biết commit index mới nhất, ví dụ qua read-index hoặc quorum check; lease-based read cần giả định thời gian an toàn. Đọc trực tiếp từ follower chưa bắt kịp thường có thể trả dữ liệu cũ.

## 9. Ví dụ nghiệp vụ: chọn consistency hay availability

### Số dư ngân hàng và chuyển tiền

Giả sử tài khoản có 100 đơn vị. Client A chuyển 80 sang tài khoản khác; cùng lúc client B cố chuyển 50 từ cùng tài khoản.

Nếu cả hai phía partition đều nhận ghi dựa trên số dư cũ 100, hệ thống có thể chấp nhận tổng 130 và tạo số dư âm khi hợp nhất. Nếu invariant “không chi tiêu vượt số dư” là bắt buộc, thao tác cần một thứ tự commit mạnh và kiểm tra số dư nguyên tử.

Thiết kế CP thường yêu cầu quorum/leader cho giao dịch. Phía không có quorum từ chối hoặc chờ, dù điều đó làm một số người dùng không giao dịch được trong thời gian partition.

### Tồn kho thương mại điện tử

Một sản phẩm chỉ còn một đơn vị. Hai kho hoặc hai vùng mạng cùng nhận đơn đặt hàng cuối cùng. Nếu cả hai đều chấp nhận để giữ availability, hệ thống có thể bán vượt tồn kho.

Nếu không được phép oversell, reservation cần phối hợp mạnh hoặc phân chia quyền sở hữu tồn kho trước (ví dụ escrow/stock allocation có giới hạn). Nếu nghiệp vụ cho phép đặt hàng chờ xác nhận, hệ thống có thể nhận yêu cầu tạm thời và xử lý xung đột sau, nhưng phải thể hiện rõ trạng thái “đang chờ” thay vì khẳng định đơn hàng đã được xác nhận.

### Bảng tin và lượt thích

Một bảng tin có thể chấp nhận người dùng đọc bản cập nhật hơi cũ hoặc lượt thích hiển thị chậm vài giây. Hệ thống có thể ưu tiên availability và hợp nhất cập nhật sau partition. Cần giữ các quan hệ nhân quả quan trọng, chẳng hạn bình luận không xuất hiện trước bài viết mà nó trả lời.

### Bộ đếm phân tán

Lượt xem hoặc số lần nhấn thích có thể được tăng cục bộ trên nhiều replica và hợp nhất bằng kiểu dữ liệu phù hợp như CRDT counter. Đây là lựa chọn AP/eventual cho dữ liệu có thể cộng dồn. Không thể áp dụng phép cộng đơn giản cho mọi nghiệp vụ: số dư tài khoản, tồn kho giới hạn và số ghế còn lại cần invariant khác.

| Tính năng | Invariant chính | Hướng thiết kế thường gặp |
|---|---|---|
| Chuyển tiền | Không tạo lịch sử ghi mâu thuẫn hoặc chi tiêu vượt số dư | Consensus/quorum, transaction tuyến tính |
| Đặt đơn vị hàng cuối | Không xác nhận vượt tồn kho | Reservation có phối hợp hoặc escrow; nếu nhận tạm phải nêu rõ trạng thái |
| Bảng tin | Giữ thứ tự nhân quả quan trọng, chấp nhận cập nhật trễ | Replication, causal/eventual consistency |
| Bộ đếm lượt xem | Hợp nhất các increment không mất dữ liệu | CRDT hoặc merge có tính kết hợp/phân phối phù hợp |

## 10. AP cần conflict resolution và hội tụ

Nếu các replica tiếp tục nhận ghi trong partition, khi mạng phục hồi chúng có thể chứa các giá trị khác nhau. Hệ thống cần xác định cách hợp nhất.

Các cách thường gặp:

- **Last-write-wins (LWW):** chọn phiên bản theo timestamp hoặc thứ tự ưu tiên. Dễ triển khai nhưng có thể làm mất cập nhật; đồng hồ lệch khiến kết quả bất ngờ.
- **Version vector/vector clock:** nhận biết quan hệ trước-sau và cập nhật concurrent; ứng dụng hoặc tầng lưu trữ quyết định merge khi không so sánh được.
- **CRDT:** dùng cấu trúc dữ liệu và phép merge được thiết kế để hội tụ khi nhận đủ cập nhật.
- **Application-level conflict resolution:** áp quy tắc nghiệp vụ, giữ cả hai phiên bản hoặc yêu cầu người dùng chọn.

Eventual convergence chỉ có thể đạt nếu cập nhật được truyền lại đầy đủ và quy tắc merge nhất quán. Nếu hệ thống bỏ quên một replica hoặc hai bên áp dụng quy tắc không giao hoán, dữ liệu có thể không hội tụ.

AP không có nghĩa dữ liệu sai vĩnh viễn. Nó cho phép trạng thái tạm thời khác nhau để tiếp tục phục vụ; hệ thống cần cơ chế đồng bộ và giải quyết xung đột sau đó.

## 11. CAP không quyết định mọi consistency model

CAP tập trung vào xung đột giữa linearizability và availability trong lúc partition. Nó không mô tả hết các mô hình yếu hơn hoặc các guarantee ứng dụng cần.

### Eventual consistency

Replica có thể trả các giá trị khác nhau trong thời gian replication lag nhưng cuối cùng hội tụ nếu cập nhật dừng và merge hoàn tất. Điều này không thỏa C của CAP nếu một read sau một write đã hoàn tất lại trả về giá trị cũ trong lịch sử cần linearizable.

### Causal consistency

Các thao tác có quan hệ nhân quả phải được quan sát theo thứ tự. Các cập nhật concurrent có thể được quan sát theo thứ tự khác nhau. Causal consistency có thể phù hợp cho bảng tin, bình luận hoặc cộng tác, nhưng không tự cung cấp linearizability cho mọi thao tác.

### Session guarantees

Read-your-writes và monotonic reads giúp một client không đọc lùi phiên bản trong session. Chúng cải thiện trải nghiệm nhưng không tự tạo thứ tự toàn cục giữa mọi client.

### Sequential consistency

Sequential consistency yêu cầu mọi tiến trình thấy cùng một thứ tự tuần tự giữ thứ tự chương trình của từng tiến trình, nhưng không nhất thiết tôn trọng thứ tự thời gian thực. C trong CAP thường là linearizability mạnh hơn.

## 12. CAP và PACELC

CAP tập trung vào thời điểm network partition. Trong điều kiện mạng bình thường, hệ thống vẫn phải chọn cách cân bằng consistency với latency và throughput.

Một cách mở rộng thường được nhắc đến là **PACELC**:

- Nếu có **P**artition, hệ thống phải cân nhắc **A**vailability hay **C**onsistency.
- **E**lse (khi không có partition), hệ thống cân nhắc **L**atency hay **C**onsistency.

PACELC giúp nhắc rằng phối hợp đồng bộ qua mạng thường làm tăng latency ngay cả khi không có partition. Đây là mô hình thảo luận bổ sung, không thay thế định lý CAP và cũng không phải phép phân loại duy nhất cho mọi kiến trúc.

Ví dụ, đọc từ follower gần người dùng có latency thấp nhưng có thể stale; đọc từ leader/quorum có thể mới hơn nhưng phải trao đổi thêm thông điệp. Một hệ thống có thể chọn chính sách khác nhau theo loại dữ liệu hoặc API.

## 13. Các ngộ nhận thường gặp

**“CAP nói hệ thống chỉ được chọn hai thuộc tính ở mọi thời điểm.”** Đánh đổi quan trọng xảy ra khi partition xuất hiện. Khi mạng khỏe, hệ thống có thể đồng thời cung cấp consistency mạnh và availability.

**“C trong CAP là mọi replica luôn có byte giống nhau.”** C là consistency tuyến tính của lịch sử thao tác, không yêu cầu mọi bản sao vật lý cập nhật cùng một nanosecond.

**“Availability nghĩa là server đang ping được.”** Availability CAP nói về phản hồi hợp lệ cho từng request đến node không lỗi; health check thành công không chứng minh mọi API đều khả dụng.

**“CP nghĩa là toàn bộ hệ thống tắt khi partition.”** Phía có quorum có thể tiếp tục; phía không có quorum phải từ chối hoặc chờ các thao tác cần phối hợp.

**“AP nghĩa là không có consistency.”** AP có thể có causal consistency, session guarantees hoặc eventual convergence; nó chỉ không bảo đảm linearizability cho mọi request trong partition.

**“Quorum R + W > N tự động bảo đảm linearizability.”** Giao nhau là điều kiện cấu trúc hữu ích, nhưng cần version ordering, commit protocol và quy tắc xử lý ghi đồng thời.

**“Một database luôn là CP hoặc AP.”** Một sản phẩm có thể cung cấp nhiều chế độ đọc/ghi khác nhau; phải đánh giá theo API, transaction, cấu hình và tình trạng partition.

**“Partition chỉ là server bị tắt.”** Partition là mất liên lạc giữa các node; các node có thể vẫn chạy và nhận request cục bộ.

**“Timeout chứng minh node đã chết.”** Timeout chỉ cho biết phản hồi không đến trong thời hạn; node có thể chậm hoặc bị cô lập.

## 14. Quy trình chọn thiết kế cho một tính năng

1. **Xác định invariant nghiệp vụ:** ví dụ số dư không âm, không bán vượt tồn kho, bình luận phải có bài gốc.
2. **Xác định thao tác cần tuyến tính:** ghi nào phải có thứ tự toàn cục? Đọc nào phải thấy ghi mới nhất?
3. **Xác định phạm vi partition:** node, zone hay datacenter nào có thể mất liên lạc? Client có thể tiếp cận những replica nào?
4. **Chọn hành vi khi thiếu quorum:** chờ, timeout, trả lỗi hay cho phép ghi cục bộ?
5. **Chọn replication protocol:** leader/consensus, quorum, multi-leader hoặc CRDT phù hợp.
6. **Thiết kế conflict resolution:** version, merge, LWW, CRDT hay quy trình nghiệp vụ.
7. **Định nghĩa API semantics:** phân biệt “đã nhận request”, “đã ghi cục bộ”, “đã commit quorum” và “đã hội tụ”.
8. **Thiết kế retry/idempotency:** client timeout có thể không biết write đã commit hay chưa; dùng request ID/idempotency key để tránh thực hiện lặp.
9. **Đặt timeout và observability:** đo quorum loss, replication lag, conflict rate, leader election và stale read.
10. **Kiểm thử partition:** xác nhận đúng phía tiếp tục phục vụ và đúng phía từ chối/chờ theo thiết kế.

## 15. Thực hành tư duy: kiểm thử partition 3 node

Giả sử có ba replica A, B, C, mỗi node lưu một khóa `inventory = 1`. Cluster dùng quorum 2 để commit.

### Kịch bản 1: mạng bình thường

1. Client gửi request đặt đơn vị cuối cùng.
2. Leader ghi reservation và nhận xác nhận từ ít nhất hai node.
3. API chỉ trả “đã xác nhận” sau khi transaction commit theo giao thức.
4. Đọc tuyến tính sau đó phải thấy reservation đã commit.

### Kịch bản 2: partition 2 + 1

1. A/B vẫn liên lạc được; C bị cô lập.
2. Client gọi phía A/B: cluster có thể commit qua quorum.
3. Client gọi trực tiếp C: C không được tự xác nhận reservation mới.
4. Sau khi mạng phục hồi, C đồng bộ log/trạng thái đã commit.

### Kịch bản 3: hệ thống ưu tiên AP

1. A và C bị partition nhưng cả hai vẫn nhận request.
2. A nhận reservation X, C nhận reservation Y cho cùng đơn vị cuối.
3. Cả hai phía trả phản hồi theo semantics đã công bố.
4. Khi mạng phục hồi, hệ thống phát hiện conflict và áp quy tắc merge/nghiệp vụ.
5. Nếu không thể giữ cả hai reservation, một đơn có thể phải chuyển sang chờ hoặc bị hủy; API cần thể hiện điều đó.

### Câu hỏi phân tích

- Kịch bản nào giữ được invariant “chỉ một reservation được xác nhận” trong thời gian partition?
- Kịch bản nào tiếp tục nhận request ở cả hai phía?
- Nếu client timeout sau khi gửi write, làm sao phân biệt request chưa đến server với write đã commit nhưng response bị mất?
- Khi mạng phục hồi, hệ thống cần kiểm tra và hợp nhất những trạng thái nào?

## 16. Kiểm thử và quan sát hệ thống thực tế

Một thử nghiệm CAP có thể dùng cluster thử nghiệm và fault injection để chia mạng thành các nhóm node. Không nên thử partition bằng cách chặn traffic tùy tiện trên hệ thống production.

### Những gì cần đo

- Tỷ lệ request thành công, timeout và lỗi theo từng phía mạng.
- Số lần ghi được xác nhận và quorum size thực tế.
- Leader election time và thời gian khôi phục commit.
- Replication lag và số phiên bản chưa hội tụ.
- Tỷ lệ stale read, conflict và merge.
- Thời gian phục hồi sau khi mạng kết nối lại.
- Số request retry và tỷ lệ duplicate được xử lý idempotent.

### Những assertion nên có

- Với API linearizable, không có read nào quan sát trạng thái cũ hơn một write đã hoàn tất trước khi read bắt đầu.
- Khi thiếu quorum, node CP không trả “commit thành công” cho một write chưa được commit.
- Với API AP, các response trong partition phù hợp với semantics đã công bố; conflict được phát hiện và cuối cùng hội tụ theo quy tắc.
- Sau phục hồi, không mất các write đã được hệ thống xác nhận theo cam kết durability.
- Retry cùng idempotency key không tạo hai thao tác nghiệp vụ độc lập.

## Câu hỏi tự kiểm tra

1. C, A và P trong CAP được định nghĩa như thế nào?
2. Vì sao C trong CAP thường được hiểu là linearizability thay vì eventual consistency?
3. Availability theo CAP khác uptime của server ở điểm nào?
4. Trong ví dụ hai replica, vì sao node B không thể vừa trả lời ngay vừa bảo đảm linearizability sau khi A đã xác nhận write?
5. CP và AP khác nhau thế nào khi partition xảy ra?
6. Với N = 3, quorum 2, partition 2 + 1 thì phía nào có thể tiếp tục commit?
7. Điều kiện `R + W > N` bảo đảm điều gì và không tự bảo đảm điều gì?
8. Vì sao leader-based consensus có thể làm request tạm thời unavailable khi leader mất?
9. Vì sao một hệ thống AP cần conflict resolution?
10. PACELC bổ sung góc nhìn nào ngoài CAP?

### Gợi ý trả lời

- C là consistency tuyến tính/atomic; A là mọi request đến node không lỗi nhận phản hồi hợp lệ; P là khả năng xử lý network partition.
- Eventual consistency chỉ yêu cầu hội tụ sau này; linearizability giữ thứ tự thời gian thực của thao tác đã hoàn tất.
- Uptime đo trạng thái dịch vụ/máy chủ; CAP availability xét phản hồi của từng request trong điều kiện lỗi mạng.
- B không biết write ở A đã xảy ra; trả dữ liệu cũ vi phạm consistency, còn chờ/từ chối làm mất availability cho request đó.
- CP từ chối/chờ ở phía thiếu quorum để giữ consistency; AP tiếp tục phản hồi và có thể tạo trạng thái khác nhau.
- Nhóm hai node có quorum; node lẻ không thể commit theo quorum 2.
- `R + W > N` tạo giao nhau giữa read và write quorum trong membership cố định; nó không tự tạo thứ tự commit tuyến tính.
- Các node cần bầu leader mới và xác minh log/quorum trước khi tiếp tục commit an toàn.
- Các phía có thể nhận cập nhật concurrent nên cần merge để hội tụ.
- PACELC xét thêm đánh đổi latency và consistency khi không có partition.

## Ghi nhớ

CAP nói rằng khi network partition thực sự xảy ra, hệ thống phân tán không thể đồng thời bảo đảm linearizability và phản hồi cho mọi request đến node không lỗi. CP ưu tiên consistency bằng cách yêu cầu quorum/leader và từ chối hoặc chờ ở phía thiếu quorum; AP ưu tiên availability bằng cách tiếp tục phục vụ, chấp nhận trạng thái tạm thời khác nhau và giải quyết xung đột sau. Quorum tạo giao nhau giữa các tập replica nhưng chỉ có ý nghĩa khi đi cùng protocol commit, version ordering và xử lý concurrent write đúng. Hãy xác định invariant nghiệp vụ trước khi chọn mô hình: số dư và tồn kho có thể cần phối hợp mạnh, trong khi bảng tin hoặc bộ đếm có thể chấp nhận hội tụ sau. CAP là công cụ phân tích hành vi trong partition, không phải nhãn đơn giản gắn cho toàn bộ một sản phẩm cơ sở dữ liệu.
