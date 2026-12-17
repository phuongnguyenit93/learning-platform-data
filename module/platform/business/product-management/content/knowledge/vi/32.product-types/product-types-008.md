# Quản trị sản phẩm dữ liệu với chất lượng, độ tươi và khả năng diễn giải

> **Trọng tâm bài học:** Thiết kế lời hứa của sản phẩm dữ liệu quanh quyết định của người dùng, với chất lượng, độ tươi và khả năng diễn giải được kiểm chứng riêng. **Nguyên tắc cốt lõi:** Chỉ phục vụ dữ liệu trong phạm vi đã xác minh, công bố giới hạn ngay tại điểm sử dụng và gắn mỗi điều kiện không đạt với người xử lý cùng hành động cụ thể.

## Mục tiêu học tập

- Xác định người dùng, quyết định cần hỗ trợ và lời hứa giá trị của một sản phẩm dữ liệu.
- Chuyển các yêu cầu mơ hồ như “dữ liệu phải chuẩn và thời gian thực” thành tiêu chí đo được.
- Phân biệt chất lượng dữ liệu, độ tươi, tính sẵn sàng và khả năng diễn giải.
- Thiết kế cách công bố trạng thái dữ liệu, xử lý sai lệch và quản lý thay đổi.
- Ưu tiên cải tiến, tổ chức ra mắt và đánh giá kết quả bằng giá trị sử dụng thay vì số lượng bản ghi hay lượt mở báo cáo.

Một bảng điều khiển có nhiều biểu đồ vẫn có thể là sản phẩm kém nếu người dùng không biết số liệu có đáng tin, đã cập nhật đến đâu hoặc vì sao hai báo cáo cho kết quả khác nhau. Ngược lại, một tập dữ liệu nhỏ nhưng có định nghĩa rõ, cập nhật đúng nhu cầu và chỉ ra được nguồn gốc có thể giúp người dùng ra quyết định nhanh hơn đáng kể.

Quản trị sản phẩm dữ liệu không chỉ là yêu cầu đội kỹ thuật xây đường ống thu thập dữ liệu. Người quản lý sản phẩm phải xác định **ai đang ra quyết định gì**, kiểm chứng giá trị của dữ liệu đối với quyết định đó, rồi phối hợp để sản phẩm đạt mức chất lượng, độ tươi và khả năng diễn giải phù hợp. Ba yếu tố này vừa tạo niềm tin, vừa quyết định chi phí vận hành và giới hạn sử dụng của sản phẩm.

## 1. Sản phẩm dữ liệu phục vụ một quyết định, không chỉ cung cấp một tài nguyên

Sản phẩm dữ liệu là một cách đóng gói dữ liệu cùng ý nghĩa, phương thức truy cập và cam kết vận hành để một nhóm người dùng giải quyết một nhu cầu lặp lại. Hình thức có thể là tập dữ liệu phân tích, API tra cứu, báo cáo quản trị, luồng sự kiện, bộ chỉ số hoặc đầu ra dự đoán.

Không phải sản phẩm dữ liệu nào cũng dùng học máy. Một API tỷ giá nội bộ và bảng điều khiển tồn kho vẫn cần chất lượng, độ tươi và khả năng diễn giải, dù không có mô hình dự đoán nào.

### 1.1. Đi từ công việc của người dùng đến đầu ra dữ liệu

Hãy mô tả nhu cầu bằng cấu trúc:

> Khi **[bối cảnh]**, **[người dùng]** cần quyết định **[hành động]** trong **[khoảng thời gian]**, dựa trên **[thông tin]**, để đạt **[kết quả]**; nếu thông tin sai hoặc chậm thì **[hậu quả]**.

Ví dụ:

> Trước khi chốt kế hoạch giao hàng trong ngày, trưởng ca kho cần phát hiện mặt hàng có nguy cơ thiếu để điều chuyển hoặc xác minh với kho. Một cảnh báo sai có thể làm phát sinh thao tác kiểm tra không cần thiết; một cảnh báo bị bỏ sót có thể làm đơn hàng giao trễ.

Mô tả này giúp tránh việc coi “làm dashboard tồn kho thời gian thực” là yêu cầu cuối cùng. Có thể người dùng chỉ ra quyết định hai lần mỗi ngày; cũng có thể một số mặt hàng cần cảnh báo nhanh, còn phần còn lại chấp nhận dữ liệu theo lô.

### 1.2. Phân biệt người mua, người dùng và người chịu ảnh hưởng

| Vai trò | Điều họ quan tâm | Câu hỏi cần kiểm chứng |
|---|---|---|
| Người tài trợ hoặc người mua | Kết quả kinh doanh, chi phí và rủi ro | Quyết định nào sẽ thay đổi khi có sản phẩm? |
| Người sử dụng trực tiếp | Dễ tìm, dễ hiểu, truy cập đúng lúc | Họ sẽ làm gì khác sau khi xem dữ liệu? |
| Nhóm tạo dữ liệu nguồn | Quy trình nghiệp vụ, tải công việc | Dữ liệu có được ghi nhận ổn định ngay từ nguồn không? |
| Nhóm tích hợp hoặc phân tích | Định nghĩa, cấu trúc, phiên bản | Thay đổi nào có thể làm hỏng cách dùng hiện tại? |
| Người chịu ảnh hưởng bởi quyết định | Sự công bằng, quyền riêng tư, khả năng phản hồi | Nếu dữ liệu sai, ai bị tác động và sửa bằng cách nào? |

Một sản phẩm có thể thành công với người mua nhưng gây thêm việc cho người dùng. Vì vậy, cần quan sát cả quy trình trước và sau khi sử dụng, không chỉ phỏng vấn người yêu cầu báo cáo.

## 2. Ba trụ cột niềm tin và mối quan hệ giữa chúng

### 2.1. Chất lượng: dữ liệu có phù hợp với mục đích sử dụng không?

Chất lượng không đồng nghĩa với “không có ô trống”. Một tập dữ liệu đầy đủ nhưng ghi nhầm đơn vị tiền tệ vẫn có thể dẫn đến quyết định sai. Một trường bị thiếu đôi khi chấp nhận được nếu người dùng không cần trường đó, nhưng việc thiếu mã kho trong quyết định điều chuyển lại có thể là lỗi nghiêm trọng.

### 2.2. Độ tươi: dữ liệu phản ánh thế giới đến thời điểm nào?

Người dùng cần biết dữ liệu đủ mới cho quyết định của mình hay chưa. “Báo cáo vừa được làm mới” chỉ có thể có nghĩa là hệ thống vừa dựng lại báo cáo từ nguồn cũ. Nó không tự chứng minh rằng các sự kiện nghiệp vụ mới nhất đã được thu thập đầy đủ.

### 2.3. Khả năng diễn giải: người dùng có hiểu và kiểm tra được đầu ra không?

Người dùng cần hiểu con số có nghĩa gì, được tạo ra như thế nào, áp dụng trong giới hạn nào và vì sao nó thay đổi. Với đầu ra dự đoán, họ còn cần biết cách hiểu dự đoán, mức độ bất định và trường hợp không nên tự động hành động.

Ba trụ cột tác động qua lại:

- Đẩy nhanh cập nhật có thể làm tăng số bản ghi chưa hoàn thiện hoặc chưa được đối soát.
- Thêm bước xác minh chất lượng có thể khiến dữ liệu đến người dùng chậm hơn.
- Một định nghĩa chỉ số thiếu rõ ràng có thể khiến dữ liệu đúng về kỹ thuật nhưng bị sử dụng sai.
- Việc giải thích rằng số liệu còn tạm tính giúp sử dụng thận trọng hơn, nhưng không thay thế nghĩa vụ sửa lỗi hoặc đạt cam kết đã đưa ra.

Mục tiêu không phải tối đa hóa đồng thời mọi chỉ số. Mục tiêu là tạo **mức tin cậy phù hợp với quyết định, trong giới hạn chi phí và rủi ro chấp nhận được**.

## 3. Biến “dữ liệu tốt” thành tiêu chí chất lượng có thể kiểm chứng

### 3.1. Chọn chiều chất lượng gắn với cách dùng

