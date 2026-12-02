# Nút độc lập, độ trễ mạng và thiếu một góc nhìn toàn cục tức thời

## 1. Một hệ thống phân tán khác gì một máy tính đơn?

Một ứng dụng trên máy tính cá nhân có thể gọi hàm, đọc bộ nhớ và cập nhật dữ liệu trong cùng một tiến trình. Các thao tác thường diễn ra trong một không gian thực thi do một hệ điều hành quản lý. Khi ứng dụng được triển khai trên nhiều máy tính, những giả định này không còn đúng: mỗi máy có CPU, bộ nhớ, hệ điều hành và trạng thái riêng; các máy trao đổi thông tin qua mạng, nơi thông điệp có thể đến chậm, bị mất, đến lặp hoặc không đến được đích.

**Hệ thống phân tán (distributed system)** là tập hợp các máy tính hoặc tiến trình độc lập phối hợp với nhau qua cơ chế giao tiếp để cung cấp một dịch vụ hoặc hoàn thành một công việc chung. Mỗi thành phần có thể tiếp tục thực thi độc lập trong khi chờ thông điệp từ thành phần khác.

Ba đặc điểm tạo nên nhiều thách thức cốt lõi:

1. **Các nút độc lập:** mỗi nút có tài nguyên và trạng thái cục bộ, có thể chạy tiến trình riêng và không chia sẻ trực tiếp bộ nhớ vật lý với nút khác.
2. **Độ trễ và tính không chắc chắn của mạng:** thời gian truyền thông điệp biến động; một yêu cầu có thể chậm, mất hoặc bị gửi lại.
3. **Thiếu một góc nhìn toàn cục tức thời:** không nút nào mặc nhiên biết chính xác trạng thái hiện tại của mọi nút và thứ tự tuyệt đối của mọi sự kiện trên toàn hệ thống.

Các đặc điểm này ảnh hưởng đến cách thiết kế giao thức, lưu trữ, đồng bộ, xử lý lỗi và bảo đảm tính nhất quán. Chúng cũng giải thích vì sao một thao tác đơn giản trong ứng dụng cục bộ có thể trở thành một quy trình phức tạp khi dữ liệu và dịch vụ được phân bố trên nhiều máy.

## 2. Nút độc lập và trạng thái cục bộ

### 2.1. Nút là gì?

**Nút (node)** là một thành phần có khả năng thực thi và tham gia giao tiếp trong hệ thống phân tán. Một nút có thể là máy chủ vật lý, máy ảo, container, tiến trình hoặc một thiết bị mạng tùy phạm vi mô hình đang xét.

Mỗi nút thường có:

- CPU và bộ nhớ riêng.
- Hệ điều hành hoặc môi trường thực thi riêng.
- Trạng thái cục bộ, chẳng hạn dữ liệu trong RAM, hàng đợi và nội dung lưu trữ.
- Danh tính hoặc địa chỉ để các thành phần khác gửi yêu cầu.
- Cơ chế gửi và nhận thông điệp qua mạng hoặc IPC.

Các nút không cần chạy cùng tốc độ. Một máy có thể xử lý nhanh, một máy khác đang chịu tải cao; một nút có thể khởi động lại trong khi những nút còn lại vẫn hoạt động.

### 2.2. Không có bộ nhớ dùng chung mặc định

Trong một chương trình đa luồng trên cùng máy, các luồng có thể truy cập cùng vùng nhớ và phối hợp bằng mutex, semaphore hoặc biến điều kiện. Trong một hệ thống phân tán, hai tiến trình trên hai máy thường không thể đọc và ghi trực tiếp cùng một địa chỉ RAM.

Thay vào đó, chúng trao đổi **thông điệp (message)**. Thông điệp có thể mang yêu cầu, dữ liệu, kết quả hoặc sự kiện. Bên nhận phân tích thông điệp rồi cập nhật trạng thái cục bộ của mình.

Ví dụ, dịch vụ đơn hàng và dịch vụ kho hàng có thể chạy trên hai nút:

- Dịch vụ đơn hàng lưu trạng thái đơn hàng.
- Dịch vụ kho lưu số lượng tồn kho.
- Khi khách đặt hàng, dịch vụ đơn hàng gửi yêu cầu giữ hàng tới dịch vụ kho.
- Dịch vụ kho kiểm tra số lượng và trả lời chấp nhận hoặc từ chối.

