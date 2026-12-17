# Cắt phạm vi theo hành trình đạt giá trị cốt lõi từ đầu đến cuối

> **Trọng tâm bài học:** Cắt MVP thành một hành trình hẹp nhưng đưa người dùng từ tình huống có nhu cầu đến kết quả có ích và quan sát được. **Nguyên tắc cốt lõi:** Giảm số trường hợp, lựa chọn và mức tự động hóa trước khi bỏ một mắt xích quyết định tính đúng, an toàn hoặc khả năng nhận giá trị.

## Mục tiêu học tập

- Viết điểm bắt đầu và điểm kết thúc có thể quan sát của một hành trình tạo giá trị.
- Phân biệt lát cắt theo tính năng với lát cắt xuyên suốt hành trình.
- Chọn bước phải xây, bước có thể làm thủ công và bước có thể để sau.
- Đặt tiêu chí nghiệm thu, số đo và giới hạn vận hành cho một MVP nhỏ nhưng hoàn chỉnh.

Một MVP không nên là vài màn hình đầu của một sản phẩm lớn. Nó cần là một phiên bản nhỏ nhưng cho phép một nhóm người dùng cụ thể hoàn thành một việc có ích từ đầu đến cuối. Nếu người dùng nhập đủ dữ liệu nhưng chưa nhận được kết quả, đội có thể đã cắt nhiều tính năng mà vẫn chưa tạo ra một sản phẩm có thể kiểm chứng.

Trong quản lý sản phẩm, cắt phạm vi theo hành trình giúp nối ba việc: vấn đề cần giải quyết, giả thuyết cần kiểm chứng và bằng chứng sẽ dùng để quyết định bước tiếp theo. Mục tiêu không phải làm ít nhất bằng mọi giá, mà là giảm công sức xây dựng trong khi vẫn giữ được một vòng tạo giá trị thật.

## 1. Bắt đầu bằng một kết quả, không phải một danh sách tính năng

### Giá trị cốt lõi là tiến bộ người dùng đạt được

Người dùng thường không muốn “sử dụng bảng điều khiển” hay “điền biểu mẫu”. Họ muốn giải quyết một việc: đặt được một lịch phù hợp, gửi được tài liệu đúng người, hoặc biết nên xử lý vấn đề nào trước.

Có thể viết lời hứa giá trị theo mẫu:

> Khi **[tình huống kích hoạt]**, **[nhóm người dùng cụ thể]** có thể **[hoàn thành công việc]**, để đạt **[kết quả có ích]**, trong **[điều kiện hoặc giới hạn đã công bố]**.

Ví dụ:

> Khi muốn học thử tiếng Anh trực tuyến, người đi làm đã chọn trung tâm có thể đặt một buổi 30 phút còn chỗ và nhận xác nhận có thông tin tham gia, mà không phải nhắn qua lại để tìm lịch.

Lời hứa này giúp nhận ra rằng “xem được danh sách lịch” chưa phải kết quả cuối cùng. Một lịch đã hết chỗ nhưng vẫn hiện nút đặt, hoặc một xác nhận không có cách tham gia, đều làm đứt vòng giá trị.

### Chọn đúng sự kiện chứng minh giá trị

**Sự kiện đạt giá trị** là dấu hiệu quan sát được cho thấy người dùng đã nhận kết quả đã hứa. Nó khác với sự kiện tương tác.

| Sự kiện tương tác | Chưa chứng minh điều gì? | Sự kiện gần với giá trị hơn |
|---|---|---|
| Mở trang lịch | Chưa biết có tìm được giờ phù hợp không | Chọn được một giờ còn chỗ |
| Bấm “Xác nhận” | Yêu cầu có thể lỗi hoặc bị trùng | Lịch hợp lệ được ghi nhận và giữ chỗ |
| Hiện trang “Thành công” | Hai bên có thể đang nhận thông tin khác nhau | Người học và giáo viên có cùng một lịch đã xác nhận, người học có thông tin tham gia |

Không phải lúc nào giá trị cuối cùng cũng xuất hiện ngay trong một phiên. Với sản phẩm luyện tập, tuyển dụng hoặc tiết kiệm thời gian hằng tuần, kết quả có thể cần nhiều ngày. Khi đó, cần nêu rõ sự kiện sớm nào chỉ là tín hiệu thay thế và phải theo dõi thêm kết quả nào về sau.

Trong ví dụ đặt lịch, buổi học diễn ra tốt là kết quả ở xa hơn. Nếu MVP chỉ kiểm chứng việc tìm và giữ lịch, không được dùng số lịch đã đặt để khẳng định người dùng học hiệu quả hay sản phẩm đã đạt độ phù hợp sản phẩm–thị trường.

## 2. Lát cắt dọc khác với làm từng tầng của sản phẩm

Một cách chia phổ biến là hoàn thành toàn bộ giao diện trước, rồi làm dữ liệu, tích hợp và vận hành sau. Cách khác là xây thật nhiều khả năng của một bước, chẳng hạn bộ lọc lịch rất phong phú, trong khi bước xác nhận chưa hoạt động. Cả hai có thể tạo ra nhiều đầu ra nhưng chưa cho người dùng hoàn thành việc cần làm.

**Lát cắt dọc** chọn một trường hợp hẹp và nối đủ các phần cần thiết để trường hợp đó đi đến kết quả.

```mermaid
flowchart TD
    A["Vào từ liên kết của trung tâm"] --> B["Xem giờ còn chỗ và điều kiện học thử"]
    B --> C["Chọn giờ và cung cấp thông tin tối thiểu"]
    C --> D{"Chỗ còn trống khi xác nhận?"}
    D -->|Có| E["Giữ chỗ hợp lệ trong nguồn lịch dùng chung"]
    E --> F["Hai bên nhận cùng một lịch và thông tin tham gia"]
    F --> G["Có đường xử lý hủy hoặc sự cố"]
    D -->|Không| H["Báo hết chỗ và giữ thông tin phù hợp để chọn lại"]
    H --> B
```

Phạm vi hẹp có thể là một trung tâm, một loại buổi học, một múi giờ và một nhóm người dùng. Nó không có nghĩa là cho mọi đối tượng vào một hành trình chỉ hoạt động được một nửa.

| Cách cắt | Đầu ra | Hạn chế |
|---|---|---|
| Chỉ làm bước đầu | Danh sách giáo viên đẹp, nhiều bộ lọc | Không kiểm chứng được việc đặt lịch |
| Chỉ làm phần hiển thị | Các màn hình mô phỏng từ đầu đến cuối | Phù hợp kiểm tra khả năng hiểu, chưa chứng minh vận hành thật |
| Lát cắt dọc hẹp | Một loại lịch thật có thể đặt, xác nhận và xử lý sự cố | Ít lựa chọn hơn nhưng có thể quan sát giá trị thật |