| Chiều chất lượng | Câu hỏi | Ví dụ phép kiểm tra | Giới hạn cần nhớ |
|---|---|---|---|
| Tính đầy đủ | Những dữ liệu cần có đã có chưa? | Tỷ lệ đơn hàng có mã kho; đối chiếu số đơn giữa nguồn và đích | Có đủ trường không đồng nghĩa có đủ toàn bộ giao dịch |
| Tính hợp lệ | Giá trị có đúng kiểu và quy tắc đã định không? | Ngày giao không trước ngày tạo theo quy tắc nghiệp vụ; mã tiền tệ thuộc danh mục | Giá trị hợp lệ vẫn có thể không đúng thực tế |
| Tính chính xác | Giá trị có phản ánh thực tế không? | Đối chiếu lượng tồn với kiểm kê tại kho | Cần nguồn đối chiếu đủ tin cậy; kiểm tra toàn bộ có thể tốn kém |
| Tính nhất quán | Các biểu diễn có mâu thuẫn không? | Cùng một đơn hàng có trạng thái tương thích giữa hai hệ thống | Có thể có độ trễ hoặc quy tắc cập nhật khác nhau cần giải thích |
| Tính duy nhất | Một thực thể hoặc sự kiện có bị đếm lặp không? | Kiểm tra khóa sự kiện trong phạm vi đã xác định | Phải phân biệt bản ghi trùng với hai giao dịch thật giống nhau |
| Tính toàn vẹn liên kết | Quan hệ giữa các dữ liệu có còn hợp lệ không? | Mã sản phẩm của dòng đơn tồn tại trong danh mục phù hợp | Danh mục lịch sử và danh mục hiện tại có thể khác nhau |
| Mức bao phủ | Dữ liệu có đại diện đủ nhóm cần phục vụ không? | Tỷ lệ cửa hàng hoặc kênh bán đã có dữ liệu | Tổng số bản ghi lớn không bảo đảm nhóm quan trọng được bao phủ |

Không cần kiểm tra mọi trường với cùng mức nghiêm ngặt. Hãy xác định **phần tử dữ liệu quan trọng**: trường hoặc chỉ số mà lỗi của nó có thể đổi quyết định, gây thiệt hại hoặc làm gián đoạn quy trình. Với quyết định điều chuyển hàng, mã hàng, mã kho, số lượng có thể dùng và thời điểm ghi nhận thường quan trọng hơn màu sắc hiển thị của sản phẩm.

### 3.2. Đặt rõ mẫu số, cửa sổ thời gian và phạm vi

Ví dụ một chỉ số tính đầy đủ ở cấp trường:

```text
Tỷ lệ đủ mã kho
= Số bản ghi phải có mã kho và có mã kho hợp lệ
  / Tổng số bản ghi theo quy tắc phải có mã kho
```

Quy tắc “phải có” cần được ghi lại. Đơn đặt trước chưa gán kho có thể khác đơn đã xuất kho; gom hai loại này mà không phân biệt sẽ tạo cảnh báo sai hoặc che lỗi thật.

Với kiểm tra tính duy nhất:

```text
Tỷ lệ bản ghi dư do trùng
= (Tổng số bản ghi - Số khóa sự kiện phân biệt)
  / Tổng số bản ghi
```

Công thức này chỉ có nghĩa khi khóa sự kiện, nguồn dữ liệu và cửa sổ đo đã rõ. Đây là tỷ lệ bản ghi dư, không phải tỷ lệ thực thể có ít nhất một bản trùng. Hai thước đo trả lời hai câu hỏi khác nhau.

Đừng tính chất lượng chỉ trên phần dữ liệu đã qua bộ lọc rồi kết luận nguồn dữ liệu tốt. Nếu hệ thống loại bỏ các bản ghi lỗi trước khi đo, mẫu số sau lọc có thể khiến tỷ lệ đẹp lên trong khi người dùng vẫn thiếu dữ liệu. Nên theo dõi riêng số nhận vào, số bị cách ly, số được cung cấp và lý do loại bỏ.

### 3.3. Không để điểm tổng che lỗi nghiêm trọng

Một bảng điểm trung bình 98% có thể che việc toàn bộ dữ liệu của một kho đang thiếu. Cần tách chỉ số theo những lát cắt ảnh hưởng đến quyết định, chẳng hạn kho, kênh, nhóm khách hàng hoặc nguồn phát sinh.

Với lỗi có hậu quả lớn, dùng điều kiện chặn độc lập thay vì bù trừ bằng điểm tốt ở nơi khác. Ví dụ: nếu phát hiện sai đơn vị số lượng thì dừng chức năng đề xuất điều chuyển tự động, dù tỷ lệ đầy đủ trường đạt cao.

Ngưỡng nên dựa trên khả năng chịu lỗi của quy trình và bằng chứng sử dụng. Không có một tỷ lệ chất lượng phổ quát phù hợp với mọi sản phẩm dữ liệu.

## 4. Quản lý độ tươi bằng thời gian nghiệp vụ, không chỉ lịch chạy

### 4.1. Gọi đúng tên các mốc thời gian

| Mốc | Ý nghĩa | Ví dụ |
|---|---|---|
| Thời điểm xảy ra sự kiện | Khi việc thật diễn ra | Hàng được xuất khỏi kho |
| Thời điểm nguồn ghi nhận | Khi hệ thống nguồn lưu sự kiện | Máy quét đồng bộ giao dịch |
| Thời điểm tiếp nhận | Khi nền tảng dữ liệu nhận được sự kiện | Sự kiện vào vùng tiếp nhận |
| Thời điểm xử lý hoặc xuất bản | Khi kết quả tính toán sẵn sàng | Bảng tồn kho mới được công bố |
| Thời điểm truy vấn hoặc hiển thị | Khi người dùng yêu cầu hoặc xem kết quả | Trưởng ca mở màn hình |

Độ trễ đầu cuối của một sự kiện có thể được định nghĩa là thời điểm sự kiện sẵn sàng cho người dùng trừ thời điểm sự kiện xảy ra. Tuổi dữ liệu tại lúc xem lại phụ thuộc vào mốc nghiệp vụ mà sản phẩm cam kết đã phản ánh đến. Hai đại lượng liên quan nhưng không giống nhau.

Ví dụ, lúc 09:10 một báo cáo được dựng lại lúc 09:08 nhưng dữ liệu nguồn chỉ được đối soát đến 08:30. Tuổi dữ liệu theo mốc đối soát là 40 phút, không phải 2 phút. Nếu chỉ hiển thị “Cập nhật 2 phút trước”, người dùng dễ đánh giá sai tình trạng thực tế.

### 4.2. Không suy độ bao phủ chỉ từ sự kiện mới nhất

Sự kiện mới nhất có thời gian 09:09 không có nghĩa là mọi sự kiện trước 09:09 đã đến. Một máy quét có thể mất kết nối rồi gửi bù sự kiện cũ. Ngược lại, một kho không có hoạt động mới vẫn có thể đang kết nối bình thường.

Vì vậy cần phân biệt:

- **Mốc mới nhất đã quan sát:** thời điểm lớn nhất trong các sự kiện đã nhận.
- **Mốc bao phủ hoặc đối soát được bảo đảm:** thời điểm mà hệ thống có cơ sở cho rằng dữ liệu thuộc phạm vi cam kết đã được thu thập, đối soát theo quy tắc đã công bố.
- **Tín hiệu sức khỏe nguồn:** trạng thái kết nối, nhịp gửi hoặc lần xác minh nguồn gần nhất.

Nếu chưa có khả năng bảo đảm mốc bao phủ, phải nói rõ giới hạn thay vì gắn nhãn “đầy đủ đến” cho thời điểm mới nhất quan sát được. Các mốc cũng cần gắn với phạm vi: từng kho có thể có tình trạng khác nhau.

### 4.3. Thiết kế cam kết độ tươi theo nhu cầu

Một cam kết đủ dùng cần nêu:

1. Phạm vi dữ liệu và nhóm người dùng được phục vụ.
2. Mốc thời gian dùng để tính tuổi hoặc độ trễ.
3. Ngưỡng chấp nhận, cửa sổ đo và khung giờ áp dụng.
4. Cách xử lý dữ liệu đến muộn, cập nhật hồi tố và sự cố nguồn.
5. Trạng thái người dùng nhìn thấy khi không đạt cam kết.

Ví dụ minh họa, không phải ngưỡng chuẩn ngành:

> Trong khung vận hành đã thống nhất, ít nhất 99% lần kiểm tra định kỳ theo từng kho có tuổi dữ liệu không quá 15 phút, dựa trên mốc bao phủ đã xác minh. Kho không đủ tín hiệu để xác định mốc bao phủ được tính là không đạt, đồng thời hiển thị “chưa xác minh độ tươi”.

Đây là một mục tiêu vận hành có thể đo, không phải lời hứa rằng mọi lần xem đều đạt. Nếu ký một cam kết với khách hàng, cần thống nhất thêm cách xác minh và hậu quả khi vi phạm.

Các khái niệm thường gặp:

- **SLI:** chỉ báo thực tế được đo, chẳng hạn tỷ lệ lần kiểm tra đạt tuổi dữ liệu yêu cầu.
- **SLO:** mục tiêu nội bộ hoặc mục tiêu đã thống nhất cho chỉ báo đó.
- **SLA:** thỏa thuận dịch vụ với các điều khoản cụ thể; không nên dùng thay cho một mục tiêu kỹ thuật chưa được chấp thuận.

### 4.4. Sẵn sàng không đồng nghĩa với tươi

Một API trả lời thành công nhưng cung cấp dữ liệu hôm qua có thể đạt chỉ số sẵn sàng mà không đạt độ tươi. Một tập dữ liệu mới nhất nhưng không truy cập được cũng không giúp người dùng ra quyết định.