Hai dịch vụ có trạng thái riêng. Việc thay đổi trạng thái kho không tự động xuất hiện trong bộ nhớ của dịch vụ đơn hàng; thông tin phải được truyền qua giao thức.

### 2.3. Trao đổi thông điệp thay cho gọi hàm trực tiếp

Gọi hàm cục bộ thường có chi phí tương đối thấp và có ngữ nghĩa trả về rõ ràng: hàm được gọi trong cùng tiến trình, hoặc lỗi xảy ra trong tiến trình đó. Gọi dịch vụ từ xa cần đóng gói yêu cầu, truyền qua mạng, chờ máy khác xử lý và nhận phản hồi.

Một lời gọi thủ tục từ xa (Remote Procedure Call, RPC) cố gắng cung cấp giao diện giống gọi hàm, nhưng mạng vẫn tạo ra các trường hợp đặc biệt. Máy gọi có thể hết thời gian chờ trong khi máy đích vẫn đang xử lý; phản hồi có thể bị mất dù thao tác đã hoàn tất.

Vì vậy, API từ xa cần quy định rõ timeout, cách thử lại, mã lỗi, định danh yêu cầu và hành vi khi kết quả chưa rõ.

## 3. Độ trễ mạng: giao tiếp không diễn ra tức thời

### 3.1. Độ trễ và thông lượng

**Độ trễ (latency)** là thời gian từ lúc một thao tác giao tiếp được bắt đầu đến khi có kết quả hoặc dữ liệu liên quan được nhận. **Thông lượng (throughput)** mô tả lượng dữ liệu hoặc số yêu cầu được xử lý trong một đơn vị thời gian.

Hai đại lượng có liên quan nhưng khác nhau. Một liên kết có thông lượng cao vẫn có thể có độ trễ lớn; một yêu cầu nhỏ có thể phải chờ lâu dù chỉ truyền vài byte.

Thời gian một yêu cầu mạng thường gồm nhiều thành phần:

- Thời gian xử lý tại ứng dụng gửi.
- Thời gian xếp hàng và xử lý tại hệ điều hành, card mạng hoặc thiết bị trung gian.
- Thời gian truyền tín hiệu qua đường mạng.
- Thời gian xử lý tại máy nhận.
- Thời gian chờ và truyền phản hồi về.

Với một thao tác cần gọi nhiều dịch vụ tuần tự, các độ trễ có thể cộng dồn. Nếu một yêu cầu phải chờ dịch vụ A, sau đó B, rồi C, thời gian hoàn thành tối thiểu thường bị chi phối bởi tổng thời gian của các chặng tuần tự.

### 3.2. Độ trễ biến động và hàng đợi

Thời gian truyền không cố định. Nó thay đổi theo khoảng cách, tuyến mạng, mức tải, kích thước thông điệp, hàng đợi, mất gói và việc truyền lại. Một hệ thống có thể có độ trễ trung bình thấp nhưng đôi lúc xuất hiện yêu cầu rất chậm.

Các phân vị như p50, p95 và p99 giúp mô tả độ trễ ở những mức khác nhau:

- p50 là mốc mà một nửa số yêu cầu hoàn tất trong khoảng thời gian đó hoặc nhanh hơn.
- p95 là mốc mà 95% yêu cầu hoàn tất trong khoảng thời gian đó hoặc nhanh hơn.
- p99 tập trung vào nhóm yêu cầu chậm nhất trong một tập đo.

Trong dịch vụ có nhiều lời gọi phụ thuộc, đuôi độ trễ (tail latency) đặc biệt quan trọng. Nếu một trang tổng hợp dữ liệu phải chờ nhiều dịch vụ cùng trả lời, chỉ một dịch vụ chậm cũng có thể kéo dài toàn bộ yêu cầu.

### 3.3. Timeout không chứng minh máy đích đã thất bại

Giả sử nút A gửi yêu cầu cập nhật tới nút B. A chờ 2 giây nhưng không nhận phản hồi nên timeout. Có nhiều khả năng:

1. Yêu cầu chưa tới B.
2. Yêu cầu đã tới nhưng B đang xử lý chậm.
3. B đã cập nhật dữ liệu nhưng phản hồi bị mất.
4. Phản hồi đang trên đường về nhưng bị trễ.
5. B đã dừng hoạt động hoặc mạng giữa A và B bị gián đoạn.

