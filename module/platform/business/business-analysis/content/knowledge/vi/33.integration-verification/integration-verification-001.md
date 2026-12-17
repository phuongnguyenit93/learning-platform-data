# Xác định hệ thống gửi, hệ thống nhận và nguồn dữ liệu chuẩn

Trong kiểm chứng tích hợp, một mũi tên “A → B” mới cho biết một phần của câu chuyện. A có thể chỉ chuyển tiếp dữ liệu từ nơi khác; B có thể tiếp nhận để hiển thị nhưng không được quyết định nội dung. Một phản hồi thành công cũng có thể chỉ xác nhận đã nhận bản tin, chưa chứng minh nghiệp vụ đã hoàn tất.

BA cần xác định **ai gửi thông điệp nào cho ai, dữ kiện bắt nguồn và được quản lý ở đâu, kết quả nào được coi là chuẩn trong phạm vi nào**. Những câu trả lời này làm căn cứ cho đặc tả, thiết kế, kiểm thử, đối soát và xử lý sai lệch.

Bài sử dụng hệ thống, mã và dữ liệu giả lập. Các sơ đồ là cách diễn giải để học, không khẳng định kiến trúc hay khả năng của một hệ thống hoặc nhà cung cấp thật.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Xác định bên gửi và bên nhận theo từng luồng, thay vì gán cố định cho cả hệ thống.
- Phân biệt bên phát sinh nghiệp vụ, bên truyền, bên giữ dữ liệu và bên sử dụng.
- Xác định nguồn dữ liệu chuẩn theo dữ kiện, mục đích, phạm vi và thời điểm.
- Mô tả ranh giới tích hợp cùng nghĩa của yêu cầu, phản hồi và sự kiện.
- Chọn định danh, tập dữ liệu và bằng chứng để kiểm chứng.
- Phân biệt bản sao, dữ liệu dẫn xuất và nguồn xác nhận khi có chênh lệch.
- Ghi rõ thông tin chưa có căn cứ, tránh tự đặt SLA, thứ tự trạng thái hoặc quyền hiệu chỉnh.

## 2. Ba câu hỏi cần tách

| Câu hỏi | Cần xác định | Điều không thể suy ra |
|---|---|---|
| Ai gửi và ai nhận? | Vai trò trong một lần trao đổi hoặc một loại luồng | Bên gửi luôn là nguồn nghiệp vụ |
| Ai quản lý và xác nhận dữ kiện? | Nguồn và trách nhiệm trong phạm vi dữ liệu | Nơi lưu nhiều dữ liệu nhất luôn đúng |
| Ai quyết định hoặc thực hiện kết quả? | Quy tắc, quyền và hành động sau khi nhận | Bên nhận được quyền sửa mọi dữ liệu |

### 2.1. “Hệ thống gửi” là một vai trò theo luồng

Trong một truy vấn đồng bộ:

- A gửi yêu cầu tới B.
- B nhận yêu cầu và gửi phản hồi.
- A nhận phản hồi.

Nếu B sau đó gửi thông báo sự kiện tới A hoặc C, đó là luồng khác. Cần gọi rõ “bên gửi yêu cầu”, “bên gửi phản hồi” hoặc “bên phát sự kiện” khi có thể nhầm.

Một hệ thống vừa gửi vừa nhận không có nghĩa sơ đồ sai; nó có nhiều vai trò trong những lần trao đổi khác nhau.

### 2.2. Bên truyền không nhất thiết tạo dữ kiện

Một cổng tích hợp có thể nhận sự kiện từ S rồi chuyển tới T. Cổng là bên gửi trực tiếp của T nhưng không tự trở thành nguồn xác nhận sự kiện đã xảy ra.

Cần giữ được đường về nguồn nghiệp vụ và các bước chuyển đổi. Nếu cổng thêm mốc nhận hoặc kết quả kiểm tra, nó lại là nguồn của **những quan sát do chính nó tạo ra**, không phải nguồn cho mọi trường trong thông điệp.

### 2.3. Bên nhận không tự là chủ dữ liệu

Hệ thống báo cáo có thể nhận số tiền để tổng hợp, hệ thống theo dõi nhận sự kiện để tính trạng thái, màn hình nhận dữ liệu để hiển thị. Những chức năng đó không tự cho phép sửa nguồn.

Khi đặc tả cần điều chỉnh dữ kiện, phải biết ai có quyền xác nhận và nơi nào thực hiện theo cơ chế thực tế. Không gán quyền chỉ từ vị trí trong sơ đồ.

## 3. Nguồn dữ liệu chuẩn cần được hiểu theo phạm vi

### 3.1. Nguồn cho dữ kiện nào, dùng vào việc gì?

Trong bài, **nguồn dữ liệu chuẩn** là nguồn được xác nhận làm căn cứ cho một dữ kiện hoặc kết quả trong phạm vi và mục đích xác định. Nó không có nghĩa mọi bản ghi của nguồn luôn không có lỗi hoặc có thể dùng cho mọi quyết định.