Thiết kế riêng cách đo truy cập được, thời gian phản hồi và độ tươi. Đừng gộp chúng thành “hệ thống xanh” rồi để người dùng tự phát hiện số liệu đã cũ.

## 5. Làm cho dữ liệu có thể hiểu, truy nguyên và chất vấn

### 5.1. Diễn giải bắt đầu từ định nghĩa nghiệp vụ

Với mỗi chỉ số quan trọng, người dùng cần tìm được:

- Tên, mục đích và câu hỏi mà chỉ số trả lời.
- Đơn vị, cấp độ chi tiết và phạm vi áp dụng.
- Công thức, điều kiện bao gồm và loại trừ.
- Cách xử lý giá trị thiếu, giá trị âm, hủy hoặc hoàn trả.
- Quy ước thời gian, múi giờ và kỳ báo cáo.
- Nguồn, chủ sở hữu và phiên bản định nghĩa.
- Giới hạn sử dụng và cách phản hồi khi thấy bất thường.

Ví dụ “tồn kho” có thể là tồn vật lý, tồn sổ sách hoặc lượng có thể cam kết cho đơn mới. Đặt ba con số khác nhau cùng nhãn “tồn kho” là lỗi thiết kế ý nghĩa, không chỉ là vấn đề tài liệu.

Một định nghĩa minh họa có thể là:

```text
Chỉ số: Lượng có thể cam kết cho đơn mới
Cấp độ: Mã hàng × kho, đơn vị: chiếc
Công thức trong phạm vi ví dụ:
  Tồn sổ sách - Lượng đã giữ cho đơn - Lượng bị khóa sử dụng
Không bao gồm: Hàng đang vận chuyển đến kho
Quy tắc nghiệp vụ bổ sung:
  Các lượng bị trừ không được tính chồng lên nhau.
  Giá trị âm được hiển thị như bất thường cần xác minh,
  không tự đổi về 0 để làm đẹp báo cáo.
```

Công thức trên chỉ là một định nghĩa cho sản phẩm giả định. Trong thực tế phải xác nhận các trạng thái kho, quan hệ giữa chúng và nhu cầu của nhóm vận hành trước khi áp dụng.

### 5.2. Truy nguyên từ kết quả về nguồn

Nguồn gốc và dòng biến đổi dữ liệu giúp trả lời “con số này từ đâu ra?”. Người dùng có thể cần nhìn được chuỗi:

```mermaid
flowchart LR
    A["Giao dịch nghiệp vụ"] --> B["Bản ghi tại nguồn"]
    B --> C["Chuẩn hóa và đối chiếu mã"]
    C --> D["Quy tắc lọc hoặc tổng hợp"]
    D --> E["Phiên bản chỉ số"]
    E --> F["Báo cáo hoặc API người dùng đang xem"]
    C --> G["Dữ liệu cách ly và lý do"]
    G --> H["Chủ nguồn xác minh và sửa lỗi"]
    H --> C
```

Mỗi cạnh là một bước tạo ra đầu ra từ đầu vào; cần lưu mã tham chiếu giữa các bước để lần ngược từ chỉ số đến nguồn. Nhánh cách ly giữ được dấu vết lỗi và chỉ đưa dữ liệu trở lại sau khi xác minh, không xóa lỗi khỏi mẫu số đầu vào.

Không nhất thiết hiển thị toàn bộ chi tiết kỹ thuật trên màn hình chính. Có thể cung cấp nhiều lớp:

1. Trạng thái ngắn ngay cạnh chỉ số: đơn vị, mốc dữ liệu, tạm tính hay đã đối soát.
2. Phần “Cách tính”: định nghĩa, phạm vi, thay đổi đáng chú ý.
3. Màn hình truy vết dành cho người có quyền: nguồn và dữ liệu đối chiếu cần thiết.

Khả năng kiểm tra không có nghĩa là mở toàn bộ dữ liệu cho mọi người. Phân quyền, che thông tin nhận diện và chỉ hiển thị phần cần thiết vẫn là yêu cầu của sản phẩm.

### 5.3. Khi sản phẩm có dự đoán hoặc gợi ý

Cần bổ sung cách hiểu đầu ra của mô hình, chẳng hạn:

- Mô hình dự đoán điều gì, cho khoảng thời gian nào và dựa trên dữ liệu đến thời điểm nào?
- Điểm số có phải xác suất đã được kiểm chứng phù hợp với bối cảnh sử dụng không, hay chỉ là điểm xếp hạng?
- Những yếu tố nào góp phần vào dự đoán cụ thể? Chúng có ổn định và dễ hiểu với người dùng không?
- Sai số, bất định và hiệu quả trên các nhóm quan trọng được kiểm tra như thế nào?
- Khi nào cần xác minh thủ công, bỏ qua gợi ý hoặc chuyển cho người có thẩm quyền?

Một lời giải thích “doanh số gần đây giảm” không chứng minh việc doanh số giảm là nguyên nhân gây thiếu hàng. Giải thích đóng góp của biến không tự tạo ra bằng chứng nhân quả, cũng không chứng minh mô hình đúng. Không nên dùng một đoạn văn trôi chảy để thay thế phép đánh giá đầu ra hoặc làm người dùng tin quá mức.

## 6. Đóng gói cam kết bằng hợp đồng dữ liệu và trách nhiệm rõ ràng

Hợp đồng dữ liệu là thỏa thuận về ý nghĩa, cấu trúc và kỳ vọng vận hành giữa bên cung cấp và bên sử dụng. Nó có thể được thể hiện bằng tài liệu kết hợp kiểm tra tự động; không nhất thiết là hợp đồng pháp lý.

Một hợp đồng nên trả lời được:

| Nội dung | Ví dụ cần chốt |
|---|---|
| Mục đích và cách dùng được hỗ trợ | Hỗ trợ xác minh điều chuyển; chưa dùng để tự động đặt mua |
| Phạm vi và cấp độ chi tiết | Mỗi dòng là một mã hàng tại một kho, không phải một giao dịch |
| Cấu trúc và ý nghĩa | Khóa, kiểu dữ liệu, đơn vị, múi giờ, trường có thể thiếu |
| Chất lượng | Kiểm tra quan trọng, ngưỡng và cách tính trên dữ liệu nhận vào |
| Độ tươi | Mốc tham chiếu, lịch phục vụ, cách xác định nguồn bị trễ |
| Thay đổi và sửa dữ liệu | Phiên bản, thông báo thay đổi, hồi tố, thời gian chuyển tiếp |
| Quyền truy cập và giới hạn | Ai được xem, dùng cho mục đích nào, lưu bao lâu |
| Hỗ trợ và sự cố | Đầu mối, kênh báo lỗi, cách tạm ngưng hoặc khôi phục |

Hợp đồng phải có người nhận trách nhiệm, không chỉ có đường dẫn tài liệu:

- **Quản lý sản phẩm:** chịu trách nhiệm về vấn đề cần giải quyết, lời hứa với người dùng, phạm vi và quyết định ưu tiên.
- **Chủ nguồn hoặc chuyên gia nghiệp vụ:** xác nhận nghĩa của dữ liệu và điều kiện phát sinh tại nguồn.
- **Đội dữ liệu/kỹ thuật:** thiết kế cách đo, kiểm soát, truy vết và vận hành trong phạm vi đã thống nhất.
- **Nhóm quản trị, bảo mật hoặc pháp chế phù hợp:** kiểm tra quyền dùng và các giới hạn cần tuân thủ.
- **Đại diện nhóm sử dụng:** xác nhận tiêu chí chấp nhận và quy trình khi dữ liệu không đạt.

Cơ cấu thực tế có thể gộp vai trò, nhưng từng nghĩa vụ quan trọng vẫn phải có người chịu trách nhiệm cuối cùng. Không thể sửa một định nghĩa nghiệp vụ mâu thuẫn chỉ bằng cách tăng số lần chạy đường ống.

## 7. Kiểm chứng giá trị, ưu tiên và lập lộ trình

### 7.1. Kiểm chứng trước khi mở rộng đầu tư

Có thể tổ chức khám phá theo ba lớp giả thuyết:

| Giả thuyết | Cách kiểm chứng ban đầu | Tín hiệu chưa đủ |
|---|---|---|
| Có vấn đề đáng giải quyết | Quan sát quyết định thực tế, đo thời gian đối soát và hậu quả sai lệch | “Chúng tôi muốn một dashboard” |
| Dữ liệu khả dụng cho vấn đề đó | Kiểm tra mẫu theo nguồn và nhóm sử dụng; đối chiếu với nghiệp vụ | Nguồn có nhiều bản ghi hoặc schema đẹp |
| Đầu ra giúp thay đổi hành động | Thử nghiệm với dữ liệu giới hạn, quan sát cách người dùng ra quyết định | Nhiều lượt mở hoặc phản hồi giao diện đẹp |

