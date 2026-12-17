# Khảo sát cấu trúc tổ chức, sản phẩm, kênh và mô hình vận hành

Trước khi phân tích một yêu cầu, BA cần biết công việc đang nằm trong bối cảnh nào: đơn vị nào chịu trách nhiệm, sản phẩm hoặc dịch vụ nào được cung cấp, người sử dụng tiếp cận qua những kênh nào và các bộ phận phối hợp ra sao. Nếu chỉ đọc sơ đồ tổ chức, BA có thể bỏ sót người kiểm tra hồ sơ thực tế. Nếu chỉ xem màn hình, BA có thể không thấy thao tác qua email hoặc công việc đối soát ngoài hệ thống.

Trong chương **Bối cảnh kinh doanh** của module **BUSINESS_ANALYSIS**, khảo sát bốn góc nhìn này tạo đầu vào cho phân tích nhu cầu, BPMN, DMN, Fit–Gap, đặc tả và nghiệm thu. Nó cũng giúp xác định nguồn dữ liệu SQL, đầu mối nhà cung cấp, ranh giới trách nhiệm hệ thống và người sở hữu kết quả sau thay đổi.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt cấu trúc tổ chức, danh mục sản phẩm, kênh và mô hình vận hành.
- Chọn nguồn thông tin, người tham gia và tình huống quan sát phù hợp.
- Nối bốn góc nhìn để phát hiện điểm bàn giao, chồng lấn và phần chưa có chủ sở hữu.
- Ghi nhận hiện trạng bằng bằng chứng, tách khỏi giả định hoặc đề xuất tương lai.
- Tạo một bộ đầu ra khảo sát đủ rõ cho bước phân tích chi tiết.

## 2. Bốn góc nhìn cùng mô tả một bối cảnh

| Góc nhìn | Câu hỏi chính | Điều dễ bỏ sót |
|---|---|---|
| Cấu trúc tổ chức | Ai thuộc đơn vị nào, chịu trách nhiệm gì và được quyền quyết định gì? | Người kiêm nhiệm, công việc thực tế khác văn bản, quyền ủy quyền. |
| Sản phẩm hoặc dịch vụ | Tổ chức cung cấp điều gì, cho ai, với điều kiện và cam kết nào? | Biến thể, ngoại lệ, dịch vụ sau bán, khác biệt giữa người dùng và người mua. |
| Kênh | Người tham gia tìm hiểu, gửi yêu cầu, nhận kết quả hoặc được hỗ trợ qua đâu? | Chuyển giữa các kênh, dữ liệu nhập lại, kênh ngoài hệ thống. |
| Mô hình vận hành | Con người, quy trình, dữ liệu, hệ thống và đối tác phối hợp thế nào để cung cấp kết quả? | Điểm chờ, xử lý thủ công, trách nhiệm khi lỗi, cách đo và khôi phục. |

Không cần khảo sát toàn doanh nghiệp cho mọi thay đổi. BA xác định sản phẩm, nhóm đối tượng, đơn vị và đoạn quy trình thuộc phạm vi, rồi mở rộng khi phát hiện phụ thuộc có ảnh hưởng.

Một phát biểu phạm vi khởi đầu có thể là: “Khảo sát việc tiếp nhận và chọn cấp duyệt phiếu chi của các đơn vị trong phạm vi cải tiến, bao gồm các kênh đang được dùng, trách nhiệm kiểm tra và dữ liệu phục vụ đo.” Những đơn vị thực tế nào được bao gồm phải được người giao việc xác nhận, không suy từ một ví dụ.

## 3. Khảo sát cấu trúc tổ chức: đi từ sơ đồ đến trách nhiệm thật

### 3.1. Thu thập những gì?

Sơ đồ tổ chức giúp tìm các đơn vị và tuyến quản lý, nhưng chưa đủ để hiểu quyền quyết định. Với mỗi vai trò liên quan, nên ghi:

- Công việc thực hiện và đầu ra chịu trách nhiệm.
- Dữ liệu được tạo, cập nhật hoặc xác nhận.
- Quyết định được phép đưa ra và giới hạn của quyền đó.
- Các bên cung cấp đầu vào, nhận đầu ra và xử lý ngoại lệ.
- Người thay thế, căn cứ ủy quyền và điều kiện áp dụng nếu có.
- Lịch hoặc điều kiện tham gia có thể ảnh hưởng đến thời gian xử lý.

BA cần hỏi trên tình huống: “Khi hồ sơ thiếu một chứng từ, ai phát hiện, ai trả lại và ai xác nhận sau bổ sung?” Câu trả lời cụ thể thường hữu ích hơn mô tả “phòng tài chính kiểm soát hồ sơ”.

### 3.2. Phân biệt ba loại quyền

| Quyền cần làm rõ | Ví dụ |
|---|---|
| Quyền quản lý nhân sự hoặc đơn vị | Trưởng bộ phận phân công người trong nhóm. |
| Quyền nghiệp vụ trên giao dịch | Cấp có trách nhiệm duyệt phiếu theo quy tắc số tiền. |
| Quyền xác nhận hoặc thay đổi quy tắc | Người được tổ chức giao thẩm quyền ban hành hoặc sửa quy định. |

Ba quyền có thể do một người nắm nhưng không tự động trùng nhau. Trong dữ kiện phiếu chi, giám đốc duyệt từ 20 triệu đồng không đủ để suy ra người đó là người duy nhất xác nhận mọi yêu cầu phần mềm. BA phải kiểm tra cơ chế thẩm quyền riêng.

### 3.3. Đối chiếu chính thức và thực tế

Có thể xảy ra trường hợp hướng dẫn ghi một người thực hiện, nhưng công việc thực tế do người khác kiêm nhiệm. BA cần ghi cả hai nguồn, lý do nếu biết và ảnh hưởng đến phạm vi thay đổi. Không tự sửa hiện trạng theo văn bản hoặc lấy thao tác tạm thời làm quy tắc chính thức.

Một bảng trách nhiệm ngắn có thể gồm:

| Công việc | Theo tài liệu | Quan sát thực tế | Điều cần xác nhận |
|---|---|---|---|
| Kiểm tra đủ chứng từ | Vai trò được quy định trong tài liệu. | Người thực hiện và cách kiểm tra đã quan sát. | Có phù hợp phân công không, ai xác nhận kết quả? |
| Chọn cấp duyệt | Quy tắc hoặc chức năng được mô tả. | Cách chọn thực tế trên từng kênh. | Có bước gửi ngoài hệ thống hoặc chuyển lại không? |

Bảng là mẫu cách ghi; không có dữ kiện thì để thành câu hỏi, không tự điền tên người cho đủ ô.

## 4. Khảo sát sản phẩm và dịch vụ: hiểu điều được cung cấp

“Sản phẩm” trong khảo sát có thể là hàng hóa, dịch vụ hoặc gói kết hợp. BA cần chọn mức mô tả phù hợp với nhu cầu phân tích. Một dịch vụ hỗ trợ nội bộ có người dùng, đầu vào, kết quả và điều kiện thực hiện, nhưng chưa chắc có doanh thu riêng.

### 4.1. Lập một phiếu mô tả sản phẩm tối thiểu

| Nội dung | Câu hỏi khảo sát |
|---|---|
| Tên và phạm vi | Đây là sản phẩm nào, biến thể nào, thời điểm nào? |
| Đối tượng | Ai dùng, ai mua hoặc tài trợ, ai chịu ảnh hưởng? |
| Kết quả mong đợi | Người nhận muốn hoàn thành việc gì? |
| Thành phần cung cấp | Gồm những hàng hóa, dịch vụ hoặc hỗ trợ nào? |
| Điều kiện và cam kết | Điều kiện tiếp nhận, giới hạn, thời điểm và ngoại lệ là gì? |
| Chủ sở hữu | Ai xác nhận chính sách và ai vận hành? |
| Dữ liệu nhận diện | Dùng mã nào để phân biệt sản phẩm, giao dịch và biến thể? |
| Phụ thuộc | Cần đơn vị, đối tác, hệ thống hoặc dữ liệu nào? |