Bản mô phỏng vẫn có ích nếu câu hỏi là “người dùng có hiểu cách chọn lịch không?”. Vấn đề là gọi đúng loại bằng chứng. Không suy ra nhu cầu sử dụng thật hoặc khả năng giao dịch thành công chỉ từ việc người dùng hoàn thành một nguyên mẫu.

## 3. Vẽ hành trình tối thiểu trước khi ưu tiên tính năng

### Bước 1: Chốt người dùng, tình huống và phạm vi lời hứa

Tránh bắt đầu với “dành cho mọi người muốn học ngoại ngữ”. Hãy xác định ai đang có việc cần làm, họ đến từ đâu và điều kiện nào đã có sẵn.

Ví dụ: người đi làm đã biết trung tâm và đi vào từ liên kết do trung tâm cung cấp. Đây không phải thử nghiệm về việc người lạ tự khám phá trung tâm trên thị trường. Vì vậy, một hệ thống tìm kiếm nhiều trung tâm không nhất thiết nằm trong lát cắt hiện tại.

Phạm vi này phải được công bố khi diễn giải kết quả. Sự thuận lợi của người dùng đã biết thương hiệu không đại diện cho toàn bộ khách hàng tiềm năng.

### Bước 2: Định nghĩa điểm vào và điểm kết thúc

Điểm vào cần đủ sớm để quan sát trở ngại liên quan tới giả thuyết. Điểm kết thúc cần đủ muộn để người dùng thực sự nhận kết quả.

- **Quá sớm:** kết thúc khi người dùng bấm nút đặt, trước khi biết còn chỗ.
- **Quá muộn:** yêu cầu xây cả hệ thống bài tập, đánh giá và gia hạn khóa học để kiểm chứng một lời hứa chỉ liên quan đến đặt lịch học thử.
- **Phù hợp:** bắt đầu khi người dùng vào trang chọn lịch; kết thúc khi lịch được giữ hợp lệ, hai bên có cùng thông tin và người học có cách tham gia.

Nếu giả thuyết là “người dùng đặt lịch mà không cần trao đổi riêng”, điểm bắt đầu không thể là sau khi nhân viên đã nhắn tin chọn giờ hộ. Việc đó đã loại bỏ đúng phần cần kiểm chứng.

### Bước 3: Liệt kê hành động và chuyển giao giữa các bên

Với mỗi bước, ghi ít nhất bốn điều:

1. Người dùng cần làm hoặc biết gì?
2. Họ cần nhận đầu ra nào để đi tiếp?
3. Ai hoặc hệ thống nào phải thực hiện phần việc phía sau?
4. Điều gì có thể khiến hành trình bị đứt?

| Bước | Người học cần | Phía sau cần bảo đảm | Điểm dễ đứt |
|---|---|---|---|
| Vào trang | Biết đây là lịch học thử và có điều kiện gì | Nội dung đúng với chương trình đang thử nghiệm | Hiểu nhầm là lịch học chính thức có phí |
| Chọn giờ | Thấy giờ còn chỗ, thời lượng, múi giờ | Nguồn lịch được cập nhật | Lịch hiển thị đã bị đặt |
| Xác nhận | Biết thông tin nào cần cung cấp | Kiểm tra hợp lệ, tránh ghi nhận trùng | Báo thành công dù giữ chỗ thất bại |
| Nhận lịch | Có mã xác nhận và thông tin tham gia | Giáo viên và người học nhận cùng thông tin | Chỉ một bên biết có lịch |
| Xử lý thay đổi | Biết liên hệ ở đâu, trong bao lâu | Có người chịu trách nhiệm và cập nhật trạng thái | Hủy ở một nơi nhưng chỗ vẫn bị giữ ở nơi khác |

Đừng chỉ vẽ phần trước mắt người dùng. Với sản phẩm nhiều bên, một thao tác của bên thứ nhất có thể chỉ tạo ra yêu cầu chờ bên thứ hai. Cần phân biệt rõ “đã gửi yêu cầu”, “đã giữ chỗ” và “đã xác nhận”.

### Bước 4: Đánh dấu bước bắt buộc để giá trị tồn tại

Hãy thử bỏ từng bước và hỏi:

> Nếu không có bước này, người dùng trong phạm vi đã chọn còn nhận được kết quả đã hứa một cách đáng tin cậy không?

Nếu câu trả lời là không, cần giữ **năng lực** đó, nhưng chưa chắc phải giữ thiết kế đầy đủ đang được đề xuất. Ví dụ, phải cho người dùng biết cách hủy lịch, nhưng chưa chắc cần một màn hình quản lý lịch với đầy đủ đổi giờ, đổi giáo viên và lịch sử.

## 4. Cắt chiều rộng và độ tinh vi, không cắt đứt kết quả

Có bốn đòn bẩy hữu ích khi thu nhỏ một hành trình.

### 4.1. Giảm số trường hợp được hỗ trợ

Có thể thu hẹp:

- Một nhóm người dùng thay vì nhiều nhóm có nhu cầu khác nhau.
- Một loại công việc hoặc giao dịch thay vì mọi loại.
- Một kênh đầu vào thay vì đồng thời web, ứng dụng và đối tác.
- Một địa bàn, ngôn ngữ hoặc múi giờ được công bố rõ.
- Một quy mô thử nghiệm nằm trong năng lực hỗ trợ thực tế.

Giới hạn phải xuất hiện trước khi người dùng bỏ công sức đáng kể. Không nên thu hút mọi người rồi cuối hành trình mới thông báo rằng họ không đủ điều kiện.

### 4.2. Giảm số lựa chọn và mức tùy chỉnh

Một buổi học thử có thời lượng cố định có thể không cần tùy chỉnh độ dài. Một trang xác nhận rõ ràng có thể thay cho nhiều lựa chọn giao diện. Ít lựa chọn làm giảm khối lượng xây dựng và số trạng thái cần kiểm tra, miễn là vẫn giải quyết đúng công việc đã chọn.

Đây là giảm độ phức tạp, không phải che giấu thông tin thiết yếu. Thời gian, điều kiện, trạng thái và nghĩa vụ của người dùng vẫn phải rõ.

### 4.3. Thay tự động hóa bằng vận hành có kiểm soát

Nhân viên có thể nhập lịch trống, chuẩn bị đường dẫn học và xử lý yêu cầu hủy trong một thử nghiệm nhỏ. Không nhất thiết phải xây ngay công cụ để giáo viên tự cấu hình mọi thứ.

Nhưng phần thủ công phải có:

- Người chịu trách nhiệm và khung giờ phục vụ.
- Giới hạn số lượng có thể xử lý.
- Thời gian phản hồi được công bố khi người dùng phải chờ.
- Một nguồn trạng thái nhất quán, tránh mỗi người giữ một bản khác nhau.
- Cách bảo vệ dữ liệu và xử lý khi nhân sự phụ trách vắng mặt.
- Ghi nhận thời gian và chi phí vận hành, không coi chúng bằng không.

Một quy trình thủ công lành mạnh giúp trì hoãn xây dựng đắt đỏ. Một quy trình thủ công che lấp vấn đề cần kiểm chứng sẽ tạo ra kết luận sai. Nếu lời hứa là đặt lịch trong năm phút mà nhân viên mất nửa giờ xác nhận, không được bỏ thời gian chờ đó ra khỏi số đo để báo rằng hành trình đạt mục tiêu.

### 4.4. Dùng dịch vụ sẵn có cho năng lực không tạo khác biệt

Có thể dùng công cụ lịch, gửi thư hoặc họp trực tuyến sẵn có thay vì tự xây toàn bộ. Tuy vậy, trải nghiệm vẫn cần được kiểm chứng xuyên suốt: liên kết có mở được không, thông tin có khớp không, người dùng có cần quyền truy cập không được báo trước không?

“Bên ngoài sản phẩm” không có nghĩa là “bên ngoài trách nhiệm đối với lời hứa giá trị”. Nếu chuyển sang một dịch vụ khác là bước bắt buộc, bước chuyển đó thuộc hành trình cần nghiệm thu.

### Những thứ không nên bị cắt dưới danh nghĩa MVP

- Tính đúng của kết quả chính, chẳng hạn không xác nhận hai lịch cho một chỗ.
- Bảo vệ dữ liệu, phân quyền và các nghĩa vụ áp dụng cho sản phẩm.
- Thông báo trung thực về giới hạn, giá và trạng thái xử lý.
- Một đường phục hồi hoặc hỗ trợ thực tế cho lỗi có thể dự kiến.
- Khả năng tiếp cận thiết yếu đối với nhóm người dùng đã cam kết phục vụ.

Có thể giảm số người được phục vụ, số loại giao dịch và mức tự động hóa. Không nên dùng người dùng thật để thử một phiên bản không có mức an toàn, tính đúng hoặc sự minh bạch tối thiểu cần thiết.

## 5. Ví dụ hoàn chỉnh: cắt MVP đặt lịch học thử

Toàn bộ dữ kiện và ngưỡng trong phần này là giả định phục vụ học tập, không phải chuẩn chung cho ngành.

### 5.1. Câu hỏi học tập và giới hạn thử nghiệm

**Câu hỏi:** người đi làm đã biết trung tâm có thể tự đặt một lịch học thử phù hợp, không cần nhắn tin chọn giờ, với thời gian hoàn tất không quá năm phút hay không?

**Phạm vi:** một trung tâm, ba giáo viên, buổi học trực tuyến 30 phút, lịch trong bảy ngày tới, một múi giờ ghi rõ là giờ Việt Nam. Học thử miễn phí, vì vậy chưa có luồng thanh toán. Đây là lựa chọn phạm vi của thử nghiệm, không phải quy tắc rằng mọi MVP đều nên miễn phí.

**Điểm vào:** người dùng mở trang chọn lịch từ liên kết của trung tâm.

**Điểm kết thúc:** một lịch còn chỗ được giữ thành công trong nguồn lịch dùng chung; giáo viên có thể thấy lịch đã đặt; người học nhận được mã xác nhận, thời gian và đường dẫn tham gia.

**Ngoài câu hỏi hiện tại:** thu hút người chưa biết trung tâm, chất lượng giảng dạy, khả năng bán khóa dài hạn và hiệu quả học tập. Có thể ghi nhận tín hiệu liên quan nhưng không diễn giải chúng như bằng chứng đã được kiểm chứng.

### 5.2. Bảng quyết định phạm vi

| Năng lực được đề xuất | Quyết định cho lát cắt đầu | Lý do và giới hạn |
|---|---|---|
| Hiển thị lịch còn chỗ trong bảy ngày | Xây phần tối thiểu | Là đầu vào trực tiếp của quyết định đặt lịch |
| Ghi rõ thời lượng, miễn phí và múi giờ | Giữ | Giảm hiểu nhầm ảnh hưởng đến giá trị thật |
| Nhập tên, thư điện tử và xác nhận giờ | Xây phần tối thiểu | Chỉ thu thông tin cần để thực hiện việc đặt lịch |
| Kiểm tra còn chỗ và chống đặt trùng | Giữ bắt buộc | Không có năng lực này thì xác nhận không đáng tin |
| Thông tin tham gia và xác nhận cho hai bên | Giữ, tận dụng dịch vụ sẵn có | Hoàn tất kết quả chứ không dừng ở việc gửi yêu cầu |
| Giáo viên tự cấu hình nhiều loại lịch | Để sau; nhân viên chuẩn bị lịch | Ba giáo viên còn nằm trong giới hạn vận hành thủ công |
| Hủy hoặc sửa thông tin bị nhập sai | Hỗ trợ thủ công qua kênh công bố trên xác nhận | Có người phụ trách, có thời hạn phản hồi; chưa xây cổng tự phục vụ |
| Tài khoản, mật khẩu và hồ sơ dài | Chưa xây nếu đặt một lần không cần chúng | Không biến đăng ký thành trở ngại không cần thiết; vẫn phải bảo vệ thông tin và quyền sửa lịch |
| Tìm kiếm nhiều trung tâm, xếp hạng giáo viên | Để sau | Phục vụ bài toán lựa chọn rộng hơn giả thuyết hiện tại |
| Nhắc lịch nhiều kênh, điểm thưởng, giới thiệu bạn | Để sau | Chưa cần để kiểm chứng việc tự đặt lịch |
| Nhật ký trạng thái, lỗi và thao tác hỗ trợ | Giữ tối thiểu | Cần truy vết thất bại và tránh kết luận từ số lượt bấm |

Trước khi mở thử nghiệm, nhân viên nhập lịch trống và chuẩn bị đường dẫn học. Khi có đặt lịch, hệ thống kiểm tra lại tình trạng còn chỗ và ghi nhận vào nguồn lịch thống nhất. Quyền xem lịch được giới hạn cho người phụ trách; không dùng một bảng công khai chứa danh tính và liên hệ của tất cả người học.

Bỏ tài khoản không đồng nghĩa với bỏ kiểm soát truy cập. Chẳng hạn, người dùng không được sửa lịch của người khác chỉ vì đoán được mã đặt lịch. Đội cần lựa chọn cách xác minh phù hợp, dù chưa xây một hệ thống hồ sơ đầy đủ.