Trong thử nghiệm sớm, có thể dùng cách xử lý thủ công có kiểm soát để kiểm chứng giá trị, nhưng phải cho người tham gia biết giới hạn. Một bản thử nghiệm được kiểm tra thủ công kỹ lưỡng không tự chứng minh rằng hệ thống tự động sẽ đạt chất lượng tương đương ở quy mô lớn.

### 7.2. Ưu tiên theo thiệt hại và giá trị quyết định

So sánh các cải tiến bằng những câu hỏi cụ thể:

1. Bao nhiêu quyết định bị ảnh hưởng, của nhóm nào?
2. Dữ liệu sai hoặc chậm làm thay đổi hành động ra sao?
3. Hậu quả có thể đảo ngược không, và người dùng có phát hiện kịp không?
4. Có biện pháp kiểm soát tạm thời nào đáng tin không?
5. Chi phí xây dựng, vận hành và phối hợp với nguồn là bao nhiêu?
6. Bằng chứng về giá trị còn yếu ở điểm nào?

Có thể ước lượng tổn thất kỳ vọng để so sánh sơ bộ:

```text
Tổn thất kỳ vọng trong một kỳ
≈ Số quyết định chịu ảnh hưởng
  × Xác suất lỗi dữ liệu làm quyết định sai
  × Tổn thất trung bình của một quyết định sai
```

Đây là mô hình hỗ trợ suy nghĩ, không phải độ chính xác mặc định. Cần tránh đếm trùng hậu quả, dùng các giả định có thể kiểm tra và thử nhiều mức ước lượng. Rủi ro về quyền sử dụng dữ liệu hoặc tác động khó đảo ngược có thể là điều kiện chặn, không nên quy hết thành tiền để bù trừ.

Ví dụ, cải thiện chú giải cho chỉ số đang bị hiểu nhầm có thể có giá trị cao hơn giảm thời gian cập nhật từ 10 phút xuống 1 phút. Tăng tốc dữ liệu sai chỉ giúp người dùng ra quyết định sai nhanh hơn.

### 7.3. Lộ trình theo năng lực và kết quả

Một lộ trình hợp lý có thể đi từ:

- **Làm rõ:** thống nhất quyết định cần hỗ trợ, định nghĩa, phạm vi và quyền truy cập.
- **Tạo mức tin cậy cơ bản:** kiểm tra dữ liệu quan trọng, hiển thị mốc dữ liệu, có quy trình xác minh thủ công.
- **Thử nghiệm có giới hạn:** phục vụ một nhóm nhỏ, đo tác động và số lần phải quay lại nguồn khác để kiểm tra.
- **Tăng độ bền:** giám sát theo từng nguồn, quản lý phiên bản, phục hồi và cập nhật hồi tố.
- **Mở rộng có điều kiện:** thêm nhóm người dùng, nguồn hoặc tự động hóa sau khi đạt tiêu chí đã thống nhất.

Mỗi bước cần có kết quả kiểm chứng và điều kiện đi tiếp, không chỉ là danh sách “làm API, làm dashboard, thêm AI”.

## 8. Sản phẩm mẫu: bảng theo dõi tồn kho cho trưởng ca

Toàn bộ số liệu dưới đây là dữ kiện giả định dùng cho học tập. Đây là một ca độc lập, không phải số liệu thực tế hay mức chuẩn ngành.

### 8.1. Bối cảnh và dữ kiện

Một nhóm vận hành đang thử bảng theo dõi lượng có thể cam kết cho đơn mới tại ba kho A, B, C. Trưởng ca dùng bảng để chọn mặt hàng cần xác minh và quyết định có điều chuyển hay không. Giai đoạn thử nghiệm **chưa cho phép tự động điều chuyển**.

Tại thời điểm 09:10 cùng ngày, cùng múi giờ nghiệp vụ, màn hình vừa dựng lại lúc 09:08. Nguồn có cơ chế đối soát theo kho và công bố được mốc bao phủ đã xác minh như sau:

| Kho | Mốc bao phủ đã xác minh |
|---|---|
| A | 09:00 |
| B | 08:30 |
| C | 09:05 |

Mục tiêu thử nghiệm về tuổi dữ liệu là không quá 15 phút ở từng kho khi người dùng ra quyết định. Mốc đúng 15 phút được tính là đạt.

Đối với một lô dữ liệu của kho B, trước mọi bước lọc hoặc loại trùng:

- Tổng số bản ghi nhận vào: 10.000.
- Số khóa sự kiện phân biệt: 9.850.
- Số bản ghi có mã kho hợp lệ: 9.800; trong lô này mọi bản ghi đều bắt buộc có mã kho.
- Số bản ghi vượt qua toàn bộ kiểm tra đã định: 9.700.
- Các tập lỗi có thể giao nhau. Chưa có dữ kiện để suy ra tỷ lệ đầy đủ của toàn bộ sự kiện thật ngoài nguồn.

Kiểm tra mẫu độc lập 200 bản ghi về số lượng so với nguồn đối chiếu đủ tin cậy cho thấy 190 bản khớp và 10 bản không khớp. Mẫu được dùng làm tín hiệu điều tra; chưa có bằng chứng cho rằng mẫu đại diện toàn bộ kho, mặt hàng và thời gian.

### 8.2. Đọc đúng các chỉ số

Tuổi dữ liệu tại 09:10:

- Kho A: 10 phút, đạt ngưỡng ở lần quan sát này.
- Kho B: 40 phút, không đạt.
- Kho C: 5 phút, đạt ngưỡng ở lần quan sát này.

Màn hình vừa dựng lại 2 phút trước không làm kho B trở nên tươi. Cũng không thể dùng ba lần quan sát này để kết luận mục tiêu 99% của cả tháng đã đạt hay chưa.

Chỉ số chất lượng của lô kho B:

```text
Tỷ lệ đủ mã kho hợp lệ = 9.800 / 10.000 = 98%

Số bản ghi dư do trùng = 10.000 - 9.850 = 150
Tỷ lệ bản ghi dư do trùng = 150 / 10.000 = 1,5%

Tỷ lệ vượt toàn bộ kiểm tra đã định = 9.700 / 10.000 = 97%

Tỷ lệ khớp số lượng trong mẫu = 190 / 200 = 95%
```

Không cộng 2% thiếu hoặc không hợp lệ mã kho với 1,5% bản ghi dư để suy ra “3,5% bản ghi lỗi”: cùng một bản ghi có thể thuộc nhiều nhóm lỗi. Không coi 97% vượt kiểm tra là 97% chính xác trong thực tế. Không khẳng định 95% của mẫu là độ chính xác của toàn bộ kho B.

### 8.3. Quyết định sản phẩm thay vì chỉ ghi nhận lỗi

Với bối cảnh này, người quản lý sản phẩm có thể thống nhất cách xử lý:

1. **Công bố trạng thái theo từng kho.** Kho B hiển thị “Dữ liệu đã đối soát đến 08:30, đang chậm”, không dùng nhãn cập nhật chung để đại diện cả ba kho.
2. **Giữ giới hạn thử nghiệm.** Không mở tự động điều chuyển. Trưởng ca phải xác minh với nguồn nghiệp vụ khi hành động dựa trên kho B.
3. **Tách hai luồng điều tra.** Một luồng xác định vì sao nguồn B chậm; một luồng xác định tác động và nguyên nhân của bản ghi trùng, thiếu mã, sai số lượng. Sửa tốc độ cập nhật không mặc nhiên sửa chất lượng.
4. **Bảo toàn dấu vết.** Cách ly hoặc đánh dấu dữ liệu theo quy tắc đã thống nhất, lưu số nhận vào và lý do xử lý; không xóa lỗi âm thầm để đạt chỉ số đẹp.
5. **Xác nhận tiêu chí khôi phục.** Chỉ bỏ cảnh báo khi dữ liệu đã được sửa hoặc đối soát đủ trong phạm vi cần thiết, không chỉ khi một lần chạy kỹ thuật thành công.

Nếu dữ liệu chưa được xác minh đủ để sử dụng, có thể phải tạm ngưng cung cấp cho quyết định liên quan. Nếu vẫn phục vụ dữ liệu cũ, phải thể hiện rõ tuổi và giới hạn sử dụng. Lựa chọn phụ thuộc hậu quả nghiệp vụ, không có quy tắc luôn đúng là “cứ giữ dashboard hoạt động”.

### 8.4. Ưu tiên với giả định chi phí minh bạch

Nhóm đang cân nhắc hai phương án trong một tháng:

| Phương án | Chi phí vận hành tăng thêm mỗi tháng | Giá trị trực tiếp ước tính mỗi tháng | Giới hạn |
|---|---:|---:|---|
| X: Tự động đối soát mã kho và cảnh báo nguồn bị trễ | 4 triệu đồng | Giảm 60 giờ đối soát thủ công, giá trị quy đổi 150.000 đồng/giờ | Chưa tính chi phí xây dựng ban đầu |
| Y: Giảm cập nhật từ mỗi 10 phút xuống mỗi 1 phút | 18 triệu đồng | Giảm 8 giờ chờ, giá trị quy đổi 150.000 đồng/giờ | Chưa có bằng chứng giảm lỗi hoặc cải thiện quyết định khác |