Từ góc nhìn của A, các trường hợp này có thể trông giống nhau: chưa có phản hồi. A không thể chỉ dựa vào timeout để biết chắc B đã thực hiện thao tác hay chưa.

Đây là một khác biệt quan trọng giữa gọi hàm cục bộ và gọi từ xa. Với lời gọi từ xa, **không nhận được phản hồi không đồng nghĩa thao tác chưa xảy ra**.

### 3.4. Thử lại và nguy cơ thực hiện trùng

Thử lại (retry) giúp vượt qua lỗi tạm thời, nhưng nếu yêu cầu đầu tiên đã hoàn tất và phản hồi bị mất, lần thử lại có thể thực hiện thao tác lần thứ hai.

Ví dụ, khách hàng nhấn “Thanh toán” và trình duyệt gửi yêu cầu. Máy chủ đã tạo giao dịch nhưng phản hồi bị mất. Nếu trình duyệt gửi lại yêu cầu như một giao dịch mới, khách hàng có thể bị trừ tiền hai lần.

Một cách xử lý phổ biến là **idempotency key** (khóa định danh thao tác lặp an toàn). Máy khách tạo một mã duy nhất cho thao tác logic; máy chủ lưu kết quả theo mã đó. Nếu nhận lại cùng mã, máy chủ trả kết quả đã ghi nhận hoặc tiếp tục quy trình an toàn thay vì tạo tác dụng phụ lần nữa.

Retry cần đi cùng các nguyên tắc:

- Chỉ thử lại lỗi có khả năng tạm thời.
- Dùng backoff, thường kèm jitter, để tránh nhiều máy cùng thử lại đồng thời.
- Đặt giới hạn số lần thử và tổng thời gian.
- Gắn mã yêu cầu ổn định cho một thao tác logic.
- Thiết kế thao tác có tính idempotent hoặc có cơ chế khử trùng lặp khi phù hợp.

## 4. Lỗi từng phần: một phần hệ thống hỏng trong khi phần khác vẫn chạy

### 4.1. Lỗi từng phần là gì?

Trong một máy tính đơn, khi hệ điều hành hoặc nguồn điện dừng, nhiều thành phần cùng mất khả năng hoạt động. Trong hệ phân tán, một nút hoặc một liên kết có thể gặp sự cố trong khi các nút khác vẫn tiếp tục chạy. Đây là **lỗi từng phần (partial failure)**.

Một số tình huống thường gặp:

- Một tiến trình bị crash nhưng máy chủ vật lý vẫn hoạt động.
- Một máy chủ không truy cập được do mất mạng.
- Một nút vẫn chạy nhưng xử lý quá chậm.
- Một vùng lưu trữ bị lỗi trong khi dịch vụ mạng còn hoạt động.
- Một phản hồi bị mất trên đường về dù yêu cầu đã được thực hiện.

Lỗi từng phần khó xử lý vì các thành phần còn hoạt động có thể không phân biệt được nút kia đã hỏng hay chỉ đang chậm.

### 4.2. Phát hiện lỗi chỉ là suy đoán có căn cứ

Hệ thống thường dùng heartbeat, health check hoặc timeout để đánh giá một nút có còn hoạt động hay không. Ví dụ, bộ điều phối gửi heartbeat định kỳ và đánh dấu nút là nghi ngờ khi không nhận được phản hồi trong một khoảng thời gian.

Tuy nhiên, heartbeat bị trễ có thể do mạng nghẽn, CPU quá tải hoặc tiến trình bị dừng tạm thời. Nếu đánh dấu nút khỏe thành lỗi quá sớm, hệ thống có thể loại bỏ một nút vẫn đang xử lý; nếu chờ quá lâu, dịch vụ có thể không kịp chuyển sang nút dự phòng.

Vì vậy, nhiều hệ thống dùng trạng thái như **healthy**, **suspected**, **unavailable** thay vì khẳng định chắc chắn chỉ từ một lần timeout. Chính sách phát hiện lỗi là sự cân bằng giữa tốc độ phản ứng và nguy cơ báo lỗi nhầm.

### 4.3. Phân vùng mạng

**Phân vùng mạng (network partition)** xảy ra khi một số nhóm nút không thể giao tiếp với nhau qua mạng, dù từng nhóm vẫn có thể hoạt động nội bộ. Ví dụ, cụm có ba nút bị chia thành nhóm hai nút và nhóm một nút.