### 5.3. Nghiệm thu theo kết quả xuyên suốt

Tiêu chí nghiệm thu không chỉ là “có đủ ba màn hình”. Nó phải kiểm tra các chuyển trạng thái và đầu ra mà người dùng dựa vào.

| Tình huống | Kết quả cần quan sát |
|---|---|
| Đặt một giờ còn chỗ với thông tin hợp lệ | Chỉ một lịch được ghi nhận; người học và giáo viên thấy cùng thời gian; người học có cách tham gia |
| Hai người cùng chọn một chỗ | Chỉ một yêu cầu được xác nhận; người còn lại được hướng dẫn chọn giờ khác, không nhận xác nhận sai |
| Giờ vừa hết chỗ trước khi gửi | Không báo thành công; giữ lại thông tin đã nhập khi phù hợp và đưa người dùng về lựa chọn còn chỗ |
| Thiếu hoặc sai định dạng thư điện tử | Chỉ rõ trường cần sửa; không âm thầm tạo một lịch không thể liên hệ |
| Thư xác nhận chưa gửi được | Phân biệt lịch đã giữ với lỗi gửi thư; có cách nhận lại thông tin qua kênh đã xác minh, không tạo lịch trùng khi thử lại |
| Người học gửi yêu cầu hủy | Biết yêu cầu đang chờ hay đã xong; nhân viên cập nhật nguồn lịch và phản hồi theo thời hạn công bố |
| Giáo viên buộc phải hủy | Có người chịu trách nhiệm thông báo và xử lý; lịch không tiếp tục hiện như vẫn chắc chắn diễn ra |

Không cần xây tự động hóa cho mọi trường hợp ngay từ đầu. Nhưng mỗi trường hợp quan trọng cần một cách xử lý khả thi. Một địa chỉ hỗ trợ không có ai trực không phải là đường phục hồi.

### 5.4. Đo giá trị và chi phí giao giá trị

Một kế hoạch đo tối thiểu có thể gồm:

- Số người dùng thuộc phạm vi thử nghiệm bắt đầu chọn lịch, đếm mỗi người một lần theo quy tắc đã xác định.
- Số người có lịch hợp lệ và nhận đủ thông tin tham gia.
- Số người hoàn tất trong năm phút, tính từ điểm vào đã định nghĩa đến điểm kết thúc; bao gồm thời gian chờ bắt buộc.
- Số người cần nhân viên chọn giờ hộ hoặc giải thích riêng mới đặt được.
- Số lỗi đặt trùng, xác nhận sai và thông tin không nhất quán.
- Số phút hỗ trợ, nhập lịch và xử lý sự cố, tách phần chuẩn bị chung với phần phát sinh cho mỗi lượt đặt.

Ví dụ, trong 40 người bắt đầu chọn lịch:

| Kết quả cuối cùng | Số người |
|---|---:|
| Đặt hợp lệ, đủ thông tin trong năm phút | 28 |
| Đặt hợp lệ, đủ thông tin nhưng quá năm phút | 6 |
| Dừng trước khi có lịch | 4 |
| Thất bại do lỗi và không hoàn tất | 2 |
| **Tổng** | **40** |

Tỷ lệ đạt mục tiêu thời gian trên toàn bộ người bắt đầu là `28 / 40 = 70%`. Tỷ lệ hoàn tất hợp lệ, không xét thời gian, là `(28 + 6) / 40 = 85%`.

Không báo `28 / 34 ≈ 82,4%` như tỷ lệ thành công của toàn hành trình: mẫu số đó đã loại bỏ sáu người dừng hoặc thất bại. Có thể dùng nó để mô tả riêng nhóm hoàn tất, nhưng phải ghi rõ mẫu số và ý nghĩa khác nhau.

Đội có thể đặt ngưỡng giả định trước thử nghiệm, chẳng hạn ít nhất 75% người bắt đầu đạt kết quả trong năm phút. Với dữ liệu trên, tiêu chí này chưa đạt. Cần tìm xem thời gian chờ, thông tin khó hiểu, thiếu lịch phù hợp hay lỗi kỹ thuật là nguyên nhân, thay vì mặc định phải thêm tính năng.

Đồng thời, không có lỗi đặt trùng trong một mẫu nhỏ chưa chứng minh rủi ro này đã biến mất. Một lỗi xác nhận sai là lý do ưu tiên bảo đảm tính đúng trước khi tăng lưu lượng. Các ngưỡng nên phù hợp với hậu quả của lỗi, quy mô thử nghiệm và mức không chắc chắn, không chỉ với một tỷ lệ chuyển đổi hấp dẫn.

### 5.5. Sản phẩm bàn giao: bản chốt phạm vi và quyết định

Bản chốt dưới đây kết nối đầu vào, thiết kế, vận hành và kết quả của chính ví dụ trên. Đây là đầu ra mà quản lý sản phẩm có thể dùng để thống nhất với thiết kế, kỹ thuật và người phụ trách trung tâm, thay vì giao một danh sách màn hình rời rạc.

Để bản bàn giao có giới hạn vận hành cụ thể, bổ sung giả định cho lát cắt này: hỗ trợ từ 09:00 đến 17:00 thứ Hai–thứ Sáu; tối đa 12 lượt đặt mới mỗi ngày; chỉ nhận buổi học nằm trọn trong khung có hỗ trợ. Những giới hạn này cũng phải đi kèm khi diễn giải kết quả, không được coi mẫu 40 người là bằng chứng cho phục vụ mọi lúc.