Theo phạm vi chi phí và giá trị trực tiếp đã cho:

```text
X: 60 × 150.000 - 4.000.000 = 5.000.000 đồng/tháng
Y:  8 × 150.000 - 18.000.000 = -16.800.000 đồng/tháng
```

X đáng ưu tiên kiểm chứng hơn trong ví dụ này. Đây chưa phải lợi nhuận thực tế hay phân tích hoàn vốn đầy đủ: giờ tiết kiệm không mặc nhiên chuyển thành tiền mặt, chi phí xây dựng chưa được tính và tác động đến quyết định vẫn cần xác minh. Nếu có nhóm nghiệp vụ khác thực sự cần dữ liệu dưới một phút để tránh tổn thất lớn, phải thu thập bằng chứng rồi đánh giá lại Y cho đúng nhóm đó.

### 8.5. Sản phẩm mẫu: đặc tả bàn giao cho thử nghiệm

Bộ đặc tả dưới đây là **đề xuất học tập cho ca ba kho**, chưa phải cam kết đã được nhóm vận hành phê duyệt. Đầu ra cuối cùng gồm thẻ định nghĩa, quy tắc trạng thái và tiêu chí chấp nhận để nhóm sản phẩm, dữ liệu và vận hành có thể cùng kiểm thử.

**Thẻ định nghĩa và trách nhiệm**

| Thuộc tính | Nội dung bàn giao |
|---|---|
| Người dùng và giá trị | Trưởng ca nhận diện mặt hàng cần xác minh để hỗ trợ quyết định điều chuyển; kiểm chứng lợi ích bằng thời gian đối soát và số lần phải làm lại |
| Phạm vi | Kho A, B, C; mỗi dòng là mã hàng × kho; đơn vị chiếc; chưa tự động điều chuyển |
| Chỉ số | Lượng có thể cam kết = tồn sổ sách − lượng đã giữ cho đơn − lượng bị khóa; hai khoản trừ không chồng lặp; không bao gồm hàng đang vận chuyển |
| Thông tin luôn đi cùng chỉ số | Phiên bản định nghĩa thử nghiệm v1, đơn vị, mốc bao phủ đã xác minh, tuổi dữ liệu, trạng thái và hướng xử lý; lần dựng màn hình là mốc riêng |
| Chất lượng đầu vào | Đo trên lô nhận vào trước lọc; giữ số nhận vào, khóa phân biệt, mã kho hợp lệ, số vượt toàn bộ kiểm tra và các bản bị cách ly; kết quả mẫu đối chiếu phải ghi riêng phạm vi mẫu |
| Chủ trách nhiệm | PM quản lý phạm vi và tiêu chí; chủ nguồn kho xác nhận mốc đối soát và sai lệch; đội dữ liệu tính trạng thái, lưu dấu vết và phối hợp phục hồi; trưởng ca xác minh trước hành động |
| Quyền và phản hồi | Trưởng ca chỉ xem kho được phân công; truy vết chi tiết chỉ dành cho người xử lý có quyền; báo bất thường bằng mã kho, mã hàng, mốc và phiên bản, không gửi bản ghi nhạy cảm vào nhóm rộng |
| Mở rộng và khôi phục | Giữ thử nghiệm giới hạn khi còn điều kiện chặn; bỏ cảnh báo chỉ sau đối soát trong phạm vi bị ảnh hưởng, chạy lại kiểm tra và xác nhận của người chịu trách nhiệm |

**Bảng quyết định trạng thái**, xét từ trên xuống trong phạm vi kho/mặt hàng bị ảnh hưởng:

| Ưu tiên | Điều kiện | Hiển thị và hành động |
|---|---|---|
| 1 | Người xem không có quyền | Không trả về số liệu hoặc chi tiết truy vết của kho đó |
| 2 | Đã xác nhận lỗi trọng yếu làm số liệu không còn dùng được, như sai đơn vị | Hiển thị “Tạm ngưng sử dụng”; ẩn giá trị hiện hành, giữ dấu vết cho người xử lý và chuyển sang quy trình xác minh nghiệp vụ |
| 3 | Thiếu mốc bao phủ đã xác minh hoặc mốc nằm sau thời điểm xem | Hiển thị “Chưa xác minh độ tươi”; không tính tuổi âm thành đạt; yêu cầu chủ nguồn kiểm tra mốc và múi giờ |
| 4 | Có mốc hợp lệ nhưng tuổi > 15 phút | Hiển thị mốc, tuổi và “Đang chậm”; chỉ giữ số cũ nếu còn được phép dùng để tham khảo, kèm yêu cầu xác minh trước hành động |
| 5 | Có mốc hợp lệ và tuổi ≤ 15 phút | Hiển thị “Đạt độ tươi tại lần xem này”; trạng thái chất lượng vẫn thể hiện riêng, không suy ra chính xác từ độ tươi |

Lượng âm là một cờ bất thường ở cấp mã hàng × kho: giữ dấu âm để điều tra, chặn dùng giá trị đó cho đề xuất và yêu cầu xác minh. Cờ này không tự làm mọi dữ liệu của các kho khác mất hiệu lực. Trong mọi trạng thái, thử nghiệm vẫn không tự động điều chuyển.

**Mẫu đầu ra tại 09:10:**

| Kho | Nhãn độ tươi | Thông tin chất lượng hiện có | Hướng xử lý |
|---|---|---|---|
| A | Đã đối soát đến 09:00; tuổi 10 phút; đạt lần xem này | Chưa có kết quả chất lượng lô A trong đề bài | Xem trong phạm vi thử nghiệm; không coi nhãn tươi là chứng nhận chính xác |
| B | Đã đối soát đến 08:30; tuổi 40 phút; đang chậm | Lô nhận vào vượt toàn bộ kiểm tra 97%; mẫu đối chiếu khớp 190/200, cần điều tra sai lệch | Xác minh với kho trước khi dựa vào số liệu; theo dõi riêng xử lý độ trễ và chất lượng |
| C | Đã đối soát đến 09:05; tuổi 5 phút; đạt lần xem này | Chưa có kết quả chất lượng lô C trong đề bài | Xem trong phạm vi thử nghiệm; vẫn kiểm tra định nghĩa và cờ bất thường |

Không điền giá trị tồn cụ thể vào mẫu vì đề bài chưa cho số lượng ở cấp mã hàng. Đó là giới hạn đầu vào, không phải lý do để tự tạo số liệu.

**Tiêu chí chấp nhận Given–When–Then:**

1. **Given** kho B đã đối soát đến 08:30, **When** xem lúc 09:10 dù màn hình dựng lúc 09:08, **Then** tuổi là 40 phút và hiện “Đang chậm; xác minh trước khi điều chuyển”, không hiện nhãn tươi theo mốc dựng màn hình.
2. **Given** một kho có mốc hợp lệ 09:00 và không bị chặn bởi quyền/lỗi trọng yếu, **When** xem lúc 09:15, **Then** độ tươi đạt tại biên 15 phút; **When** xem lúc 09:16 mà mốc không đổi, **Then** chuyển sang đang chậm.
3. **Given** nguồn mất mốc đã xác minh hoặc gửi mốc trong tương lai, **When** dựng trạng thái, **Then** hiển thị “Chưa xác minh độ tươi”, tính lần kiểm tra là không đạt khi áp dụng SLO và không thay bằng thời gian dựng màn hình.
4. **Given** lượng tính ra âm, **When** người dùng xem dòng liên quan, **Then** giữ dấu âm, gắn cờ cần xác minh và không cho dùng dòng đó làm đề xuất; không tự sửa về 0.
5. **Given** chủ nguồn đã sửa một lỗi trọng yếu, **When** đường ống chạy xong nhưng chưa đối soát, **Then** chưa bỏ trạng thái tạm ngưng; chỉ khôi phục sau khi đối soát, kiểm tra lại và xác nhận đúng phạm vi bị ảnh hưởng.

### 8.6. Vì sao chọn thiết kế này và xử lý biên

- **Trạng thái theo từng kho:** B chậm không bị che bởi A và C; người dùng biết chính xác nơi cần xác minh. Tách cột chất lượng tránh việc “đạt độ tươi” bị đọc thành “đúng mọi mặt”.
- **Quy tắc có thứ tự ưu tiên:** quyền truy cập và lỗi trọng yếu được xử lý trước nhãn tươi. Một bản ghi rất mới nhưng sai đơn vị không được dùng chỉ vì đạt ngưỡng 15 phút.
- **Định nghĩa nằm cạnh đầu ra:** người dùng phân biệt lượng có thể cam kết với tồn vật lý; phiên bản và dấu vết giúp giải thích khi số quá khứ được sửa hoặc định nghĩa thay đổi.
- **Khôi phục theo kết quả nghiệp vụ:** chạy xử lý thành công chưa chứng minh dữ liệu đúng. Đối soát lại và xác nhận phạm vi tránh xóa cảnh báo sớm, đồng thời giúp tìm các quyết định đã chịu ảnh hưởng.