Trong tình huống này, nhóm hai nút có thể liên lạc với nhau nhưng không nhận được thông tin mới từ nút còn lại. Nút đơn lẻ cũng có thể tiếp tục xử lý yêu cầu nếu không có cơ chế ngăn nó hoạt động độc lập. Nếu cả hai phía cùng cho phép ghi dữ liệu, trạng thái có thể phân nhánh và gây xung đột khi kết nối phục hồi.

Thiết kế cần quy định phía nào được quyền tiếp tục xử lý, thao tác nào phải từ chối hoặc trì hoãn, và cách hợp nhất trạng thái sau khi mạng trở lại. Một số hệ thống ưu tiên tính nhất quán bằng cách yêu cầu quorum; hệ thống khác chấp nhận một mức nhất quán yếu hơn để duy trì khả năng phục vụ.

### 4.4. Phân biệt crash failure và omission failure

- **Crash failure:** một tiến trình hoặc nút dừng hoạt động và không tiếp tục gửi thông điệp.
- **Omission failure:** một thông điệp hoặc thao tác gửi/nhận bị bỏ sót, chẳng hạn gói tin bị mất hoặc một nút không gửi được phản hồi.
- **Timing failure:** thành phần trả lời nhưng quá muộn so với giới hạn thời gian mà hệ thống yêu cầu.
- **Byzantine failure:** thành phần có thể hành xử tùy ý hoặc gửi thông tin mâu thuẫn, kể cả do lỗi hoặc bị kiểm soát độc hại.

Không phải hệ thống nào cũng cần chịu được Byzantine failure. Mô hình lỗi cần được xác định theo yêu cầu và môi trường triển khai; giả định quá mạnh có thể làm thiết kế tốn kém không cần thiết, còn giả định quá yếu có thể bỏ sót rủi ro thực tế.

## 5. Không có góc nhìn toàn cục tức thời

### 5.1. Trạng thái phân tán nằm ở nhiều nơi

Trong hệ thống tập trung, một thành phần có thể quản lý trạng thái chính. Trong hệ thống phân tán, trạng thái được chia giữa các nút. Mỗi nút biết trạng thái cục bộ của nó và những thông điệp nó đã nhận, nhưng không nhất thiết biết mọi thay đổi vừa xảy ra ở các nút khác.

Ví dụ, dịch vụ kho vừa giảm tồn kho từ 10 xuống 9, nhưng dịch vụ báo cáo chưa nhận sự kiện cập nhật nên vẫn hiển thị 10. Cả hai nút đều có một góc nhìn cục bộ hợp lý theo thời điểm và thông điệp chúng đã nhận; chưa có một ảnh chụp tức thời được chia sẻ tự động giữa toàn hệ thống.

### 5.2. Không có đồng hồ toàn cục hoàn hảo

Mỗi máy có đồng hồ vật lý riêng. Đồng hồ có thể lệch nhau do sai số bộ dao động, cấu hình, độ trễ đồng bộ và việc điều chỉnh thời gian. NTP hoặc các giao thức đồng bộ thời gian khác giúp giảm độ lệch, nhưng không biến mọi đồng hồ thành một nguồn thời gian hoàn hảo và tuyệt đối.

Nếu máy A ghi sự kiện lúc 10:00:00.100 và máy B ghi sự kiện lúc 10:00:00.090, không thể kết luận chắc chắn sự kiện ở B xảy ra trước sự kiện ở A nếu chưa biết sai số đồng hồ và cách đồng bộ.

Dấu thời gian hữu ích để quan sát và xử lý nghiệp vụ, nhưng không nên dùng như bằng chứng duy nhất về thứ tự nhân quả trong mọi hệ thống.

### 5.3. Thứ tự nhân quả và quan hệ happens-before

Thay vì cố gắng xác định một thứ tự thời gian tuyệt đối cho mọi sự kiện, hệ phân tán có thể mô tả quan hệ nhân quả:

- Hai sự kiện trong cùng một tiến trình có thứ tự theo thứ tự thực thi.
- Việc gửi một thông điệp xảy ra trước việc nhận thông điệp đó.
- Nếu A xảy ra trước B và B xảy ra trước C, thì A xảy ra trước C theo quan hệ bắc cầu.

Quan hệ này được gọi là **happens-before**. Hai sự kiện không có quan hệ happens-before theo bất kỳ chiều nào có thể được xem là đồng thời theo mô hình nhân quả, dù đồng hồ vật lý hiển thị hai thời điểm khác nhau.