| Trường | Nội dung đã chốt cho MVP học thử |
|---|---|
| Người dùng và giả thuyết | Người đi làm đã biết trung tâm tự chọn và giữ lịch học thử trong năm phút, không cần nhân viên chọn giờ hộ |
| Phạm vi được hỗ trợ | Một trung tâm, ba giáo viên, buổi trực tuyến miễn phí 30 phút, lịch bảy ngày tới, giờ Việt Nam |
| Hợp đồng đầu-cuối | Vào trang chọn lịch → chọn giờ → kiểm tra và giữ chỗ → hai bên có lịch thống nhất, người học có mã xác nhận và thông tin tham gia |
| Phần xây hoặc tích hợp | Trang chọn giờ và nhập dữ liệu tối thiểu, kiểm tra còn chỗ tại xác nhận, nguồn trạng thái thống nhất, trang xác nhận và gửi thông tin |
| Phần thủ công và trách nhiệm | Nhân viên điều phối chuẩn bị lịch, đường dẫn học, xử lý hủy và sự cố; trưởng ca thay thế khi vắng. Phản hồi hỗ trợ trong 30 phút trong giờ phục vụ; yêu cầu ngoài giờ được báo đang chờ và xử lý trong 30 phút đầu của ca tiếp theo |
| Điều kiện mở thử nghiệm | Chỉ công bố khung giờ đã có đường dẫn học và người hỗ trợ; giới hạn 12 lượt đặt mới/ngày. Đóng nhận đặt ở khung bị ảnh hưởng nếu thiếu người phụ trách, lịch sai hoặc quyền truy cập dữ liệu chưa được kiểm tra |
| Không xây trong đợt này | Tìm nhiều trung tâm, xếp hạng giáo viên, hồ sơ dài, cổng giáo viên tự cấu hình và nhắc lịch nhiều kênh |
| Nghiệm thu và ngoại lệ | Chạy đủ các tình huống ở mục 5.3; hết chỗ không được báo thành công; lỗi gửi thư không được tạo lịch thứ hai khi gửi lại |
| Số đo và kết quả | Mỗi người bắt đầu chọn lịch được tính một lần trong đợt thử; đạt trong năm phút: 28/40 = 70%; hoàn tất hợp lệ: 34/40 = 85%; can thiệp của nhân viên và phút vận hành ghi riêng |
| Quyết định từ dữ liệu | Chưa đạt ngưỡng giả định 75% trong năm phút; tìm và sửa điểm nghẽn trước khi tăng phạm vi. Nếu có xác nhận sai, tạm ngừng nhận đặt mới ở luồng bị ảnh hưởng để sửa và kiểm tra lại |
| Giới hạn kết luận | Chưa chứng minh nhu cầu của người lạ, khả năng trả tiền, hiệu quả học hay độ phù hợp sản phẩm–thị trường |

Ba quyết định thiết kế cần bảo vệ khi bị yêu cầu cắt tiếp:

1. **Giữ kiểm tra chỗ tại xác nhận:** thông tin lúc mở trang có thể cũ; tiết kiệm bước này đánh đổi tính đúng của kết quả, không chỉ tốc độ giao diện.
2. **Giữ đường dẫn tham gia trong đầu ra, hoãn cổng cấu hình:** chuẩn bị thủ công có thể thay một công cụ nội bộ, nhưng không thể thay bằng việc bỏ thông tin mà người học cần.
3. **Giữ mẫu số toàn hành trình và ghi nhận cứu hộ:** số người chỉ hoàn tất sau khi được hỗ trợ cho thấy điểm nghẽn tự phục vụ; loại họ khỏi báo cáo sẽ làm sai câu hỏi thử nghiệm.

## 6. Kiểm tra xem cắt phạm vi có làm sai thử nghiệm không

Cắt phạm vi luôn thay đổi điều kiện tạo ra bằng chứng. Trước khi chốt, hãy kiểm tra bốn dạng lệch sau.

### Chọn nhóm dễ thành công hơn thị trường mục tiêu

Người dùng thân quen có thể kiên nhẫn và sẵn sàng hỏi nhân viên. Kết quả ở nhóm đó có ích để phát hiện lỗi hành trình, nhưng không đủ để kết luận khách mới sẽ tự dùng tốt. Khi mở rộng nhóm, phải kiểm chứng lại những giả định liên quan.

### Dùng con người thay cho chính năng lực muốn kiểm chứng

Nếu đang kiểm chứng khả năng tự chọn giờ, nhân viên không nên chọn hộ rồi ghi nhận là người dùng tự hoàn thành. Nếu nhân viên cần can thiệp, ghi nhận can thiệp như một phần kết quả. Những lần cứu hộ là dữ liệu học tập, không phải những trường hợp cần xóa để làm đẹp tỷ lệ.

### Bỏ bước gây ma sát nhưng là một phần của mô hình thật

Một thử nghiệm miễn phí không đo được khả năng chấp nhận giá của dịch vụ trả phí. Một nguyên mẫu không yêu cầu chia sẻ dữ liệu thật không chứng minh người dùng sẽ sẵn sàng chia sẻ dữ liệu đó. Có thể trì hoãn các phép thử này, nhưng cần ghi rõ điều chưa biết.

### Cắt đường xử lý lỗi khỏi “hành trình chuẩn”

Không nhất thiết hỗ trợ mọi ngoại lệ hiếm gặp, nhưng các lỗi dễ dự kiến và có hậu quả lớn phải có phương án. Nếu chỉ người dùng may mắn mới đạt giá trị, lát cắt chưa đủ đáng tin để mở rộng.

Một câu hỏi hữu ích là:

> Bằng chứng thu được có còn trả lời đúng giả thuyết ban đầu sau tất cả những gì ta vừa cắt bỏ không?

Nếu không, hãy thu hẹp lời hứa và cách diễn giải kết quả, hoặc khôi phục phần năng lực bị cắt. Không giữ một lời hứa rộng với một phép thử quá hẹp.

## 7. Chốt một bản phạm vi đủ để đội cùng thực hiện

Thay vì chỉ có danh sách “làm” và “không làm”, hãy chốt một bản thỏa thuận ngắn gồm:

```text
Người dùng và tình huống:
Công việc cần hoàn thành:
Giả thuyết cần kiểm chứng:
Điểm bắt đầu của hành trình:
Sự kiện đạt giá trị và điều kiện hợp lệ:
Các bước xuyên suốt phải hoạt động:
Phần xây / dùng dịch vụ sẵn có / làm thủ công:
Giới hạn phạm vi và thông tin phải báo trước:
Các lỗi chính và người chịu trách nhiệm xử lý:
Số đo, mẫu số, cửa sổ theo dõi:
Điều kiện tiếp tục, chỉnh sửa hoặc dừng:
Những điều thử nghiệm này chưa chứng minh:
```

Khi có đề xuất thêm tính năng, đánh giá nó bằng ba câu hỏi:

1. Không có nó thì vòng giá trị đã chọn có bị đứt, sai hoặc không an toàn không?
2. Nó có cần để kiểm chứng giả thuyết quan trọng ngay trong đợt này không?
3. Có cách đơn giản hơn để đáp ứng cùng nhu cầu với chi phí vận hành chấp nhận được không?

Nếu một đề xuất chỉ làm sản phẩm đẹp hoặc rộng hơn mà không thay đổi giá trị hay chất lượng bằng chứng của đợt này, thường có thể để sau. Ngược lại, một thay đổi ít nổi bật như làm rõ trạng thái xác nhận có thể quan trọng hơn một tính năng lớn vì nó sửa đúng điểm đứt hành trình.