Hai trường hợp biên quan trọng là **đúng 15 phút vẫn đạt** và **không có mốc thì chưa xác minh**, chứ không phải đạt vì không quan sát thấy lỗi. Nếu cả nguồn ngừng hoạt động nhưng màn hình vẫn truy cập được, giữ nhãn độ tươi/giới hạn sử dụng; không dùng chỉ số sẵn sàng của màn hình để bỏ cảnh báo nguồn.

## 9. Ra mắt, vận hành và quản lý thay đổi

### 9.1. Ra mắt là chuyển giao một lời hứa sử dụng

Trước khi mở rộng từ thử nghiệm, cần có bằng chứng rằng:

- Người dùng hiểu định nghĩa, phạm vi và mốc dữ liệu, đồng thời biết khi nào không nên hành động.
- Các kiểm tra quan trọng có người theo dõi và có cách phản ứng khi không đạt.
- Quyền truy cập đúng đối tượng, chỉ cung cấp dữ liệu cần thiết cho mục đích đã xác định.
- Có kênh phản hồi và người tiếp nhận; lỗi dữ liệu có thể được truy về nguồn hoặc quy tắc liên quan.
- Có cách thu hồi đầu ra sai, thông báo người đã sử dụng và phục hồi trạng thái đáng tin.
- Tiêu chí thành công và điều kiện dừng mở rộng đã được thống nhất trước.

Nên thử với phạm vi nhỏ có chủ đích, không chỉ chọn nhóm dễ đạt nhất rồi suy rộng. Các nguồn hay chậm hoặc nhóm có quy trình khác biệt cần được đưa vào kiểm chứng trước khi hứa phục vụ họ.

### 9.2. Phân biệt sửa số liệu với đổi ý nghĩa

Các thay đổi có thể gây tác động khác nhau:

- Sửa sai dữ liệu lịch sử: con số quá khứ có thể thay đổi nhưng định nghĩa vẫn giữ nguyên.
- Thêm cột tùy chọn: có thể ít rủi ro, nhưng vẫn cần kiểm tra các tích hợp sử dụng cấu trúc cố định.
- Đổi đơn vị từ đồng sang nghìn đồng: có thể không đổi kiểu dữ liệu nhưng làm sai toàn bộ cách diễn giải nếu không thông báo.
- Đổi định nghĩa doanh thu hoặc tồn kho: phá vỡ khả năng so sánh giữa các kỳ nếu người dùng không biết.

Với thay đổi ảnh hưởng cách dùng, cần chỉ ra phiên bản, thời điểm áp dụng, dữ liệu nào được tính lại và thời gian chuyển tiếp. Khi cần, cung cấp song song định nghĩa cũ và mới trong khoảng chuyển đổi đã thỏa thuận. Không âm thầm thay nghĩa của một trường chỉ vì hệ thống vẫn chạy.

### 9.3. Xử lý sự cố theo tác động đến quyết định

Một trình tự phối hợp có thể là:

```text
Phát hiện → Khoanh vùng phạm vi và tác động
          → Hạn chế cách dùng có rủi ro
          → Thông báo trạng thái và cách xử lý tạm thời
          → Sửa nguồn/quy tắc, cập nhật lại dữ liệu cần thiết
          → Đối soát và xác nhận khôi phục
          → Rút kinh nghiệm, cập nhật kiểm soát
```

Thông báo hữu ích cần nói dữ liệu nào bị ảnh hưởng, từ phạm vi thời gian nào, người dùng nên làm gì và lần cập nhật trạng thái tiếp theo. Không khẳng định đã khôi phục chỉ vì đường ống chạy xong; cần kiểm tra kết quả và xem xét những quyết định đã được đưa ra bằng dữ liệu sai.

Khi điều tra, tránh phát tán bản ghi nhạy cảm vào nhóm trao đổi rộng. Dùng thông tin tổng hợp, mã tham chiếu hoặc quyền truy cập phù hợp với nhu cầu xử lý.

## 10. Đo thành công bằng kết quả và mức tin cậy được kiểm chứng

Một bộ đo cân bằng cần nhiều lớp:

| Lớp đo | Ví dụ | Cách đọc |
|---|---|---|
| Kết quả của người dùng | Thời gian chốt quyết định, thời gian đối soát, tỷ lệ phải làm lại | Sản phẩm có làm công việc tốt hơn không? |
| Hành vi có giá trị | Tỷ lệ quyết định trong phạm vi được hỗ trợ có sử dụng dữ liệu đúng cách | Có tham gia quy trình thật hay chỉ được mở thử? |
| Chất lượng và độ tươi | Tỷ lệ đạt kiểm tra quan trọng, mức bao phủ, tuổi dữ liệu theo nguồn | Có giữ lời hứa cung cấp không? |
| Khả năng diễn giải | Người dùng giải thích đúng chỉ số, nhận ra dữ liệu cũ, tìm được nguyên nhân chênh lệch | Họ có hiểu đúng hay chỉ tự tin hơn? |
| Hàng rào an toàn | Sự cố quyết định do dữ liệu sai, truy cập ngoài quyền, tác động lệch giữa nhóm | Giá trị có đi kèm rủi ro không chấp nhận được không? |
| Hiệu quả kinh tế | Chi phí phục vụ một quy trình hoặc một quyết định được hỗ trợ | Mở rộng có bền vững không? |

Để kiểm tra khả năng diễn giải, có thể đưa một tình huống số liệu chênh lệch rồi yêu cầu người dùng tìm định nghĩa, mốc dữ liệu và nêu hành động thích hợp. Việc họ nói “tôi tin báo cáo” không đủ thay cho bằng chứng họ hiểu đúng.

Khi so sánh trước và sau ra mắt, cần ghi nhận những thay đổi khác như sản lượng, đội ngũ, mùa vụ hoặc quy trình. Nếu điều kiện cho phép, tổ chức thử nghiệm theo nhóm hoặc triển khai theo đợt để tạo đối chiếu phù hợp. Không khẳng định sản phẩm là nguyên nhân duy nhất chỉ vì chỉ số kinh doanh tốt lên cùng thời điểm.

Các tín hiệu sử dụng nhiều cũng có thể đánh lừa. Người dùng mở báo cáo liên tục có thể vì nó hữu ích, nhưng cũng có thể vì họ chờ dữ liệu hết chậm. Cần kết hợp số đo với quan sát quy trình và phản hồi có ngữ cảnh.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Nhận mọi yêu cầu “thời gian thực” mà không hỏi quyết định nào cần nhanh | Tăng chi phí nhưng giá trị không tăng tương ứng | Xác định nhịp ra quyết định và hậu quả của độ trễ |
| Dùng thời điểm dựng báo cáo làm thời điểm dữ liệu mới nhất | Người dùng hành động dựa trên dữ liệu cũ mà không biết | Hiển thị riêng mốc nghiệp vụ, mốc bao phủ và lần dựng lại khi cần |
| Gộp chất lượng thành một điểm xanh toàn hệ thống | Che lỗi nghiêm trọng của một nguồn hoặc nhóm | Tách trạng thái theo kho; nếu một kho sai đơn vị thì chặn phạm vi đó dù các kho khác đạt kiểm tra |
| Chỉ đo sau khi loại bản ghi lỗi | Mất dấu mức thiếu hụt thật | Giữ mẫu số đầu vào và thống kê phần bị cách ly |
| Cho rằng kiểm tra hợp lệ chứng minh chính xác | Sai thực tế vẫn đi qua quy tắc | Đối soát với nguồn đáng tin và kiểm tra mẫu có chủ đích |
| Viết tài liệu nhưng không thử mức hiểu của người dùng | Định nghĩa tồn tại nhưng vẫn bị dùng sai | Đưa công thức cạnh chỉ số; yêu cầu trưởng ca giải thích một ca kho chậm và chọn hành động xác minh |
| Mở truy vết cho mọi người để tăng minh bạch | Lộ dữ liệu ngoài nhu cầu | Hiện định nghĩa chung ở màn hình chính; giới hạn bản ghi đối chiếu cho người xử lý và kho được phân quyền |
| Đổi định nghĩa mà giữ nguyên tên và không thông báo | Mất khả năng so sánh, làm hỏng tích hợp | Gắn phiên bản, mốc áp dụng, phạm vi hồi tố; chạy song song định nghĩa cũ/mới trong cửa sổ chuyển tiếp đã thỏa thuận |
| Dùng số lượt xem làm thước đo thành công duy nhất | Tối ưu sự chú ý thay vì kết quả | Đo thời gian chốt quyết định và số thao tác làm lại; quan sát xem lượt mở tăng vì hữu ích hay vì chờ dữ liệu |

## Bài thực hành

Sáu bài dưới đây độc lập, dùng dữ kiện giả định và tăng dần từ xác định giá trị đến thiết kế xử lý ngoại lệ. Không cần kết quả bài trước để làm bài sau; không tự suy mức thiệt hại hoặc tính đại diện của mẫu.

