# Phân vùng mạng và cách hiểu đúng đánh đổi CAP ở mức nhập môn

Một nền tảng học trực tuyến đặt dịch vụ tại hai trung tâm dữ liệu để người học vẫn truy cập được khi một nơi xảy ra sự cố. Bình thường, dữ liệu được sao chép giữa hai nơi nên ứng dụng trả kết quả nhanh và thuận tiện. Nhưng một ngày, đường kết nối giữa hai trung tâm dữ liệu bị đứt: mỗi bên vẫn phục vụ được một số học viên, song không còn trao đổi thông tin đáng tin cậy với bên kia.

Giả sử học viên hoàn thành bài L10 ở trung tâm A, còn giảng viên cập nhật quyền xem L10 ở trung tâm B. Nếu cả hai trung tâm đều trả lời thành công ngay khi không liên lạc được nhau, ứng dụng có thể **không còn bảo đảm mọi thao tác được quan sát như một bản dữ liệu chung duy nhất**. Nếu hệ thống muốn giữ một quy tắc đọc–ghi mạnh cho dữ liệu ấy, có thể cần **từ chối hoặc trì hoãn một số thao tác** cho tới khi có đủ thông tin phối hợp.

Đó là tình huống mà **định lý CAP** giúp giải thích. Nhưng CAP thường bị diễn đạt sai thành “một cơ sở dữ liệu phải chọn đúng hai trong ba: Consistency, Availability, Partition tolerance”. Câu này dễ làm người mới nghĩ rằng có thể tùy ý bỏ khả năng chịu phân vùng mạng, hoặc rằng hệ nhất quán luôn chậm, hệ sẵn sàng luôn sai dữ liệu. Thực tế tinh tế hơn nhiều.

Bài **“Phân vùng mạng và cách hiểu đúng đánh đổi CAP ở mức nhập môn”**, thuộc chương **Hệ thống phân tán** trong mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, giải thích ba thuộc tính theo ngữ cảnh kỹ thuật, phân tích những kịch bản lịch sử thao tác, quorum, leader và replica, rồi liên hệ với tiến độ học, cấp chứng chỉ, phân quyền, API, mạng, hệ điều hành và dữ liệu bền vững. Mục tiêu là **biết đặt câu hỏi đúng khi một mạng phân tán bị chia cắt**, không dùng CAP như một nhãn quảng cáo sản phẩm.

## 1. Hệ thống phân tán bắt đầu từ nhiều máy và thông điệp

### 1.1. Một máy tính khác nhiều máy tính

Trên một máy, các thread có thể dùng chung RAM và primitive đồng bộ như mutex để bảo vệ biến. Trong hệ phân tán, những tiến trình ở các máy khác nhau thường liên lạc bằng **thông điệp qua mạng**, mỗi máy có:
- Bộ nhớ và tiến trình riêng.
- Đồng hồ, hệ điều hành và scheduler riêng.
- Khả năng bị crash/restart riêng.
- Hàng đợi mạng, kết nối và timeout riêng.
- Một phần dữ liệu hoặc bản sao dữ liệu.

Không thể giả định các máy cùng đọc một biến RAM tức thời hay dùng một mutex cục bộ là đủ để phối hợp mọi cập nhật.

### 1.2. Vì sao cần sao chép dữ liệu?

Một dịch vụ có thể triển khai dữ liệu lên nhiều replica vì:
- Muốn giảm thời gian đáp ứng cho người dùng ở nhiều vùng địa lý.
- Muốn hệ còn hoạt động khi một máy hỏng.
- Muốn phân tải đọc.
- Muốn bảo vệ trước một số sự cố phần cứng.
- Muốn bảo trì mà ít gián đoạn.

Tuy nhiên, mỗi replica mới tạo thêm câu hỏi: **khi một replica nhận bản ghi mới, replica khác biết lúc nào và theo thứ tự nào?** Đây là vấn đề giao tiếp, nhất quán và phục hồi, không chỉ là sao chép byte.

### 1.3. Một kiến trúc đơn giản

~~~text
              Người dùng
                /  \
               /    \
              v      v
         Trung tâm A  Trung tâm B
          Replica A    Replica B
               \        /
                \      /
             Đồng bộ trạng thái
~~~

Bình thường, A và B có thể gửi thông điệp và thống nhất trạng thái theo một giao thức. Khi kết nối giữa A và B ngắt, cả hai bên có thể vẫn nhận request của người dùng, nhưng không thể lập tức biết bên kia đang làm gì.

**Một máy còn chạy và một dịch vụ còn phục vụ được request không đồng nghĩa toàn hệ có thể đáp ứng mọi bảo đảm dữ liệu.**

### 1.4. Những kiểu lỗi quan trọng

- **Crash failure:** Máy hoặc process ngừng hoạt động.
- **Message loss:** Thông điệp bị mất.
- **Message delay:** Thông điệp đến chậm hơn dự kiến.
- **Network partition:** Hai nhóm node không thể trao đổi thông điệp đáng tin cậy trong một khoảng thời gian.
- **Clock skew:** Đồng hồ của các máy không hoàn toàn trùng nhau.
- **Byzantine behavior:** Một tác nhân có thể gửi thông tin sai hoặc hành xử tùy ý, cần mô hình chịu lỗi khác.

CAP tập trung vào khả năng giao tiếp bị phân vùng trong mô hình phân tán, **không phải** một định lý xử lý mọi dạng tấn công hoặc mọi vấn đề hiệu năng.

## 2. Phân vùng mạng (network partition) thực sự là gì?

### 2.1. Định nghĩa bằng khả năng giao tiếp

Một **network partition** xảy ra khi tập node trong hệ thống không thể trao đổi thông điệp với những node thuộc nhóm khác theo giả định cần thiết của hệ, trong khi một số node vẫn còn hoạt động và nhận request.

~~~text
Trước phân vùng:

     Node A <-----------> Node B
        \                   /
         \                 /
          +---- Node C ----+

Trong phân vùng:

    Nhóm 1                 Nhóm 2
   Node A <---> Node C      Node B
          X X X X X X X X
       Không trao đổi được
~~~

Đường bị đứt có thể ở giữa data center, zone, cụm mạng, hoặc do firewall, routing, congestion hay cơ chế điều khiển khiến thông điệp không tới. Không nhất thiết tất cả node đều ngừng chạy.

### 2.2. Phân vùng mạng khác crash

Nếu Node B ngừng hoạt động hoàn toàn, nó không thể phản hồi request. Nếu B vẫn hoạt động nhưng bị cô lập khỏi A và C, B **có thể** nhận request từ client nằm cùng phía và cố xử lý.

Đối với Node A, khi không nhận được phản hồi từ B, A có thể khó phân biệt:
- B đã crash.
- Mạng mất gói.
- B rất chậm.
- Thông điệp đang bị trì hoãn.
- B bị cô lập chỉ theo một hướng.

Đây là lý do **timeout là dấu hiệu nghi ngờ**, không phải bằng chứng chắc chắn node kia đã chết.

### 2.3. Partition có thể bất đối xứng

Đường A→B có thể hoạt động nhưng B→A bị lỗi, hoặc một loại lưu lượng được cho qua còn loại khác bị chặn. Trong đời thực, topology có thể phức tạp hơn “cắt đôi bằng một đường kẻ”.

Vì vậy các giao thức phải xét **khả năng trao đổi thông điệp thành công theo quy tắc của chúng**, chứ không chỉ một phép ping thành công ở một chiều.

### 2.4. Mạng chậm có thể giống mạng bị chia cắt

Giả sử server A đặt timeout 500 ms. Một thông điệp từ B mất 2 giây mới tới. A có thể kết luận B không phản hồi trong thời hạn của nó. Nhưng B không nhất thiết đã crash hoặc mất kết nối vĩnh viễn.

Trong hệ phân tán, **không thể suy ra “đã mất vĩnh viễn” chỉ từ việc chưa nhận phản hồi ở thời điểm hiện tại** nếu không có giả định giới hạn độ trễ hoặc cơ chế lỗi mạnh hơn.

### 2.5. Vì sao không thể đơn giản “tránh P”?

Một ứng dụng chạy trên nhiều máy nối mạng luôn có khả năng đường giao tiếp gặp lỗi. Nhà thiết kế có thể:
- Tăng số đường kết nối.
- Bố trí máy trong cùng zone.
- Dùng nhiều provider.
- Chọn topology tốt hơn.
- Giám sát và phục hồi nhanh.

Những giải pháp ấy **giảm xác suất/thời gian xảy ra phân vùng**, nhưng không biến mạng thành phương tiện không bao giờ mất thông điệp. Khi thật sự xảy ra phân vùng, hệ vẫn phải quyết định **phục vụ thao tác nào với bảo đảm gì**.

## 3. CAP là gì, và định lý thực sự nói về điều gì?

### 3.1. Ba chữ cái trong CAP

- **C — Consistency:** Trong ngữ cảnh định lý CAP thường nói đến tính nhất quán mạnh kiểu **linearizability** của một đối tượng phân tán, có thể hình dung như một bản ghi duy nhất với thứ tự thao tác phù hợp thời gian thực.
- **A — Availability:** Theo định nghĩa lý thuyết, **mỗi request được gửi tới một node không lỗi phải cuối cùng nhận được response**, ngay cả khi có phân vùng, không chỉ “API online 99,9%” như cách dùng availability trong vận hành.
- **P — Partition tolerance:** Hệ tiếp tục hoạt động trong mô hình mà **thông điệp giữa một số nhóm node có thể bị mất hoặc trì hoãn vô hạn**, và phải xét hành vi dưới tình huống đó.

Cần đọc cả định nghĩa và giả định của mô hình. Đặc biệt, **CAP-C không phải chữ C trong ACID**; chúng có liên hệ khi thiết kế DB nhưng không phải cùng một định nghĩa.

### 3.2. Câu phát biểu đúng ở mức nhập môn

Một cách phát biểu hữu ích:

> Khi mạng bị phân vùng, một hệ có bản sao dữ liệu ở nhiều phía không thể đồng thời luôn trả lời thành công mọi yêu cầu trên các node vẫn hoạt động và duy trì một lịch sử đọc–ghi linearizable cho cùng đối tượng nếu những thao tác ấy cần sự phối hợp không thể thực hiện qua đường bị đứt.

Phát biểu cần được hiểu theo **mô hình và thao tác đang xét**, không phải một lời cấm tất cả server được phép phản hồi bất cứ gì.

### 3.3. “Chọn hai trong ba” vì sao dễ gây hiểu lầm?

Cách nói phổ biến:

~~~text
Chọn C + A, hoặc C + P, hoặc A + P
~~~

dễ gây ba nhầm lẫn:

1. **P không phải một tiện ích tùy chọn** đối với hệ phân tán thực tế: partition có thể xảy ra dù không muốn.
2. **Đánh đổi cốt lõi xuất hiện trong lúc partition** đối với những thao tác cần liên lạc qua ranh giới bị đứt. Khi mạng bình thường, nhiều hệ có thể cho cả đọc/ghi nhất quán mạnh và phản hồi thành công với điều kiện tải/lỗi phù hợp.
3. **C và A không phải nút bật/tắt tuyệt đối** của sản phẩm: những API, key, kiểu thao tác, mức nhất quán và vị trí client khác nhau có thể có hành vi khác nhau.

Cách đặt câu hỏi hiệu quả hơn:

**“Khi các replica không thể trao đổi thông điệp, thao tác nào cần giữ một thứ tự dữ liệu toàn cục, và thao tác nào được phép trả kết quả từ trạng thái cục bộ?”**

### 3.4. CAP không nói rằng mạng nhanh hay chậm

CAP là một kết quả về **khả năng bảo đảm tính chất dưới lỗi giao tiếp**, không phải công thức ước lượng:
- Mbps băng thông.
- P95 API latency.
- Throughput database.
- Chi phí cloud.
- Số replica tối ưu.

Các đặc tính hiệu năng có thể chịu ảnh hưởng bởi cơ chế nhất quán, nhưng muốn biết tốc độ cần đo và phân tích thêm **quorum, round-trip, disk I/O, serialization, index và workload**.

### 3.5. CAP không phải toàn bộ lý thuyết hệ phân tán

Hệ thực tế còn phải xét:
- Durability và backup.
- Consistency level cụ thể hơn linearizability/eventual.
- Atomic transaction nhiều đối tượng.
- Isolation.
- Failure recovery.
- Network latency ngoài trường hợp partition.
- Security và authorization.
- Chi phí vận hành và khả năng mở rộng.
- Các mục tiêu SLO theo request.

CAP là **một công cụ lập luận tập trung**, không phải bảng chọn database hoàn chỉnh.

## 4. Consistency trong CAP: đọc–ghi như một bản sao duy nhất

### 4.1. Đối tượng chia sẻ và lịch sử thao tác

Ta bắt đầu bằng một key đơn giản:

~~~text
Key: lesson:L10:visibility
Value ban đầu: public
~~~

Hai replica A và B cùng giữ bản sao logic của key này. Ứng dụng có các thao tác:
- WRITE(key, newValue).
- READ(key) trả về value đã ghi theo hợp đồng.

Để phân tích consistency, ta xét **thời điểm request bắt đầu, lúc trả response, giá trị nhận được và sự chồng lấn giữa các thao tác**. Không thể chỉ nhìn trạng thái ở cuối ngày.

### 4.2. Linearizability: tính nguyên tử theo thứ tự thời gian thực

Một lịch sử thao tác được gọi là **linearizable** nếu có thể tưởng tượng mỗi thao tác đã hoàn thành xảy ra tức thời tại **một điểm nào đó giữa lúc gọi và lúc trả kết quả**, sao cho:

1. Các thao tác tuân thủ **đặc tả tuần tự** của đối tượng.
2. Nếu thao tác X **hoàn thành trước khi** thao tác Y **bắt đầu**, X phải đứng trước Y trong thứ tự logic.
3. Những thao tác chồng lấn có thể được sắp thứ tự phù hợp với kết quả và đặc tả.

Đây là **một tính chất của lịch sử quan sát được**, không nhất thiết có một bản sao vật lý duy nhất hay mọi node ghi vào RAM cùng thời điểm.

### 4.3. Ví dụ một lịch sử linearizable

~~~text
Thời gian ------------------------------------------>

Client A: WRITE(x = 7) ------- OK
Client B:                          READ(x) ---> 7
~~~

WRITE đã trả OK **trước** khi READ bắt đầu; nếu READ trên cùng đối tượng trả 7 và không có ghi khác, lịch sử phù hợp linearizability.

Ví dụ tiếp theo cũng có thể hợp lệ:

~~~text
Client A: WRITE(x = 7) ----------- OK
Client B:           READ(x) ------------> 0
~~~

Vì READ bắt đầu khi WRITE vẫn đang diễn ra, hai thao tác **chồng lấn**; READ trả giá trị cũ có thể phù hợp với một thứ tự tuần tự đặt READ trước điểm linearization của WRITE. Không thể kết luận sai chỉ vì nhìn timestamp bắt đầu mà không xét khoảng thực thi.

### 4.4. Ví dụ vi phạm sau một WRITE đã hoàn tất

~~~text
Ban đầu x=0

Client A -> Replica A: WRITE(x=7) ---> OK

                       Một khoảng sau

Client B -> Replica B: READ(x)  -----> 0
~~~

Nếu không có ghi khác, WRITE thành công đã hoàn tất trước khi READ bắt đầu, nhưng READ thấy 0. Với mô hình một key register và giao diện đã cam kết linearizability, lịch sử này **không hợp lệ**.

Một hệ eventual consistency có thể vẫn coi READ 0 là **đúng theo hợp đồng yếu hơn**. Vấn đề nằm ở **bảo đảm đã công bố**, không phải cứ đọc cũ thì có bug trong mọi hệ.

### 4.5. Linearizability không có nghĩa mọi đọc luôn thấy “đúng giờ nhất”

Hai client không có đồng hồ tuyệt đối đồng bộ. Định nghĩa dựa vào thứ tự thực tế của **sự kiện gọi và trả kết quả** (real-time precedence), không yêu cầu mọi timestamp trên server trùng nhau.

Một read chồng lấn với write có thể thấy cũ hoặc mới tùy thứ tự hợp lệ. Không nên đồng nhất linearizability với “mọi replica cập nhật bytes tại cùng thời điểm vật lý”.

### 4.6. Đọc trên một object khác giao dịch nhiều object

CAP thường được giới thiệu với một **read/write register** có bản sao. Một database có thể cung cấp linearizable operation cho một key nhưng **không tự suy ra transaction nguyên tử xuyên nhiều key**.

Ví dụ:
- key A là số suất còn lại.
- key B là enrollment của học viên.

Muốn cập nhật cả hai như một transaction cần thêm phạm vi atomicity/isolation phù hợp. **Consistency mạnh của từng key không tự tạo giao dịch nhiều key nguyên tử**.

### 4.7. Linearizability khác serializability

- **Serializability**: Các transaction cho kết quả tương đương một thứ tự tuần tự hợp lệ, nhưng định nghĩa cơ bản không bắt buộc tôn trọng thứ tự thời gian thực của mọi transaction không chồng lấn.
- **Strict serializability**: Kết hợp serializability với thứ tự thời gian thực; mạnh hơn serializability cơ bản.

Hai tính chất này thuộc phân tích transaction. **Linearizability** thường diễn đạt cho thao tác trên object; khi bàn tới transaction phải xác định lịch sử và abstraction được áp dụng.

Không đánh đồng **CAP-C** với toàn bộ chữ **Consistency của ACID**, vốn liên quan các bất biến hợp lệ khi transaction biến đổi trạng thái.

## 5. Availability trong CAP: không chỉ là uptime

### 5.1. Định nghĩa trong mô hình lý thuyết