Việc mở rộng cũng nên theo lát cắt có lý do. Sau khi một loại lịch hoạt động, có thể thử thêm múi giờ nếu nhu cầu ngoài địa bàn là giả thuyết tiếp theo. Có thể ưu tiên tự động hóa vận hành nếu số phút xử lý đang chặn tăng trưởng. Không cần mở đồng loạt mọi giới hạn chỉ vì đã có một đợt thử tốt.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dành cả đợt làm bộ lọc nhưng chưa đặt được lịch | Ưu tiên số tính năng hoàn thành thay vì kết quả; không quan sát được một giao dịch thật | Sai: thêm năm bộ lọc. Đúng: một loại lịch ít lựa chọn nhưng chọn, giữ chỗ, xác nhận và tham gia được |
| Bỏ kiểm tra còn chỗ ở bước xác nhận | Nhầm dữ liệu đã xem với trạng thái tại lúc ghi nhận; hai người có thể được hứa cùng một chỗ | Giữ năng lực xác nhận chỗ hợp lệ và nghiệm thu tình huống tranh chấp; người không giữ được chỗ phải nhận thông báo chọn lại |
| Nhân viên chọn giờ hộ nhưng báo là người dùng tự phục vụ | Phần thủ công thay đúng năng lực đang thử; tỷ lệ hoàn tất che lấp khó khăn sử dụng | Gắn cờ mọi can thiệp, đo thời gian hỗ trợ và báo riêng hoàn tất có hỗ trợ với tự hoàn tất |
| Trang thành công xuất hiện trước khi có thông tin tham gia, còn việc gửi sau không có thời hạn | Cắt nhầm đầu ra thiết yếu; người dùng chưa nhận giá trị dù chỉ số bấm nút đẹp | Chỉ tính hoàn tất khi đạt sự kiện giá trị đã chốt; nếu phải chờ thì công bố thời hạn, theo dõi trạng thái và tính cả thời gian chờ |
| Dùng bảng lịch công khai chứa liên hệ của mọi người vì chưa làm tài khoản | Đồng nhất hoãn hồ sơ người dùng với bỏ bảo vệ dữ liệu; người không liên quan có thể xem hoặc sửa lịch | Chỉ người phụ trách được xem nguồn lịch; xác minh quyền nhận lại hoặc sửa lịch bằng cách phù hợp, không dựa vào mã dễ đoán |
| Báo 28/34 là tỷ lệ đạt mục tiêu của toàn bộ 40 người bắt đầu | Chọn mẫu số sau khi bỏ các lượt dừng hoặc thất bại; đánh giá cao hơn chất lượng hành trình | Báo 28/40 = 70% trên toàn bộ người bắt đầu; nếu báo 28/34 thì ghi rõ đây chỉ là tỷ lệ đúng hạn trong nhóm hoàn tất |

## Bài thực hành

Các dữ kiện dưới đây là giả định học tập. Bài 1–3 là ba tình huống độc lập, không cộng dữ liệu với mẫu 40 người ở phần ví dụ; bài 4 dùng lại bối cảnh đặt lịch đã nêu và bổ sung ràng buộc riêng.

### Bài 1. Chốt điểm cuối thay vì chọn tính năng

**Dữ kiện:** Một công cụ giúp người làm tự do gửi hóa đơn PDF đã được duyệt cho khách hàng hiện hữu. Lời hứa là khách nhận đúng hóa đơn và mở được tệp của mình, không nhìn thấy tệp khách khác. Năm năng lực đang được đề xuất: tải PDF lên, kiểm soát quyền mở đúng tệp, thông báo có liên kết đúng, gắn nhiều nhãn và biểu đồ tổng hợp tuần. Thu tiền và đối soát ngân hàng chưa thuộc lời hứa này.

**Đầu ra:** Viết một câu lời hứa giá trị, điểm bắt đầu, điểm kết thúc và một sự kiện đạt giá trị. Xếp ba năng lực bắt buộc và hai năng lực để sau; nêu vì sao “người gửi bấm Gửi” chưa đủ làm sự kiện kết thúc.

### Bài 2. Giữ vòng giá trị khi có tranh chấp và lỗi gửi

**Dữ kiện:** Một MVP đăng ký workshop chỉ còn một chỗ. Hai người cùng xác nhận, nhưng chỉ một người được giữ chỗ. Sau khi hệ thống đã ghi nhận chỗ cho người thắng, dịch vụ gửi thư lỗi; người đó bấm gửi lại yêu cầu vì chưa thấy thư. Hệ thống có thể trả lại mã đăng ký đã ghi nhận và một kênh hỗ trợ do điều phối viên phụ trách.

**Đầu ra:** Viết ba tiêu chí Given–When–Then cho tranh chấp một chỗ, lỗi thư sau khi đã giữ chỗ và yêu cầu gửi lại. Phân biệt “đã giữ chỗ” với “đã gửi thư”; chỉ định đầu ra hoặc người xử lý để người dùng không bị mắc kẹt. Không thiết kế thêm hệ thống tài khoản hoàn chỉnh.

### Bài 3. Đọc số đo của một lát cắt độc lập

**Dữ kiện:** Trong một đợt thử khác, có 60 người hợp lệ bắt đầu: 36 người nhận đủ kết quả trong năm phút, 12 người hoàn tất sau năm phút, 9 người bỏ dở, 3 người lỗi và không hoàn tất. Trong 48 người hoàn tất có 18 người cần nhân viên can thiệp. Công chuẩn bị chung là 60 phút; công hỗ trợ phát sinh là 120 phút. Ngưỡng đã chốt là ít nhất 65% toàn bộ người bắt đầu nhận đủ kết quả trong năm phút.

**Đầu ra:** Tính tỷ lệ hoàn tất hợp lệ, tỷ lệ đạt thời gian, tỷ lệ cần can thiệp trên toàn bộ người bắt đầu và số phút hỗ trợ phát sinh trên mỗi lượt hoàn tất. Kết luận ngưỡng đã đạt chưa; đề xuất một kiểm tra tiếp theo mà không tự suy ra nguyên nhân từ tỷ lệ tổng hợp. Ghi riêng chi phí chuẩn bị, không gộp ngầm vào số phút hỗ trợ phát sinh.

### Bài 4. Bảo vệ vòng giá trị khi nguồn lực bị giảm

Bạn phụ trách MVP đặt lịch học thử trong ví dụ. Đội chỉ còn đủ thời gian xây luồng chọn giờ, nhập thông tin, giữ chỗ và trang xác nhận. Công cụ lịch hiện có cho phép giáo viên xem lịch riêng. Nhân viên có thể chuẩn bị lịch và xử lý hỗ trợ trong giờ hành chính; ngoài khung đó không có người trực.

Ba đề xuất được đưa ra:

- **A:** bỏ thông tin tham gia khỏi xác nhận; khi nào rảnh, nhân viên sẽ gửi sau.
- **B:** bỏ trang giáo viên tự cấu hình lịch, dùng nhân viên chuẩn bị các khung giờ và đường dẫn tham gia trước khi công bố.
- **C:** bỏ kiểm tra còn chỗ lúc xác nhận vì danh sách đã được cập nhật khi người dùng mở trang.