### Bài 1. Lời hứa và cách hiểu chỉ số

**Đầu vào:** Trưởng ca phải xác minh mặt hàng có thể thiếu trước khi quyết định điều chuyển. Chỉ số dự kiến là tồn sổ sách trừ lượng giữ cho đơn và lượng bị khóa, hai khoản trừ không chồng lặp; đơn vị chiếc, cấp mã hàng × kho, không tính hàng đang vận chuyển. Thử nghiệm chưa tự động điều chuyển.

**Đầu ra:** Viết một lời hứa giá trị có người dùng, quyết định, lợi ích cần đo và giới hạn. Soạn ba nhóm thông tin phải hiện cạnh chỉ số để không bị hiểu thành tồn vật lý.

### Bài 2. Đo chất lượng mà không suy quá dữ kiện

**Đầu vào:** Một lô nhận vào có 10.000 bản ghi trước lọc, 9.850 khóa sự kiện phân biệt, 9.800 bản ghi có mã kho hợp lệ và 9.700 bản ghi vượt mọi kiểm tra. Tất cả bản ghi bắt buộc có mã kho; tập lỗi có thể giao nhau. Mẫu riêng 200 bản ghi đối chiếu được 190 bản khớp; chưa biết mẫu có đại diện không.

**Đầu ra:** Tính tỷ lệ đủ mã kho hợp lệ, bản ghi dư do trùng, vượt mọi kiểm tra và khớp trong mẫu. Nêu ít nhất ba kết luận không thể rút ra và lý do không cộng các tỷ lệ lỗi.

### Bài 3. Nhãn trạng thái và các biên thời gian

**Đầu vào:** Lúc xem 09:10, cùng ngày và múi giờ, mốc bao phủ đã xác minh của A là 09:00, B là 08:30, C là 09:05; màn hình dựng lúc 09:08. Tuổi ≤ 15 phút đạt. Hai ca kiểm thử độc lập khác: D không có mốc đã xác minh; E gửi mốc 09:12 trong khi vẫn xem lúc 09:10. Chưa có bằng chứng lỗi chất lượng trọng yếu hay vi phạm quyền trong các ca này.

**Đầu ra:** Viết nhãn và hành động cho A–E. Kiểm tra lại A lúc 09:15 và 09:16 nếu mốc vẫn là 09:00. Giải thích vì sao thời gian dựng màn hình không thay thế mốc bao phủ và vì sao E không được tính tuổi −2 phút là đạt.

### Bài 4. Ưu tiên theo giá trị trực tiếp có giới hạn

**Đầu vào:** X tự động đối soát mã kho và cảnh báo nguồn trễ, tăng chi phí vận hành 4 triệu đồng/tháng, dự kiến giảm 60 giờ đối soát/tháng. Y tăng nhịp cập nhật từ mỗi 10 phút lên mỗi 1 phút, tăng chi phí vận hành 18 triệu đồng/tháng, dự kiến giảm 8 giờ chờ/tháng. Cả hai dùng giá trị quy đổi 150.000 đồng/giờ; chưa biết chi phí xây dựng hay tác động khác.

**Đầu ra:** Tính giá trị trực tiếp ròng mỗi tháng, chọn phương án kiểm chứng trước và nêu ít nhất ba dữ kiện còn thiếu cho quyết định đầu tư. Nêu một điều kiện có thể làm thay đổi ưu tiên, không tự bịa thiệt hại.

### Bài 5. Tiêu chí mở rộng có thể kiểm thử

**Đầu vào:** Nhóm đề xuất thử trong 5 ngày, ba kho A–C, kiểm tra độ tươi mỗi 5 phút từ 08:00 đến trước 18:00 mỗi ngày, dựa trên mốc bao phủ đã xác minh. Ngưỡng tuổi đề xuất là ≤ 15 phút; mục tiêu đề xuất là ≥ 99% lần kiểm tra theo từng kho. Có 5 trưởng ca, mỗi người làm hai tác vụ diễn giải dữ liệu, gồm nhận diện nguồn chậm và chọn hành động xác minh. Chưa có kết quả quan sát; mọi ngưỡng mở rộng còn chờ thống nhất.

**Đầu ra:** Viết hai tiêu chí chấp nhận: một cho độ tươi và một cho diễn giải. Mỗi tiêu chí có mẫu số, ngưỡng, cách thu bằng chứng, người chịu trách nhiệm và hành động khi không đạt. Xử lý rõ lần thiếu mốc; không biến năm ngày thử thành chứng nhận cho cả tháng.

### Bài 6. Bàn giao thay đổi và khôi phục

**Đầu vào:** Trong một thử nghiệm độc lập, dòng hàng M tại kho K ban đầu được hiển thị với tồn sổ sách 100, giữ cho đơn 30, bị khóa 5, cùng được coi là đơn vị chiếc; hai khoản trừ không chồng lặp, không tính hàng đang vận chuyển. Lúc 10:00, mốc đã xác minh là 09:50, tuổi tối đa cho phép 15 phút. Sau đó phát hiện nguồn đang ghi “thùng” nhưng hệ thống đọc là “chiếc”; chưa có tỷ lệ quy đổi được xác nhận. Một lần chạy sửa đã hoàn thành, nhưng nguồn chưa đối soát lại. Trưởng ca chỉ được xem kho K; chưa cho phép tự động điều chuyển.