Trong phát biểu CAP, availability thường được hiểu là:

> Mỗi request được gửi tới một node **không bị lỗi** cuối cùng phải nhận được một response hợp lệ theo thao tác, kể cả trong điều kiện partition của mô hình.

Nếu một replica vẫn sống và nhận request nhưng mãi không trả lời vì phải chờ replica bị cô lập, nó **không đáp ứng** thuộc tính availability này. Việc trả lỗi “không phục vụ” cho mọi request không nên được coi là vừa đạt availability của thao tác vừa giữ consistency một cách miễn phí: cần phân biệt response bình thường với refusal/unavailable.

### 5.2. Availability trong vận hành là khái niệm khác

Một SLO có thể nói “99,95% request trong tháng trả HTTP 2xx hoặc 3xx trong 300 ms”. Đây là **operational availability**, có thời hạn, phạm vi và phương pháp đo.

CAP-A không tự quy định:
- 99,95% uptime.
- P99 dưới 300 ms.
- Error budget theo tháng.
- Không có request nào timeout trong vận hành.

Không được thay hai khái niệm bằng nhau khi thảo luận kiến trúc.

### 5.3. Một câu trả lời lỗi có được tính không?

Trong hệ thực tế, trả HTTP 503 hoặc lỗi “không có quorum” có thể là cách **giữ dữ liệu an toàn**, thừa nhận request không thể được phục vụ theo hợp đồng mạnh tại thời điểm ấy. Đó **không phải** cùng kết quả với việc thao tác ghi thành công.

Nếu người dùng hỏi “có đọc được bài học không?”, server trả “tạm thời không thể xác minh quyền” là một response HTTP hợp lệ ở tầng giao thức nhưng **không phải hoàn thành thành công yêu cầu đọc bài**. Cần nêu rõ availability metric đang đếm loại kết quả nào.

### 5.4. Từ chối ghi nhưng vẫn phục vụ đọc có thể là chính sách hợp lý

Một hệ có thể cho phép:
- Đọc metadata public từ bản sao cache.
- Không cho cập nhật quyền truy cập khi mất quorum.
- Đọc trạng thái thanh toán từ leader có quorum.
- Ghi telemetry vào buffer tạm nếu chính sách cho phép.
- Từ chối cấp chứng chỉ cho tới khi kiểm tra được uniqueness.

Vì vậy không nhất thiết phải chọn “toàn database tắt” hoặc “toàn database trả stale data”. **Đánh đổi có thể diễn ra theo endpoint, loại dữ liệu và thao tác**.

### 5.5. Những giả định cần nói rõ

Nếu không có node nào reachable từ client, service không thể trả response dù replication hoàn hảo. Availability trong CAP là tính chất đặt trong **mô hình node đang hoạt động và request tới được node đó**.

Trong vận hành, lỗi DNS, load balancer, client offline, firewall, credentials, CPU exhaustion và vô số nguyên nhân khác cũng làm ứng dụng không truy cập được. CAP **không bao phủ mọi kiểu mất khả dụng**.

## 6. Chứng minh trực giác của đánh đổi CAP bằng hai replica

### 6.1. Bối cảnh

Giả sử hai replica A và B đều phục vụ cùng một key x:

~~~text
Ban đầu:
    A.x = 0
    B.x = 0

Đường A <----X----> B bị ngắt.
~~~

Ở thời điểm này, một client vẫn kết nối tới A, client khác vẫn kết nối tới B. Các replica không thể gửi thông điệp qua chỗ đứt để biết tình trạng của nhau.

### 6.2. Client ghi ở A

~~~text
Client 1 --> A: WRITE(x=1)

A chọn trả OK trước khi có xác nhận từ B
=> A.x có thể là 1
=> B.x vẫn là 0 trong thời gian không liên lạc
~~~

Nếu hệ yêu cầu **write thành công ở cả hai phía**, A không thể biết B đã thấy giá trị 1 khi liên kết đang đứt. A có thể chờ hoặc từ chối, tức đánh đổi availability đối với WRITE tại A.

### 6.3. Client đọc tại B

~~~text
Sau khi A đã trả WRITE OK

Client 2 --> B: READ(x)

B chỉ biết trạng thái cục bộ x=0
~~~

B có hai hướng thiết kế:

- **Trả x=0 ngay:** Đọc thành công với dữ liệu cục bộ, nhưng vi phạm linearizability nếu READ bắt đầu sau WRITE(x=1) đã hoàn tất.
- **Chờ phối hợp hoặc từ chối đọc:** Giữ khả năng không trả sai theo hợp đồng mạnh, nhưng request đọc tại B không có kết quả thành công sẵn có trong thời gian partition.

B không thể phân biệt hai thế giới chỉ từ trạng thái local:
1. A chưa hề nhận WRITE.
2. A đã nhận và xác nhận WRITE(x=1) nhưng thông điệp không tới B.

Đây là **lập luận indistinguishability**: nếu hai lịch sử khác nhau trông giống hệt nhau đối với B, B không thể trả lời cùng một giá trị mà đồng thời đáp ứng cả yêu cầu cũ/mới trong mọi lịch sử.

### 6.4. Điều gì nếu A không trả WRITE OK?

Nếu A chọn chờ B xác nhận rồi mới báo thành công, hệ có thể **giữ tính nhất quán mạnh**, nhưng client ở A sẽ bị trì hoãn hoặc nhận lỗi khi mạng chưa phục hồi. Đây là hành vi **ưu tiên C trong lúc P xảy ra**, chấp nhận giảm availability của thao tác.

### 6.5. Vì sao không thể đợi “chỉ một chút là biết”?

Không có cơ sở chắc chắn khi nào mạng phục hồi trong mô hình partition không giới hạn. Chờ 1 giây, 10 giây hoặc 1 giờ không biến một thông điệp không thể gửi thành đã được xác nhận.

Timeout chỉ quy định **ngừng đợi sau bao lâu**, không chứng minh bên kia không có ghi mới. Nếu bỏ qua xác nhận và báo OK, ta đã chọn một hợp đồng nhất quán khác.

### 6.6. Một sơ đồ quyết định

~~~text
                 Có partition
                      |
                      v
            Request cần trạng thái
              nhất quán toàn cục?
                 /           \
               Có             Không/được phép stale
                |                   |
                v                   v
      Có quorum/đủ phối hợp?  Có thể phục vụ local
          /        \          theo hợp đồng yếu hơn
        Có          Không
        |             |
        v             v
     Xử lý và     Chờ/từ chối
     trả OK        một số thao tác
~~~

Sơ đồ là **cách suy nghĩ**, không phải thuật toán triển khai được cho mọi hệ. Những thao tác chỉ đọc dữ liệu bất biến hay chỉ xử lý thông tin cục bộ có thể có bảo đảm khác, và quorum cũng không tự biến mọi thiết kế thành linearizable.

### 6.7. Không nên chỉ nhìn giá trị cuối cùng

Sau khi mạng nối lại, hai replica có thể hội tụ về x=1. Nhưng nếu trong thời gian partition B đã trả x=0 sau khi A báo WRITE OK, **lịch sử từng vi phạm linearizability** rồi. Hội tụ cuối cùng không làm thay đổi lịch sử quan sát trong quá khứ.

Ngược lại, một hệ có thể từ chối ghi lúc partition rồi thành công sau phục hồi; việc gián đoạn không chứng minh dữ liệu đã bị mất hoặc sai.

## 7. CP: ưu tiên tính nhất quán mạnh khi phân vùng xảy ra

### 7.1. CP là cách gọi tắt, không phải nhãn tuyệt đối

Trong phân loại thông dụng, **CP** nói về một hệ cố giữ consistency mạnh trong tình huống partition, chấp nhận rằng **một số request không thể được phục vụ thành công** khi các node không phối hợp đủ.

Ví dụ:
- Không cho ghi mới vào bản sao cô lập khi thiếu quorum.
- Chặn hoặc từ chối một số thao tác đọc cần trạng thái mới nhất.
- Chỉ cho bên có leader/quorum hợp lệ tiếp tục xử lý.
- Sau khi liên lạc phục hồi, đồng bộ node bị tụt lại trước khi phục vụ những thao tác đòi consistency mạnh.

Điều đó không có nghĩa mọi request từ mọi node đều luôn bị từ chối. **Phía có quorum có thể tiếp tục phục vụ**, còn phía cô lập không đủ điều kiện phải chờ hoặc trả lỗi.

### 7.2. Ví dụ cụm ba replica

~~~text
Ban đầu:
    A <----> B <----> C
    A, B, C có cùng log/state cam kết.

Phân vùng:
    [ A <----> B ]   X   [ C ]

Nhóm A-B: 2 trong 3 node
Node C:   1 trong 3 node
~~~

Với một giao thức yêu cầu majority quorum **2 trong 3** để cam kết ghi, nhóm A-B có thể có đủ node để tiến triển. Node C không thể tự cam kết những ghi đòi majority.

Nếu client chỉ có thể kết nối tới C, một WRITE cần linearizability có thể phải trả “không có quorum/temporarily unavailable”. Đó là **đánh đổi availability trên phía thiểu số**, không phải tất cả dữ liệu biến mất.

### 7.3. Tại sao chỉ một leader chưa đủ?

Một hệ có thể chỉ định A là leader, nhưng khi partition A bị cô lập, những node còn lại cần quyết định **liệu có được bầu leader mới** và lúc nào leader cũ mất quyền cam kết.

Nếu không có nhiệm kỳ, quorum hoặc cơ chế phân định quyền ghi, có thể xảy ra **split brain**: hai node cùng nghĩ mình là leader và cùng xác nhận những ghi không thể sắp thứ tự nhất quán.

Một leader an toàn cần **giao thức bầu chọn, thứ tự log, cam kết và phục hồi** phù hợp, không chỉ một biến boolean isLeader trong RAM.

### 7.4. Đọc ở phía có quorum cũng phải đúng giao thức

Một hệ consensus có majority không tự có nghĩa bất kỳ follower trong đa số luôn được phép trả GET local như một linearizable read. Follower có thể tụt lại hoặc chưa áp dụng log tương ứng.

Một **linearizable read path** có thể cần:
- Đọc qua leader đã xác minh quyền lãnh đạo.
- Một bước xác nhận quorum/read index phù hợp.
- Leader lease dưới giả định thời gian nghiêm ngặt và hợp đồng được chứng minh.
- Chờ state machine áp dụng log đã cam kết.

Cách thực hiện khác nhau giữa hệ thống. **Quorum cho ghi không tự làm mọi local read nhất quán mạnh**.

### 7.5. Khi nào ưu tiên CP?

Các thao tác có thể cần bảo đảm mạnh:
- Không cấp vượt số lượng chỗ học còn lại.
- Không phát hành hai chứng chỉ cùng định danh khi domain cấm.
- Không cho tài khoản đã bị thu hồi quyền tiếp tục truy cập dữ liệu nhạy cảm chỉ vì bản sao cũ.
- Cập nhật trạng thái giao dịch tài chính.
- Đổi chủ sở hữu một resource độc quyền.

Dù vậy, “CP” không tự đảm bảo các bất biến này: còn cần **transaction, ràng buộc duy nhất và authorization** theo đúng phạm vi.

### 7.6. CP không giải quyết mọi vấn đề

Một hệ giữ linearizability cho key x vẫn có thể:
- Mất dữ liệu do không có backup hoặc cấu hình durability yếu.
- Trả HTTP lỗi do quá tải dù mạng không partition.
- Có giao dịch nhiều key sai.
- Lộ dữ liệu qua API phân quyền sai.
- Có P99 latency rất cao.
- Gặp deadlock ở tầng ứng dụng.

CAP-C là một tính chất quan trọng, **không là bảo chứng tổng quát cho mọi khía cạnh an toàn**.

## 8. AP: ưu tiên tiếp tục phục vụ dưới phân vùng

### 8.1. AP thường mang nghĩa chấp nhận consistency yếu hơn

Trong phân loại phổ biến, **AP** nói đến việc các node còn hoạt động vẫn phục vụ request trong lúc không thể phối hợp qua partition, đổi lại không luôn cung cấp lịch sử đọc–ghi linearizable cho dữ liệu có bản sao.

~~~text
A và B bị phân vùng:

A nhận WRITE(status="done") -> OK tại A
B nhận READ(status)         -> có thể thấy "pending"

Sau khi mạng phục hồi:
A và B trao đổi thay đổi, hòa giải hoặc hội tụ
~~~

Nếu ứng dụng đã công bố eventual consistency, B thấy pending một thời gian **có thể là hành vi được phép**. Nhưng phải định nghĩa cách hội tụ, xử lý ghi xung đột và thời hạn/điều kiện đồng bộ; AP không có nghĩa “kết quả nào cũng được”.

### 8.2. Availability phụ thuộc loại thao tác

Nếu một API chỉ cần đọc một bản sao cục bộ, nó có thể tiếp tục trả dữ liệu ngay. Nhưng nếu một API yêu cầu **chỉ cấp chứng chỉ khi mọi điều kiện toàn cục cùng đúng**, việc trả thành công không kiểm tra điều kiện có thể làm sai nghiệp vụ.

Một hệ có thể **cung cấp local-write API** với bảo đảm yếu cho ghi nhật ký, nhưng tắt API bảo đảm strong uniqueness. Không cần buộc toàn ứng dụng cùng một chiến lược.

### 8.3. Ví dụ phù hợp với dữ liệu có thể chậm đồng bộ

Một số workload cho phép kết quả cũ trong giới hạn:
- Số lượt xem gần đúng.
- Danh sách bài học được đề xuất.
- Thống kê tương tác không phải căn cứ cấp quyền.
- Trạng thái online/presence hiển thị cho người khác.
- Telemetry có thể đẩy lên khi mạng trở lại.

Những lựa chọn này phải nói rõ **mức chậm cho phép** và trường hợp dữ liệu cục bộ chưa cập nhật. Nếu giao diện báo “đã ghi bền và toàn cục” dù mới nhận vào RAM local, đó là lỗi hợp đồng, không phải lựa chọn AP có kỷ luật.

### 8.4. Hai phía cùng ghi: phải xử lý xung đột

Giả sử hai replica cùng nhận update trên profile:

~~~text
A: displayName = "An"
B: displayName = "Anh"

Mạng phục hồi -> Hai giá trị khác nhau
~~~

Có nhiều chính sách:
- Chọn một phiên bản theo một thứ tự xác định.
- Giữ cả hai phiên bản, yêu cầu người dùng chọn.
- Merge những thay đổi trên các field không xung đột.
- Sử dụng CRDT cho một kiểu dữ liệu phù hợp.
- Gửi những xung đột nghiệp vụ về một nguồn có thẩm quyền.

**Không có thuật toán merge tổng quát luôn giữ đúng mọi quy tắc nghiệp vụ.** Một phép merge cho tên hiển thị không thể tự dùng lại cho số dư tài khoản.

### 8.5. Eventual consistency không tự tương đương “mọi ghi đều thành công”

Nếu client ghi vào replica local, node có thể hết đĩa, crash hoặc không có quyền. AP không biến storage thành vô hạn hay tự loại bỏ lỗi ứng dụng. Availability CAP đặt giả định về node không lỗi và response, **không hứa mọi hoạt động đều thành công khi phần cứng hoặc đầu vào bất hợp lệ**.

Nếu cần bảo đảm bền vững qua mất một node, một local write được ACK ở một bản sao duy nhất có thể chưa đủ. Cần tách **acceptance, replication, acknowledgment và durability**.

### 8.6. Khi nào ưu tiên AP?

Có thể hợp lý nếu:
- Mục tiêu quan trọng nhất là tiếp tục nhận hoạt động cục bộ dưới mạng lỗi.
- Ứng dụng có thể giải thích và xử lý conflict.
- Thao tác có tính giao hoán/đơn điệu hoặc có mô hình merge rõ.
- Dữ liệu cũ không gây rò quyền, chi tiền, cấp tài nguyên vượt giới hạn.
- Sau lỗi có cơ chế đồng bộ, kiểm tra và sửa bất đồng.

Nếu không có cách hòa giải dữ liệu, “chọn AP” có thể chỉ **đẩy khó khăn sang giai đoạn phục hồi**.

## 9. “CA” có nghĩa gì trong tranh luận CAP?

### 9.1. Tại sao danh sách CA/CP/AP không phải menu tùy ý?

Nếu hệ có **một bản sao duy nhất**, không có partition giữa nhiều replica của cùng đối tượng, có thể cung cấp một số bảo đảm nhất quán mạnh và phục vụ request trong điều kiện node vẫn sống. Nhưng khi node duy nhất lỗi, availability giảm, và hệ chưa giải quyết bài toán bản sao khi mất mạng.

Nếu hệ nhiều node nhưng giả định **kết nối luôn hoạt động**, cũng có thể thiết kế để đạt consistency và availability dưới các điều kiện nhất định. Khi giả định không còn đúng, hệ cần **định nghĩa hành vi dưới partition**.

Do đó từ “CA” trong bảng phân loại thường mang ý nghĩa **không xem partition là tình huống phải chịu được**, không phải một kiểu DB có phép màu tránh mạng bị đứt.

### 9.2. “Không cần chịu partition” có phải lựa chọn được không?

Có thể chọn triển khai đơn node để giảm rủi ro bất đồng replica. Nhưng không thể dùng quyết định đó để khẳng định một dịch vụ nhiều vùng địa lý **không bao giờ bị chia cắt**. Khi có kết nối mạng và nhiều tiến trình phối hợp, partition vẫn là rủi ro.

Một architecture có thể **fail stop** khi phát hiện mất liên lạc, thay vì cố hoạt động trong mọi tình huống. Đó là một **chính sách phản ứng với lỗi**, không phải sự phủ nhận hiện tượng vật lý.