Không đồng nhất tên thương mại với quy tắc vận hành. Hai gói có tên khác nhau có thể dùng chung luồng; hai giao dịch cùng tên có thể có điều kiện khác theo thời điểm hoặc kênh. Cần kiểm tra bằng ví dụ và nguồn chính sách.

### 4.2. Tránh gọi mọi đối tượng là sản phẩm

Phiếu chi là một đối tượng nghiệp vụ trong quy trình nội bộ; mã vận đơn nhận diện lô giao; sự kiện API là thông tin về một diễn biến. Không cần gọi tất cả là sản phẩm để đưa vào khảo sát. Điều quan trọng là biết chúng phục vụ sản phẩm hoặc hoạt động nào và ai chịu trách nhiệm.

Tương tự, CRM là một hệ thống hỗ trợ quan hệ khách hàng trong bối cảnh bài Fit–Gap. Muốn so sánh hai phương án CRM, trước hết cần hiểu các sản phẩm, khách hàng, kênh và công việc mà hệ thống phải hỗ trợ.

## 5. Khảo sát kênh: theo dõi hành trình và chuyển tiếp

Kênh là phương tiện để các bên tìm hiểu, tương tác, gửi yêu cầu hoặc nhận kết quả. Một hành trình có thể đi qua nhiều kênh; mỗi lần chuyển kênh có thể làm mất thông tin hoặc tạo thêm công việc.

Ví dụ giả lập: người gửi nhận hướng dẫn qua trang nội bộ, lập phiếu trên ứng dụng, gửi bổ sung qua email rồi hỏi trạng thái bằng chat. Chỉ kiểm tra ứng dụng sẽ không thấy toàn bộ hành trình đó. Cần xác minh kênh nào đang được tổ chức cho phép dùng và kênh nào chỉ là cách xử lý tạm thời.

### 5.1. Ma trận kênh

| Nội dung | Điều cần ghi cho từng kênh |
|---|---|
| Mục đích | Tìm hiểu, tiếp nhận, xử lý, thông báo hay hỗ trợ? |
| Người sử dụng | Vai trò nào, có cần quyền truy cập gì? |
| Dữ liệu | Những thông tin nào được nhận và mã tham chiếu nào đi theo? |
| Điều kiện tiếp nhận | Quy tắc nào được kiểm tra, ở bước nào và bởi ai? |
| Hệ thống ghi nhận | Đâu là nguồn được dùng làm căn cứ theo dõi? |
| Chuyển tiếp | Chuyển sang ai hoặc kênh nào; dữ liệu có phải nhập lại không? |
| Ngoại lệ | Nếu thiếu, sai, gửi lại hoặc kênh gián đoạn thì làm gì? |
| Đo lường | Có dấu thời gian và trạng thái đủ để đánh giá không? |

API thường là giao diện tích hợp giữa các hệ thống. Nó có thể là một phần đường đi dữ liệu, không nhất thiết là kênh người dùng cuối trực tiếp thao tác. Trong bản khảo sát, nên phân biệt kênh tương tác của con người với giao diện trao đổi hệ thống, rồi nối chúng ở nơi liên quan.

### 5.2. Kiểm tra tính nhất quán giữa các kênh

Cùng một quy tắc nghiệp vụ có thể được kiểm tra bằng cách khác nhau trên từng kênh, nhưng phải cho kết quả phù hợp. Với phiếu chi, kênh nhập liệu hoặc quy trình thủ công không được bỏ qua điều kiện số tiền và chứng từ chỉ vì kênh khác đã có kiểm tra.

Cũng cần xác minh một yêu cầu chuyển từ kênh này sang kênh khác có giữ được cùng mã tham chiếu và lịch sử không. Không có mã đối chiếu, BA khó chứng minh một phiếu bị chậm ở đâu hoặc xác định thông báo đang nói về lần gửi nào.

## 6. Khảo sát mô hình vận hành: nối người, việc, dữ liệu và hệ thống

Trong bài học, mô hình vận hành là cách các thành phần phối hợp để cung cấp kết quả. Nó bao gồm nhiều hơn luồng bước; cần thấy cả trách nhiệm, dữ liệu, công cụ, đối tác và cách theo dõi.

Có thể lập bảng cho từng đoạn công việc:

| Thành phần | Câu hỏi |
|---|---|
| Điểm bắt đầu và đầu vào | Điều gì kích hoạt, dữ liệu nào phải có? |
| Người thực hiện và quyền | Ai làm, ai kiểm tra, ai được quyết định? |
| Quy tắc | Điều kiện nào quyết định bước tiếp theo? |
| Công cụ hoặc hệ thống | Thao tác ở đâu, có làm ngoài hệ thống không? |
| Đầu ra và bàn giao | Tạo kết quả gì, giao cho ai và bằng cách nào? |
| Ngoại lệ | Xử lý thiếu, sai, gửi lại, gián đoạn hoặc bất đồng thế nào? |
| Kiểm soát và bằng chứng | Lưu dấu vết nào để đối chiếu? |
| Chỉ số | Đo kết quả gì, cần mốc thời gian và đơn vị đếm nào? |

### 6.1. Ví dụ thứ tự kiểm tra phiếu chi

Dùng quy tắc giả lập bắt buộc:

```text
Nhận phiếu
   ↓
Kiểm tra số tiền là số nguyên dương, đơn vị đồng
   ├─ Không hợp lệ → Thông báo không hợp lệ; chưa chọn cấp duyệt
   └─ Hợp lệ
        ↓
      Kiểm tra chứng từ
        ├─ Thiếu → Trả lại bổ sung; chưa chọn cấp duyệt
        └─ Đủ
             ↓
           Chọn cấp theo số tiền
             ├─ Dưới 20.000.000 đồng → Trưởng bộ phận
             └─ Từ 20.000.000 đồng → Giám đốc
```

BA cần khảo sát ai thực hiện từng bước, bước nào hệ thống tự kiểm tra, bước nào cần người xác nhận và dữ liệu nào chứng minh kết quả. Dữ kiện đã cho chưa mô tả tiêu chí đủ chứng từ, người ủy quyền khi vắng mặt hoặc toàn bộ điều kiện phê duyệt chi. Không tự bổ sung các chính sách đó vào luồng.

### 6.2. Ví dụ bàn giao với đối tác giao hàng

Sự kiện API giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Khảo sát vận hành phải làm rõ:

- Mã vận đơn liên kết sự kiện với lô hàng như thế nào.
- Mã sự kiện nhận diện từng sự kiện và bản gửi lại ra sao.
- Bên nào sở hữu nghĩa trạng thái và quy tắc xử lý đến muộn.
- Nguồn nào cho biết các sự kiện kỳ vọng; điều kiện nào dùng để xác định thiếu.
- Ai theo dõi, yêu cầu gửi lại hoặc khôi phục và xác nhận dữ liệu sau xử lý.

Chỉ thấy “đối tác gửi API” trên sơ đồ chưa đủ để biết trách nhiệm khi dữ liệu sai. Cần cả đầu mối nghiệp vụ, chủ hệ thống và vận hành của những bên liên quan.

## 7. Thiết kế một đợt khảo sát có bằng chứng

### Bước 1: Xác định phạm vi và câu hỏi

Ghi rõ điều cần hiểu để phục vụ quyết định nào. Ví dụ: “Xác định các kênh nhận phiếu và nơi kiểm tra chứng từ để làm rõ yêu cầu định tuyến.” Phạm vi này cụ thể hơn “tìm hiểu quy trình công ty”.

### Bước 2: Chọn người và nguồn

Kết hợp tài liệu được phép dùng, phỏng vấn, quan sát thao tác, mẫu giao dịch và dữ liệu hệ thống trong phạm vi được giao. Nguồn chính thức cho biết quy định; quan sát cho biết cách thực hiện; dữ liệu giúp kiểm tra tần suất hoặc thời điểm khi đủ chất lượng.

Không một loại nguồn nào tự giải thích mọi thứ. Thiếu bản ghi có thể là thiếu ghi nhận, chưa chắc không có công việc. Một tình huống được kể lại chưa đủ đại diện cho mọi sản phẩm hoặc kênh.

### Bước 3: Theo một giao dịch từ đầu đến cuối