**Đầu ra:** Tính giá trị hiển thị trước khi phát hiện sai đơn vị và nêu giới hạn của kết quả đó. Viết bảng quyết định tối thiểu ba trạng thái: trước phát hiện, đang có lỗi, sau lần chạy sửa chưa đối soát. Viết ba tiêu chí Given–When–Then cho điều kiện chặn, khôi phục và quyền xem; kèm ba thông tin cần công bố nếu phải thay định nghĩa chỉ số.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Bài 1:** “Giúp trưởng ca nhận diện mặt hàng cần xác minh trước khi quyết định điều chuyển, nhằm giảm thời gian đối soát và thao tác làm lại; bản thử chưa tự động điều chuyển.” Ba nhóm thông tin là: (a) công thức và trạng thái bị trừ, không đếm chồng; (b) cấp mã hàng × kho và đơn vị chiếc; (c) mốc bao phủ, giới hạn không bao gồm hàng đang vận chuyển và cờ bất thường. Các thông tin này ngăn việc dùng lượng có thể cam kết như lượng tồn vật lý; lợi ích vẫn phải đo chứ không coi lời hứa là kết quả.
2. **Bài 2:** Đủ mã kho hợp lệ = 9.800/10.000 = **98%**; số dư do trùng = 150, tỷ lệ = **1,5%**; vượt mọi kiểm tra = **97%**; khớp trong mẫu = **95%**. Không suy được độ chính xác của toàn kho, số sự kiện thật chưa đến, hay SLO cả tháng từ các số này. Không cộng 2% thiếu/không hợp lệ mã kho với 1,5% dư do trùng vì cùng bản ghi có thể thuộc hai nhóm; 97% vượt kiểm tra cũng không chứng minh đúng thực tế.
3. **Bài 3:** A: “Đến 09:00; tuổi 10 phút; đạt độ tươi lần xem này”; B: “Đến 08:30; tuổi 40 phút; đang chậm, xác minh trước hành động”; C: “Đến 09:05; tuổi 5 phút; đạt độ tươi lần xem này”. A/C vẫn phải tuân giới hạn thử nghiệm, không tự động điều chuyển. D: “Chưa xác minh độ tươi; liên hệ chủ nguồn”; E: “Mốc thời gian bất thường; chưa xác minh độ tươi; kiểm tra múi giờ/mốc nguồn”. A đạt ở 09:15 và chậm ở 09:16. Mốc dựng màn hình chỉ chứng minh phần hiển thị vừa được tạo; tuổi âm là tín hiệu mốc không hợp lệ, không phải dữ liệu đặc biệt tươi.
4. **Bài 4:** X: 60 × 150.000 − 4.000.000 = **5.000.000 đồng/tháng**; Y: 8 × 150.000 − 18.000.000 = **−16.800.000 đồng/tháng**. Ưu tiên kiểm chứng X theo phạm vi lợi ích đã cho. Cần thêm chi phí xây dựng, mức chắc chắn và tính lặp lại của giờ tiết kiệm, khả năng chuyển thời gian thành giá trị, tác động đến quyết định và rủi ro. Y có thể cần đánh giá lại nếu có bằng chứng một nhóm quyết định thực sự cần dữ liệu dưới một phút; chưa có bằng chứng đó nên không gán thêm lợi ích để đảo lựa chọn.
5. **Bài 5:** Một phương án **đề xuất, chờ phê duyệt** là: (a) đội dữ liệu ghi kết quả 600 lần kiểm tra dự kiến/kho trong 5 ngày: 120 lần/ngày × 5; mỗi kho cần ít nhất 594/600 lần đạt tuổi ≤ 15 phút. Thiếu mốc hoặc thiếu lần đo tính không đạt, không xóa khỏi mẫu số; giữ cảnh báo và chưa mở rộng kho không đạt. Chủ nguồn xác minh các lần mất mốc. (b) PM quan sát 10 tác vụ của 5 trưởng ca, chấm theo quy tắc đúng cả nguồn chậm lẫn hành động xác minh; đề xuất 10/10 tác vụ đúng. Nếu không đạt, sửa nhãn/hướng dẫn, tiếp tục giới hạn và thử lại với tình huống tương đương. Ngay cả khi đạt, đây chỉ là bằng chứng cho phạm vi thử nhỏ, chưa đại diện mọi người dùng hay chứng minh SLO cả tháng.
6. **Bài 6:** Trước phát hiện, phép tính theo giả định cùng đơn vị cho **100 − 30 − 5 = 65 chiếc**, tuổi 10 phút đạt. Kết quả này chỉ hợp lệ dưới giả định đơn vị nguồn đúng; phát hiện sai đơn vị làm mất cơ sở sử dụng, không được tự quy đổi. Bảng trạng thái: trước phát hiện → hiển thị 65 với định nghĩa/mốc/giới hạn; lỗi đơn vị → tạm ngưng giá trị hiện hành, xác minh nguồn, rà phạm vi và quyết định đã chịu ảnh hưởng; chạy sửa chưa đối soát → vẫn tạm ngưng vì chưa đủ bằng chứng khôi phục. Ba tiêu chí: **Given** sai đơn vị đã xác nhận, **When** xem K/M, **Then** chặn dùng giá trị dù tuổi đạt; **Given** sửa xong nhưng chưa đối soát, **When** yêu cầu mở lại, **Then** giữ chặn cho đến khi xác nhận đơn vị, đối soát, kiểm tra lại cả chất lượng và độ tươi; **Given** trưởng ca chỉ có quyền K, **When** yêu cầu kho khác, **Then** không trả số liệu/truy vết kho đó. Nếu đổi định nghĩa, công bố phiên bản và ý nghĩa mới, thời điểm áp dụng/cửa sổ chuyển tiếp, dữ liệu quá khứ nào được tính lại và cách so sánh với định nghĩa cũ. Như vậy khôi phục và đổi nghĩa đều có bằng chứng, không âm thầm thay số.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một API trả lời thành công vẫn có thể không giữ được lời hứa của sản phẩm dữ liệu?
2. “Số bản ghi có trường bắt buộc” và “số sự kiện thật đã được thu thập” đo hai vấn đề khác nhau thế nào?
3. Khi nguồn không có giao dịch mới, có được kết luận nguồn đang chậm chỉ từ thời gian của sự kiện cuối cùng không? Vì sao?
4. Phân biệt SLI, SLO và SLA. Một mục tiêu nội bộ có tự trở thành SLA không?
5. Tại sao giải thích yếu tố đóng góp vào dự đoán không chứng minh quan hệ nhân quả hoặc dự đoán đúng?
6. Điều gì có thể xảy ra khi số lượt mở báo cáo tăng mà nhóm chỉ xem đó là bằng chứng giá trị tăng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. API có thể sẵn sàng nhưng trả dữ liệu cũ, sai hoặc khó hiểu. Sẵn sàng chỉ đo truy cập được; cần đo riêng độ tươi, chất lượng và việc đầu ra có giúp quyết định đúng phạm vi không.
2. Chỉ số thứ nhất đo tính đầy đủ ở cấp trường trên tập bản ghi đang xét. Chỉ số thứ hai cần biết tập sự kiện thật kỳ vọng từ nguồn; có đủ trường trong các bản đã nhận không chứng minh không bỏ sót giao dịch.
3. Không. Nguồn có thể không phát sinh giao dịch nhưng vẫn hoạt động; cũng có thể mất kết nối. Cần tín hiệu sức khỏe nguồn và mốc bao phủ đã xác minh, không dùng thời gian sự kiện cuối như bằng chứng duy nhất.
4. SLI là chỉ báo được đo, SLO là mục tiêu cho chỉ báo, SLA là thỏa thuận dịch vụ với điều khoản cụ thể. Mục tiêu nội bộ chưa được thỏa thuận không tự tạo thành SLA, nên PM phải gọi đúng tên khi trao đổi với người dùng.
5. Đóng góp mô tả cách mô hình tạo đầu ra theo phương pháp giải thích được chọn; mối liên hệ có thể do tương quan hoặc yếu tố khác. Cần đánh giá độ đúng và bằng chứng nhân quả riêng, tránh dùng giải thích dễ đọc để tạo niềm tin vượt bằng chứng.
6. Người dùng có thể mở liên tục để chờ nguồn hết trễ hoặc so sánh số liệu bất nhất. Chỉ số sử dụng tăng vì phát sinh công sức; cần quan sát tác vụ, thời gian quyết định và thao tác làm lại để xác định giá trị thật.

</details>

## Checklist nghiệm thu

- [ ] Nêu rõ người dùng, quyết định được hỗ trợ, giá trị cần kiểm chứng và hành động chưa được phép tự động hóa.
- [ ] Mỗi chỉ số quan trọng có công thức, đơn vị, cấp độ, phạm vi loại trừ, quy tắc thiếu/âm và phiên bản định nghĩa.
- [ ] Kiểm tra chất lượng ghi rõ mẫu số trước lọc, cửa sổ đo và các lát cắt; theo dõi dữ liệu cách ly thay vì âm thầm loại bỏ.
- [ ] Phân biệt kết quả kiểm tra hợp lệ với độ chính xác thực tế; mẫu đối chiếu có ghi phạm vi và giới hạn suy rộng.
- [ ] Độ tươi dùng mốc bao phủ có căn cứ theo từng nguồn/kho; lần dựng màn hình được ghi riêng.
- [ ] Có ca kiểm thử đúng ngưỡng, vượt ngưỡng, thiếu mốc và mốc tương lai; thiếu tín hiệu không được tự coi là đạt.
- [ ] Tách trạng thái chất lượng, độ tươi và khả năng truy cập; lỗi trọng yếu chặn sử dụng dù các chỉ số khác đạt.
- [ ] Người dùng thấy ngay giới hạn và hành động cần làm khi dữ liệu chậm, sai hoặc chưa xác minh; có kiểm thử diễn giải bằng tác vụ.
- [ ] Quyền xem, truy vết và báo lỗi chỉ cấp theo nhu cầu; đã kiểm thử không rò dữ liệu của kho ngoài quyền.
- [ ] Mỗi sự cố có người chịu trách nhiệm, phạm vi ảnh hưởng, cách xử lý tạm thời và bằng chứng cần có trước khôi phục.
- [ ] Thay đổi ý nghĩa có phiên bản, mốc áp dụng, phạm vi tính lại lịch sử và kế hoạch chuyển tiếp cho người sử dụng.
- [ ] Tiêu chí thử nghiệm/mở rộng có ngưỡng, cửa sổ, chủ trách nhiệm, điều kiện dừng; đo kết quả quyết định và chi phí thay vì chỉ lượt mở.

## Kết luận

Quản trị sản phẩm dữ liệu là quản trị một lời hứa giúp người dùng ra quyết định bằng dữ liệu phù hợp. Chất lượng cho biết dữ liệu đáng dùng đến mức nào; độ tươi cho biết nó phản ánh tình hình đến đâu; khả năng diễn giải giúp người dùng hiểu, kiểm tra và sử dụng đúng giới hạn.

Hãy bắt đầu từ quyết định cần hỗ trợ, chọn tiêu chí có thể đo và gắn mỗi cam kết với người chịu trách nhiệm. Ưu tiên những cải tiến làm giảm sai lệch hoặc công sức thật, ra mắt có điều kiện và kiểm chứng kết quả. Dữ liệu đáng tin không chỉ là dữ liệu đúng trong hệ thống, mà còn phải được hiểu đúng và dùng đúng trong công việc.

## Tài liệu tham khảo

1. [W3C — Data on the Web Best Practices: Data Quality Vocabulary](https://www.w3.org/TR/vocab-dqv/)
   Tra cứu cách mô tả chiều chất lượng, chỉ số và kết quả đo; đây là Working Group Note, không phải Recommendation quy định một ngưỡng chất lượng chung.
2. [W3C — PROV-O: The PROV Ontology](https://www.w3.org/TR/prov-o/)
   Tra cứu mô hình thực thể, hoạt động và tác nhân để diễn tả nguồn gốc, bước biến đổi và trách nhiệm trong truy nguyên dữ liệu.
3. [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/)
   Tra cứu cách chọn chỉ báo, mục tiêu mức dịch vụ và ngân sách lỗi; áp dụng để xây cam kết có thể đo thay vì chỉ công bố lịch chạy.
4. [W3C — Data Catalog Vocabulary (DCAT), Version 3](https://www.w3.org/TR/vocab-dcat-3/)
   Tra cứu siêu dữ liệu cho tập dữ liệu và danh mục, hỗ trợ mô tả, khám phá và trao đổi thông tin về sản phẩm dữ liệu.