### 9.3. Không gọi một sản phẩm là CA chỉ vì test không gặp partition

Một test với 100% gói đến đúng hạn không quan sát được trade-off CAP. Để biết behavior dưới partition, cần kiểm thử:
- Node không nhận thông điệp.
- Node tách thành các nhóm.
- Ghi/đọc tới từng phía.
- Network hồi phục với các bản ghi xung đột.
- Các request đang chờ ở giữa quá trình chuyển trạng thái.

**Không có bằng chứng từ đường thành công rằng hệ sẽ giữ cả C và A khi phân vùng.**

## 10. Bảng so sánh cách ứng xử với partition

| Tình huống | Ưu tiên C theo mô hình CP | Ưu tiên A theo mô hình AP |
| --- | --- | --- |
| Bên thiểu số không liên lạc được đa số | Có thể từ chối/chờ ghi cần quorum | Có thể nhận ghi local theo hợp đồng yếu |
| Đọc dữ liệu đã cập nhật ở phía khác | Có thể chờ/từ chối nếu không xác minh được độ mới | Có thể trả phiên bản cũ |
| Hai phía cùng chỉnh một key | Cố tránh hai ghi độc lập cùng được cam kết mạnh | Cần chính sách conflict/merge sau đó |
| Khi mạng phục hồi | Đồng bộ node tụt lại với log/state đã cam kết | Trao đổi thay đổi và hòa giải |
| Dữ liệu cực nhạy với stale read | Phù hợp hơn nếu kiểm soát đúng đường đọc/quyền | Có rủi ro nếu dùng local stale data thiếu kiểm soát |
| Telemetry/gợi ý gần đúng | Có thể không cần bảo đảm mạnh | Có thể phù hợp nếu có chấp nhận chậm |
| Lỗi vận hành khác như disk full | Vẫn có thể lỗi | Vẫn có thể lỗi |
| Tự động giải quyết business invariant | Không | Không |
| Đảm bảo backup/restore | Không từ nhãn CP | Không từ nhãn AP |

Bảng là **mô hình quyết định**, không phải bảng xếp hạng sản phẩm. Một database có thể hỗ trợ nhiều mức consistency theo cấu hình hoặc theo từng thao tác. Trong một service, các dữ liệu khác nhau có thể cần những chính sách khác nhau.

### 10.1. Câu hỏi thay cho “nên chọn CP hay AP?”

Hãy viết:
- “Trong lúc hai vùng không liên lạc, có cho phép học viên **ghi ghi chú cá nhân** vào local replica không?”
- “Trong lúc mất quorum, có cho phép **cấp chứng chỉ mới** không?”
- “Nếu profile A và B cùng được sửa, phần mềm có thể **merge** hay cần người quyết định?”
- “Một request **đọc quyền truy cập** có được phép nhận bản sao cũ không?”
- “Một ACK ghi có nghĩa đã ở **RAM, disk, quorum hay nguồn bền**?”

Trả lời các câu này giúp thiết kế cụ thể hơn nhiều so với chọn một nhãn hai chữ.

## 11. Quorum: vì sao nhiều replica không nhất thiết tăng số phía được ghi?

### 11.1. Quorum là số lượng xác nhận cần thiết

Một **quorum** là một tập đủ số thành viên để một thao tác được phép đi tiếp theo giao thức. Ví dụ cụm có N=5 replica, một giao thức majority quorum yêu cầu:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1
=\left\lfloor\frac{5}{2}\right\rfloor+1=3.
\]

Một phía chỉ có hai node sẽ **không đủ majority**. Một phía có ba node có thể tiến triển nếu các điều kiện còn lại của giao thức được đáp ứng.

### 11.2. Tính chất giao nhau

Với N=5, bất kỳ hai tập có **ít nhất ba thành viên** trong cùng một tập năm node phải có ít nhất một thành viên chung.

Lý do: nếu hai tập ba node không giao nhau, tổng cộng sẽ cần sáu node khác nhau, mâu thuẫn với N=5.

Tổng quát, với hai tập R và W được chọn trong cùng N replica:

\[
R+W>N
\]

là một điều kiện **đủ về giao nhau của hai tập** nếu các tập thực sự được chọn trong cùng N thành viên, theo mô hình đơn giản.

Tính chất giao nhau là một **thành phần rất quan trọng** khi thiết kế quorum, nhưng **không tự bảo đảm linearizability**.

### 11.3. Ví dụ nhóm 3–2

~~~text
N=5:
  A, B, C, D, E

Partition:
  Nhóm 1: [A, B, C]  = 3
  Nhóm 2: [D, E]     = 2

Majority quorum = 3
~~~

Nếu giao thức cần majority để cam kết:
- Nhóm ABC có đủ số node về mặt hình thức.
- Nhóm DE không thể tự cam kết một ghi đòi majority.

Nhưng nếu ABC không có leader hợp lệ, các node chưa bầu được leader hoặc storage chậm, nó vẫn có thể không xử lý thành công ngay. **Có đủ số node không đồng nghĩa bảo đảm luôn tiến triển tức thì**.

### 11.4. Ví dụ nhóm 2–2

Với N=4 và quorum majority Q=3:

~~~text
Partition:
  Nhóm 1: [A, B]
  Nhóm 2: [C, D]

Mỗi nhóm có 2 < 3.
~~~

Không nhóm nào có đa số, nên một giao thức phải có majority sẽ không cam kết các ghi mới chỉ dựa trên những nhóm ấy. Đây là lý do số node lẻ thường được dùng cho cụm consensus: với cùng một mức chịu lỗi node, số voter chẵn có thể không tăng khả năng tiếp tục ghi như người mới kỳ vọng.

Tuy nhiên lựa chọn 3 hay 5 voters còn phụ thuộc quorum latency, failure domains và chi phí; không phải **cứ nhiều node hơn là hệ luôn sẵn sàng hơn**.

### 11.5. R, W và N trong cơ chế đọc–ghi quorum

Một họ thiết kế replica có thể dùng:
- N: số bản sao mong muốn.
- W: số replica cần xác nhận ghi.
- R: số replica cần tham gia đọc.

Có một quy tắc trực giác:

\[
R+W>N.
\]

Nó giúp đảm bảo read quorum và write quorum giao nhau trong mô hình **quorum cố định trên cùng tập replica**. Với N=3, R=2, W=2, một lượt đọc hai replica và một lượt ghi được xác nhận bởi hai replica sẽ có ít nhất một replica chung.

Nhưng **không được kết luận từ phép cộng này rằng mọi hệ dùng R=2, W=2 đều linearizable**. Phải xét:
- Thứ tự các ghi đồng thời.
- Khi nào write được coi committed.
- Read có thực hiện reconciliation/read repair không.
- Replica có thể trả version chưa cam kết hay không.
- Quorum có thật sự là trên cùng tập node hay có sloppy quorum.
- Membership change, failure, hinted handoff.
- Có leader/consensus hoặc read protocol đủ mạnh không.

### 11.6. Quorum không phải “lấy ý kiến đa số về giá trị”

Nếu hai replica có value x=10 và replica thứ ba có x=8, một read quorum không có nghĩa cứ “hai phiếu 10 thắng” là luôn đúng. Một replica có thể giữ giá trị mới nhất nhưng chưa được nhân rộng, hoặc các phiên bản có quan hệ nhân quả khác nhau.

Quorum là **một phần giao thức**, không phải bộ đếm phiếu giản đơn trên giá trị trả về.

### 11.7. Quorum và latency

Nếu cần ba xác nhận trên năm node, thời gian response có thể phụ thuộc **thành viên xác nhận chậm thứ ba** trong nhóm được chờ, cùng network RTT, disk durability và scheduling. Nếu một replica rất chậm, giao thức có thể dùng các node khác để đạt quorum, tùy cấu trúc.

Tăng W có thể tăng phạm vi xác nhận nhưng ảnh hưởng latency hoặc khả năng phục vụ dưới lỗi. Đây là đánh đổi vận hành cần đo, **không là công thức CAP cho throughput**.

### 11.8. Quorum membership phải có quy tắc

Khi thêm hoặc xóa replica, hai phía có thể có **nhận thức khác nhau về danh sách thành viên**. Nếu mỗi phía tự tính majority trên một tập cũ/mới không phối hợp, tính chất giao nhau có thể bị phá.

Các giao thức consensus xử lý reconfiguration bằng những quy tắc membership đặc biệt, chẳng hạn **joint consensus** trong một số thiết kế. Không tự thay N từ 3 thành 5 ở từng node độc lập rồi coi quorum vẫn đúng.

## 12. Leader, Raft và replicated state machine ở mức nhập môn

### 12.1. Ý tưởng của log được sao chép

Một cách xây dựng dịch vụ có consistency mạnh là cho các node thống nhất **thứ tự các lệnh** trong một log rồi áp dụng vào cùng một state machine xác định.

~~~text
Command log đã cam kết:
  1. CreateLesson(L10)
  2. SetVisibility(L10, private)
  3. RecordCompletion(U42, L10)

Replica A áp dụng 1 -> 2 -> 3
Replica B áp dụng 1 -> 2 -> 3
Replica C áp dụng 1 -> 2 -> 3
~~~

Nếu lệnh cùng một thứ tự và logic cập nhật đủ xác định, các replica có thể tạo cùng trạng thái logic theo mô hình.

### 12.2. Raft giải quyết vấn đề nào?

**Raft** là một thuật toán consensus có leader để các replica đạt thỏa thuận về một log trong những giả định nhất định của hệ lỗi crash/network.

Các ý tưởng quan trọng:
- **Leader election** qua nhiệm kỳ (term).
- **Log replication** từ leader sang follower.
- **Commit** các entry theo điều kiện quorum/an toàn của giao thức.
- **Safety** của log đã cam kết qua thay đổi leader.
- **Recovery** khi node quay trở lại và nhận log thiếu.

Raft không là cơ chế tự động làm mọi business API đúng; ứng dụng còn phải **xây state machine và đường đọc/ghi** dựa trên log đúng cách.

### 12.3. Một ghi được xử lý ra sao?

~~~text
Client gửi WRITE(x=7)
          |
          v
        Leader
          |
          | đề xuất log entry
          v
  Followers nhận entry
          |
          | đủ acknowledgments theo quy tắc commit
          v
    Entry được commit
          |
          v
  State machine áp dụng thay đổi
          |
          v
   Client nhận success
~~~

Sơ đồ khái niệm, không thể dùng làm bản cài đặt chính xác của Raft. Điều kiện commit của Raft liên quan term và log matching, không chỉ đếm bất kỳ ba ACK rời rạc. Một leader cũng phải theo dõi trạng thái áp dụng trước khi trả kết quả nếu response phụ thuộc hiệu ứng của lệnh.

### 12.4. Safety và liveness của consensus

**Safety:** Hai leader hợp lệ không được tạo những quyết định cam kết mâu thuẫn trong lịch sử cho cùng vị trí log theo giao thức.

**Liveness:** Hệ cuối cùng tiến triển nếu đủ node còn hoạt động, thông điệp được chuyển trong những điều kiện thời gian phù hợp và scheduler cho phép.

Trong một mạng **asynchronous không có giới hạn trễ**, không thể mặc nhiên bảo đảm thời điểm leader election/commit hoàn tất. Trong thực tế, Raft dùng timeout ngẫu nhiên và dựa vào những giai đoạn mạng đủ ổn định để tiến triển.

### 12.5. Mất leader có thể gây khoảng trống phục vụ

Khi leader crash hoặc bị cách ly:
1. Follower phát hiện không thấy heartbeat trong khoảng timeout.
2. Một candidate bắt đầu election.
3. Nếu có majority và điều kiện log đáp ứng, có thể bầu leader.
4. Client chuyển tới leader mới hoặc retry theo cơ chế tương ứng.

Quá trình này tạo **một khoảng giảm availability/latency**, dù cụm cuối cùng tiếp tục được. CAP không nói hệ chuyển leader trong bao nhiêu mili-giây; đó là mục tiêu thiết kế và đo đạc.

### 12.6. Leader cũ vẫn có thể còn sống

Một leader cũ nằm ở phía thiểu số có thể vẫn:
- Chạy process.
- Nhận request từ client cục bộ.
- Chưa biết rằng phía đa số đã bầu leader mới.

Một giao thức an toàn không cho leader cũ **cam kết những ghi mâu thuẫn không cần majority**. Nhưng nếu nó đã nhận request rồi timeout, client cần hiểu **trạng thái ghi có thể chưa chắc chắn**, không tự retry một thao tác có tác dụng phụ mà không có idempotency.

### 12.7. Consensus không đồng nghĩa mọi DB phải dùng Raft

Có nhiều giao thức và mô hình:
- Paxos/Multi-Paxos và những biến thể consensus khác.
- Raft.
- Primary–backup với những giới hạn/failure model riêng.
- Replication bất đồng bộ.
- Leaderless quorum replication.
- CRDT/gossip.
- Log replication theo thiết kế DB cụ thể.

Chọn dựa trên mức consistency/durability, latency, partition behavior và yêu cầu vận hành. **Không nhất thiết triển khai consensus cho mọi cache hoặc counter gần đúng**.

## 13. Split brain và fencing: hai phía tưởng mình có quyền

### 13.1. Split brain là gì?

**Split brain** xảy ra khi nhiều phần hệ thống tin rằng mình cùng có quyền điều khiển hoặc ghi một tài nguyên mà lẽ ra phải được quản lý độc quyền, dẫn tới những quyết định cạnh tranh.

Ví dụ:
~~~text
A tưởng mình là primary
B cũng tưởng mình là primary

A xác nhận update x=1
B xác nhận update x=2
~~~

Nếu không có thứ tự cam kết thống nhất hoặc giao thức hòa giải phù hợp, lịch sử có thể vi phạm những bất biến.

### 13.2. Vì sao heartbeat timeout chưa đủ?

Node A không nhận heartbeat của B trong 5 giây. A **không có bằng chứng** B đã dừng hoàn toàn; có thể chỉ mạng A↔B bị chia cắt. Nếu A tự cấp quyền primary và B vẫn giữ quyền cũ, hệ có thể tồn tại hai primary.

Giải pháp không chỉ là đặt heartbeat timeout dài hơn. Timeout dài hơn giảm một số false suspicion nhưng làm failover chậm hơn; vấn đề nền tảng là **điều phối quyền điều khiển**.

### 13.3. Lease và giới hạn của thời gian

Một **lease** cho quyền dùng resource trong một khoảng thời gian theo giao thức. Hệ có thể dùng lease để tránh phải hỏi coordinator trước mỗi thao tác, nhưng điều này đòi giả định về:
- Đồng hồ/độ lệch thời gian.
- Gia hạn lease.
- Thời gian xử lý.
- Khoảng chậm mạng.
- Hành vi client sau khi lease hết hạn.

Nếu một process bị dừng bởi GC pause hoặc OS scheduling lâu, lease có thể hết hạn rồi được cấp cho node khác trong khi process cũ **chưa biết**. Khi process cũ chạy tiếp, nó có thể vẫn cố ghi vào tài nguyên.

### 13.4. Fencing token

Một giải pháp quan trọng là **fencing token**: mỗi lần cấp quyền đi kèm token tăng theo một thứ tự có thẩm quyền; hệ thống đích từ chối thao tác có token thấp hơn token đã được chấp nhận.

~~~text
A nhận lease token 41
A bị tạm dừng lâu

Lease A hết hạn
B nhận lease token 42
B gửi ghi với token 42 -> thành công

A chạy lại
A gửi ghi với token 41
Storage kiểm tra: 41 < 42 -> từ chối
~~~

Điều kiện: **storage/đích phải thực hiện kiểm tra token một cách an toàn**. Chỉ phát token mà tài nguyên không kiểm tra thì không giúp chống thao tác stale.

### 13.5. Fencing khác distributed mutex

Một lock phân tán có thể thông báo “A hiện giữ lock”. Nhưng nếu A không thể bị cưỡng bức ngừng thao tác sau khi lock hết hạn, lock đó **chưa ngăn được stale actor tác động lên tài nguyên ngoài**.

Fencing giúp tài nguyên đích phát hiện writer cũ. Vẫn cần transaction/quy tắc idempotency và xử lý trạng thái quyền theo domain.

### 13.6. Ví dụ trong nền tảng học tập

Một worker được cấp quyền chạy job chấm bài J7. Worker A tạm ngừng lâu, job lease hết hạn; Worker B nhận J7 và ghi kết quả mới. A tỉnh dậy và muốn ghi kết quả cũ.

Nếu DB ghi kết quả theo **job version/generation** và từ chối generation cũ, A không ghi đè B. Nếu cả A và B chỉ UPDATE submission SET grade=... không có điều kiện, kết quả cũ có thể thắng.

**CAP không tự giải quyết duplicate worker sau failover.** Cần **fencing/versioned writes** và chính sách kết quả chấm bài.

### 13.7. Khi nào phải nghĩ đến split brain?

- Active/passive database failover.
- Leader election và đổi primary.
- Distributed locks cho thao tác độc quyền.
- Storage mount có thể được ghi từ hai máy.
- Scheduler/worker pool có lease.
- Giao dịch yêu cầu duy nhất một người thực hiện.

Một dịch vụ chỉ phát telemetry gần đúng có thể chịu duplicate tốt hơn, nhưng một dịch vụ cập nhật tiền, quyền hoặc chứng chỉ không thể bỏ qua vấn đề này.

## 14. Các mức nhất quán: giữa linearizability và eventual consistency

### 14.1. Không chỉ có hai lựa chọn

Trong thực tế, hệ dữ liệu có nhiều hợp đồng khác nhau. Một số thuật ngữ quan trọng:

| Mức/hợp đồng | Trực giác | Điều không được suy ra |
| --- | --- | --- |
| Linearizability | Thao tác trên object như xảy ra nguyên tử theo thứ tự thời gian thực | Tự động có transaction nhiều object |
| Sequential consistency | Các thao tác có thể sắp vào một thứ tự chung giữ thứ tự chương trình từng client | Không bắt buộc giữ real-time order giữa client |
| Causal consistency | Những thao tác có quan hệ nhân quả phải được thấy theo thứ tự phù hợp | Những thao tác đồng thời hoàn toàn được thấy cùng một thứ tự |
| Read-your-writes | Session đọc lại thấy những ghi của chính nó theo hợp đồng | Mọi client khác cũng thấy ngay |
| Monotonic reads | Một session không quay lui về phiên bản cũ hơn đã thấy | Mọi ghi mới nhất đều được nhìn thấy |
| Eventual consistency | Khi ngừng ghi và đủ điều kiện đồng bộ, các bản sao cuối cùng hội tụ | Có thời hạn hội tụ mặc định |
| Bounded staleness | Độ cũ được giới hạn theo quy định cụ thể | Luôn linearizable |

Các mức này không phải một chuỗi một chiều hoàn hảo trong mọi mô hình; định nghĩa chính xác phụ thuộc **loại thao tác, đối tượng, session và điều kiện hệ**.

### 14.2. Read-your-writes

Học viên U42 hoàn thành bài L10 ở replica A. Ngay sau đó, chính U42 mở trang tiến độ qua replica B.

Nếu B chưa nhận cập nhật, trang có thể hiển thị L10 chưa hoàn thành. Đây là trải nghiệm khó hiểu dù eventual consistency vẫn có thể cho phép.

Một hợp đồng **read-your-writes** có thể đạt bằng:
- Đọc từ leader/nguồn vừa ghi theo giao thức.
- Session stickiness trong giới hạn khả thi.
- Gắn version/watermark vào response, chỉ đọc replica đã bắt kịp.
- Trả ngay trạng thái sau ghi và đối soát nguồn.

Nếu chọn chờ version trên B, B không reachable với phía mới nhất có thể làm request đọc **bị trì hoãn**; bảo đảm session cũng có giá của nó dưới partition.

### 14.3. Monotonic reads

Giả sử client đã nhìn thấy progress version 12 rồi request tiếp theo được route tới replica chỉ có version 10.

Nếu hiển thị version 10, người học có cảm giác **tiến độ bị lùi**. Monotonic reads yêu cầu không trả phiên bản cũ hơn theo quan hệ version hợp lệ đã thấy trong cùng session, trừ khi hợp đồng cho phép reset/rollback có chủ ý.

Một giải pháp là dùng version token, route tới replica đủ mới hoặc báo tạm thời chưa thể phục vụ. Cần phân biệt version tăng đơn điệu với timestamp wall clock: **timestamp không phải lúc nào phản ánh chính xác thứ tự nhân quả**.

### 14.4. Causal consistency

Giả sử giảng viên:
1. Tạo bài học L10.
2. Sau khi thao tác tạo thành công, tạo thông báo “bài L10 đã có”.

Thông báo **phụ thuộc nhân quả** vào việc bài tồn tại. Một replica chỉ thấy thông báo nhưng chưa thấy bài có thể tạo trải nghiệm không hợp lý.

Causal consistency nhằm duy trì thứ tự những sự kiện có quan hệ **happens-before**. Những ghi đồng thời ở các nhánh khác nhau có thể không có thứ tự nhân quả và cần xử lý riêng.

### 14.5. Thứ tự chương trình khác thứ tự thời gian giữa khách hàng

Nếu một client làm WRITE x=1 rồi WRITE x=2, sequential consistency cần một thứ tự tổng thể giữ thứ tự của client đó. Nhưng nó không nhất thiết yêu cầu ghi của client A đã hoàn thành trước request của client B phải xuất hiện trước theo real time như linearizability.

**Điểm khác nằm ở thứ tự thời gian giữa các client**, không chỉ ở việc một client thấy thao tác của chính mình.

### 14.6. Bounded staleness

Một API có thể cam kết:
- Bản sao đọc không chậm quá X version hoặc Y giây theo mô hình phù hợp.
- Khi không thể thỏa giới hạn, request sẽ chờ hoặc lỗi.

Trong partition kéo dài không giới hạn, **không thể hứa vừa phục vụ mọi request trên mọi node vừa giữ một giới hạn độ cũ hữu hạn cho dữ liệu liên tục thay đổi ở phía khác**. Nếu không thể đồng bộ, hệ phải hy sinh độ mới hoặc availability đối với request đó.

### 14.7. Consistency cần được nêu ở mức thao tác

Một bảng thiết kế có thể ghi:

~~~text
GET public course catalog:
    Có thể chậm cập nhật tối đa theo SLO công bố.

GET my progress immediately after PUT:
    Yêu cầu read-your-writes trong session.

POST issue certificate:
    Cần kiểm tra duy nhất và transaction nguồn.

GET current access permissions:
    Không chấp nhận đọc quyền đã bị thu hồi từ replica quá cũ.

POST telemetry:
    Chấp nhận eventual ingestion và dedup về sau.
~~~

Cách nói này hữu ích hơn “database của chúng ta là CP” vì thể hiện **điều kiện nghiệp vụ cụ thể**.

## 15. Ghi đồng thời và xung đột ở mô hình ưu tiên phục vụ

### 15.1. Concurrent writes không phải hai ghi nối tiếp bình thường

Giả sử A và B bị phân vùng, cùng sửa một field:

~~~text
State ban đầu:
  title = "Graph"

Ở A:
  title = "Đồ thị cơ bản"

Ở B:
  title = "Lý thuyết đồ thị"
~~~

Khi mạng trở lại, không có một thứ tự được xác nhận chung giữa hai thao tác nếu thiết kế cho cả hai cùng ghi local. Không thể chỉ “lấy bản cuối” nếu không có một **định nghĩa về cuối** và chấp nhận rủi ro mất cập nhật.

### 15.2. Last-write-wins (LWW)

Một chính sách hòa giải thường gặp là chọn giá trị có timestamp lớn hơn hoặc token thứ tự xác định.

Ví dụ:
~~~text
A: "Đồ thị cơ bản", timestamp 10:00:01
B: "Lý thuyết đồ thị", timestamp 10:00:03
=> Chọn B theo timestamp.
~~~

Vấn đề:
- Đồng hồ hai máy có thể lệch.
- Một update chứa dữ liệu hữu ích có thể bị mất.
- Ghi lại muộn hơn không nhất thiết có quyền ghi đè.
- Phép chọn timestamp phải có tie-breaker và xử lý version phù hợp.

LWW có thể là **chính sách được chấp nhận cho dữ liệu có thể ghi đè**, không phải một thuật toán merge luôn đúng cho tiền, quyền hay số lượng.

### 15.3. Cập nhật trên field độc lập

Nếu A sửa displayName còn B sửa avatarUrl, ứng dụng có thể merge theo field nếu mô hình hỗ trợ:

~~~text
State ban đầu:
  name = "An"
  avatar = "old.png"

A: name = "Anh"
B: avatar = "new.png"

Merge hợp lệ theo hợp đồng:
  name = "Anh"
  avatar = "new.png"
~~~

Nhưng nếu A/B cùng sửa **một field**, hoặc hai field có invariant phụ thuộc lẫn nhau, merge từng field có thể không đủ.

### 15.4. Detect conflict không đồng nghĩa giải conflict

Một cơ chế version vector hoặc metadata nhân quả có thể giúp phân biệt:
- Version V2 là hậu duệ của V1.
- V3 và V4 là những phiên bản **đồng thời** không có quan hệ nhân quả xác định.

Phát hiện concurrent version giúp tránh ghi đè âm thầm, nhưng **không tự biết nên chọn tên bài nào**. Có thể phải giữ siblings, yêu cầu người biên tập quyết định hoặc áp dụng quy tắc business.

### 15.5. Vector clocks ở mức giới thiệu

Với hai replica A, B, metadata có thể mô hình hóa là cặp số:

~~~text
Ban đầu: [0,0]

A ghi độc lập:
  VA=[1,0]

B ghi độc lập:
  VB=[0,1]
~~~

Hai vector không cái nào lớn hơn cái kia theo thứ tự thành phần, nên chúng biểu thị **những cập nhật đồng thời** trong mô hình này.

Nếu A sau đó biết update của B và ghi tiếp, vector có thể phản ánh:
~~~text
VA_new=[2,1]
~~~
và so sánh với [0,1] sẽ thể hiện A_new có thứ tự nhân quả sau B trong mô hình.

Vector clocks chỉ mô tả một lớp cơ chế tracking nhân quả; triển khai thực có chi phí metadata, thay đổi membership và các biến thể khác. Không nên tự triển khai một phiên bản bằng cách ghép hai số mà không xử lý retry/identity/membership.

### 15.6. Những phép cập nhật có thể giao hoán

Nếu hai phía độc lập thêm **hai sự kiện có ID khác nhau** vào một tập append-only, ta có thể hợp nhất bằng phép hợp tập:

\[
S_{\text{merged}}=S_A\cup S_B.
\]

Phép hợp tập có tính giao hoán:

\[
A\cup B=B\cup A,
\]

kết hợp:

\[
(A\cup B)\cup C=A\cup(B\cup C),
\]

và lũy đẳng:

\[
A\cup A=A.
\]

Những tính chất này hỗ trợ hội tụ khi nhận lại message, đổi thứ tự hoặc lặp. Nhưng một “bài hoàn thành” phải có **ID duy nhất** nếu muốn tránh đếm trùng khi retry.

### 15.7. Hợp nhất không bảo đảm mọi invariant

Giả sử số suất lớp còn 1. A và B bị phân vùng, cả hai cùng xem còn một suất và đều ghi nhận một enrollment mới.

Sau merge, có **hai enrollment** cho một suất. Tập event có thể được hợp nhất không mất event, nhưng **bất biến không vượt capacity** đã bị vi phạm.

Do đó một thao tác có thể merge tốt về mặt dữ liệu nhưng **không phù hợp với ràng buộc toàn cục**. Nếu muốn nhận ghi mọi phía, cần thiết kế quyền cấp suất phân tán rõ, ví dụ escrow theo phần quota đã được phân bổ trước, hoặc chấp nhận xử lý bồi hoàn.

## 16. CRDT: phối hợp kết quả mà không cần thứ tự ghi chung

### 16.1. CRDT giải quyết lớp vấn đề nào?

**Conflict-free Replicated Data Types (CRDTs)** là các cấu trúc dữ liệu được thiết kế để replica có thể cập nhật độc lập và sau đó hội tụ theo các giả định truyền/merge nhất định, với các tính chất toán học giúp xử lý message đến trễ, đảo thứ tự hoặc lặp.

CRDT không biến mọi transaction thành local operation an toàn và không loại bỏ nhu cầu **kiểm soát quyền, durability hoặc business invariants**.

### 16.2. G-Counter: bộ đếm chỉ tăng

Một **grow-only counter** có thể giữ một vector, mỗi replica chỉ tăng thành phần của chính mình:

~~~text
Replica A: [3,0]
Replica B: [0,2]

Merge theo max từng thành phần:
  [max(3,0), max(0,2)] = [3,2]

Value tổng: 3+2=5
~~~

Nếu A nhận lại cùng thông điệp nhiều lần, phép max không làm tổng tăng trùng. Một cấu trúc như vậy có:
- Cập nhật local.
- Hợp nhất theo max.
- Hội tụ nếu thông tin được chuyển và mọi replica cuối cùng tiếp nhận.

Nhưng không thể giảm bộ đếm G-Counter theo nghĩa thông thường, và số thành phần/identity cần được quản lý đúng.

### 16.3. PN-Counter: tăng và giảm

Một cách mở rộng là dùng hai G-Counter:
- P đếm số lần tăng.
- N đếm số lần giảm.

Giá trị:

\[
value=\sum_i P_i-\sum_i N_i.
\]

Có thể merge mỗi vector bằng max theo thành phần. Nhưng nếu domain yêu cầu **value không âm ở mọi thời điểm** và hai phía đều được giảm, PN-Counter đơn giản có thể vi phạm invariant đó sau merge. Cần thiết kế quota/escrow hoặc phối hợp mạnh hơn.

### 16.4. Set CRDT và thêm/xóa đồng thời

Một grow-only set có thể merge bằng phép hợp. Với tập có cả add/remove, phải định nghĩa rõ:
- Add-wins hoặc remove-wins khi hai thao tác đồng thời.
- Cách định danh event/add tag.
- Tombstone/garbage collection.
- Điều kiện replica đã nhìn thấy các update để xóa metadata an toàn.

Không thể chỉ lưu một set thông thường tại từng replica và luôn union nếu domain có yêu cầu **xóa**; một phần tử đã xóa có thể được hồi sinh bởi bản sao cũ.

### 16.5. CRDT phù hợp với những bài toán nào?

Có thể hữu ích cho:
- Một số loại bộ đếm sự kiện phân tán.
- Danh sách đánh dấu thêm nhiều nơi khi có quy tắc merge.
- Chỉnh sửa cộng tác dựa trên cấu trúc chuyên dụng.
- Dữ liệu presence hoặc trạng thái đồng bộ offline theo hợp đồng.
- Một số metadata chỉ tăng, hoặc operation có tính giao hoán.

Không mặc nhiên phù hợp cho:
- “Chỉ một người nhận suất cuối cùng.”
- “Tổng debit không vượt balance.”
- “Chỉ một certificate có ID duy nhất được cấp.”
- “Không cho phép truy cập private sau khi bị thu hồi.”
- “Mọi thao tác cần cùng thứ tự thời gian thực.”

Đây là khác biệt giữa **hội tụ trạng thái** và **giữ invariant toàn cục ngay trong lúc partition**.

### 16.6. Không phải mọi phép cộng là an toàn dưới retry

Nếu client gửi “tăng 1” hai lần vì timeout, một counter thông thường có thể tăng hai lần. CRDT chỉ giúp tránh nhân đôi **cùng một cập nhật đã được định danh ở giao thức replica**, không tự suy được hai request có cùng ý định nghiệp vụ hay không.

Nếu yêu cầu “mỗi lesson hoàn thành được tính đúng một lần”, nên lưu một **event ID hoặc khóa duy nhất theo (studentId, lessonId)** rồi tính tổng các event hợp lệ. Cần ngăn duplicate nghiệp vụ, không chỉ merge giá trị counter.

### 16.7. Hội tụ là một quá trình vận hành

Ngay cả với CRDT:
- Replica có thể offline lâu.
- Message có thể bị drop.
- Thiết bị có thể mất local state.
- Cần cơ chế anti-entropy/gossip/retry.
- Cần retention và compaction.
- Cần phân quyền và kiểm tra integrity update.

**Thiết kế merge được không đồng nghĩa tất cả bản sao sẽ tự đồng bộ khi mạng chưa hoạt động trở lại.**

## 17. CAP khác ACID, isolation, durability và transaction

### 17.1. Chữ C của CAP không phải chữ C của ACID

**ACID** thường được diễn giải là:
- **Atomicity:** Một transaction thay đổi dữ liệu như một đơn vị toàn vẹn.
- **Consistency:** Transaction đưa DB từ trạng thái hợp lệ sang trạng thái hợp lệ theo ràng buộc được định nghĩa.
- **Isolation:** Các transaction đồng thời tương tác theo một mức cô lập đã chọn.
- **Durability:** Kết quả đã commit được giữ theo failure model/hợp đồng bền vững.

**CAP-C** được giới thiệu ở đây là **linearizability** cho thao tác của một đối tượng phân tán. Các chữ giống nhau nhưng **mô hình và câu hỏi khác nhau**.

### 17.2. Ví dụ ACID-consistent nhưng không linearizable ở mọi replica

Giả sử một DB có transaction giữ invariant completedCount >= 0. Sau khi commit, một replica đọc vẫn chậm vài giây.

Các bản ghi ở cả hai replica có thể đều **hợp lệ theo ràng buộc**, nhưng một client đọc bản sao cũ sau write đã hoàn tất có thể **không đạt linearizability**. Không được nói “DB bảo đảm ACID nên mọi read từ mọi replica phải mới nhất”.

### 17.3. Linearizable key không thay thế transaction hai key

Một hệ cung cấp linearizable GET/PUT riêng cho:
- seatsRemaining:C7
- enrollment:U42:C7

Nhưng hai thao tác liên tiếp:
~~~text
PUT seatsRemaining = 0
PUT enrollment:U42:C7 = enrolled
~~~
có thể bị crash giữa chừng. Từng PUT có thể linearizable nhưng **giao dịch toàn bộ** chưa nguyên tử.

Cần transaction, conditional mutation hoặc mô hình trạng thái/bồi hoàn phù hợp. CAP **không xác nhận tính nguyên tử nhiều đối tượng**.

### 17.4. Serializability và write skew

Một hệ có thể cho phép hai transaction cùng đọc trạng thái rồi ghi vào **hai đối tượng khác nhau**, tạo write skew ở một mức isolation không ngăn được hiện tượng đó.

Ví dụ phải luôn có ít nhất một giảng viên đang trực:
- T1 thấy B còn trực, đặt A off.
- T2 thấy A còn trực, đặt B off.
- Cả hai commit, không còn ai trực.

Nếu yêu cầu invariant này, cần cách thực thi transaction/constraint phù hợp, có thể là **serializable isolation** hoặc dữ liệu điều phối chung. Đừng chỉ chọn một DB “CP” rồi bỏ qua transaction isolation.

### 17.5. Durability khác việc replica nhìn thấy dữ liệu