Chọn tình huống thuận và tình huống ngoại lệ. Với phiếu chi, cần có số tiền không hợp lệ, thiếu chứng từ, đủ điều kiện dưới ngưỡng và đúng ngưỡng. Với API, cần xem cả sự kiện sai thứ tự, trùng và thiếu theo nguồn kỳ vọng.

Ghi điểm bàn giao, người thực hiện, công cụ, dữ liệu và dấu thời gian. Không chỉ hỏi mỗi phòng ban làm gì trong phạm vi riêng rồi tự giả định các đầu ra khớp nhau.

### Bước 4: Đối chiếu giữa bốn góc nhìn

Ví dụ: sản phẩm có cam kết thông tin giao hàng, nhưng đối tác chưa có nguồn sự kiện kỳ vọng để đối soát; kênh thông báo cho khách tồn tại, nhưng chưa có người chịu trách nhiệm trạng thái sai. Các chỗ đứt liên kết đó là phát hiện cần phân tích, chưa phải lý do tự chỉ định một hệ thống mới.

### Bước 5: Xác nhận và lập câu hỏi còn mở

Mỗi phát hiện nên có nội dung, nguồn, thời điểm, phạm vi và tình trạng xác nhận. Người thực hiện xác nhận thao tác; người có quyền xác nhận quy tắc; kỹ thuật xác nhận khả năng và dữ liệu; chủ quy trình phối hợp xử lý bất đồng theo thẩm quyền.

## 8. Bộ đầu ra khảo sát tối thiểu

Một bộ đầu ra có thể gồm:

1. Sơ đồ bối cảnh thể hiện đơn vị, vai trò, đối tác và hệ thống liên quan.
2. Bảng sản phẩm hoặc dịch vụ trong phạm vi cùng điều kiện và chủ sở hữu.
3. Ma trận kênh và các lần chuyển tiếp quan trọng.
4. Luồng vận hành cấp tổng quan kèm trách nhiệm và ngoại lệ.
5. Danh sách quy tắc, nguồn dữ liệu, giả định, mâu thuẫn và câu hỏi cần quyết định.

Có thể gộp thành một tài liệu nếu thay đổi nhỏ. Đầu ra cần đủ để người đọc biết điều gì là hiện trạng đã xác minh, điều gì đang theo quy định và điều gì chỉ là đề xuất.

### Mẫu ghi một phát hiện

```text
Mã phát hiện:
Sản phẩm/dịch vụ, đơn vị và kênh liên quan:
Tình huống và điểm bàn giao:
Điều quan sát được:
Nguồn, thời điểm và giới hạn bằng chứng:
Quy tắc hoặc phân công cần đối chiếu:
Ảnh hưởng đến yêu cầu hoặc cách đo:
Người cần xác nhận và việc tiếp theo:
```

“Cần tự động hóa” là đề xuất, chưa phải mô tả phát hiện. Nên ghi điều đang xảy ra trước, chẳng hạn dữ liệu phải nhập lại giữa hai kênh và không giữ mã tham chiếu, rồi phân tích phương án xử lý.

## 9. Khảo sát để đo đúng thời gian chờ và sai cấp

Với phiếu chi, cần thu đủ dữ liệu để phân biệt chờ bổ sung, chờ duyệt và xử lý duyệt. Một định nghĩa đề xuất:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý duyệt − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp ở lần định tuyến đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần khảo sát nguồn và nghĩa của hai mốc thời gian, đơn vị đếm, cách xử lý gửi lại, giờ liên tục hay giờ làm việc và cách báo cáo phiếu chưa được xử lý. Nếu một kênh không lưu mốc bắt đầu xử lý, cần nêu giới hạn hoặc bổ sung yêu cầu dữ liệu trước khi tính chỉ số.

Phiếu không hợp lệ hoặc thiếu chứng từ bị đưa vào hàng chờ là vi phạm điều kiện tiếp nhận, cần theo dõi riêng. Bản ghi thiếu cấp thực tế không được âm thầm loại bỏ để báo tỷ lệ trên phần còn lại như toàn bộ hiện trạng.