Ví dụ, nút A cập nhật đơn hàng rồi gửi thông điệp cho nút B. Việc cập nhật ở A happens-before việc B nhận thông điệp. Nhưng một sự kiện độc lập tại nút C có thể không có quan hệ nhân quả với hai sự kiện đó.

### 5.4. Đồng hồ logic Lamport

Đồng hồ Lamport gán một bộ đếm logic cho sự kiện để bảo đảm nếu A happens-before B thì timestamp của A nhỏ hơn timestamp của B. Quy tắc cơ bản:

1. Mỗi nút duy trì bộ đếm L.
2. Trước mỗi sự kiện cục bộ, tăng L lên 1.
3. Khi gửi thông điệp, gắn giá trị L hiện tại vào thông điệp.
4. Khi nhận thông điệp mang timestamp T, cập nhật L = max(L, T) + 1.

Đồng hồ Lamport bảo toàn thứ tự nhân quả theo chiều một: nếu A xảy ra trước B thì L(A) nhỏ hơn L(B). Chiều ngược lại không đúng; L(A) nhỏ hơn L(B) không đủ chứng minh A có quan hệ nhân quả với B.

Để biểu diễn quan hệ nhân quả chi tiết hơn, một số hệ thống dùng **vector clock**. Vector clock lưu bộ đếm theo từng nút hoặc thành phần; so sánh hai vector có thể cho biết một sự kiện có quan hệ trước, sau hay không thể so sánh với sự kiện kia. Đổi lại, kích thước vector và chi phí quản lý tăng theo số thành phần được theo dõi.

## 6. Hệ quả đối với thiết kế giao thức và dữ liệu

### 6.1. Cần định nghĩa rõ trạng thái và chủ sở hữu dữ liệu

Khi nhiều nút cùng lưu hoặc cập nhật dữ liệu, hệ thống cần quy định dữ liệu nào là nguồn sự thật, nút nào có quyền ghi, và thay đổi được truyền sang các bản sao bằng cách nào.

Các lựa chọn có thể gồm:

- Một nút hoặc một nhóm nút điều phối quyền ghi.
- Phân vùng dữ liệu theo khóa hoặc theo phạm vi.
- Sao chép dữ liệu sang nhiều nút để tăng khả năng đọc và chịu lỗi.
- Dùng log sự kiện hoặc cơ chế đồng bộ để truyền thay đổi.
- Dùng quorum hoặc giao thức đồng thuận để thống nhất một số quyết định.

Không có một cách tổ chức phù hợp với mọi workload. Hệ thống cần cân nhắc độ trễ, thông lượng, tính sẵn sàng, mức nhất quán và chi phí vận hành.

### 6.2. Nhất quán và tính sẵn sàng khi có phân vùng

Khi mạng bị phân vùng, các nút ở hai phía không thể trao đổi thông tin cần thiết để biết đầy đủ trạng thái của nhau. Một hệ thống phải chọn cách phản ứng phù hợp với mục tiêu:

- Có thể từ chối hoặc trì hoãn một số thao tác ghi để bảo vệ tính nhất quán.
- Có thể tiếp tục phục vụ một số yêu cầu đọc hoặc ghi cục bộ, rồi đồng bộ và xử lý xung đột sau.
- Có thể yêu cầu quorum để một thao tác được chấp nhận, nhờ đó phía không có đủ thành viên không tự quyết định.

Định lý CAP thường được dùng để thảo luận lựa chọn khi xảy ra network partition: một hệ thống phân tán không thể đồng thời bảo đảm mọi yêu cầu đọc/ghi đều có phản hồi (availability theo định nghĩa của CAP) và tính nhất quán tuyến tính (linearizability) trong mọi tình huống phân vùng. CAP không có nghĩa hệ thống chỉ được chọn hai trong ba thuộc tính một cách đơn giản ở mọi thời điểm; điểm mấu chốt là khi phân vùng xảy ra, thiết kế phải xác định ưu tiên nào được giữ.

### 6.3. Idempotency, deduplication và xử lý yêu cầu

Vì phản hồi có thể mất, máy khách thường phải thử lại. Hệ thống cần phân biệt yêu cầu mới với lần gửi lại cùng một yêu cầu logic.