Một write có thể đã được ghi bền vào đĩa của leader nhưng follower chưa áp dụng. Ngược lại hệ có thể trả value mới từ cache RAM nhưng chưa flush theo chính sách durability.

Cần biết:
- Write ACK có nghĩa đã được commit theo giao thức?
- Bao nhiêu bản sao đã nhận?
- Có fsync/WAL không?
- Một data center mất điện có mất dữ liệu không?
- Read từ replica nào và mức consistency nào?
- Sau failover, kết quả đã xác nhận có thể bị mất theo hợp đồng không?

**Cần đọc durability contract và consistency contract riêng**, không suy từ chữ CP/AP.

### 17.6. Backup vẫn bắt buộc

Một cụm majority-consensus không tự bảo vệ khỏi thao tác xóa nhầm có quyền: lệnh DELETE có thể được đồng thuận và replicate đến toàn bộ node. Cần:
- Backup độc lập.
- Retention và point-in-time recovery nếu cần.
- Thử restore định kỳ.
- Giới hạn quyền xóa.
- Quy trình phục hồi và kiểm tra dữ liệu.

Replication giảm một số lỗi node, **không thay thế backup**.

### 17.7. Giao dịch qua nhiều service còn khó hơn

Một yêu cầu “học viên đăng ký khóa” có thể gồm:
1. Giữ một suất trong database.
2. Xác nhận thanh toán qua hệ ngoài.
3. Tạo enrollment.
4. Gửi email.

Không thể giả định một transaction DB bao phủ toàn bộ payment provider và email. Có thể cần **saga, outbox, idempotency và trạng thái trung gian** để đảm bảo business workflow.

CAP giúp hỏi hệ phản ứng khi không liên lạc được; nó **không tự cung cấp distributed transaction protocol**.

## 18. Timeout, retry và trạng thái thao tác chưa chắc chắn

### 18.1. Timeout không chứng minh server chưa ghi

Client gửi request:

~~~text
Client ------ WRITE -----> Server
        (server commit thành công)

Client <--- RESPONSE ----- Server
       X response bị mất

Client hết timeout
~~~

Từ góc nhìn client, không biết:
- Request chưa tới server.
- Request tới nhưng chưa được xử lý.
- Request đã commit, response bị mất.
- Request đã commit nhưng server crash trước response.
- Request đang xử lý và có thể commit sau timeout.

Đây là **ambiguous outcome**. Timeout là quan sát về việc **chưa nhận response đúng hạn**, không phải kết luận nghiệp vụ thất bại.

### 18.2. Retry mù quáng có thể nhân đôi tác dụng phụ

Nếu API tạo chứng chỉ nhận request lần đầu, commit xong nhưng response mất, client retry có thể tạo chứng chỉ thứ hai nếu hệ không có cơ chế chống trùng.

Một nguyên tắc:
- GET thuần không có tác dụng phụ thường dễ retry hơn, nhưng vẫn phải xét permission/cache/side effects ngoài ý muốn.
- PUT gán trạng thái theo key có thể được thiết kế idempotent.
- POST tạo resource hoặc thanh toán thường cần **idempotency key**.
- Một số thao tác chỉ có thể retry khi biết chắc điều kiện an toàn của giao thức.

Không thể dựa hoàn toàn vào tên phương thức HTTP để khẳng định thao tác thật sự không tạo tác dụng phụ.

### 18.3. Idempotency key

Giả sử người học nộp bài với request ID R123:

~~~text
POST /submissions
Idempotency-Key: R123

Body:
  studentId = U42
  lessonId = L10
  contentDigest = ...
~~~

Server có thể:
1. Ghi nhận R123 theo một cơ chế duy nhất ở nguồn sự thật.
2. Ràng buộc R123 với hash/tham số request.
3. Thực hiện một lần chuyển trạng thái nghiệp vụ có kiểm soát.
4. Lưu response/result có thể truy vấn lại.
5. Nếu R123 được retry, trả kết quả trước đó hoặc trạng thái phù hợp.

**Không đủ** chỉ kiểm tra key rồi mới ghi nếu hai request đồng thời có thể cùng vượt qua kiểm tra. Cần atomic insert/unique constraint/transaction hoặc cơ chế điều phối tương đương.

### 18.4. “Exactly once” cần định nghĩa phạm vi

Một message broker có thể nói hỗ trợ exactly-once processing trong một phạm vi nhất định. Điều này không tự có nghĩa:
- Email không bao giờ gửi lặp.
- Payment provider không bao giờ bị gọi hai lần.
- Hai DB độc lập cùng commit đúng một lần.
- Consumer bên ngoài không bao giờ thấy duplicate.

Muốn “mỗi học viên được cấp chứng chỉ tối đa một lần”, cần **bất biến tại nguồn dữ liệu có thẩm quyền** như unique (studentId, courseId, certificateType) và idempotent workflow. Không chỉ gắn nhãn exactly-once cho queue.

### 18.5. Retry có thể tạo thác tải

Khi partition hoặc backend chậm, nhiều client timeout rồi retry ngay có thể tăng số request và làm hệ phục hồi chậm hơn.

Các cơ chế cần cân nhắc:
- **Exponential backoff**.
- Randomized **retry jitter** để tránh cùng đánh thức.
- Tổng số lần retry và retry budget.
- Deadline toàn bộ.
- Circuit breaker và giới hạn in-flight.
- Idempotency và monitoring.
- Phân biệt lỗi tạm thời với lỗi quyền/validation không nên retry.

**Retry jitter** là ngẫu nhiên hóa khoảng chờ retry; khác **network jitter** là biến thiên độ trễ của gói tin.

### 18.6. Deadline và lựa chọn consistency

Một ứng dụng có thể yêu cầu “đọc trạng thái chính xác trong tối đa 500 ms”. Nếu replica không thể xác minh trạng thái mới trong 500 ms, những lựa chọn an toàn:
- Trả lỗi tạm thời, hướng dẫn thử lại.
- Dùng một nguồn authoritative reachable theo giao thức.
- Chỉ phục vụ một giá trị cũ nếu **hợp đồng endpoint cho phép** và người dùng biết.

Không được lén đổi từ strong consistency sang stale read cho một endpoint quyền truy cập chỉ vì gần hết timeout mà không xét hậu quả bảo mật.

### 18.7. Thời điểm phục hồi cũng có thể khó

Khi link nối lại, các replica có thể:
- Chuyển leader.
- Đồng bộ log thiếu.
- Hòa giải version.
- Dọn phiên quá hạn.
- Replay event bị giữ.
- Áp dụng retry backlog.

Client có thể gặp **một khoảng tăng latency/tỷ lệ lỗi** sau khi mạng phục hồi dù liên kết đã hoạt động. Cần metrics cho catch-up và điều phối retry, không chỉ ping giữa các máy.

## 19. PACELC: nghĩ cả lúc không có partition

### 19.1. Giới hạn của câu hỏi CAP

CAP giúp phân tích trường hợp **P: network partition**. Nhưng mạng bình thường hầu hết thời gian, hệ vẫn có thể phải chọn:
- Chờ đủ replica xác nhận rồi mới trả WRITE.
- Hay trả sớm từ một replica và đồng bộ các replica khác sau?

Lựa chọn này ảnh hưởng **latency** và consistency ngay cả khi không xảy ra partition rõ rệt.

### 19.2. Trực giác PACELC

**PACELC** là một khung phân tích thường diễn đạt:

~~~text
If Partition:
    trade-off Availability vs Consistency.
Else:
    trade-off Latency vs Consistency.
~~~

Viết gọn:
- **P → A/C** trong tình huống phân vùng.
- **Else → L/C** khi không bị phân vùng.

PACELC là một **khung suy nghĩ bổ sung**, không phải phép tính có thể định danh mọi sản phẩm bằng đúng hai nhãn mà không cần xét cấu hình và workload.

### 19.3. Ví dụ ghi xuyên hai vùng

Giả sử người dùng ở Việt Nam gửi bài vào vùng A, trong khi vùng B nằm rất xa. Nếu API chỉ ACK sau khi B đã xác nhận đồng bộ, thời gian hoàn tất có thể chịu thêm round-trip liên vùng.

Nếu ACK ngay khi A ghi local rồi nhân bản sang B bất đồng bộ, response có thể nhanh hơn, nhưng:
- B có thể đọc bản cũ.
- Nếu A lỗi trước khi dữ liệu lan tới B, chính sách failover/durability có thể cho kết quả khác.
- Cần cách phục hồi và xác định ACK contract.

**Kể cả khi không có partition**, đường ghi cũng có đánh đổi latency–consistency/durability theo giao thức cụ thể.

### 19.4. RTT vật lý và kiến trúc

Dữ liệu từ TP.HCM tới một vùng rất xa phải chịu **propagation delay** và các hop trên mạng. Tăng CPU không xóa thời gian lan truyền tín hiệu. Khi yêu cầu quorum ở nhiều vùng địa lý, latency có thể bị giới hạn bởi đường đi mạng.

Nhưng một write cần đồng thuận mạnh không nhất thiết phải chờ **mọi replica ở tất cả vùng**; thiết kế quorum, placement và leadership ảnh hưởng rất lớn. Cần xem topology cụ thể thay vì nói “strong consistency luôn chậm”.

### 19.5. Đọc từ replica gần người dùng

Một replica gần có thể làm GET nhanh, nhưng nếu nó chậm dữ liệu thì endpoint cần read-your-writes hoặc linearizable read có thể phải:
- Chuyển tiếp về leader.
- Chờ replica bắt kịp.
- Kiểm tra version.
- Từ chối nếu không đáp ứng deadline.

Một CDN cache cho bài học public có thể được phép stale vài phút; một GET quyền riêng tư hiện tại thường không thể dùng cùng chính sách. **Chọn mô hình theo loại dữ liệu**.

### 19.6. P99 quan trọng hơn mean trong nhiều thao tác

Một hệ có trung bình 20 ms nhưng P99 2 giây có thể làm giao diện “thỉnh thoảng đứng”. Quorum chờ replica chậm, đổi leader và retry có thể ảnh hưởng phân phối latency.

Khi thiết kế SLO, nên đo:
- P50/P95/P99 theo endpoint.
- Availability/error rate theo vùng.
- Replica lag.
- Quorum wait time.
- Election/failover duration.
- Timeout và retry rate.
- Stale read rate nếu có phép đo.
- Số thao tác bị từ chối trong partition.

CAP không cho trực tiếp các số này; cần **telemetry vận hành**.

### 19.7. Không xếp hạng các sản phẩm chỉ bằng PACELC

Một DB có chế độ đọc eventual, chế độ đọc quorum và chế độ đọc leader. Nó có thể có nhiều điểm trên mặt phẳng latency/consistency tùy thao tác.

Một dịch vụ khác dùng cache và nguồn mạnh: cùng GET có thể trả nhanh/stale ở trang catalog, nhưng bắt buộc đọc mạnh cho quyền. Vì vậy **kiến trúc ứng dụng là tập quyết định theo endpoint**, không chỉ một loại DB.

## 20. Tình huống xuyên suốt: nền tảng học tập có hai vùng dữ liệu

### 20.1. Mô hình hệ thống

Giả sử một nền tảng học tập có người dùng ở hai vùng. Dịch vụ bài học và tiến độ được triển khai trên các replica, ngoài ra có một hệ lưu trữ bền vững cho enrollment và chứng chỉ.

~~~text
           Học viên miền 1              Học viên miền 2
                 |                             |
                 v                             v
           Gateway A                      Gateway B
                 |                             |
                 v                             v
           Service A                      Service B
                 |                             |
                 v                             v
           Replica A  <---- Network ----> Replica B
                 \                             /
                  \          quorum            /
                   +-- Coordination group ----+
~~~

Sơ đồ chỉ là khái niệm; việc có hai gateway không có nghĩa database chỉ được có hai voting replica. Có thể bố trí thêm một node độc lập/đa số để giữ quorum theo failure domains, nhưng phải xét latency và độ tin cậy thực.

### 20.2. Phân loại dữ liệu theo hậu quả stale/loss

| Loại dữ liệu | Nếu đọc cũ có nguy hiểm? | Nếu ghi trùng có nguy hiểm? | Gợi ý chính sách |
| --- | --- | --- | --- |
| Tiêu đề bài public | Thường là trải nghiệm, có thể chấp nhận chậm | Thường có cách merge/ghi lại | Cache/replica có freshness SLO |
| Số lượt xem | Có thể chỉ cần gần đúng | Có thể sai số thống kê | Event IDs, aggregate/hội tụ |
| Ghi chú cá nhân offline | Có thể cần bảo tồn nhiều phiên bản | Có thể có conflict | Local-first + merge rõ |
| Tiến độ hoàn thành | UI cần thấy mình vừa ghi | Không được đếm trùng một lesson | Idempotent completion + read-your-writes |
| Quyền bài private | Có thể rò dữ liệu nếu cũ | Có thể cấp quyền sai | Authoritative permission check |
| Suất đăng ký còn lại | Có thể oversell nếu cũ | Có thể vượt số chỗ | Transaction/atomic constraint |
| Chứng chỉ duy nhất | Trạng thái sai gây tranh chấp | Không cho phát hành trùng | Unique constraint + workflow |
| Nhật ký tương tác | Có thể đọc sau | Duplicate có thể xử lý | Event ID, delayed ingestion |

**Không chọn một mode toàn hệ** chỉ vì database hỗ trợ; xác định dựa trên tác dụng của việc trả dữ liệu cũ hoặc ACK ghi local.

### 20.3. Đọc bài public khi mất kết nối giữa hai vùng

Nếu bài L10 đã xuất bản và nội dung không thay đổi trong thời gian sự cố, Gateway B có thể phục vụ một bản cache còn hợp lệ theo **hợp đồng freshness**.

Nhưng phải hỏi:
- Bài có bị đổi thành private ở A không?
- Có thông tin cá nhân trong body không?
- Cache có hiệu lực bao lâu?
- B được phép biết bản quyền mới nhất bằng cách nào?

Một bản cache public thiếu cơ chế invalidation cho thay đổi quyền có thể thành **lỗ hổng bảo mật**, dù hoạt động rất nhanh trong partition.

### 20.4. Quyền riêng tư khi partition

Giả sử bài L10 được chuyển private ở A và A báo cập nhật thành công. B chưa biết vì đường A↔B bị chia cắt.

Nếu B tiếp tục phục vụ bài dựa trên cache public cũ, hệ có thể tiết lộ nội dung sau khi quyền đã bị thu hồi. Với một yêu cầu **thu hồi quyền có hiệu lực ngay**, B phải có cơ chế xác minh trạng thái đủ mới hoặc **tạm từ chối** thay vì tùy tiện trả stale.

Hành vi “deny until verified” có thể giảm availability của một số request nhưng bảo vệ dữ liệu. Quyết định bảo mật này **không chỉ là bài toán database consistency**, mà còn liên quan authorization, cache/CDN invalidation và lifecycle.

### 20.5. Tiến độ học: chọn bảo đảm vừa đủ

Học viên U42 nhấn “Hoàn thành L10” khi kết nối tới vùng A. Có các mục tiêu:
1. Không mất sự kiện đã được báo hoàn tất theo durable contract.
2. Không đếm L10 hai lần nếu client retry.
3. Chính U42 mở trang tiến độ sau đó nên thấy L10 đã hoàn thành.
4. Báo cáo toàn trường có thể chậm cập nhật theo SLO nếu được chấp nhận.

Một thiết kế có thể:
- Ghi record duy nhất theo (studentId, lessonId).
- ACK sau mức durable/commit phù hợp.
- Trả version của tiến độ.
- GET trong session dùng read-your-writes/version.
- Dashboard aggregate được cập nhật bất đồng bộ có idempotency.

**Không cần linearizable read trên mọi bảng thống kê** nếu chỉ số đó được phép trễ; nhưng phải giữ tính đúng của sự kiện hoàn thành ở nguồn.

### 20.6. Offline-first và phân biệt local acceptance với global commit

Một ứng dụng học trên điện thoại có thể cho phép ghi chú khi offline:

~~~text
Thiết bị offline:
  Add note N1
  Local database lưu tạm
  UI báo "Đã lưu trên thiết bị, chưa đồng bộ"

Khi kết nối trở lại:
  Gửi N1 có unique operation ID
  Server kiểm tra quyền/schema
  Đồng bộ hoặc hòa giải nếu conflict
  UI báo "Đã đồng bộ"
~~~

Cần phân biệt:
- **Accepted locally:** Thiết bị nhận thao tác trong local storage.
- **Committed centrally:** Server authoritative đã xác nhận theo hợp đồng.
- **Replicated:** Các bản sao đã nhận theo cấp độ cụ thể.
- **Visible elsewhere:** Một thiết bị khác đã có thể đọc được thay đổi.

Nếu UI chỉ hiển thị “Đã lưu” mà người dùng hiểu là cloud commit, có thể gây hiểu lầm và mất dữ liệu khi thiết bị hỏng trước khi sync.

### 20.7. Cấp chứng chỉ

Giả sử một học viên đủ điều kiện cấp chứng chỉ C7 và hai vùng cùng nhận request. Nếu mỗi vùng đều tạo certificate ID khác nhau rồi ACK, sau merge có thể tồn tại hai chứng chỉ dù nghiệp vụ chỉ cho một.

Đối với invariant “tối đa một chứng chỉ theo (student, course, version)”, cần một điểm kiểm soát **duy nhất/transaction** theo giao thức nguồn. Khi không thể xác nhận toàn cục, có thể:
- Ghi nhận yêu cầu “pending” cục bộ nhưng **không báo đã cấp thành công**.
- Đợi hệ nguồn đạt đủ quorum.
- Trả lỗi tạm thời và retry với idempotency key.
- Cấp sau khi coordinator phục hồi.