Microsoft mô tả trong hệ thống phân tán có thể có một nơi làm nguồn cho một thực thể, trong khi các nơi khác giữ bản sao hoặc tập con. Cần xác định mức nhất quán và cách cập nhật lan truyền phù hợp thay vì coi mọi bản sao đều có cùng vai trò. [Microsoft — Data Considerations for Microservices](https://learn.microsoft.com/en-us/azure/architecture/microservices/design/data-considerations)

Không cần dự án phải dùng microservices để áp dụng câu hỏi về nguồn. Nguyên tắc thực hành là xác định đúng phạm vi và quan hệ của dữ kiện.

### 3.2. Phân biệt bốn loại nguồn

| Loại | Có thể chứng minh điều gì? | Chưa tự chứng minh |
|---|---|---|
| Nguồn phát sinh/xác nhận nghiệp vụ | Dữ kiện nghiệp vụ theo trách nhiệm được xác nhận | Mọi bản sao đã nhận và xử lý đúng |
| Nơi quản lý bản ghi | Nội dung và phiên bản đang được lưu/quản lý | Bản ghi có thẩm quyền nếu thiếu căn cứ |
| Nguồn quan sát kỹ thuật | Đã gửi, nhận, kiểm tra hoặc xử lý một bước | Nghiệp vụ cuối đã hoàn tất |
| Nguồn kết quả dẫn xuất | Kết quả tính theo dữ kiện và quy tắc | Dữ kiện đầu vào hoặc quy tắc luôn đúng |

Một thành phần có thể thuộc nhiều loại cho những trường khác nhau. Ví dụ I xác nhận thời điểm nó nhận bản tin, nhưng không tự xác nhận thời điểm sự kiện nghiệp vụ thực sự xảy ra.

### 3.3. Nguồn theo trường, không chỉ theo toàn hệ thống

| Dữ kiện | Câu hỏi cần làm rõ |
|---|---|
| Mã đối tượng nghiệp vụ | Nơi tạo/quản lý, phạm vi duy nhất và ánh xạ |
| Nội dung sự kiện | Bên nào phát sinh hoặc được giao xác nhận |
| Thời điểm nhận | Thành phần nào quan sát và quy ước thời gian |
| Kết quả kiểm tra | Bộ quy tắc nào và nơi nào thực hiện |
| Trạng thái dẫn xuất | Chủ quy tắc, tập đầu vào và phiên bản |
| Giá trị hiển thị | Lấy từ nguồn nào, là bản sao hay kết quả mới |
| Dữ liệu lịch sử | Phiên bản/mốc nào cần dùng để giải thích quá khứ |

Câu “CRM là nguồn chuẩn” quá rộng nếu chưa biết đang nói tên khách hàng, trạng thái thanh toán hay sự kiện giao hàng. Cần đủ cụ thể để chọn đúng căn cứ khi dữ liệu không khớp.

### 3.4. Nguồn chuẩn vẫn cần quy trình xử lý nghi vấn

Nếu dữ kiện nguồn có mâu thuẫn hoặc thiếu bằng chứng, không nên chép đè mọi nơi chỉ để giống nguồn. Cần xác minh và dùng cơ chế hiệu chỉnh đúng quyền.

Thỏa thuận nguồn giúp biết nơi đặt câu hỏi và căn cứ so sánh. Nó không xóa trách nhiệm kiểm tra chất lượng hoặc biến mọi phản hồi của nguồn thành một quyết định nghiệp vụ mới.

### 3.5. Phiên bản và thời điểm là phần của ý nghĩa

Một trạng thái có thể khác giữa hai nơi vì chúng được quan sát ở hai thời điểm. Một quy tắc hiện tại có thể chưa phải căn cứ cho giao dịch quá khứ.

Cần phân biệt thời điểm xảy ra, gửi, nhận, xử lý và mốc chốt đối soát. Ngày lưu tệp hoặc ngày cập nhật bản sao không tự cho biết hiệu lực nghiệp vụ.

Bài không đặt một khoảng trễ chấp nhận, tần suất đồng bộ hoặc SLA. Nếu quyết định phụ thuộc các điều kiện đó, phải xác nhận nguồn và giới hạn thực tế.

## 4. Vẽ ranh giới tích hợp đủ để kiểm chứng

### 4.1. Bắt đầu bằng một mục đích nghiệp vụ

Thay vì “kiểm tra API A–B”, nêu:

> Trong phạm vi đã chọn, dữ kiện nào cần được chuyển tới đâu để hỗ trợ kết quả nghiệp vụ nào?

Ví dụ giả lập: nhận sự kiện giao hàng để đối soát vận đơn và cung cấp thông tin theo dõi có căn cứ. Câu này chưa tự định nghĩa trạng thái cuối; còn phải làm rõ logic và nguồn.

Phạm vi nên có điểm đầu, điểm cuối và phần ngoài phạm vi. Nhận bản tin khác với tính trạng thái, hiển thị khác với hoàn tất một nghiệp vụ.

### 4.2. Sơ đồ phân biệt nguồn và đường truyền

```mermaid
flowchart LR
    S["S: nguồn sự kiện trong phạm vi được xác nhận"] -->|"Bản tin sự kiện"| I["I: tiếp nhận / chuyển đổi"]
    I -->|"Dữ kiện sau kiểm tra / ánh xạ"| T["T: sử dụng để theo dõi"]
    I -->|"Bằng chứng đã nhận"| R["R: chức năng đối soát"]
    T -->|"Bằng chứng đã dùng / kết quả"| R
    S -.->|"Dữ kiện đối chiếu nếu có khả năng đã xác nhận"| R
```

S, I, T và R là vai trò chức năng giả lập, không nhất thiết là bốn sản phẩm. R có thể là một chức năng trong I hoặc T. Đường nét đứt không khẳng định nguồn thật có API truy vấn lại; đó là khả năng cần xác nhận.

### 4.3. Ghi nhãn mũi tên bằng dữ kiện và mục đích

“A → B” chưa cho biết bên nhận kỳ vọng gì. Mỗi luồng nên có mã/tên, nội dung, sự kiện kích hoạt, kết quả mong đợi và nghĩa phản hồi.

Nếu có bên trung gian, vẽ từng chặng. Không gộp thành một mũi tên rồi dùng bằng chứng I nhận để tuyên bố T đã tiêu thụ.

## 5. Danh mục luồng gửi–nhận

### 5.1. Một dòng danh mục cho một loại trao đổi

| Trường | Nội dung cần xác định |
|---|---|
| Mã/tên luồng | Nhận diện ổn định trong phạm vi |
| Mục đích | Kết quả nghiệp vụ hoặc bước được hỗ trợ |
| Bên gửi trực tiếp | Thành phần thực sự gửi ở chặng đang xét |
| Bên nhận trực tiếp | Thành phần tiếp nhận ở chặng đó |
| Nguồn ban đầu | Dữ kiện bắt nguồn hoặc được xác nhận ở đâu |
| Kích hoạt | Sự kiện, yêu cầu người dùng hoặc điều kiện nào tạo trao đổi |
| Nội dung | Loại thông điệp và các dữ kiện có nghĩa |
| Định danh | Khóa đối tượng và cách lần theo lần trao đổi nếu có |
| Phản hồi | Bên phản hồi, nội dung và nghĩa của từng kết quả |
| Kết quả bước | Bằng chứng nào cho biết chặng đã hoàn tất |
| Phụ thuộc | Luồng sau hoặc hành động tiếp theo cần dữ kiện gì |
| Phiên bản/phạm vi | Hợp đồng, môi trường và nhóm đối tượng |
| Câu hỏi mở | Khả năng hoặc quy tắc chưa được xác nhận |

Bảng có thể nằm trong một công cụ hoặc đặc tả đang dùng. Không cần tạo tệp riêng cho mọi dòng. Quan trọng là người thiết kế và kiểm thử chỉ được cùng một luồng khi trao đổi.

### 5.2. Không gộp yêu cầu và phản hồi thành một chiều

**Ví dụ bổ sung giả lập:** T chủ động hỏi S về dữ kiện một vận đơn.

| Luồng | Bên gửi | Bên nhận | Nội dung |
|---|---|---|---|
| Q-REQ | T | S | Yêu cầu truy vấn theo định danh đã thống nhất |
| Q-RES | S | T | Phản hồi dữ kiện hoặc kết quả không có/không xác minh được theo hợp đồng |

T là bên gửi yêu cầu nhưng có thể là bên dùng dữ liệu. S là bên nhận yêu cầu nhưng có thể là nguồn của dữ kiện phản hồi. Điều này cho thấy tên “sender” không tự trả lời câu hỏi nguồn chuẩn.

Ví dụ không khẳng định nguồn giao hàng thực tế có API truy vấn. Khả năng truy vấn, nội dung và phạm vi phản hồi phải được xác nhận trước khi đưa vào kế hoạch kiểm chứng.

### 5.3. Callback hoặc sự kiện là một luồng khác

Nếu S gửi thông báo sau đó, cần danh mục riêng: S gửi, bên tiếp nhận tương ứng nhận. Không lấy vai trò của luồng truy vấn trước để xác định hướng của thông báo.

Cũng cần phân biệt bên tạo kết quả với thành phần gửi thông báo thay mặt. Một cổng gửi callback không tự được quyền thay nội dung nghiệp vụ.

### 5.4. Nghĩa phản hồi phải được ghi bằng lời

Một phản hồi có thể nghĩa là:

- Đã tiếp nhận ở ranh giới.
- Đã kiểm tra cấu trúc/định danh.
- Đã ghi nhận để xử lý sau.
- Đã hoàn tất một hành động cụ thể.
- Chưa đủ dữ kiện hoặc không thể thực hiện.
- Kết quả chưa được xác minh trong phạm vi yêu cầu.

Không tự ánh xạ một mã thành “đã cập nhật thành công toàn bộ” khi hợp đồng chỉ xác nhận tiếp nhận. Mã kỹ thuật cụ thể cần được thống nhất cùng nghĩa nghiệp vụ; bài không đặt một bộ HTTP status chung cho mọi luồng.

Nếu một bên báo “thành công”, câu hỏi kiểm chứng là: thành công của bước nào, đối tượng nào, theo bằng chứng nào và còn bước nào chưa được xác nhận?

## 6. Ma trận nguồn dữ liệu chuẩn

### 6.1. Mỗi hàng mô tả một dữ kiện hoặc kết quả

| Dữ kiện/kết quả | Nguồn được đề nghị làm căn cứ | Vì sao và bằng chứng cần có | Bên dùng | Phần còn mở |
|---|---|---|---|---|
| Mã vận đơn và quan hệ đối tượng | Nơi được giao quản lý định danh | Căn cứ tạo/quản lý và ánh xạ | I, T, đối soát | Phạm vi duy nhất, quan hệ với mã nội bộ |
| Nội dung sự kiện | Bên có trách nhiệm xác nhận sự kiện | Hợp đồng, mẫu dữ kiện, bằng chứng nghiệp vụ | I, T | Cơ chế hiệu chỉnh và giới hạn nguồn |
| Thời điểm I nhận | I | Quan sát tại chặng nhận, quy ước thời gian | Chẩn đoán, đối soát | Độ tin cậy và cách truy xuất |
| Dữ kiện sau ánh xạ | Thành phần thực hiện ánh xạ, cùng dữ liệu gốc | Quy tắc và phiên bản chuyển đổi | T | Cách giữ nghĩa và phát hiện lỗi |
| Trạng thái dẫn xuất | Nơi được giao quản lý kết quả theo quy tắc | Tập đầu vào, logic và phiên bản | Màn hình/báo cáo | Quy tắc trạng thái chưa có trong dữ kiện bài |
| Kết quả hiển thị | Nguồn mà giao diện thực sự đọc | Truy vết tới bản ghi/giá trị dẫn xuất | Người sử dụng | Mốc cập nhật và giới hạn bản sao |

Đây là mẫu cần điền, chưa xác nhận một hệ thống cụ thể là nguồn chuẩn. Một ô “đề nghị” chưa phải quyết định. Cần người/nguồn có trách nhiệm xác nhận trước khi dùng làm căn cứ kết luận trong công việc thật.

### 6.2. Cách chọn căn cứ khi có nhiều ứng viên

Hãy kiểm tra:

1. Ứng viên quản lý dữ kiện gốc, bản sao hay kết quả tính?
2. Nó được xác nhận cho mục đích đang xét chưa?
3. Có cùng phạm vi đối tượng, thời điểm và phiên bản không?
4. Có giữ đủ dữ liệu để trả lời câu hỏi không?
5. Có cơ chế giải thích hoặc hiệu chỉnh khi dữ kiện bị nghi ngờ không?
6. Ai chịu trách nhiệm nội dung và ai cung cấp bằng chứng?
7. Khả năng truy xuất đã được xác minh hay chỉ được giả định?

Không chọn một nguồn chỉ vì truy vấn dễ, giao diện đẹp hoặc cập nhật gần nhất. Các yếu tố đó có thể giúp sử dụng nhưng không thay căn cứ nghiệp vụ.

### 6.3. Một nguồn chuẩn có thể không đủ cho mọi câu hỏi

Nguồn sự kiện có thể xác nhận nội dung sự kiện; I xác nhận bản tin đã nhận; T xác nhận kết quả đã tính. Muốn giải thích vì sao T khác nguồn cần ghép cả ba.

Một màn hình tổng hợp có thể có nhiều nguồn theo trường. Khi đối soát, phải biết nhãn nào lấy từ đâu. Không dùng một mốc “làm mới trang” để đại diện thời điểm của mọi dữ kiện.

### 6.4. Khi chưa thống nhất nguồn

Ghi rõ:

- Dữ kiện nào còn tranh chấp hoặc chưa xác nhận.
- Những nguồn đang có và giới hạn của từng nguồn.
- Câu hỏi cần người có trách nhiệm quyết định.
- Công việc nào có thể tiếp tục với dữ kiện đã biết.
- Kết luận nào chưa nên công bố.

Không lấy biểu quyết kỹ thuật hoặc một phép so sánh số dòng để tự tạo thẩm quyền. Có thể kiểm tra đường truyền và nghĩa dữ liệu trong khi chờ nguồn được xác nhận, nhưng phải giới hạn kết luận tương ứng.

## 7. Ca chính: sự kiện API giao hàng

### 7.1. Dữ kiện bắt buộc của tình huống

- Sự kiện có thể **đến sai thứ tự**.
- Có thể **gửi trùng**.
- Có thể **thất lạc**.
- Đối soát theo **mã vận đơn + mã sự kiện**.

Chưa có danh sách trạng thái, thứ tự nghiệp vụ, nguồn truy vấn lại, khả năng cung cấp toàn bộ lịch sử, SLA hoặc quyền hiệu chỉnh. Không tự bổ sung những điều đó.

### 7.2. Ghi đúng vai trò theo từng chặng

Dùng các vai trò S, I và T trong sơ đồ giả lập:

| Chặng | Bên gửi trực tiếp | Bên nhận | Nguồn nội dung | Bằng chứng cần phân biệt |
|---|---|---|---|---|
| G01 | S | I | Nguồn sự kiện trong phạm vi được xác nhận | S đã gửi; I đã nhận; nội dung có cùng nghĩa không |
| G02 | I | T | Có thể bắt nguồn từ S, có chuyển đổi tại I | I đã chuyển; T đã nhận/tiêu thụ; phiên bản ánh xạ |
| G03 nếu có | Bên được xác nhận cung cấp dữ kiện đối chiếu | R | Theo từng trường và phạm vi phản hồi | Tập đối chiếu bao phủ gì, tại mốc nào |

G03 là khả năng cần làm rõ, không khẳng định luôn có. Với G02, I là bên gửi trực tiếp nhưng không tự là nguồn xác nhận sự kiện gốc. I lại là nguồn bằng chứng về phép ánh xạ và thao tác của chính nó.

### 7.3. Hợp đồng dữ liệu rút gọn

| Dữ kiện | Nghĩa cần giữ | Câu hỏi kiểm chứng |
|---|---|---|
| Mã vận đơn | Thành phần nhận diện vận đơn theo phạm vi tích hợp | Có bị cắt, đổi kiểu hoặc ánh xạ sai không? |
| Mã sự kiện | Thành phần thứ hai của khóa đối soát | Có bị gộp chỉ vì cùng mã ở vận đơn khác không? |
| Nội dung sự kiện | Dữ kiện nguồn cung cấp | Ánh xạ có giữ nghĩa và phiên bản không? |
| Mốc sự kiện nếu có | Thời điểm nghiệp vụ theo định nghĩa cần xác nhận | Không tự coi là thời điểm nhận |
| Mốc tiếp nhận | Quan sát tại từng bên nhận | Có đúng chặng và quy ước không? |
| Kết quả xử lý | Bước nào đã hoàn tất hoặc còn chờ | Có bị gộp ACK với cập nhật trạng thái không? |

Nếu định danh có ký tự đặc biệt, chữ/số hoặc số 0 đầu, cách biểu diễn phải được thống nhất. Không tự chuyển thành số hoặc chuẩn hóa làm đổi mã. Đây là câu hỏi thiết kế khi dữ liệu thực tế yêu cầu, chưa phải mô tả định dạng của một hãng vận chuyển.

### 7.4. Truy vết theo đối tượng nghiệp vụ và lần trao đổi

Cặp mã vận đơn + mã sự kiện là khóa đối soát trong bài. Một lần truyền có thể còn có mã theo dõi kỹ thuật nếu hệ thống thực tế cung cấp; nó giúp ghép log theo chặng nhưng không tự thay khóa nghiệp vụ.

Cần phân biệt:

- Một sự kiện nghiệp vụ.
- Nhiều lần truyền của cùng sự kiện.
- Nhiều bước xử lý sau tiếp nhận.
- Kết quả trạng thái được tính từ tập sự kiện.

Nếu dùng mỗi mã lần gọi để đếm sự kiện, gửi lại có thể bị đếm mới. Nếu chỉ dùng khóa sự kiện để xem log, có thể không phân biệt được các lần truyền cần chẩn đoán. Hai loại nhận diện phục vụ hai câu hỏi.

## 8. Tập dữ liệu để kiểm chứng nguồn và đường truyền

### 8.1. Giả định bổ sung được nêu rõ

Để tự giải bài, **giả định học tập** rằng tại mốc chốt C, một nguồn đối chiếu đã được xác nhận bao phủ đầy đủ **riêng vận đơn VD-10**, gồm ba cặp khóa:

| Mã vận đơn | Mã sự kiện | Nội dung ký hiệu |
|---|---|---|
| VD-10 | EV-A | X-A |
| VD-10 | EV-B | X-B |
| VD-10 | EV-C | X-C |

Tên EV-A/B/C là nhãn nhận diện, không xác định thứ tự nghiệp vụ hay trạng thái giao hàng.

I quan sát các lần nhận sau:

| Thứ tự nhận | Mã vận đơn | Mã sự kiện | Nội dung |
|---:|---|---|---|
| 1 | VD-10 | EV-B | X-B |
| 2 | VD-10 | EV-A | X-A |
| 3 | VD-10 | EV-B | X-B |
| 4 | VD-20 | EV-A | Y-A |

Giả định về tập nguồn dùng để có căn cứ đối soát trong bài. Trong thực tế phải xác minh khả năng bao phủ và mốc nguồn, không tự cho mọi phản hồi là toàn bộ lịch sử.

### 8.2. Kết luận có căn cứ

- I có **4 lần nhận**.
- Toàn tập I có **3 cặp khóa duy nhất**.
- Riêng VD-10, I nhận 3 lần nhưng chỉ có **2 cặp duy nhất**.
- VD-10/EV-B được gửi lặp cùng nội dung.
- VD-10/EV-C không có trong tập I so với tập nguồn xác nhận tại C.
- VD-20/EV-A khác VD-10/EV-A vì mã vận đơn khác.
- Chưa thể chọn trạng thái nghiệp vụ cuối từ thứ tự nhận.

Nguồn đối chiếu chỉ bao phủ VD-10, nên không đủ căn cứ nói VD-20 là dữ liệu thừa hoặc sai. “Chỉ có ở một bên” cần được diễn giải trong đúng phạm vi.

### 8.3. Những điều chưa thể kết luận

Từ tập I, chưa biết T đã nhận và dùng bao nhiêu sự kiện. Cần bằng chứng chặng G02 và kết quả T.

Từ việc thiếu EV-C trong I, chưa xác định điểm thất lạc: S chưa gửi, đường truyền chưa tới, I từ chối/lọc hoặc bằng chứng nhận chưa đầy đủ đều cần kiểm tra. Trong bối cảnh thật chưa xác nhận tập nguồn, kết luận còn phải yếu hơn: “chưa thấy trong tập nhận được quan sát”.

Không kết luận “đã giao hàng”, “chưa giao hàng” hoặc “trạng thái cuối là EV-A” vì dữ kiện chưa có nghĩa trạng thái và quy tắc xác định.

### 8.4. Cùng khóa nhưng nội dung khác

Nếu I nhận thêm **VD-10/EV-B/X-B2**, đây là xung đột cùng khóa theo dữ kiện hiện có. Không tự bỏ như lặp bình thường hoặc cho bản nhận sau ghi đè.

Cần xác nhận nguồn có cơ chế hiệu chỉnh cùng mã không, nội dung thay do nguồn hay ánh xạ, và phiên bản/bằng chứng nào quyết định. Bài chưa có câu trả lời, nên giữ trạng thái cần xác minh.

## 9. Bằng chứng nào đủ cho từng kết luận?

### 9.1. Chọn bằng chứng theo câu hỏi

| Kết luận muốn đưa ra | Bằng chứng phù hợp cần tìm | Bằng chứng riêng lẻ chưa đủ |
|---|---|---|
| S đã gửi đúng dữ kiện | Bản tin/ghi nhận gửi gắn đúng đối tượng, nội dung và chặng | Tổng số lần gọi toàn hệ thống |
| I đã nhận | Ghi nhận tại I cho đúng cặp khóa/lần trao đổi | Log S báo đã gửi |
| Dữ liệu giữ nguyên nghĩa qua I | Đầu vào, quy tắc ánh xạ/phiên bản và đầu ra | Hai bản tin cùng tên trường |
| T đã tiêu thụ | Ghi nhận xử lý tại T hoặc bằng chứng kết quả theo hợp đồng | I đã chuyển thành công |
| Kết quả dẫn xuất đúng | Tập căn cứ, quy tắc/phiên bản và kết quả kiểm chứng | Màn hình hiện một trạng thái hợp lý |
| Tập dữ liệu đầy đủ trong phạm vi | Nguồn đối chiếu có căn cứ bao phủ và so sánh cùng mốc/phạm vi | Hai bên có cùng số dòng |
| Không tạo tác động lặp | Bằng chứng đầu vào lặp và kết quả nghiệp vụ không bị nhân lên | Giao diện chặn bấm đôi |
| Một nguồn được dùng làm chuẩn | Quyết định/căn cứ về dữ kiện, phạm vi và trách nhiệm | Nguồn dễ truy vấn nhất |

Không phải kết luận nào cũng cần mọi loại log hoặc truy vấn. Chọn đúng bằng chứng để trả lời câu hỏi, giữ giới hạn nếu chưa có.

### 9.2. Bằng chứng có phạm vi và phiên bản

Ghi nhận kiểm chứng nên cho biết:

- Luồng và chặng đang kiểm tra.
- Bộ phiên bản/hợp đồng và môi trường.
- Đối tượng, tập dữ liệu và mốc quan sát.
- Dữ kiện đầu vào.
- Mong đợi theo nguồn.
- Kết quả thực tế và nguồn bằng chứng.
- Phần mô phỏng hoặc chưa xác minh.
- Sai lệch và việc tiếp theo.

Một bài kiểm thử qua ở môi trường thử chưa tự chứng minh môi trường vận hành cùng cấu hình. Một phản hồi mẫu chưa chứng minh khả năng trả dữ kiện thật. Cần kết luận tương xứng với bằng chứng.

### 9.3. Giữ đường truy vết về nhu cầu

IREB mô tả truy vết yêu cầu gồm quan hệ về nguồn, tới thiết kế/triển khai/kiểm thử và tới các phụ thuộc. Trong tích hợp, các liên hệ này giúp biết vì sao một trường được truyền, ai dùng nó và ca nào kiểm chứng kết quả cần có. [IREB — CPRE Glossary, Traceability](https://cpre.ireb.org/en/downloads-and-resources/glossary)

Một trường có trong schema nhưng không biết phục vụ mục đích nào dễ bị sao chép mà không có trách nhiệm rõ. Một yêu cầu nghiệp vụ không nối được tới luồng nào có thể bị bỏ sót khi triển khai.

Không cần mọi quan hệ nằm trong một bảng thủ công. Cần có khả năng tìm lại và nhận diện đúng phiên bản.

### 9.4. So nội dung sau khi đã thống nhất cách biểu diễn

Hai dữ kiện có thể khác chuỗi nhưng cùng nghĩa sau phép chuyển đổi được xác nhận; cũng có thể cùng chuỗi mà khác đơn vị hoặc phạm vi.

Khi đối chiếu, cần biết quy tắc chuẩn hóa/ánh xạ. Không tự cắt mã, làm tròn số hoặc gộp trạng thái chỉ để tăng số bản ghi khớp.

Nếu dùng SQL hoặc công cụ so tập, kiểm tra khóa ghép, điều kiện lọc, mốc dữ liệu và cách xử lý trùng. Truy vấn chạy được không tự chọn nguồn có thẩm quyền hoặc chứng minh dữ liệu đầy đủ.

## 10. Kiểm chứng bằng kịch bản đầu cuối có phạm vi

### 10.1. Đi từ dữ kiện tới mục đích sử dụng

Một kịch bản có thể theo dõi:

1. Nguồn tạo/cung cấp dữ kiện trong phạm vi đã xác nhận.
2. Bên gửi tạo thông điệp theo hợp đồng.
3. Các bên nhận trực tiếp tiếp nhận và kiểm tra.
4. Chuyển đổi hoặc truyền tiếp nếu có.
5. Bên dùng sử dụng đúng loại dữ kiện.
6. Kết quả thực tế được đối chiếu với nguồn/quy tắc phù hợp.

Kết quả cuối cần ghi rõ. Kịch bản kết thúc ở T nhận bản tin không tự bao phủ việc người dùng thấy thông tin hoặc nghiệp vụ hoàn tất.

### 10.2. Các ca quan trọng trong tình huống giao hàng

| Ca | Điều cần kiểm chứng |
|---|---|
| Nhận một sự kiện theo hợp đồng | Nhận diện được bên gửi/nhận và dữ kiện đúng nghĩa |
| Nhận lại cùng khóa, cùng nội dung | Phân biệt truyền lặp với sự kiện mới |
| Cùng mã sự kiện, khác vận đơn | Không gộp sai khóa |
| Nhận khác thứ tự | Không lấy thứ tự tiếp nhận làm thứ tự nghiệp vụ ngoài căn cứ |
| Thiếu so nguồn đã xác nhận | Phát hiện trong đúng phạm vi, không tự gán nguyên nhân |
| Cùng khóa, khác nội dung | Giữ xung đột để xác minh theo hợp đồng |
| Đã nhận ở I, chưa có ở T | Xem đúng chặng G02, không dùng bằng chứng G01 để kết luận |
| Chưa có nguồn đủ bao phủ | Giữ giới hạn, không tuyên bố toàn bộ dữ liệu đã đủ |
| Ánh xạ/phiên bản thay đổi | Biết dữ kiện và kết quả nào cần kiểm tra lại |
| Mất phản hồi | Phân biệt kết quả chưa biết với chưa thực hiện |

Bài không cho phép tác động lên hệ thống thật để tạo lỗi. Kịch bản có thể dùng dữ liệu và môi trường phù hợp; cách kiểm chứng phải nằm trong phạm vi được tổ chức cho phép.

### 10.3. Truyền lặp cần nhìn cả tác động phía sau

I có thể nhận biết bản tin trùng nhưng T vẫn tạo tác động mới nếu nhận lại qua một đường khác hoặc không cùng hợp đồng. Vì vậy, cần biết kiểm soát nằm ở đâu và kết quả nào phải được bảo toàn.

Không dùng cụm “chỉ một lần” để che điều chưa được chứng minh. Hãy mô tả cụ thể đầu vào có thể lặp, định danh nào được dùng và tác động nghiệp vụ cần không bị nhân lên.

### 10.4. Khi kiểm chứng phát hiện lệch

Ghi đúng:

- Chặng và đối tượng.
- Mong đợi có nguồn.
- Quan sát cụ thể.
- Bằng chứng đã đủ và chưa đủ.
- Bên cần cung cấp dữ kiện hoặc xác nhận.
- Phạm vi ảnh hưởng tới kết luận.

Ví dụ: “T chưa có bằng chứng tiêu thụ VD-10/EV-C” khác “S không phát EV-C”. Câu thứ hai cần nguồn và bằng chứng khác. Việc nhận vấn đề không cần đợi quy được nguyên nhân, nhưng kết luận nguyên nhân phải có căn cứ.

## 11. Trách nhiệm giữa hệ thống và nhóm phụ trách

### 11.1. Hệ thống thực thi, nhóm chịu trách nhiệm

Cần có người/nhóm tương ứng cho:

- Xác nhận nghĩa và nguồn của dữ kiện.
- Quản lý hợp đồng và phiên bản luồng.
- Cung cấp bằng chứng gửi/nhận/xử lý.
- Quản lý ánh xạ và logic dẫn xuất.
- Tiếp nhận câu hỏi đối soát.
- Quyết định và thực hiện hiệu chỉnh trong phạm vi quyền.
- Kiểm chứng lại kết quả.

Không chỉ ghi “hệ thống A chịu trách nhiệm” khi thực tế cần ai đó trả lời câu hỏi hoặc xác nhận quy tắc. Bảng phân vai phải nối tới trách nhiệm thực tế; bài không tự gán chức danh hoặc thẩm quyền.

### 11.2. Phân biệt khả năng đọc với quyền sửa

Người kiểm chứng có thể được cung cấp dữ liệu đọc hoặc bằng chứng để đối chiếu. Điều đó không tự cho phép sửa nguồn, chạy lại hàng loạt hoặc tạo giao dịch.

Nếu phát hiện sai, cần phân loại và chuyển theo cơ chế thực tế. Một bản sao lệch có thể cần cập nhật bản sao; dữ kiện nguồn sai có thể cần chủ nguồn xác nhận; kết quả dẫn xuất sai có thể cần xem logic. Không dùng cùng một biện pháp cho mọi chênh lệch.

### 11.3. Bàn giao nguồn và luồng

Sau bàn giao, cần giữ:

- Danh mục gửi–nhận và các bên trung gian.
- Ma trận nguồn theo dữ kiện.
- Hợp đồng/ánh xạ và phiên bản.
- Cách tra bằng chứng theo đối tượng và chặng.
- Tình huống đã kiểm chứng và giới hạn.
- Câu hỏi/sai lệch còn mở.
- Đầu mối tiếp nhận khi có thay đổi.

Không tự đặt thời hạn giữ log hoặc dữ liệu. Nhu cầu bằng chứng và chính sách lưu giữ/quyền truy cập phải được xác nhận trong bối cảnh.

## 12. Ca hoàn tiền độc lập: bên truyền không phải khoản nghiệp vụ

Dữ kiện giả lập riêng:

- Đơn hàng **900.000 đồng**.
- Hai khoản hoàn **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai gửi trùng.

Kết quả đúng là hoàn duy nhất **500.000 đồng**, còn **400.000 đồng**. Lần truyền lại không tạo khoản thứ ba.

Cần xác định:

| Câu hỏi | Vì sao cần |
|---|---|
| Hệ thống nào yêu cầu hoàn? | Biết nguồn ý định và bên gửi từng luồng |
| Hệ thống nào ghi nhận/thực hiện kết quả? | Chọn bằng chứng nghiệp vụ thực tế |
| Bên trung gian nào chỉ tiếp nhận/chuyển tiếp? | Không lấy số dòng truyền làm số khoản |
| Nguồn nào dùng để đối soát tổng hoàn? | Phân biệt yêu cầu, kết quả thực hiện và bản sao báo cáo |
| Cơ chế nhận diện mới/lặp là gì? | Không tạo thêm tác động do gửi lại |
| Phản hồi xác nhận bước nào? | Tránh mất phản hồi bị hiểu chắc chắn chưa thực hiện |

Các vai trò chưa được đề bài gán cho ứng dụng cụ thể. Cơ chế khóa của hoàn tiền cũng chưa được cho; không tự dùng mã vận đơn + mã sự kiện của giao hàng.

Nếu bên gửi ghi ba lần gửi còn hệ thống nghiệp vụ có hai khoản, chưa thể kết luận thiếu. Trước hết phải kiểm tra đối tượng được đếm và quan hệ nguồn.

## 13. Ca phê duyệt chi phí độc lập: nguồn quy tắc khác nguồn phân công

### 13.1. Dữ kiện được cho

1. Kiểm tra tiền là **số nguyên dương trước tiên**.
2. Nếu hợp lệ nhưng phiếu thiếu chứng từ, **trả bổ sung trước chọn cấp**.
3. Phiếu hợp lệ, đủ chứng từ:
   - Trưởng bộ phận duyệt dưới **20.000.000 đồng**.
   - Giám đốc duyệt từ **20.000.000 đồng**, gồm bằng ngưỡng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, nguồn xác nhận đầy đủ, ánh xạ người nhận, SLA, mục tiêu, lịch hiệu lực hoặc quyền đổi quy tắc.

### 13.2. Các nguồn cần phân biệt

- Nguồn quy tắc xác định cấp **đúng**.
- Nguồn xác nhận tiền/chứng từ cung cấp điều kiện.
- Thành phần tính cấp tạo **kết luận**.
- Nguồn phân công ghi cấp **thực tế được giao**.
- Nguồn sự kiện ghi thời điểm phân công và bắt đầu xử lý.

Các chức năng có thể nằm cùng một ứng dụng hoặc nhiều ứng dụng. Không tự mặc định một kiến trúc; cần giữ nghĩa riêng dù nằm cùng nơi.

Với phiếu đúng 20 triệu đủ chứng từ, cấp đúng là giám đốc. Nếu một bảng tính trả giám đốc nhưng hệ thống giao trưởng bộ phận, kết luận logic đúng chưa chứng minh hành động đúng. Nếu thiếu chứng từ mà đã chọn cấp, vấn đề là điều kiện định tuyến, không chỉ ngưỡng.

### 13.3. Nguồn cho tỷ lệ sai cấp lần đầu

Định nghĩa dùng trong bài:

- **Mẫu số:** phiếu tiền nguyên dương, chứng từ đã xác nhận đầy đủ và cấp giao đầu thực tế đã xác minh.
- **Tử số:** các phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo quy tắc.
- Giữ lỗi đầu dù sau đó sửa.
- Tiền không hợp lệ hoặc thiếu chứng từ nhưng đã chọn cấp báo riêng là vi phạm điều kiện định tuyến.
- Mẫu số bằng 0 không phải 0% sai.

Cần cả căn cứ cấp đúng và bằng chứng cấp giao đầu; không lấy cấp hiện tại hoặc kết quả đề xuất thay một trong hai.

### 13.4. Nguồn cho thời gian chờ

**Chờ hoàn tất = lúc người nhận lần đầu bắt đầu xử lý − lúc phân công lần đầu.**

- Hai mốc đã xác minh: tính chờ hoàn tất.
- Xác nhận chưa bắt đầu tại mốc chốt, có mốc giao: báo tuổi chờ đang mở.
- Chưa xác minh tình trạng: báo chưa xác định, không gán 0 và không tự coi đang mở.

Người nhận sai cấp bắt đầu vẫn là mốc người nhận đầu. Ví dụ giao đầu 09:00, sai cấp bắt đầu 09:04, giao lại 09:10, đúng cấp bắt đầu 09:18: chờ người nhận đầu **4 phút**; từ giao đầu tới đúng cấp bắt đầu **18 phút**; từ giao lại tới đúng cấp bắt đầu **8 phút**. Các phép đo có nghĩa riêng, không thay cho nhau.

Không có SLA hoặc bằng chứng phê duyệt cuối để suy đạt SLA hay đã duyệt xong. Mở màn hình hoặc bấm nút cũng chưa tự là mốc bắt đầu xử lý nếu nguồn chưa xác nhận.

## 14. Hai bài lựa chọn dùng nguồn riêng

- Fit-Gap so sánh **hai phương án CRM**.
- Lựa chọn nhà cung cấp dùng **ba hồ sơ độc lập**, loại bên **chưa chứng minh đủ điều kiện trước khi chấm điểm**.

Nếu một ứng dụng truyền điểm đánh giá sang ứng dụng tổng hợp, cần biết điểm thuộc bộ hồ sơ nào, theo tiêu chí/phiên bản nào và bằng chứng điều kiện từ đâu. Bên gửi điểm không tự được quyền cho một hồ sơ chưa đủ vào vòng chấm.

Không dùng ba hồ sơ nhà cung cấp như ba CRM, không lấy điểm giá để bù điều kiện bắt buộc và không dùng dữ kiện tiền của các ca khác để tự tạo tiêu chí. Bài chưa cho chức năng CRM thật hoặc nội dung điều kiện cụ thể; cần giữ câu hỏi nguồn.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Gán cả hệ thống chỉ là gửi hoặc nhận | Không rõ hướng của phản hồi/callback | Xác định vai trò theo từng luồng |
| Bên gửi trực tiếp được coi là nguồn nghiệp vụ | Cổng chuyển tiếp trở thành nguồn quyết định ngoài ý muốn | Giữ nguồn ban đầu và bước chuyển đổi |
| Bên nhận được coi là chủ mọi dữ liệu | Sửa bản sao hoặc nguồn sai quyền | Phân biệt quyền sử dụng và quyền xác nhận/sửa |
| Một hệ thống luôn đúng mọi trường | Bỏ nghĩa riêng của dữ kiện và kết quả dẫn xuất | Lập ma trận theo trường/mục đích |
| Nguồn chuẩn không có phạm vi | Áp căn cứ ra ngoài đối tượng được xác nhận | Ghi phạm vi, thời điểm và phiên bản |
| ACK được hiểu là hoàn tất nghiệp vụ | Bỏ bước phía sau chưa chạy | Ghi phản hồi xác nhận bước nào |
| Hai bên cùng số dòng là coi khớp | Thiếu có thể bù với trùng | So tập khóa, nội dung và điều kiện |
| Chỉ dùng mã sự kiện | Gộp hai vận đơn khác nhau | Dùng mã vận đơn + mã sự kiện |
| Nhận cuối là nghiệp vụ cuối | Sai khi sự kiện đến muộn | Dùng quy tắc trạng thái có nguồn |
| Không thấy là không xảy ra | Bỏ khả năng thất lạc hoặc thiếu quan sát | Xác minh nguồn và giữ giới hạn |
| Cùng khóa khác nội dung bị bỏ như lặp | Mất xung đột hoặc hiệu chỉnh | Làm rõ hợp đồng trước khi chọn bản |
| Nguồn “mới nhất” thay mọi lịch sử | Tái dựng sai giao dịch cũ | Giữ căn cứ phiên bản/mốc phù hợp |
| Truy vấn dễ nhất là nguồn chuẩn | Thuận tiện thay căn cứ nghiệp vụ | Chọn theo trách nhiệm và bằng chứng |
| Cả luồng thành công từ một chặng | Bỏ sót điểm chuyển tiếp | Kiểm chứng từng kết luận và phạm vi đầu cuối |

## 16. Bài tập tự thực hành

Các tình huống đều giả lập. Không tự thêm khả năng truy vấn lại, SLA, quyền hiệu chỉnh hoặc thứ tự trạng thái ngoài dữ kiện.

### Bài 1. Điền vai trò theo luồng

Kiến trúc giả lập:

- S tạo/cung cấp sự kiện trong phạm vi cần xác nhận.
- I nhận bản tin từ S, ánh xạ rồi chuyển cho T.
- T dùng dữ kiện để cung cấp thông tin theo dõi.
- T cũng có thể gửi yêu cầu hỏi dữ kiện tới S trong một luồng truy vấn giả lập; S phản hồi.

Yêu cầu:

1. Liệt kê bên gửi và bên nhận cho các chặng sự kiện.
2. Liệt kê bên gửi/nhận yêu cầu và phản hồi truy vấn.
3. Giải thích vì sao I là bên gửi trực tiếp cho T nhưng chưa tự là nguồn xác nhận sự kiện.
4. Nêu hai dữ kiện mà I có thể là nguồn quan sát.
5. Nêu một khả năng của S còn cần xác minh trước khi áp dụng kiến trúc vào thực tế.

### Bài 2. Chọn nguồn cho từng câu hỏi

Có các nguồn giả lập:

- S cung cấp nội dung sự kiện theo phạm vi nghiệp vụ được xác nhận.
- I giữ bằng chứng nhận.
- T giữ tập dữ kiện đã tiêu thụ và kết quả tính theo quy tắc.
- Giao diện U đọc một bản sao từ T.

Hãy nêu nguồn/bằng chứng cần dùng cho:

- Sự kiện có nội dung gì.
- I đã nhận hay chưa.
- T đã dùng dữ kiện nào.
- Vì sao trạng thái hiển thị khác nội dung sự kiện.
- U hiển thị giá trị từ thời điểm nào.

Giải thích vì sao không thể chọn U làm nguồn cho tất cả chỉ vì đó là nơi người dùng nhìn thấy.

### Bài 3. Đối soát tập giao hàng

Nguồn được giả định đã xác nhận đầy đủ tại C **cho riêng VD-10**:

- VD-10/EV-A/X-A.
- VD-10/EV-B/X-B.
- VD-10/EV-C/X-C.

I nhận theo thứ tự:

1. VD-10/EV-B/X-B.
2. VD-10/EV-A/X-A.
3. VD-10/EV-B/X-B.
4. VD-20/EV-A/Y-A.

Yêu cầu:

1. Đếm lần nhận và cặp khóa duy nhất toàn tập.
2. Đối chiếu riêng VD-10.
3. Nêu có thể kết luận VD-20 là dư/sai không.
4. Nêu có thể kết luận trạng thái nghiệp vụ cuối không.
5. Nêu bằng chứng cần thêm để biết T đã tiêu thụ EV-C hay chưa.
6. Nếu nhận thêm VD-10/EV-B/X-B2, cần phân loại và hỏi gì?

### Bài 4. Kết luận vượt bằng chứng

Một báo cáo ghi:

> S báo gửi thành công. I có log nhận một sự kiện. Vì thế toàn bộ tích hợp đã đúng, dữ liệu T đầy đủ và trạng thái cuối chính xác.

Hãy:

- Chỉ ra các kết luận chưa được bằng chứng hỗ trợ.
- Viết lại kết luận giới hạn đúng.
- Nêu ba loại bằng chứng bổ sung có thể cần.
- Nêu vì sao số dòng bằng nhau vẫn chưa đủ.

### Bài 5. Hoàn tiền độc lập

Đơn hàng 900.000 đồng có hai khoản hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Bên tiếp nhận giữ ba dòng truyền, hệ thống nghiệp vụ giữ hai khoản và tổng 500.000 đồng. Một người muốn “đồng bộ đủ ba khoản”.

Yêu cầu:

1. Nêu kết quả đúng.
2. Phân biệt đối tượng hai bên đang đếm.
3. Nêu những nguồn và luồng cần xác định.
4. Giải thích vì sao chưa được tạo thêm khoản 200.000.
5. Nêu dữ kiện kỹ thuật chưa được cung cấp.

### Bài 6. Nguồn cho phép đo phê duyệt độc lập

Dùng quy tắc phê duyệt trong bài. Dữ liệu giả lập:

- Có 5 phiếu tiền nguyên dương, đủ chứng từ đã xác nhận và cấp giao đầu thực tế đã xác minh.
- Hai phiếu trong nhóm sai lần đầu; một trong hai đã chuyển đúng sau đó.
- Một phiếu khác thiếu chứng từ nhưng đã chọn cấp.
- Trong nhóm 5 phiếu, ba phiếu có chờ hoàn tất 4, 7 và 10 phút; một phiếu xác nhận chưa bắt đầu có tuổi chờ 20 phút tại C; một phiếu chưa xác minh tình trạng bắt đầu.

Hãy tính tỷ lệ sai cấp lần đầu và trung bình chờ hoàn tất, nêu các nhóm báo riêng và nguồn cần cho từng thành phần. Nêu điều chưa đủ dữ kiện để kết luận.

### Bài 7. Ma trận nguồn chưa thống nhất

Một nhóm ghi “hệ thống gửi điểm là nguồn chuẩn”, nhưng dữ liệu có hai bài:

- Fit-Gap với hai CRM.
- Nhà cung cấp với ba hồ sơ độc lập; một hồ sơ chưa chứng minh đủ điều kiện vẫn có điểm.

Hãy nêu những phạm vi/nguồn cần phân biệt và quy tắc được cho phải giữ. Giải thích vì sao một điểm đã được truyền không tự chứng minh hồ sơ được phép chấm.

## 17. Gợi ý tự đối chiếu

### Bài 1

Các chặng sự kiện: S gửi/I nhận; I gửi/T nhận. Luồng truy vấn: T gửi yêu cầu/S nhận; S gửi phản hồi/T nhận.

I là bên gửi trực tiếp của chặng sau, nhưng nội dung sự kiện có thể bắt nguồn từ S. I có thể cung cấp bằng chứng **lúc nó nhận** và **kết quả/phiên bản ánh xạ do nó thực hiện**. Điều đó không tự cho I quyền xác nhận sự kiện nghiệp vụ hay quy tắc trạng thái.

Khả năng cần xác minh có thể là S có cung cấp truy vấn lại không, phạm vi dữ kiện, tính đầy đủ, nghĩa phản hồi hoặc cơ chế hiệu chỉnh. Kiến trúc giả lập không thay bằng chứng của hệ thống thật.

### Bài 2

| Câu hỏi | Căn cứ phù hợp |
|---|---|
| Nội dung sự kiện | S theo phạm vi đã xác nhận, cùng dữ kiện thực tế được truyền |
| I đã nhận chưa | Bằng chứng tại I cho đúng đối tượng/chặng |
| T đã dùng gì | Bằng chứng tiêu thụ và tập đầu vào của T |
| Trạng thái vì sao khác | Dữ kiện nguồn/đã nhận/đã dùng, quy tắc và phiên bản tính tại T |
| U hiển thị mốc nào | Nguồn đọc, bản sao và cơ chế cập nhật của U trong phạm vi |

U giúp quan sát kết quả người dùng nhìn thấy. Nó chưa tự chứng minh nguồn sự kiện, bước tiếp nhận hay tập dữ liệu đã dùng. Một màn hình có thể đọc bản sao chưa cập nhật hoặc một giá trị dẫn xuất.

### Bài 3

- I có **4 lần nhận**, **3 cặp khóa duy nhất** toàn tập.
- Riêng VD-10 có **2 cặp duy nhất**, EV-B truyền lặp, EV-C thiếu trong tập I so với nguồn xác nhận tại C.
- VD-20 khác phạm vi nguồn, chưa đủ căn cứ gọi dư/sai.
- Thứ tự nhận và nhãn A/B/C chưa cho biết thứ tự nghiệp vụ; không xác định trạng thái cuối.
- Muốn biết T tiêu thụ EV-C cần bằng chứng G02 và dữ kiện xử lý tại T theo khóa/phạm vi. Tập I riêng lẻ chưa trả lời đầy đủ câu hỏi đó.
- VD-10/EV-B/X-B2 là cùng khóa khác nội dung. Cần hỏi cơ chế hiệu chỉnh, nguồn thay đổi, ánh xạ và phiên bản/bằng chứng; không tự chọn bản nhận sau hoặc bỏ như lặp bình thường.

Kết luận thiếu dựa trên giả định nguồn đã xác nhận đầy đủ cho VD-10 tại C. Nếu thực tế không có căn cứ đó, phải nói giới hạn yếu hơn.

### Bài 4

Log gửi và một log nhận chỉ hỗ trợ những bước được nhận diện trong bằng chứng. Chúng chưa chứng minh toàn tập, các chặng sau, việc T tiêu thụ hay trạng thái dẫn xuất đúng.

Có thể viết:

> Có ghi nhận S gửi thành công và I nhận một sự kiện trong phạm vi log đã xem. Cần ghép đúng khóa/nội dung/mốc để xác nhận chặng này; chưa đủ bằng chứng cho tính đầy đủ của T hoặc trạng thái cuối.

Bằng chứng bổ sung có thể gồm tập nguồn bao phủ cùng phạm vi, log/kết quả tiêu thụ tại T, quy tắc/phiên bản tính trạng thái và đối chiếu giao diện. Số dòng bằng nhau không bảo đảm cùng tập khóa hoặc cùng nội dung: một bản thiếu có thể bị che bởi một bản trùng.

### Bài 5

Tổng hoàn duy nhất **500.000 đồng**, còn **400.000 đồng**. Bên tiếp nhận đếm lần truyền; hệ thống nghiệp vụ đếm khoản hoàn duy nhất. Ba dòng truyền không tạo ba khoản.

Cần xác định nơi yêu cầu, nơi chuyển, nơi thực hiện/ghi nhận và nguồn đối soát kết quả. Chưa được tạo thêm 200.000 vì lần gửi thứ hai lặp lại cùng yêu cầu nghiệp vụ theo dữ kiện.

Cơ chế hoặc khóa kỹ thuật nhận diện trùng chưa được cho. Không tự dùng cặp mã giao hàng hoặc chỉ dựa vào hai khoản cùng số tiền để suy trùng trong mọi tình huống.

### Bài 6

- Sai cấp lần đầu: **2/5 × 100% = 40%**.
- Sửa đúng sau đó không xóa lỗi đầu.
- Phiếu thiếu chứng từ đã chọn cấp báo riêng là vi phạm điều kiện định tuyến.
- Trung bình chờ hoàn tất: **(4 + 7 + 10)/3 = 7 phút**.
- Báo riêng một phiếu đang mở tuổi chờ 20 phút và một phiếu chưa xác định.
- Không gán 0 hoặc tự xếp hồ sơ chưa xác minh vào đang mở.

Cần nguồn quy tắc để xác định cấp đúng; nguồn tiền/chứng từ cho điều kiện; bằng chứng phân công cho cấp giao đầu thực tế; sự kiện bắt đầu của người nhận đầu và mốc chốt/xác nhận chưa bắt đầu.

Trung bình chỉ mô tả ba khoảng chờ hoàn tất. Không có SLA, mục tiêu hoặc kết quả phê duyệt cuối để kết luận đạt SLA, đã duyệt xong hay thay đổi đã tạo lợi ích.

### Bài 7

Cần tách hai CRM trong Fit-Gap với ba hồ sơ nhà cung cấp. Trong từng bài, xác định nhu cầu/tiêu chí, phiên bản, nguồn bằng chứng, nơi ghi nhận kết quả và nơi tổng hợp.

Bên chưa chứng minh đủ điều kiện nhà cung cấp phải loại trước chấm theo dữ kiện. Có điểm hoặc truyền điểm thành công không tự chứng minh đủ điều kiện. Cần xem nguồn điều kiện và hành vi đưa hồ sơ vào vòng chấm, không lấy điểm cao bù điều kiện hoặc lấy kết quả CRM để giải thích.

## 18. Bảng kiểm trước khi chốt phạm vi kiểm chứng tích hợp

- Mục đích nghiệp vụ, điểm đầu/cuối và phần ngoài phạm vi đã rõ.
- Hướng gửi–nhận được xác định cho từng luồng và phản hồi.
- Bên trung gian được nhận diện, không bị gộp vào nguồn ban đầu.
- Mỗi dữ kiện có nghĩa, nguồn, phạm vi và thời điểm phù hợp.
- Nguồn được xác nhận làm căn cứ, không chỉ được đề nghị trong tài liệu.
- Bản sao và kết quả dẫn xuất khác với dữ kiện nguồn.
- Khóa đối tượng khác với nhận diện lần truyền khi cần.
- Ca giao hàng giữ mã vận đơn + mã sự kiện.
- Phản hồi kỹ thuật nói rõ bước nào được xác nhận.
- Bằng chứng đã gửi, đã nhận, đã dùng và kết quả nghiệp vụ được phân biệt.
- Tập đối chiếu cùng phạm vi/mốc; chưa đủ nguồn thì giữ giới hạn.
- Trùng, muộn, thiếu và cùng khóa khác nội dung có câu hỏi xử lý phù hợp.
- Kết luận có bộ phiên bản, môi trường và mức mô phỏng.
- Có nhóm chịu trách nhiệm nguồn/hợp đồng/bằng chứng sau bàn giao.
- Quyền đọc để kiểm chứng không bị coi là quyền sửa dữ liệu.
- Không tự đặt khả năng nguồn, SLA, thứ tự trạng thái hoặc thẩm quyền.

Xác định đúng gửi, nhận và nguồn chuẩn giúp phép kiểm chứng có mục tiêu: biết cần nhìn ở chặng nào, hỏi bên nào và dùng dữ kiện nào để kết luận. Khi bằng chứng chưa đủ, ghi đúng giới hạn giúp nhóm tiếp tục tìm nguyên nhân mà không tạo thêm sai lệch.

## Tài liệu tham khảo

- [Microsoft — Data Considerations for Microservices](https://learn.microsoft.com/en-us/azure/architecture/microservices/design/data-considerations): tham chiếu phân biệt nguồn, bản sao và yêu cầu nhất quán của dữ liệu phân tán.
- [IREB — CPRE Online Glossary, Traceability](https://cpre.ireb.org/en/downloads-and-resources/glossary): tham chiếu quan hệ giữa nguồn, yêu cầu, triển khai, kiểm thử và phụ thuộc.

Các hệ thống S/I/T/R/U, luồng, ma trận và tập dữ liệu mở rộng trong bài là giả lập. Trước khi dùng để kết luận về một tích hợp thật, cần thay bằng hợp đồng, trách nhiệm, phạm vi và bằng chứng đã được xác nhận.