Một API thanh toán có thể nhận `Idempotency-Key`. Máy chủ lưu khóa cùng trạng thái và kết quả giao dịch. Khi nhận lại khóa đã xử lý, nó trả kết quả cũ thay vì tạo khoản thanh toán mới. Để cơ chế đúng, thao tác kiểm tra khóa và ghi nhận tác dụng phụ phải được phối hợp nguyên tử trong phạm vi lưu trữ có thẩm quyền.

Định danh yêu cầu không thay thế việc xác thực và phân quyền. Máy chủ vẫn phải kiểm tra người gọi có quyền thực hiện thao tác và khóa idempotency được gắn với đúng ngữ cảnh tài khoản hoặc phiên.

### 6.4. Timeout, deadline và backpressure

Timeout giới hạn thời gian một thành phần chờ phản hồi. **Deadline** là thời điểm cuối cùng mà toàn bộ thao tác còn có giá trị. Khi một yêu cầu gọi qua nhiều dịch vụ, deadline nên được truyền hoặc tính toán nhất quán để tránh mỗi chặng tự chờ thêm một khoảng dài.

**Backpressure** là cơ chế báo cho thành phần gửi giảm tốc khi thành phần nhận hoặc hàng đợi không thể xử lý thêm. Nếu không có giới hạn hàng đợi và backpressure, hệ thống có thể tiếp tục nhận yêu cầu, tiêu thụ bộ nhớ và làm độ trễ tăng cho đến khi sụp đổ.

Các cơ chế như giới hạn đồng thời, hàng đợi có dung lượng, rate limiting, circuit breaker và load shedding giúp kiểm soát quá tải. Chúng không loại bỏ độ trễ mạng nhưng làm hệ thống phản ứng có kiểm soát hơn.

## 7. Ví dụ tổng hợp: dịch vụ đặt hàng phân tán

Giả sử một nền tảng thương mại điện tử có ba dịch vụ:

- Order Service quản lý đơn hàng.
- Inventory Service quản lý tồn kho.
- Payment Service xử lý thanh toán.

Một yêu cầu đặt hàng có thể đi qua các bước:

1. Trình duyệt gửi yêu cầu tạo đơn tới Order Service.
2. Order Service tạo mã đơn và gửi yêu cầu giữ hàng tới Inventory Service.
3. Inventory Service kiểm tra tồn kho và phản hồi.
4. Order Service yêu cầu Payment Service xử lý thanh toán.
5. Payment Service trả trạng thái thành công hoặc thất bại.
6. Order Service cập nhật trạng thái đơn và trả kết quả cho trình duyệt.

Ở mỗi bước, các nút hoạt động độc lập và trao đổi thông điệp. Một dịch vụ có thể timeout trong khi dịch vụ khác vẫn chạy. Nếu Payment Service đã trừ tiền nhưng phản hồi bị mất, Order Service không thể kết luận thanh toán thất bại chỉ vì hết thời gian chờ.

Thiết kế cần mã giao dịch và cơ chế idempotency để tránh thanh toán trùng; trạng thái đơn cần biểu diễn các bước đang chờ hoặc cần đối soát; các dịch vụ cần timeout, retry có giới hạn và quan sát trạng thái vận hành.

Nếu Inventory Service tạm thời không truy cập được, hệ thống phải quyết định có nhận đơn ở trạng thái chờ giữ hàng hay từ chối ngay. Nếu mạng bị phân vùng, các dịch vụ không thể có cùng một góc nhìn tức thời về đơn hàng. Sự kiện cập nhật có thể tới trễ và bảng báo cáo có thể tạm thời hiển thị dữ liệu cũ.

Ví dụ này cho thấy độ tin cậy không đến từ việc giả định mạng luôn hoạt động, mà từ việc xác định rõ trạng thái trung gian, cách xử lý lỗi và quy tắc phục hồi.

## 8. Những nhầm lẫn thường gặp

**“Timeout nghĩa là máy chủ không thực hiện yêu cầu.”** Timeout chỉ cho biết bên gọi chưa nhận được phản hồi trong thời hạn. Máy chủ có thể đã hoàn tất thao tác.

**“Gửi lại một yêu cầu luôn an toàn.”** Retry có thể tạo tác dụng phụ lặp nếu yêu cầu không idempotent hoặc không có cơ chế khử trùng lặp.

**“Heartbeat chứng minh nút kia đã chết.”** Heartbeat bị thiếu có thể do nút dừng, mạng gián đoạn hoặc xử lý quá chậm. Đây là tín hiệu để nghi ngờ, không phải bằng chứng tuyệt đối trong môi trường bất đồng bộ.