Một phản hồi pending không phải một chứng chỉ đã được cấp. Phải nói rõ trạng thái với client.

### 20.8. Số chỗ học và kỹ thuật escrow

Một lớp chỉ còn 10 chỗ, nhưng muốn hai vùng tiếp tục ghi danh khi partition. Một cách thiết kế có thể **phân bổ trước quota**:
- Vùng A sở hữu quyền cấp tối đa 6 suất.
- Vùng B sở hữu quyền cấp tối đa 4 suất.
- Mỗi vùng chỉ cấp trong quota local đã được ủy quyền.

Nếu giao thức phân chia và chuyển quyền an toàn, tổng cấp không vượt 10 mà mỗi vùng vẫn có thể xử lý một số request khi cô lập. Nhưng nếu A hết sáu suất trong khi B còn bốn, A không thể tự lấy quyền từ B khi không liên lạc được.

Đây là minh họa rằng **một số invariant có thể được giữ mà vẫn có tiến triển cục bộ nếu thiết kế quyền tài nguyên trước**, chứ không phải phủ nhận CAP. Ta đã giới hạn những thao tác có thể thành công ở mỗi phía.

### 20.9. Bảng quyết định cho bốn API

| API | Khi bình thường | Khi mất liên lạc vùng | Phản hồi rõ ràng |
| --- | --- | --- | --- |
| GET bài public đã cache theo version hợp lệ | Phục vụ gần người dùng | Có thể phục vụ theo freshness/permission policy | Có thể hiển thị trạng thái cache |
| POST ghi chú offline | Commit vào nguồn khi online | Ghi cục bộ nếu ứng dụng hỗ trợ | “Chưa đồng bộ” |
| POST cấp chứng chỉ | Kiểm tra unique, commit | Chờ/từ chối nếu không đủ phối hợp | “Pending” hoặc “Tạm thời không thể cấp” |
| GET quyền bài private | Authoritative/versioned check | Không phục vụ stale nếu gây lộ | “Không thể xác minh quyền” |

**Chính sách phải do nghiệp vụ xác định, sau đó mới chọn DB và primitive.**

## 21. Quan sát và kiểm thử lỗi phân vùng

### 21.1. Không thể kiểm thử CAP chỉ với một lần tải trang thành công

Một bài test khi A và B kết nối tốt không thể chứng minh hệ ứng xử đúng khi partition. Cần cố tình tạo các tình huống lỗi trong **môi trường được phép**, với dữ liệu thử và kế hoạch rollback.

Các phép thử có thể gồm:
- Chặn đường A↔B.
- Chặn một chiều.
- Tăng delay hoặc packet loss.
- Restart leader.
- Giảm khả năng đọc/ghi disk.
- Tạo request song song trên hai phía.
- Phục hồi kết nối khi vẫn còn request in flight.
- Gửi duplicate hoặc out-of-order event.

Không gây fault injection trên production nếu chưa có **ủy quyền, phạm vi và kế hoạch an toàn**.

### 21.2. Lịch sử thao tác có định danh

Một cách kiểm thử consistency là ghi lịch sử:

~~~text
operationId
clientId
key
operationType
invocationTime
responseTime
inputValue
outputValue
errorOrTimeout
region
replicaId (nếu phù hợp)
~~~

Dữ liệu này giúp dựng lại **thứ tự thực tế** của các thao tác và kiểm tra xem có thể giải thích bằng một thứ tự linearizable không.

Nếu timestamp từ nhiều máy không đồng bộ, cần phương pháp ghi lịch sử/thời gian có xử lý sai số; không tự sắp mọi sự kiện bằng wall-clock timestamp thô rồi coi là chứng minh.

### 21.3. Một test nhỏ cho lỗi đọc cũ

~~~text
Ban đầu x=0

1. Client A WRITE x=7 ở phía 1, nhận OK.
2. Ghi nhận rằng WRITE đã hoàn tất.
3. Client B bắt đầu READ x ở phía 2.
4. Trong lúc partition, quan sát response.

Kết quả:
  READ trả 0 -> vi phạm linearizability của register nếu WRITE đã thật sự commit.
  READ chờ/lỗi -> có thể phù hợp cách giữ consistency nhưng giảm phục vụ.
  READ trả 7 -> không vi phạm lịch sử này; cần test thêm trường hợp khác.
~~~

Một test lịch sử duy nhất **không chứng minh hệ luôn linearizable**. Cần nhiều lịch xen kẽ, concurrent writes, failover, retries và phân tích toàn bộ hoạt động.

### 21.4. Đo availability bằng định nghĩa rõ

Một báo cáo cần nói:
- Request nào được xét.
- Node nào được xem là non-failing.
- Client có kết nối tới node đó không.
- Success response gồm các trạng thái nào.
- Có timeout ứng dụng hay không.
- Trong bao lâu mạng bị partition.
- Endpoint nào cần strong consistency.

Ví dụ:
~~~text
PUT certificate:
  120 requests tới nhóm minority
  0 thành công
  120 báo temporarily unavailable trong deadline

GET public catalog:
  120 requests tới cùng nhóm
  118 thành công từ cache đã được phép
  2 lỗi do cache miss không có nguồn xác minh
~~~

Hai endpoint có availability khác nhau **trong cùng một partition**. Tổng hợp thành “DB 50% available” mà không có định nghĩa có thể làm mất ý nghĩa.

### 21.5. Metrics nên theo dõi

| Metric | Giúp trả lời |
| --- | --- |
| quorum_size / healthy_voters | Còn đủ thành viên để cam kết không? |
| leader_changes | Có bầu leader liên tục không? |
| election_duration | Failover mất bao lâu? |
| write_commit_latency | Chờ ghi xác nhận lâu không? |
| read_consistency_mode | Read được phục vụ theo hợp đồng nào? |
| replica_apply_lag | Replica chậm bao nhiêu version/seconds? |
| replication_queue_depth | Backlog đồng bộ còn bao nhiêu? |
| stale_read_observations | Có thấy phiên bản cũ trái hợp đồng không? |
| conflicting_versions | Có bao nhiêu ghi cần hòa giải? |
| reconciliation_errors | Có lỗi merge/projection không? |
| timeout/retry_rate | Client có đang tạo thác retry không? |
| business_invariant_violations | Có trùng chứng chỉ, vượt suất, sai quyền không? |
| RPO/RTO exercises | Phục hồi và dữ liệu có đúng mục tiêu không? |

Không phải sản phẩm nào cũng xuất mọi metric y hệt; cần map theo giao thức và thành phần hệ thật.

### 21.6. Kiểm tra sau khi partition kết thúc

Khi mạng nối lại:
1. Replica nào được quyền phục vụ strong reads/writes?
2. Những log entries đã commit có bị mất không?
3. Replica thiểu số có bắt kịp không?
4. Có concurrent versions cần merge không?
5. Có event duplicate/out-of-order không?
6. Cache và search projection đã bắt kịp phiên bản mới chưa?
7. Có ghi nào được client ACK nhưng không tồn tại theo hợp đồng không?
8. Quyền private có bị phục vụ stale trong khoảng lỗi không?

**Hết partition không đồng nghĩa mọi trạng thái phụ đã hội tụ và an toàn ngay lập tức.**

### 21.7. Không chỉ kiểm tra safety

Một hệ CP có thể **không trả giá trị sai** nhưng chờ vô hạn vì không phát hiện leader hoặc lock bị giữ mãi. Một hệ AP có thể **luôn trả response** nhưng conflict kéo dài và không hội tụ.

Test nên xem:
- **Safety:** Không có điều cấm xảy ra.
- **Liveness:** Với những điều kiện phục hồi, thao tác cuối cùng có thể tiến triển.
- **Durability:** Ghi đã xác nhận sống sót qua failure model.
- **Operability:** Có phát hiện, cảnh báo và sửa được tình huống.

Một chỉ số requests/s lớn không chứng minh cả bốn.

## 22. Bảo mật, giới hạn quyền và lỗi khi dữ liệu cũ

### 22.1. Một stale read có thể chỉ gây khó chịu hoặc thành sự cố bảo mật

Trang gợi ý khóa học chưa phản ánh tiêu đề mới có thể là lỗi trải nghiệm nhẹ. Nhưng một replica chưa thấy thao tác **thu hồi quyền xem tài liệu cá nhân** có thể trả nội dung không được phép.

Vì vậy consistency policy phải phụ thuộc **sensitivity và hậu quả của stale data**, không chỉ latency mong muốn.

### 22.2. Fail open và fail closed

Khi không thể xác minh một điều kiện bảo mật:
- **Fail closed:** Từ chối thao tác nhạy cảm cho tới khi kiểm tra được.
- **Fail open:** Cho phép tiếp tục theo trạng thái hiện có.

Fail open có thể nâng availability nhưng tăng rủi ro lộ dữ liệu hoặc truy cập trái phép. Fail closed có thể gây gián đoạn. Cần phân biệt đường đăng nhập, đọc nội dung public, đọc dữ liệu nhạy cảm và các nhiệm vụ khẩn cấp theo chính sách tổ chức.

Không có quy tắc “mọi lỗi phải fail closed” cho tất cả endpoint, nhưng **không được âm thầm dùng stale permission nếu có thể gây mất an toàn**.

### 22.3. Quorum không thay thế xác thực

Một write được đa số replica xác nhận vẫn có thể là write **không được phép** nếu API thiếu authorization. Consensus chỉ giúp thống nhất thứ tự quyết định, không tự quyết định quyết định có hợp pháp theo quyền user hay không.

Cần:
- Xác thực caller.
- Kiểm tra quyền với dữ liệu đủ mới.
- Validation input và kiểm soát tenant.
- Audit cho thao tác nhạy cảm.
- Giới hạn và bảo vệ secrets.
- Cơ chế thu hồi quyền có ngữ nghĩa rõ.

### 22.4. Cache/CDN là các bản sao dữ liệu theo nghĩa vận hành

Một hệ có database strong consistency nhưng phục vụ response qua cache lâu không invalidation vẫn có thể trả stale cho người dùng. **End-to-end consistency của API** phụ thuộc cả:
- Database read.
- Application in-memory cache.
- CDN.
- Browser cache.
- Search index/read model.
- Queue đồng bộ.

Không được chỉ kiểm chứng database rồi nói **toàn request path** đã linearizable.

### 22.5. Đồng bộ quyền khi offline

Một ứng dụng offline có thể lưu ghi chú nháp cục bộ, nhưng không được tự cấp quyền đọc tài liệu đã được gỡ bỏ trên server nếu hợp đồng bắt buộc thu hồi ngay.

Trong mô hình offline cần xác định:
- Dữ liệu nào được giữ cache tại thiết bị.
- Cơ chế mã hóa/đăng xuất/xóa local.
- Khi nào cần revalidate access.
- Nếu offline kéo dài, nội dung cũ có được hiển thị không.
- Khi reconnect, xử lý các thao tác bị từ chối quyền thế nào.

Đây là **quyết định sản phẩm và bảo mật** kết hợp với lựa chọn consistency.

### 22.6. Tránh tiết lộ thông tin trong log phân vùng

Log lịch sử thao tác rất có ích để kiểm tra linearizability, nhưng có thể chứa:
- Token xác thực.
- Tên học viên.
- Nội dung bài nộp.
- Giá trị nhạy cảm trước/sau update.
- Địa chỉ mạng nội bộ.

Nên dùng request ID, hash hoặc metadata cần thiết; phân quyền truy cập log và đặt retention phù hợp. **Khả năng quan sát không phải giấy phép thu thập dữ liệu cá nhân vô giới hạn**.

## 23. Những ranh giới lý thuyết cần hiểu đúng

### 23.1. Safety và liveness trong hệ phân tán

Trong nghiên cứu hệ phân tán thường phân biệt:

- **Safety:** “Không có điều xấu xảy ra”. Ví dụ hai write đã commit không phá thứ tự log, không cấp hai chứng chỉ cùng khóa khi domain cấm.
- **Liveness:** “Điều tốt cuối cùng xảy ra” dưới những giả định cụ thể. Ví dụ nếu mạng ổn định đủ lâu và có quorum, một request cuối cùng được commit.

Một giao thức có thể duy trì safety khi mạng mất liên lạc bằng cách **không tiến hành những thao tác thiếu thông tin**. Như vậy liveness/availability của những thao tác ấy bị ảnh hưởng. Đây là trực giác sát với đánh đổi CAP.

### 23.2. Trạng thái chưa biết khác trạng thái sai

Một hệ có thể **chưa biết** lệnh gửi sang một node khác đã commit chưa. Đó là thông tin thiếu do mạng.

Cần phân biệt:
- **Không có kết quả:** Timeout/unknown.
- **Thao tác bị từ chối:** Invalid input, thiếu quyền hoặc không đủ quorum theo hợp đồng.
- **Thao tác được xác nhận:** Commit thành công theo cấp durability/consistency đã định.
- **Đọc giá trị cũ:** Có response thành công nhưng không mới, có thể được phép hoặc là vi phạm.

Nếu API luôn chuyển mọi timeout thành “operation failed and had no effect”, client có thể retry sai.

### 23.3. CAP và FLP khác nhau

**FLP impossibility** là một kết quả cổ điển về giới hạn của deterministic consensus trong mô hình hoàn toàn bất đồng bộ khi có khả năng một tiến trình crash, theo những giả định cụ thể. Nó cho thấy không thể bảo đảm **consensus termination trong mọi lịch hợp lệ** của mô hình ấy.

CAP nói tới **bất khả thi đồng thời giữ linearizable consistency và availability của các thao tác trong tình huống network partition** theo mô hình CAP. Hai kết quả liên quan qua giới hạn thông tin/giao tiếp, nhưng **không phải một định lý và không nói cùng một điều**.

### 23.4. Consensus thực tế vẫn hoạt động

Không nên hiểu FLP thành “Raft/Paxos không thể hoạt động”. Các giao thức thực tế thường:
- Bảo vệ safety trong các điều kiện rộng.
- Đạt tiến triển khi mạng đủ ổn định theo những giả định thời gian thích hợp.
- Dùng timeout, randomized election hoặc failure detector.
- Chấp nhận có khoảng tạm ngừng phục vụ trong sự cố.

Định lý về **không thể bảo đảm termination dưới mọi lịch bất đồng bộ** không phủ định việc hệ chạy rất tốt trong môi trường thường ngày.

### 23.5. Không giả định phát hiện lỗi hoàn hảo

Một failure detector dựa trên timeout có thể **nghi nhầm** node chậm là crash. Nếu yêu cầu tránh split brain, giao thức phải xử lý tình huống nghi nhầm mà vẫn giữ safety.

Chỉ tăng thời gian timeout có thể giảm số lần nghi nhầm nhưng làm failover chậm. Cần trade-off theo workload và lỗi mạng thực, không chỉ chọn một số giây rồi coi là đã giải quyết mọi partition.

### 23.6. Replica consistency và end-to-end correctness

Giả sử DB bảo đảm linearizable update cho progressCount, nhưng hai API worker cùng phát một request hoàn thành bài L10 với hai event ID khác nhau do retry.

DB có thể ghi nhận hai lần increment theo đúng thứ tự và vẫn **linearizable**. Nhưng nếu nghiệp vụ yêu cầu “mỗi lesson chỉ được tính một lần”, kết quả là **sai nghiệp vụ**.

Cần unique completion ID/constraint và idempotency. **Tính nhất quán ở tầng lưu trữ không tự đảm bảo semantic correctness của ứng dụng.**

### 23.7. Hệ bất đồng bộ không có thời hạn chờ mặc định

Một định nghĩa lý thuyết chỉ yêu cầu request **cuối cùng hoàn thành** không đồng nghĩa P99 dưới 200 ms. Một response sau một giờ vẫn là một response cuối cùng ở một số mô hình liveness, nhưng vận hành ứng dụng không chấp nhận.

Vì vậy luôn kết hợp:
- **Mô hình safety/consistency**.
- **Giới hạn thời gian phục vụ**.
- **Chính sách retry/cancel**.
- **Mục tiêu SLO và tính đúng nghiệp vụ**.

### 23.8. CAP không nói về xác suất xảy ra phân vùng

Nếu một nhà cung cấp nói xác suất mất link giữa hai vùng cực nhỏ, điều đó **không phủ nhận CAP**. Định lý trả lời câu hỏi hành vi **khi partition thực sự xảy ra** theo mô hình; số lần xảy ra trong một năm là vấn đề reliability engineering riêng.

Một hệ có thể chấp nhận xác suất rất nhỏ của lỗi tạm thời, nhưng không được đồng nhất “hiếm gặp” với “không thể xảy ra”.

### 23.9. Dữ liệu bất biến có thể tránh một số xung đột

Nếu một object đã được tạo một lần, không bao giờ sửa/xóa và các replica đều có bản trước khi mạng chia cắt, local read trên mỗi replica có thể an toàn và nhanh theo hợp đồng.

Nhưng nếu object chưa được replicate trước partition, hoặc trạng thái quyền truy cập vẫn thay đổi, không thể suy từ “nội dung immutable” rằng **toàn hệ không còn vấn đề consistency**. Phải chỉ rõ tập thao tác hợp lệ và dữ liệu đang có ở từng phía.

### 23.10. Phân tách nhóm thao tác là một kỹ thuật thiết kế

Một hệ có thể:
- Ghi chép local vào một hàng đợi tạm với status pending.
- Đọc public content từ cache có TTL.
- Từ chối phát chứng chỉ khi không đạt quorum.
- Giới hạn số suất cục bộ qua quota đã phân bổ.
- Trả progress theo read-your-writes.

Vì các thao tác **có hợp đồng khác nhau**, không có mâu thuẫn khi hành vi chúng khác nhau trong cùng partition. **Cần tài liệu hóa hợp đồng cho từng thao tác**, thay vì tranh cãi nhãn CP/AP của toàn bộ sản phẩm.