Hãy trả lời:

1. Đề xuất nào giữ được vòng giá trị tốt nhất? Vì sao hai đề xuất còn lại gây rủi ro?
2. Nêu ít nhất hai giới hạn vận hành phải bổ sung để phương án được chọn khả thi.
3. Viết một tiêu chí nghiệm thu cho hai người cùng chọn một chỗ.
4. Viết một số đo giúp phát hiện việc nhân viên đang che lấp trở ngại của người dùng.
5. Nếu chỉ được thử trong giờ có người hỗ trợ, kết luận của thử nghiệm cần được giới hạn thế nào?

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1.** Một lời hứa phù hợp: “Khi cần gửi hóa đơn đã duyệt, người làm tự do gửi được đúng PDF cho khách hiện hữu để khách mở được hóa đơn của mình mà không truy cập tệp của khách khác.” Điểm vào là lúc bắt đầu gửi tệp đã duyệt; điểm cuối là khách mở thành công đúng tệp được cấp quyền. Sự kiện giá trị có thể là lượt mở thành công được ghi nhận cho đúng khách và đúng hóa đơn, không ghi nội dung hóa đơn vào nhật ký không cần thiết. Ba năng lực phải giữ là tải tệp, kiểm soát quyền mở và thông báo liên kết đúng; nhãn và biểu đồ để sau vì không quyết định việc nhận hóa đơn. Bấm Gửi chỉ thể hiện ý định: tệp có thể sai quyền, liên kết hỏng hoặc thông báo chưa đến người nhận. Chưa có bằng chứng khách đã trả tiền, vì đó nằm ngoài điểm cuối của thử nghiệm.

**Bài 2.** Ba tiêu chí có thể nghiệm thu như sau:

| Given | When | Then |
|---|---|---|
| Còn đúng một chỗ và có hai yêu cầu hợp lệ | Hai người cùng xác nhận | Chỉ một mã đăng ký được giữ chỗ thành công; người còn lại thấy hết chỗ và đường quay lại hoặc liên hệ, không nhận xác nhận sai |
| Chỗ đã được ghi nhận, thư chưa gửi được | Dịch vụ thư báo lỗi | Hiển thị đúng trạng thái chỗ đã giữ và mã đăng ký; báo riêng lỗi thư cùng cách nhận lại thông tin, điều phối viên xử lý nếu gửi lại vẫn lỗi |
| Một đăng ký đã được ghi nhận | Người dùng gửi lại cùng yêu cầu sau lỗi thư | Trả lại đăng ký hiện có theo cơ chế nhận diện yêu cầu phù hợp; không chiếm thêm chỗ, không đổi thành đặt mới; chỉ thử gửi lại thông tin cho người có quyền |

Giữ chỗ là trạng thái nghiệp vụ, còn gửi thư là một bước chuyển giao thông tin. Tách hai trạng thái giúp phục hồi lỗi mà không tạo đăng ký trùng hoặc nói dối người dùng rằng chỗ đã mất. Trước khi mở lại thông tin qua hỗ trợ, điều phối viên phải xác minh người yêu cầu có quyền với đăng ký đó.

**Bài 3.** Hoàn tất hợp lệ: `48/60 = 80%`; đạt trong năm phút: `36/60 = 60%`; cần can thiệp trên toàn bộ người bắt đầu: `18/60 = 30%`; hỗ trợ phát sinh trên mỗi lượt hoàn tất: `120/48 = 2,5 phút`. Mẫu số cuối cùng bao gồm cả người có và không được hỗ trợ: đây là chi phí hỗ trợ bình quân cho một lượt hoàn tất của đợt thử, không phải thời gian trung bình của riêng người cần trợ giúp. Công chuẩn bị 60 phút báo riêng để không biến vận hành thành chi phí bằng không. Ngưỡng 65% chưa đạt vì chỉ có 60% đạt thời gian. Cần xem thời gian từng bước, lý do bỏ dở và loại can thiệp để tìm điểm nghẽn; dữ liệu tổng chưa cho biết do thiếu lịch, nội dung khó hiểu hay lỗi kỹ thuật. Chưa thể suy ra tỷ lệ tự phục vụ trong năm phút vì chưa biết nhóm 36 người giao nhau với nhóm được trợ giúp thế nào.

**Bài 4.**

**1. Lựa chọn và rủi ro:** **B là phương án phù hợp nhất với dữ kiện.** Nó bỏ một công cụ tự phục vụ của giáo viên nhưng vẫn giữ năng lực cung cấp lịch thật, có thể đặt và tham gia. Đây là thay cách thực hiện một bước phía sau, không bỏ đầu ra mà người học cần.

**A làm đứt điểm kết thúc đã cam kết.** Người dùng có thể có một lịch trên danh nghĩa nhưng chưa có cách tham gia. Nếu đổi sang dịch vụ gửi thông tin sau, phải định nghĩa lại thời gian hoàn tất, thời hạn gửi và kỳ vọng; khi đó không được tiếp tục tuyên bố đã kiểm chứng lời hứa cũ.

**C có thể tạo xác nhận sai.** Lịch còn chỗ khi mở trang không có nghĩa vẫn còn chỗ khi xác nhận. Cần bảo đảm tính đúng tại lúc giữ chỗ, bằng cơ chế phù hợp với hệ thống được dùng.

**2. Giới hạn vận hành:** Các giới hạn vận hành có thể gồm số giáo viên và số khung giờ tối đa, người chịu trách nhiệm chuẩn bị và đối soát lịch, kênh hỗ trợ có thời hạn phản hồi rõ, cùng quy trình xử lý khi giáo viên thay đổi khả năng tham gia. Giờ hỗ trợ phải hiển thị trước khi đặt; sự cố ngoài giờ cần được cân nhắc trước khi nhận lịch có thể phát sinh ngoài giờ đó.

**3. Tiêu chí nghiệm thu:** Khi hai người xác nhận cùng một chỗ, tối đa một người nhận xác nhận thành công; người còn lại nhận trạng thái hết chỗ và có thể chọn lịch khác. Không để hai bên cùng tin rằng đã giữ được một chỗ duy nhất.

**4. Số đo can thiệp:** Có thể theo dõi tỷ lệ người bắt đầu cần nhân viên chọn giờ hoặc giải thích riêng, kèm thời gian can thiệp. Không chỉ theo dõi tỷ lệ hoàn tất sau khi đã được nhân viên giúp.