Chưa có dữ liệu đường cơ sở thì chưa kết luận chờ dài bao nhiêu hoặc sai cấp bao nhiêu phần trăm. Khảo sát tốt giúp biết phải thu dữ liệu gì để trả lời.

## 10. Bài thực hành: khảo sát một bối cảnh nhiều điểm bàn giao

### 10.1. Đề bài

Các dữ kiện sau là giả lập riêng cho bài tập:

- Doanh nghiệp bán hàng trực tuyến, có nhóm bán hàng, vận hành, tài chính và kỹ thuật; giao hàng do một đối tác thực hiện.
- Khách đặt hàng qua trang bán hàng và hỏi trạng thái qua nhóm hỗ trợ.
- Nhân viên các đơn vị lập phiếu chi qua một biểu mẫu nội bộ. Một số chứng từ bổ sung được gửi qua email, nhưng chưa xác minh cách gắn email với phiếu.
- Người kiểm tra chứng từ xem hồ sơ trước khi chọn cấp duyệt. Chưa có dữ kiện về người được quyền xác nhận tiêu chí đủ.
- Hệ thống có cấp duyệt thực tế và thời điểm vào hàng chờ, chưa xác minh có thời điểm bắt đầu xử lý.
- Đối tác phát sự kiện API theo mã vận đơn và mã sự kiện; có trường hợp sai thứ tự, trùng hoặc thiếu theo nguồn kỳ vọng cần kiểm tra.

Áp dụng nguyên vẹn quy tắc số tiền, chứng từ và ngưỡng 20 triệu đồng ở mục 6. Bốn phiếu để thảo luận:

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| S01 | 0 | Đủ |
| S02 | 18.000.000 | Thiếu |
| S03 | 19.999.999 | Đủ |
| S04 | 20.000.000 | Đủ |

Yêu cầu:

1. Ghi một phát hiện hoặc câu hỏi cho mỗi góc nhìn: tổ chức, sản phẩm, kênh, vận hành.
2. Chọn ít nhất sáu vai trò cần tham gia, với một nội dung cụ thể cần họ xác nhận.
3. Lập ma trận kênh cho biểu mẫu và email bổ sung; không tự khẳng định email đã được gắn đúng phiếu.
4. Chọn hai giao dịch hoặc tình huống để theo dõi từ đầu đến cuối và giải thích lý do.
5. Xác định kết quả bốn phiếu; nêu ba dữ kiện còn thiếu để đặc tả hoặc đo đầy đủ.
6. Viết một phát hiện về API có nguồn, giới hạn và đầu mối cần xác nhận.

### 10.2. Tự đối chiếu

Ví dụ theo bốn góc nhìn:

| Góc nhìn | Nội dung phù hợp |
|---|---|
| Tổ chức | Chưa xác định người đủ quyền xác nhận tiêu chí chứng từ; cần làm rõ với chủ quy trình. |
| Sản phẩm | Cần xác nhận cam kết về thông tin giao hàng và phạm vi hỗ trợ sau bán; chưa tự gán cam kết thời gian. |
| Kênh | Email bổ sung là một điểm chuyển tiếp cần kiểm tra mã tham chiếu và cách cập nhật hồ sơ. |
| Vận hành | Cần kiểm tra nơi ghi trạng thái đủ chứng từ, chọn cấp và dấu thời gian bắt đầu xử lý. |

Các vai trò cần có gồm người lập phiếu, kiểm tra chứng từ, đại diện hai cấp duyệt, chủ quy trình, kỹ thuật, dữ liệu hoặc vận hành; phía khách hàng cần hỗ trợ và đầu mối đối tác khi khảo sát giao hàng. Tên phòng ban chưa thay thế được vai trò thực hiện và quyền quyết định cụ thể.

Ma trận kênh phải nêu biểu mẫu nhận phiếu, email nhận bổ sung, dữ liệu đi theo, ai cập nhật nguồn hồ sơ và cách thông báo cho người gửi. Những mục chưa biết phải ghi là câu hỏi. Không tự giả định email là nguồn có hiệu lực hoặc đã được đồng bộ.