## 24. Checklist thiết kế khi có thể bị phân vùng

**Bước 1 — Xác định dữ liệu và nguồn sự thật.** Khóa/record nào được sao chép? Có một authoritative source không? Những bản cache/search/read model có được phép cũ không?

**Bước 2 — Liệt kê thao tác.** GET theo ID, cập nhật field, increment, enrollment, cấp chứng chỉ, xóa quyền, phát event, xử lý job.

**Bước 3 — Viết invariant.** Chẳng hạn tối đa một chứng chỉ cho một học viên/khóa/phiên bản; không vượt số suất; không phục vụ dữ liệu private sau khi thu hồi quyền theo hợp đồng.

**Bước 4 — Ghi consistency requirement.** Tuyến nào cần linearizability/transaction; tuyến nào chấp nhận eventual, causal hoặc read-your-writes.

**Bước 5 — Nêu failure model.** Có thể crash bao nhiêu node? Partition một chiều? Có node ở nhiều zone? Có thể mất cả vùng hay chỉ link giữa vùng?

**Bước 6 — Vẽ partition topology.** Với 3, 5 hoặc 7 voters, những nhóm nào còn majority? Client còn kết nối tới phía nào?

**Bước 7 — Xác định quy tắc commit.** Ghi được ACK sau RAM, WAL, disk, quorum hay khi nghiệp vụ external hoàn tất? Có thể mất write đã ACK khi failover không?

**Bước 8 — Xác định đường đọc.** Local replica read có chấp nhận cũ không? Có cần leader/read index? Có kiểm tra version/watermark không?

**Bước 9 — Giữ safety khi chuyển leader.** Election, term, log, membership và fencing phải ngăn writer cũ cam kết mâu thuẫn.

**Bước 10 — Thiết kế timeout và retry.** Client timeout phải có trạng thái unknown; retry có idempotency, backoff, jitter và deadline.

**Bước 11 — Xử lý conflict.** Nếu cho phép ghi hai phía, dữ liệu được merge bằng gì? LWW, siblings, event IDs, CRDT hay giải quyết thủ công?

**Bước 12 — Bảo vệ quyền.** Không dùng cache đã cũ cho thao tác nhạy cảm nếu nó có thể cho truy cập bị thu hồi; xác định chính sách fail closed/open theo endpoint.

**Bước 13 — Đặt mục tiêu liveness/SLO.** Trong điều kiện nào có thể commit? Dưới partition, API nào lỗi? Khi mạng ổn định lại, bao lâu phục hồi?

**Bước 14 — Thiết kế recovery.** Đồng bộ log, reconcile versions, event replay, cache invalidation, checkpoint và repair read model.

**Bước 15 — Test failure.** Chặn link, trì hoãn gói, khởi động lại leader, tạo concurrent writes, phục hồi kết nối, đo lịch sử và invariant.

**Bước 16 — Giám sát.** Quorum, leader changes, replica lag, retries, uncommitted writes, conflict count, stale reads, failover duration và lỗi nghiệp vụ.

**Bước 17 — Phân biệt bền vững với bản sao.** Backup độc lập, RPO/RTO, restore rehearsal và cleanup dữ liệu nhạy cảm phải được thiết kế riêng.

**Bước 18 — Công bố hợp đồng với client.** Những trạng thái “accepted locally”, “pending”, “committed”, “replicated” phải có nghĩa cụ thể; không trả success mơ hồ khi chưa xác nhận.

### 24.1. Một mẫu hợp đồng endpoint

~~~text
API: POST /students/U42/completions/L10

Business invariant:
  Một completion duy nhất theo (studentId, lessonId).

Write semantics:
  Request có operationId/idempotency key.
  Unique constraint ở source of truth.
  Chỉ báo completed sau commit theo mức durability chọn.

Consistency:
  GET trạng thái trong session phải thỏa read-your-writes.
  Dashboard aggregate có thể chậm tối đa theo chính sách.

During partition:
  Nếu thiếu quyền commit -> trả pending hoặc unavailable,
  không tự tạo completion thứ hai trong replica cô lập.

On retry:
  Trùng operationId -> trả trạng thái/kết quả đã lưu.
  Nếu kết quả chưa rõ -> query status theo operationId.

Recovery:
  Reconcile event projection/version, kiểm tra duplicate.

Security:
  Xác minh người gọi có quyền ghi completion cho U42.
~~~

Đây là **mẫu mô tả**, không phải một REST API cụ thể đã triển khai.

### 24.2. Một mô hình quyết định cho thao tác

~~~text
Có thao tác mới
       |
       v
Thao tác có thể ảnh hưởng invariant toàn cục?
       | 
    Có|                      Không
       v                        |
Có thể chia trước quyền/quota?   v
   /         \              Có thể lưu local
 Có           Không         và merge an toàn?
 |              |              /       \
 v              v            Có         Không
Dùng quota     Cần phối hợp    |           |
an toàn        mạnh khi ghi    v           v
 |              |           Local write  Xác định
 v              v           + merge      conflict
Test quota     Thiếu quorum    + status    policy
transfer       -> từ chối       rõ ràng
               /pending
~~~

Sơ đồ nhấn mạnh **quy tắc dữ liệu** trước lựa chọn hạ tầng. Một quota có thể chia trước chỉ khi phép phân bổ và chuyển quyền được thực thi an toàn theo mô hình lỗi, không chỉ do một biến cấu hình ghi trên hai server.

## 25. Những ngộ nhận cần tránh

| Ngộ nhận | Vì sao không đúng | Cách hiểu nên dùng |
| --- | --- | --- |
| “CAP bảo phải chọn bất kỳ hai trong ba” | P không thể biến khỏi mạng bằng lựa chọn công nghệ | Khi có partition, xét C–A theo thao tác |
| “P nghĩa hệ luôn có mạng hoạt động” | P là chịu được tình huống truyền thông bị chia cắt | Mô hình hóa lỗi liên lạc |
| “CP nghĩa toàn cluster ngừng” | Nhóm có quorum có thể vẫn chạy | Xem phía đa số/thiểu số |
| “AP nghĩa mọi dữ liệu đều sai” | Có thể local read đúng hoặc dữ liệu không đổi | Xem consistency contract |
| “CA là database không thể bị partition” | Đó là giả định thiếu lỗi phân vùng hoặc đơn node | Không phủ nhận sự cố mạng |
| “CAP-C là ACID Consistency” | Khác phạm vi/định nghĩa | CAP-C thường là linearizability |
| “Linearizability đồng nghĩa transaction nhiều key” | Có thể chỉ bảo đảm một object | Xem atomicity/isolation riêng |
| “Linearizable nghĩa mọi replica luôn cùng RAM” | Là thuộc tính lịch sử thao tác | Đọc/ghi phải theo giao thức đủ mạnh |
| “WRITE đang chạy thì READ phải thấy giá trị mới” | Thao tác chồng lấn có thể hợp lệ với old value | Xét real-time completion |
| “Eventual nghĩa dữ liệu chắc chắn mới trong 1 giây” | Không có deadline mặc định | Đặt freshness SLO riêng |
| “Replicas hội tụ thì lịch sử quá khứ đã linearizable” | Vi phạm trong partition không bị xóa | Kiểm tra cả lịch sử |
| “R+W>N tự bảo đảm linearizable” | Cần giao thức đọc/ghi, phiên bản, quorum thật | Xem commit/read protocol |
| “Majority là chọn giá trị xuất hiện nhiều nhất” | Quorum về thành viên và lịch sử, không là poll dữ liệu | Dùng log/version/consensus đúng |
| “Bốn node chịu partition 2–2 tốt hơn ba node” | Majority 3/4 không bên nào có | Xem quorum topology |
| “Leader cũ đã chết vì không trả heartbeat” | Có thể mạng bị chia hoặc pause | Term/quorum/fencing |
| “Chỉ cần một flag isLeader=true” | Hai phía có thể cùng tin là leader | Election và commit protocol |
| “Node có majority thì mọi local read là linearizable” | Follower có thể lag; leader cũng cần read path an toàn | Read index/leader verification |
| “Timeout chứng minh write không commit” | Response có thể mất sau commit | Unknown outcome + idempotency |
| “Retry POST luôn an toàn” | Có thể nhân đôi tác dụng phụ | Unique key và workflow |
| “Đã dùng queue exactly-once thì email không gửi lặp” | Bảo đảm có phạm vi | Business dedup |
| “LWW luôn chọn bản đúng nhất” | Clock skew và semantic conflict | Chọn theo domain |
| “Vector clock tự merge nội dung” | Chỉ giúp phân biệt nhân quả | Có conflict policy |
| “CRDT giữ được mọi invariant” | Hội tụ không đồng nghĩa không vượt quota | Xét invariant toàn cục |
| “Replica ghi local nghĩa ghi bền toàn cụm” | ACK/durability phụ thuộc số bản và disk | Công bố write concern |
| “Đã replicate là có backup” | Xóa nhầm có thể propagate | Backup/PITR riêng |
| “Quorum cần chờ mọi replica” | Quorum thường là một tập đủ thành viên | Xem N và điều kiện cam kết |
| “Strong consistency luôn chậm vô hạn” | Bình thường có thể nhanh, tùy topology | Đo latency thực |
| “AP luôn nhanh hơn CP cho mọi request” | Merge, retry, conflict cũng có chi phí | Benchmark theo workload |
| “CAP đo được throughput” | Là giới hạn bảo đảm dưới lỗi | Dùng load tests/metrics |
| “PACELC là định lý thay thế CAP” | Là khung phân tích bổ sung | P:A/C, Else:L/C |
| “Network partition và node crash giống nhau hoàn toàn” | Node cô lập vẫn nhận request | Xét topology và client |
| “Ping thất bại nghĩa node chết” | Có thể ICMP bị lọc/chậm, route lỗi | Kiểm tra theo giao thức phù hợp |
| “Một cache public mãi mãi vẫn an toàn” | Quyền có thể bị thu hồi | Invalidation/permission check |
| “Quorum tự kiểm tra quyền người dùng” | Consensus không biết domain permission | Authorization riêng |
| “Chọn AP là chấp nhận tất cả ghi xung đột” | Cần chính sách merge và giới hạn invariant | Công bố nghiệp vụ |
| “Thêm replica luôn tăng availability” | Majority, topology và failure domains quyết định | Mô phỏng partition |
| “Mạng hồi phục là dữ liệu đã hội tụ” | Log/merge/cache có thể còn backlog | Theo dõi lag và reconciliation |
| “Test bình thường chứng minh chịu partition” | Không kiểm tra lịch bị chia cắt | Fault injection được phép |
| “Một lần test đúng chứng minh linearizability toàn hệ” | Chỉ quan sát một lịch nhỏ | Kiểm tra nhiều lịch và mô hình |
| “SLO 99,9% giống CAP-A” | Khác định nghĩa thời gian và request | Tách availability vận hành và lý thuyết |
| “CAP chọn thay cho thiết kế sản phẩm” | Không quyết định quyền, UX, RPO/RTO | Lập hợp đồng theo endpoint |

### 25.1. Một nguyên tắc để tránh các câu khẩu hiệu

Khi nghe câu “database này là AP” hoặc “hệ này bảo đảm CP”, hãy hỏi:

**“Phiên bản nào, cấu hình nào, thao tác nào, read/write concern nào, failure model nào, những replica nào, client đang ở đâu và khi lỗi thì API trả điều gì?”**

Nếu không trả lời được, nhãn đó **chưa đủ để chọn kiến trúc hay cam kết với người dùng**.

## 26. Bài tập tự luyện và hướng giải

### Bài tập 1 — Định nghĩa partition

Có ba server A, B và C. A/B/C đều đang chạy. A có thể liên lạc B nhưng không liên lạc C; B cũng không thể gửi thông điệp tới C. Một số client vẫn truy cập được C. Đây có phải network partition không?

**Đáp án:** Có theo mô hình giao tiếp giữa các nhóm. Nhóm {A,B} không trao đổi được với nhóm {C} trong khoảng quan sát, dù C không crash và vẫn trả lời một số client. Đây là khác biệt quan trọng giữa **phân vùng mạng** và **sự cố tắt máy hoàn toàn**.

### Bài tập 2 — Timeout có chứng minh crash không?

A gửi heartbeat tới B nhưng sau hai giây không thấy phản hồi. A kết luận B đã chết và cho phép hai nhóm tự ghi độc lập. Lập luận có an toàn không?

**Đáp án:** Không. B có thể đang chậm, bị pause, mất thông điệp hoặc bị chia cắt khỏi A nhưng vẫn chạy. Timeout là **nghi ngờ**, không chứng minh crash. Để giữ thứ tự ghi mạnh, cần giao thức **leader/quorum/term hoặc cơ chế phân định quyền** phù hợp.

### Bài tập 3 — “Chọn hai trong ba”

Một kỹ sư nói: “Chúng ta sẽ chọn Consistency và Availability, bỏ Partition tolerance, như vậy liên kết giữa hai data center sẽ không bao giờ đứt”. Sai ở đâu?

**Đáp án:** Quyết định công nghệ không làm mất khả năng xảy ra phân vùng vật lý. Có thể đầu tư để giảm xác suất và thời gian lỗi, nhưng khi link thực sự bị chia cắt vẫn phải định nghĩa **phục vụ hay từ chối thao tác nào**. “CA” trong bảng phổ biến thường là mô hình **không xét partition**, không phải phép ngăn partition.

### Bài tập 4 — CAP-C là gì?

Trong CAP, “C” có đồng nghĩa với việc mỗi record luôn thỏa check constraint của database hay mọi transaction có ACID không?

**Đáp án:** Không. CAP-C trong mô hình nhập môn của bài nói về **linearizability** của thao tác trên đối tượng phân tán: kết quả có thể được diễn giải như một thứ tự tuần tự giữ real-time precedence. ACID Consistency và transaction isolation là các khái niệm **khác phạm vi**.

### Bài tập 5 — Ghi xong mới đọc

Ban đầu x=0. Client A gọi WRITE(x=7) tại replica A và nhận OK. Sau khi response đó hoàn tất, client B mới gọi READ(x) tại replica B và nhận 0. Không có ghi nào khác. Lịch sử có linearizable không?

**Đáp án:** Không, nếu WRITE đã được xác nhận theo một **giao diện register linearizable**. READ bắt đầu sau WRITE hoàn tất nên phải quan sát 7 trong mô hình này. Nếu hợp đồng chỉ eventual consistency, READ 0 có thể được cho phép; phải xem **cam kết API**, không gán nhãn lỗi cho mọi mô hình.

### Bài tập 6 — Hai thao tác chồng lấn

A bắt đầu WRITE(x=7), rồi trước khi nó hoàn thành B bắt đầu READ(x) và nhận 0. Sau đó A nhận OK. Có nhất thiết vi phạm linearizability không?

**Đáp án:** Không nhất thiết. READ và WRITE **chồng lấn**, nên một thứ tự hợp lệ có thể đặt READ trước điểm linearization của WRITE. Cần xem cả những thao tác khác và kết quả theo lịch sử đầy đủ.

### Bài tập 7 — Availability khác HTTP response

Trong partition, một replica vẫn sống và nhận 100 request WRITE nhưng luôn trả 503 “không có quorum”. Có nên nói nó hoàn thành thành công 100 request WRITE và giữ CAP availability chỉ vì đã trả HTTP response?

**Đáp án:** Không. Trả 503 có thể là lựa chọn **an toàn và minh bạch** khi không đủ quorum, nhưng không phải WRITE thành công theo hợp đồng ứng dụng. Phải phân biệt **API phản hồi ở tầng HTTP** với **availability của thao tác được yêu cầu** trong mô hình CAP.

### Bài tập 8 — Majority quorum 3 node

Một cụm 3 voters {A,B,C} bị chia thành {A,B} và {C}. Majority quorum là bao nhiêu? Phía nào có đủ số thành viên để có thể commit theo một giao thức yêu cầu majority?

**Đáp án:**

\[
Q=\lfloor3/2\rfloor+1=2.
\]

Nhóm {A,B} có **2** nên có thể đủ số; {C} chỉ có 1 nên không đủ. Nhưng nhóm {A,B} còn cần leader hợp lệ, log và điều kiện commit của **giao thức cụ thể**, không thể chỉ đếm node rồi bảo đảm mọi request thành công.

### Bài tập 9 — Majority quorum 5 node

N=5, mạng chia thành nhóm ba và nhóm hai. Có bao nhiêu node tối thiểu để tạo majority? Nhóm nào có khả năng xử lý ghi cần majority?

**Đáp án:**

\[
Q=\lfloor5/2\rfloor+1=3.
\]

Nhóm **3 node** có thể đạt majority; nhóm 2 node không thể tự đạt. Đây là lý do trong phân vùng, một phía có thể tiếp tục phục vụ còn phía kia từ chối các write cần phối hợp.

### Bài tập 10 — Cụm 4 node tách 2–2

Một cụm N=4 có quorum majority Q=3, bị tách 2–2. Có phía nào có thể tự commit ghi cần 3 xác nhận không?

**Đáp án:** Không. Mỗi phía chỉ có 2 node, **nhỏ hơn 3**. Thêm node thứ tư không làm partition 2–2 có thể tiến triển cho majority writes. Cần xem topology/voting configuration và failure domains, không chỉ tổng số máy.

### Bài tập 11 — R + W > N

Một replicated store có N=3, R=2, W=2. Vì \(R+W=4>3\), hãy nói rõ điều kiện nào được đảm bảo về mặt tập hợp và điều gì chưa được chứng minh.