**“Đồng hồ của các máy giống nhau nên timestamp xác định thứ tự sự kiện.”** Đồng hồ vật lý có độ lệch và sai số. Thứ tự nhân quả cần được suy ra từ quan hệ gửi/nhận hoặc đồng hồ logic phù hợp.

**“Một hệ thống phân tán có một trạng thái toàn cục luôn mới nhất.”** Mỗi nút chỉ biết trạng thái cục bộ và thông điệp đã nhận. Bản sao dữ liệu có thể cập nhật chậm và không có một ảnh chụp tức thời miễn phí.

**“CAP yêu cầu mọi hệ thống chọn đúng hai thuộc tính.”** CAP tập trung vào đánh đổi giữa tính nhất quán tuyến tính và tính sẵn sàng khi có phân vùng mạng. Ngoài thời điểm phân vùng, hệ thống vẫn có thể đạt nhiều thuộc tính khác nhau.

**“Nhiều nút đồng nghĩa hệ thống luôn nhanh hơn.”** Phân tán có thể tăng khả năng mở rộng, nhưng giao tiếp mạng, đồng bộ, sao chép và điều phối tạo thêm độ trễ và chi phí.

## 9. Cách phân tích một hệ thống phân tán

Khi đọc kiến trúc hoặc điều tra sự cố, hãy lần lượt đặt các câu hỏi:

1. **Thành phần:** có những nút và dịch vụ nào? Mỗi nút sở hữu trạng thái nào?
2. **Giao tiếp:** các nút dùng request/response, message queue, stream hay giao thức khác?
3. **Độ trễ:** chặng nào nằm trên đường đi tuần tự? Có đo p95/p99 và deadline không?
4. **Lỗi:** điều gì xảy ra nếu yêu cầu hoặc phản hồi mất, nút khởi động lại hay mạng bị phân vùng?
5. **Thử lại:** yêu cầu có idempotent không? Hệ thống nhận diện lần gửi trùng bằng cách nào?
6. **Thời gian và thứ tự:** có cần thứ tự nhân quả không? Timestamp vật lý có đủ hay cần sequence number, Lamport clock hoặc vector clock?
7. **Dữ liệu:** nguồn sự thật nằm ở đâu? Bản sao được cập nhật theo cơ chế nào? Hệ thống chấp nhận mức nhất quán nào?
8. **Quá tải:** hàng đợi có giới hạn không? Có backpressure, rate limiting và load shedding không?

Không phải ứng dụng nào cũng cần đồng thuận phân tán, vector clock hay kiến trúc nhiều vùng. Cần chọn cơ chế dựa trên yêu cầu thực tế và mô hình lỗi mà hệ thống phải chịu được.

## 10. Kết nối với nền tảng hệ thống máy tính

Các đặc điểm của hệ thống phân tán mở rộng những khái niệm đã học ở các phần khác:

- **CPU, tiến trình và luồng:** mỗi nút có lịch thực thi và tranh chấp tài nguyên cục bộ.
- **Hệ điều hành:** socket, bộ đệm mạng, timeout và driver là nền tảng để tiến trình giao tiếp qua mạng.
- **Bộ nhớ và lưu trữ:** mỗi nút có trạng thái RAM và dữ liệu bền vững riêng; sao chép dữ liệu tạo ra vấn đề đồng bộ bản sao.
- **Mạng máy tính:** độ trễ, mất gói, định tuyến, thông lượng và phân vùng tác động trực tiếp đến hành vi dịch vụ.
- **Ảo hóa và container:** nhiều nút logic có thể chạy trên cùng hạ tầng vật lý, nhưng vẫn phải tính đến lỗi host và miền lỗi chung.
- **Mật mã và kênh an toàn:** xác thực nút, bảo vệ thông điệp và chống phát lại giúp giao tiếp giữa dịch vụ đáng tin cậy hơn.
- **Quản lý dữ liệu:** giao dịch, WAL, bản sao và phục hồi cần phối hợp khi dữ liệu được lưu trên nhiều nút.

Một hệ thống phân tán không có góc nhìn toàn cục tức thời vì mỗi nút chỉ quan sát được trạng thái cục bộ và thông điệp đến với độ trễ không cố định. Khi chấp nhận đặc điểm này như một điều kiện thiết kế, ta có thể xây dựng giao thức rõ ràng hơn cho timeout, đồng bộ, nhất quán và phục hồi lỗi.