Có thể chọn một phiếu thiếu chứng từ được bổ sung qua email để quan sát điểm bàn giao, và một phiếu đủ điều kiện đúng 20 triệu đồng để quan sát ranh giới định tuyến. Với luồng giao hàng, nên chọn một vận đơn có chuỗi sự kiện bất thường để kiểm tra mã đối chiếu và trách nhiệm khôi phục, ngoài tình huống thuận.

| Phiếu | Kết quả đúng |
|---|---|
| S01 | Số tiền không hợp lệ; chưa chọn cấp duyệt. |
| S02 | Trả lại bổ sung; chưa chọn cấp duyệt. |
| S03 | Chuyển trưởng bộ phận. |
| S04 | Chuyển giám đốc. |

Ba dữ kiện còn thiếu có thể là tiêu chí và quyền xác nhận đủ chứng từ, cách gắn email với phiếu cùng lịch sử gửi lại, và sự kiện bắt đầu xử lý để tính chờ. Bảng phiếu chỉ cho phép xác định quyết định mong đợi, chưa cho phép kết luận tỷ lệ sai cấp thực tế.

Phát hiện API tham khảo: “Trong phạm vi mẫu vận đơn đã kiểm tra, nhật ký cho thấy có thông điệp lặp cùng mã sự kiện. Cần đối chiếu với nguồn sự kiện kỳ vọng và quy tắc định danh để xác nhận đây là bản gửi lại của cùng sự kiện, đồng thời kiểm tra có gây cập nhật trùng không. Mẫu hiện tại chưa đủ kết luận tần suất trên toàn bộ giao dịch. Đầu mối kỹ thuật bên phát, bên nhận và chủ nghiệp vụ cần xác nhận cách xử lý.” Nếu chưa thực sự có nhật ký, phải viết đó là kế hoạch kiểm tra, không gọi là quan sát đã có.

## 11. Những lỗi cần tránh khi khảo sát

| Lỗi | Hệ quả | Cách điều chỉnh |
|---|---|---|
| Chỉ hỏi trưởng đơn vị. | Bỏ sót thao tác và ngoại lệ thực tế. | Kết hợp người quyết định với người trực tiếp làm việc. |
| Chỉ khảo sát kênh chính thức trên hệ thống. | Không thấy công việc qua email, bảng tính hoặc chat. | Theo giao dịch thực tế và kiểm tra cách tổ chức cho phép sử dụng các kênh. |
| Gộp mọi sản phẩm hoặc nhóm khách. | Mất khác biệt về nhu cầu, điều kiện và luồng. | Xác định phạm vi, biến thể và nguồn quy tắc. |
| Dùng sơ đồ tổ chức làm ma trận quyền. | Gán sai người xác nhận hoặc phê duyệt. | Kiểm tra quyền theo từng quyết định. |
| Chỉ xem luồng thuận. | Thiếu yêu cầu trả lại, gửi lại và khôi phục. | Chọn mẫu có các ngoại lệ liên quan. |
| Ghi giải pháp trước khi ghi phát hiện. | Khó xem bằng chứng có hỗ trợ đề xuất không. | Tách quan sát, giả định, ảnh hưởng và phương án. |
| Kết luận rộng hơn mẫu khảo sát. | Làm người đọc tin vào mức chắc chắn không có. | Ghi phạm vi và giới hạn bằng chứng. |

## 12. Dấu hiệu khảo sát đã đủ cho bước tiếp theo

Bộ thông tin đủ dùng khi BA có thể chỉ ra ai nhận kết quả, sản phẩm hoặc dịch vụ liên quan, các kênh chính trong phạm vi, những điểm bàn giao quan trọng và người có trách nhiệm xác nhận. Những khoảng trống ảnh hưởng đến đặc tả hoặc đo lường phải được ghi thành câu hỏi có đầu mối, thay vì để ẩn trong sơ đồ.

Có thể đưa vào hồ sơ năng lực một bản đồ bối cảnh, ma trận kênh và một ví dụ phát hiện khác biệt giữa phân công với thực tế. Cần giải thích cách bằng chứng khảo sát đã dẫn đến câu hỏi, quyết định hoặc yêu cầu nào. Đó là phần cho thấy năng lực BA, vượt ra ngoài việc vẽ lại sơ đồ tổ chức.