**Đáp án:** Trong mô hình cố định trên cùng tập N=3 node, mọi read quorum kích thước 2 và write quorum kích thước 2 **phải giao ít nhất một node**. Nhưng điều đó **chưa chứng minh linearizability**, vì còn xử lý version, concurrent writes, log commit, sloppy quorums, membership và read-repair/đường đọc.

### Bài tập 12 — Read local từ follower

Một ghi đã commit ở leader theo majority. Follower C chưa apply entry ấy. Client READ trực tiếp state local ở C và nhận phiên bản cũ. Việc leader có quorum có khiến READ ấy tự linearizable không?

**Đáp án:** Không. Follower vẫn có thể lag. Để cung cấp **linearizable read**, hệ cần đường đọc an toàn như leader/read-index/quorum verification và bảo đảm state đã áp dụng tương ứng theo giao thức. Không đồng nhất **quorum write** với **mọi follower read**.

### Bài tập 13 — Split brain

A được coi là leader, nhưng mất kết nối. B và C bầu leader mới. A vẫn chạy và tự nhận WRITE mà không hỏi majority. Hậu quả là gì?

**Đáp án:** Có nguy cơ **split brain**, tức hai phía xác nhận những cập nhật cạnh tranh mà không có một thứ tự cam kết chung. Giao thức an toàn phải giới hạn quyền commit của A khi thiếu quorum và dùng term/election/log phù hợp. Chỉ đổi isLeader tại B/C không bảo vệ nếu A tiếp tục ghi tự do.

### Bài tập 14 — Fencing token

A từng giữ lease token 41, sau đó mất quyền. B nhận token 42 và ghi vào storage. Khi A tỉnh lại, A gửi WRITE với token 41. Storage nên làm gì trong một thiết kế fencing đúng?

**Đáp án:** Storage **từ chối token 41** nếu đã biết/ghi nhận token 42 mới hơn theo quy tắc token được cấp an toàn. Điều kiện là **đích thật sự kiểm tra token** và không cho stale writer ghi vượt qua. Một lease hết hạn không tự dừng mã cũ đang chạy.

### Bài tập 15 — Eventual consistency

Một client cập nhật title ở A và nhận OK theo hợp đồng local-write eventual. B vẫn đọc title cũ trong khi link đứt. Có được phép không? Khi nào phải có cơ chế bổ sung?

**Đáp án:** Có thể được phép theo hợp đồng eventual/availability-first, nếu client hiểu ACK chỉ nói trạng thái nào đã nhận và hệ có chính sách hội tụ. Nếu cần **read-your-writes, quyền riêng tư hoặc giá trị mới nhất trước khi trả API**, phải thêm cơ chế đọc mạnh, version hoặc tạm từ chối.


### Bài tập 16 — LWW và clock skew

Trong partition, A ghi title="Alpha" tại đồng hồ 10:00:05; B ghi title="Beta" tại đồng hồ 10:00:07. Hai đồng hồ có thể lệch vài giây. Chọn Beta theo LWW timestamp có chắc là kết quả nghiệp vụ đúng nhất không?

**Đáp án:** Không. Timestamp đồng hồ có thể sai thứ tự thực và ngay cả khi đúng thứ tự thời gian, việc ghi sau cũng không bảo đảm được ưu tiên nghiệp vụ. LWW là **một chính sách giải quyết xung đột** có khả năng mất một update. Với nội dung biên tập, có thể cần version/siblings hoặc người dùng chọn.

### Bài tập 17 — Hai version vector đồng thời

Một key có version vector tại A là [3,0], tại B là [0,2]. Theo thứ tự thành phần, có thể nói A chắc chắn đã biết update của B hoặc B chắc chắn đã biết update của A không?

**Đáp án:** Không. Hai vector **không so sánh được theo thứ tự thành phần**: [3,0] lớn hơn ở thành phần A, nhỏ hơn ở thành phần B. Trong mô hình hai replica, chúng đại diện cho hai nhánh cập nhật **đồng thời về quan hệ nhân quả**. Metadata giúp phát hiện conflict chứ chưa chọn được nội dung đúng.

### Bài tập 18 — G-Counter

A có G-Counter [4,0], B có [0,3]. Merge theo max từng thành phần. Vector cuối và giá trị tổng là gì? Nếu cùng message của B tới lại lần nữa thì sao?

**Đáp án:**

\[
merge([4,0],[0,3])=[4,3].
\]

Giá trị tổng là \(4+3=7\). Merge lần nữa vẫn [4,3] vì **max lũy đẳng**, nên không nhân đôi cùng một trạng thái replica. Nhưng nếu client gửi **hai thao tác nghiệp vụ tăng khác nhau do retry**, bộ đếm không tự biết chúng thực chất cùng một ý định.

### Bài tập 19 — PN-Counter và số chỗ còn lại

Một lớp có một suất cuối. A và B bị phân vùng, mỗi bên đều giảm PN-Counter một đơn vị để đăng ký một học viên. Sau khi merge, giá trị có thể thành âm. PN-Counter đơn giản có giữ invariant không âm không?

**Đáp án:** Không. PN-Counter hỗ trợ **hội tụ các phép tăng/giảm**, nhưng không tự giữ số dư không âm khi hai phía cùng giảm. Cần quyền tiêu dùng suất được phân bổ trước, transaction/coordinator hoặc chính sách từ chối/bồi hoàn phù hợp.

### Bài tập 20 — Hòa giải add-only events

A tạo event Complete(U42,L10,id=E1), B tạo event Complete(U42,L11,id=E2). Khi merge tập event bằng union, tập cuối là gì? Nếu E1 được gửi lại có bị nhân đôi không?

**Đáp án:** Tập cuối gồm **{E1,E2}**. Union theo event ID giúp một event E1 lặp không được thêm lần thứ hai. Nhưng nếu client tạo **hai ID khác nhau cho cùng completion U42:L10**, cần thêm quy tắc business uniqueness trên (studentId, lessonId).

### Bài tập 21 — Read-your-writes

U42 ghi progress version 12 ở A. Request tiếp theo tới B đang có version 10. Nếu API cam kết read-your-writes, B nên làm gì?

**Hướng giải:** B không nên trả version 10 như một kết quả đọc hoàn tất theo cam kết đó. Nó có thể **chờ bắt kịp, chuyển request tới nguồn đủ mới, dùng session token/version** hoặc trả tạm thời unavailable nếu không phục vụ đúng deadline. Nếu chỉ cần eventual, có thể cho stale nhưng phải công bố khác.

### Bài tập 22 — Monotonic reads

Trong cùng phiên, client đã đọc version 12; request sau lại thấy version 10. Đó là vi phạm gì? Có nhất thiết mọi client khác cũng phải đọc version 12 không?

**Đáp án:** Đây là vi phạm **monotonic reads** cho phiên đó theo định nghĩa đã cam kết. Không nhất thiết các client khác cũng ngay lập tức thấy 12 nếu hệ chỉ cung cấp session consistency. Phải phân biệt bảo đảm **theo phiên** với linearizability toàn cục.

### Bài tập 23 — CAP và ACID

Một database có transaction giữ tất cả row thỏa CHECK balance >= 0, nhưng read replica ở vùng xa có thể chậm 2 giây. Có thể nói database hoàn toàn linearizable ở mọi read path chỉ vì có ACID không?

**Đáp án:** Không. ACID consistency về invariant và transaction isolation/durability theo hợp đồng không tự làm read trên replica xa luôn nhìn thấy write mới. Cần xác định **consistency level của read path**, giao thức replication và thời điểm write được xác nhận.

### Bài tập 24 — Timeout sau commit

Client gửi POST cấp chứng chỉ, server commit thành công nhưng response bị mất. Client timeout và lập tức POST lại với ID khác. Rủi ro gì và nên sửa thế nào?

**Đáp án:** Có thể tạo hai chứng chỉ hoặc hai hiệu ứng bên ngoài. Cần **idempotency key ổn định theo ý định nghiệp vụ**, unique constraint ở nguồn có thẩm quyền, trạng thái request có thể truy vấn và retry có giới hạn. Timeout phải được coi là **kết quả chưa rõ**, không tự khẳng định server chưa xử lý.

### Bài tập 25 — PACELC

Hai vùng có mạng hoạt động bình thường. Ghi chỉ ACK sau khi bản sao ở vùng xa xác nhận nên response chậm hơn. Trường hợp này có cần partition để xuất hiện đánh đổi latency–consistency không?

**Đáp án:** Không. Ngay **khi không có partition**, chọn đồng bộ/ACK nhiều bản sao so với ghi local/replicate async đã có đánh đổi latency, consistency và durability theo giao thức. PACELC nhắc ta xem cả **P → A/C** và **Else → L/C**.

### Bài tập 26 — Dữ liệu private

Bản sao B đang giữ bản public của bài L10. A đã commit chuyển L10 thành private nhưng bị partition khỏi B. Nếu yêu cầu thu hồi quyền có hiệu lực ngay, B có thể tiếp tục phát nội dung dựa vào cache cũ không?

**Đáp án:** Không nếu điều đó vi phạm chính sách quyền. B cần đường **xác minh quyền đủ mới** hoặc từ chối phục vụ khi không thể xác minh. Việc giữ availability của cache không được ưu tiên hơn bảo vệ dữ liệu nhạy cảm khi hợp đồng yêu cầu.

### Bài tập 27 — Chỉ số vận hành

SLO API đạt 99,9% request thành công tháng này. Có thể từ đó kết luận API bảo đảm CAP-A dưới bất kỳ network partition nào không?

**Đáp án:** Không. 99,9% là **operational availability** theo cửa sổ và tiêu chí đếm cụ thể, trong khi CAP-A là tính chất lý thuyết đối với request tới node không lỗi trong mô hình partition. Một hệ có thể rất đáng tin trong vận hành thường ngày nhưng từ chối ghi khi mất quorum.

### Bài tập 28 — Kiểm thử partition

Một team chỉ chạy load test khi mạng bình thường và thấy 100.000 GET/s, rồi tuyên bố database chịu mọi partition mà không đọc cũ. Thiếu những bằng chứng gì?

**Hướng giải:** Cần fault injection trong môi trường được phép:
- Chia replica thành các nhóm và thử đọc/ghi trên từng phía.
- Quan sát lịch sử thao tác với thời gian gọi/trả.
- Kiểm tra các ghi đã ACK, failed/unknown outcomes.
- Kiểm tra quorum, leader election và follower lag.
- Phục hồi link, xem log convergence và conflicts.
- Xác minh invariant và quyền truy cập không bị vi phạm.

Throughput khi bình thường **không đo CAP behavior**.

### Bài tập 29 — Một hệ vừa phục vụ local vừa giữ invariant

Một lớp có 10 suất và hai vùng. Để tiếp tục đăng ký khi mất liên lạc mà không vượt 10 suất, team muốn phân trước A=6, B=4. Thiết kế này có trái CAP không?

**Đáp án:** Không. Hệ đã **chia trước quyền sử dụng tài nguyên**. Mỗi vùng chỉ được cấp số suất thuộc quota local, nên không cần phối hợp cho những quyền đã có. Khi A hết quota, nó không thể tự lấy quota B qua partition. **Tập thao tác được phục vụ bị giới hạn trước**; thiết kế không đảm bảo mọi request đều thành công ở mọi phía.

### Bài tập 30 — Thiết kế tổng hợp cho nền tảng học tập

Một nền tảng hoạt động ở hai vùng với dữ liệu:
- Bài học public và private.
- Ghi chú có thể làm offline.
- Tiến độ học phải không đếm trùng.
- Một lớp chỉ có 100 suất.
- Chứng chỉ phải duy nhất.
- Dashboard thống kê cho phép chậm một phút.

Khi hai vùng tách mạng, hãy đề xuất **trạng thái API, consistency requirement, cơ chế chống trùng và đường phục hồi**. Không cần chọn một sản phẩm thương mại cụ thể.

**Hướng giải tham khảo:**

**1. Bài public:** Có thể phục vụ cache khi đã xác định nội dung/phiên bản và chính sách quyền cho phép stale. Nhưng nếu có thể đổi private trong lúc lỗi và yêu cầu thu hồi ngay, đọc quyền phải dùng nguồn đủ mới hoặc fail closed.

**2. Ghi chú offline:** Cho ghi cục bộ với **operation ID** và thông báo trạng thái “chưa đồng bộ”. Khi mạng trở lại, đồng bộ và merge theo quy tắc đã công bố; có thể cần giải quyết conflict ở cùng đoạn văn.

**3. Tiến độ:** Ghi record completion duy nhất theo (studentId, lessonId) hoặc event ID có business dedup. Khi không đủ cơ chế commit thì trả pending/unavailable, không báo “đã đồng bộ toàn cục”. Nếu đã commit, GET theo phiên cần read-your-writes/version phù hợp.

**4. Suất lớp:** Nếu bảo đảm không vượt 100 suất, dùng transaction/counter authoritative hoặc **escrow quota** phân trước nếu cần local enrollment trong partition. Hết quota ở một phía thì từ chối hoặc đợi.

**5. Chứng chỉ:** Unique constraint theo (student, course, certificate version), workflow idempotent. Nếu thiếu quorum để cấp hợp lệ, trả trạng thái chưa hoàn tất thay vì tự tạo certificate ở cả hai phía.

**6. Dashboard:** Có thể dùng read model eventual chậm trong giới hạn đã công bố; theo dõi replica lag, event dedup và độ mới.

**7. Phục hồi:** Đồng bộ log/version, reconcile local writes và event projections, xử lý duplicate/out-of-order, audit những thao tác chưa rõ trạng thái, kiểm tra không vượt suất và không có chứng chỉ trùng. Chỉ mở lại strong endpoint sau khi đạt điều kiện phục vụ an toàn.

**8. Kiểm thử:** Chạy concurrent requests ở cả hai phía khi partition, đo lịch sử read/write, timeout, leader failover, replica catch-up, bảo mật stale data và các bất biến. Tách kết quả safety, availability và user experience.

**Kết luận:** Một kiến trúc tốt không nói “tất cả CP” hoặc “tất cả AP”, mà đặt **hợp đồng rõ cho từng endpoint** và chỉ báo thành công khi điều kiện cần đã được đáp ứng.

## 27. Tổng kết

**CAP không phải “muốn thì chọn hai trong ba chữ C, A, P”.** Đối với hệ có bản sao phân tán và một đường mạng có thể bị chia cắt, câu hỏi cốt lõi là: **nếu các phía không thể trao đổi thông điệp, ta có tiếp tục phục vụ mọi thao tác hay giữ một lịch sử nhất quán mạnh?**

Ba khái niệm cần ghi nhớ:

- **Partition tolerance:** Mô hình phải xét khả năng thông điệp bị mất/trì hoãn và các nhóm node không liên lạc được.
- **CAP Consistency:** Trong mô hình phổ biến của định lý, linearizability đòi mỗi thao tác trông như xảy ra nguyên tử, tôn trọng thứ tự thời gian thực của thao tác không chồng lấn.
- **CAP Availability:** Những request tới node không lỗi phải cuối cùng nhận response hợp lệ theo thao tác trong mô hình, chứ không chỉ một HTTP 503 trả rất nhanh hoặc SLO uptime theo tháng.

Khi partition xảy ra, **ưu tiên C** có thể buộc phía thiếu quorum từ chối/chờ một số thao tác. **Ưu tiên A** có thể cho phép đọc/ghi cục bộ và chấp nhận kết quả chưa đồng bộ, nhưng phải có giao thức conflict resolution và hiểu rằng **hội tụ sau đó không xóa được những quan sát cũ**.

Quorum, leader, Raft và fencing giúp xây dựng những bảo đảm nhất định, nhưng **đếm được majority hoặc có leader chưa đủ tự chứng minh mọi read/write linearizable**. Với hệ ưu tiên phục vụ, LWW, version vectors, CRDT và event dedup giúp giải quyết một số dạng xung đột, nhưng **không tự bảo vệ invariant toàn cục** như không cấp vượt suất, không cấp trùng chứng chỉ hoặc không lộ dữ liệu đã bị thu hồi quyền.

Để hiểu đúng một hệ, cần phân biệt:
1. **CAP-C** với **ACID Consistency**, và tính nhất quán theo object với transaction nhiều object.
2. **Availability theo định lý** với uptime/SLO và thời hạn phục vụ thực tế.
3. **Timeout** với bằng chứng thao tác chưa commit.
4. **Replication** với durability/backup.
5. **Hội tụ dữ liệu** với giữ đúng business invariants tại mọi thời điểm.
6. **Local acceptance** với cloud commit, và read model với source of truth.
7. **Không có partition** với không có đánh đổi latency–consistency; khung PACELC giúp đặt câu hỏi ở cả hai trạng thái.

Một kỹ sư nên luôn hỏi: **“Dữ liệu nào đang được sao chép?”, “Giao thức nào xác nhận ghi?”, “Đọc từ đâu và cần mới tới mức nào?”, “Nếu mạng chia cắt thì nhóm nào có quorum?”, “Request không thể phục vụ sẽ chờ, lỗi hay pending?”, “Client retry có làm lặp hiệu ứng không?”, “Nếu ghi hai phía cùng lúc, ta merge thế nào?”, “Đâu là bất biến không được phá?”, “Khi mạng trở lại, ai sửa phần dữ liệu lệch?”**.

Tư duy đó kết nối nền tảng khoa học máy tính với mạng máy tính, hệ điều hành, thuật toán đồng thuận, cơ sở dữ liệu và thiết kế dịch vụ thực tế. Thay vì gắn nhãn CP/AP cho cả sản phẩm, hãy **thiết kế tính đúng và khả năng tiến triển ở từng thao tác**, kiểm thử tình huống phân vùng và công bố rõ điều người dùng có thể tin vào khi hệ gặp sự cố.