**5. Giới hạn kết luận:** Nếu chỉ thử trong giờ có hỗ trợ, bằng chứng chỉ áp dụng cho điều kiện đó. Nó chưa chứng minh sản phẩm có thể vận hành tự phục vụ mọi lúc hoặc với cùng chi phí khi mở rộng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thu hẹp xuống một nhóm người dùng có thể hợp lý hơn bỏ bước xác nhận cuối cùng cho mọi nhóm?
2. Một nguyên mẫu bấm được từ đầu đến cuối có thể cung cấp bằng chứng gì, và chưa chứng minh được điều gì về vận hành thật?
3. Vì sao thử nghiệm miễn phí chưa trả lời được câu hỏi người dùng có chấp nhận mức giá dự kiến không?
4. Có phải mọi bước thủ công đều làm MVP không hợp lệ? Điều gì quyết định có nên giữ bước đó trong thử nghiệm?
5. Nếu mẫu nhỏ không ghi nhận lỗi đặt trùng, tại sao chưa nên bỏ tình huống tranh chấp khỏi nghiệm thu?
6. Điều gì xảy ra với kết luận “người dùng tự chọn giờ” nếu điểm bắt đầu chỉ được tính sau khi nhân viên đã chọn giờ hộ?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6 sau khi tự trả lời</summary>

1. Một nhóm hẹp vẫn có thể nhận kết quả hoàn chỉnh và cho bằng chứng đúng trong phạm vi đó. Bỏ xác nhận cuối làm mọi nhóm dừng trước giá trị; nhiều người đi vào chưa đồng nghĩa có nhiều người được giải quyết vấn đề.
2. Nguyên mẫu giúp kiểm tra cách hiểu, thứ tự bước và khả năng tìm thao tác trong điều kiện thử. Nó chưa chứng minh dữ liệu thật được ghi đúng, hai bên nhận cùng thông tin hoặc đội đủ năng lực xử lý sự cố khi phục vụ thật.
3. Mức miễn phí đã bỏ một rào cản thuộc quyết định mua. Kết quả cho thấy hành vi trong điều kiện không trả tiền; muốn đánh giá giá phải có phép thử riêng phù hợp và minh bạch, không diễn giải số đặt miễn phí thành nhu cầu trả tiền.
4. Không. Thủ công phù hợp nếu giữ lời hứa, có người chịu trách nhiệm, giới hạn công suất, thời gian và chi phí được ghi nhận. Nếu nhân viên làm thay chính hành vi muốn kiểm chứng rồi được tính là tự phục vụ, bằng chứng không còn trả lời đúng giả thuyết.
5. Sự cố hiếm có thể chưa xuất hiện trong một mẫu nhỏ nhưng vẫn có hậu quả lớn khi tăng lưu lượng. Cần tiếp tục kiểm tra đồng thời và tính đúng tại giữ chỗ; số lỗi quan sát bằng không không bảo đảm rủi ro thực bằng không.
6. Phép đo đã loại phần tự chọn giờ ra khỏi hành trình và chỉ còn đo các bước sau khi được trợ giúp. Phải tính từ trước bước cần kiểm chứng, ghi nhận can thiệp, hoặc thu hẹp kết luận thành xác nhận lịch đã được nhân viên chọn sẵn.

</details>

## Checklist nghiệm thu

- [ ] Viết rõ nhóm người dùng, tình huống kích hoạt và kết quả được hứa; không dùng “mọi khách hàng” khi chỉ thử ở một trung tâm.
- [ ] Đặt điểm vào trước hành vi cần kiểm chứng và điểm cuối sau khi người dùng nhận đủ đầu ra để tiếp tục công việc.
- [ ] Kiểm tra từng bước và chuyển giao của lát cắt; không có bước chỉ “sẽ làm sau” khiến kết quả chính bị đứt.
- [ ] Phân loại rõ năng lực phải xây, dùng dịch vụ sẵn có, làm thủ công và để sau, kèm lý do gắn với giả thuyết.
- [ ] Nghiệm thu tình huống hai người giữ một chỗ: tối đa một xác nhận hợp lệ, người còn lại có thông báo và đường chọn lại.
- [ ] Thử lỗi gửi thư và gửi lại: trạng thái chỗ giữ không sai, không tạo lịch trùng, người có quyền nhận lại được thông tin.
- [ ] Chốt người phụ trách, người thay thế, giới hạn công suất, giờ phục vụ và thời hạn phản hồi cho phần thủ công trước khi nhận người dùng thật.
- [ ] Công bố phạm vi và điều kiện đủ sớm; người học biết thời lượng, múi giờ, miễn phí và cách xử lý thay đổi trước khi đặt.
- [ ] Xác minh quyền xem và sửa lịch; người ngoài không xem được danh tính, liên hệ hoặc dữ liệu của người khác.
- [ ] Ghi rõ quy tắc đếm người bắt đầu, sự kiện đạt giá trị, cửa sổ theo dõi; báo đủ lượt dừng, lỗi, thời gian chờ và can thiệp.
- [ ] Tách phút chuẩn bị khỏi phút hỗ trợ phát sinh; đặt ngưỡng tiếp tục, sửa hoặc dừng trước khi đọc kết quả.
- [ ] Ghi rõ những điều chưa được chứng minh: tự phục vụ ngoài điều kiện thử, chấp nhận giá, hiệu quả học và độ phù hợp sản phẩm–thị trường.

## Kết luận

Cắt phạm vi tốt là giữ một lời hứa nhỏ nhưng thực hiện trọn vẹn. Hãy thu hẹp người dùng, tình huống, lựa chọn và mức tự động hóa trước khi bỏ một mắt xích quyết định kết quả. Khi một lát cắt cho thấy người dùng thực sự đạt giá trị, đội mới có cơ sở để quyết định nên mở rộng phạm vi, sửa điểm nghẽn hay thay giả thuyết. Đó là nền tảng học hỏi về MVP, chưa phải bằng chứng tự động rằng sản phẩm đã đạt độ phù hợp với thị trường.

## Tài liệu tham khảo

1. [Jeff Patton — User Story Mapping](https://jpattonassociates.com/story-mapping/): Nguồn của tác giả về lập bản đồ câu chuyện người dùng; tra cách nhìn toàn hành trình trước khi chọn lát cắt phát hành.
2. [The Lean Startup — Methodology](https://theleanstartup.com/principles): Tra vai trò của MVP trong vòng xây dựng, đo lường và học hỏi có kiểm chứng, thay vì coi danh sách tính năng nhỏ là đích đến.
3. [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html): Tra nguyên tắc giao phần mềm có giá trị sớm, thường xuyên và giữ tính đơn giản khi chọn phạm vi.

Các bảng phạm vi, dữ liệu số và ngưỡng trong bài là ví dụ học tập do bài học xây dựng để áp dụng những nguyên tắc trên; không phải số liệu thực nghiệm hoặc quy định định lượng của các nguồn.
