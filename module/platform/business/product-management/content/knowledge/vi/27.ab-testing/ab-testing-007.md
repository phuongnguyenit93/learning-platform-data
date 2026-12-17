# Ngăn nhiễm chéo giữa nhóm và xử lý hiệu ứng mạng lưới

> **Trọng tâm bài học:** Nhận diện khi nào A/B theo người dùng bị ảnh hưởng bởi nhận diện sai, tương tác giữa người dùng hoặc cạnh tranh nguồn lực. **Nguyên tắc cốt lõi:** Chọn đơn vị ngẫu nhiên hóa và đại lượng tác động theo quyết định triển khai, không coi chênh lệch A/B ở một mức độ phủ là lợi ích khi bật cho toàn bộ sản phẩm.

## Mục tiêu học tập

- Phân biệt nhiễm chéo do phân phối sai phiên bản với lan truyền tích cực và cạnh tranh nguồn lực.
- Lập bản đồ đường tác động giữa các đơn vị để chọn cụm, thị trường hoặc khối thời gian phù hợp.
- Tính và giải thích riêng tác động trực tiếp, tác động lan truyền và tác động trung bình của chính sách độ phủ.
- Thiết kế bản đặc tả thử nghiệm có quy tắc gán nhóm, ghi nhận tiếp xúc, xử lý ngoại lệ và phân tích đúng đơn vị.
- Phát hiện kết luận vượt quá bằng chứng, đặc biệt khi có ít cụm độc lập, tồn lưu hoặc tương tác vượt biên.

Trong thử nghiệm A/B, việc gán mỗi người dùng vào A hoặc B chưa bảo đảm hai nhóm thực sự tách biệt. Một người có thể thấy cả hai phiên bản qua nhiều thiết bị. Người được dùng tính năng mới có thể thay đổi hành vi của đồng nghiệp chưa được dùng. Trong sàn giao dịch, ưu đãi cho một bên có thể thay đổi giá, thời gian chờ và cơ hội giao dịch của bên còn lại.

Vấn đề của Product Manager không chỉ là “chia nhóm có đúng 50/50 không”, mà còn là: **đơn vị nào cần được chia nhóm để phép so sánh trả lời đúng quyết định sản phẩm?** Bài học này trình bày cách nhận diện nhiễm chéo, thiết kế thử nghiệm có tương tác giữa người dùng và diễn giải kết quả mà không nhầm tác động cục bộ với hiệu quả khi triển khai rộng.

## 1. Phân biệt nhiễm chéo triển khai và hiệu ứng lan truyền

### 1.1. Nhiễm chéo do triển khai

Nhiễm chéo triển khai xảy ra khi trải nghiệm thực tế không còn tuân thủ cách gán nhóm đã thiết kế. Ví dụ:

- Người dùng thuộc A trên ứng dụng nhưng thuộc B trên website.
- Tài khoản được phân vào A, nhưng một thành viên dùng chung tài khoản đã bật cấu hình B.
- Người dùng bị chia nhóm lại sau mỗi phiên, nên lúc thấy A, lúc thấy B trong cùng quá trình ra quyết định.
- Bộ nhớ đệm hoặc cấu hình phía máy chủ trả về phiên bản sai nhóm.
- Một liên kết chia sẻ mở thẳng giao diện B cho người được gán A.

Đây chủ yếu là vấn đề nhận diện, phân phối tính năng và ghi nhận dữ liệu. Cần sửa hệ thống trước khi kỳ vọng phân tích thống kê giải quyết được.

### 1.2. Hiệu ứng lan truyền giữa các đơn vị

Hiệu ứng lan truyền, còn gọi là spillover hay interference, xảy ra khi kết quả của một đơn vị phụ thuộc vào việc đơn vị khác được can thiệp. Người thuộc A vẫn có thể luôn thấy đúng giao diện A, nhưng hành vi của họ chịu tác động từ người thuộc B.

Ví dụ trong công cụ cộng tác:

1. B nhận gợi ý soạn nội dung tốt hơn.
2. B tạo tài liệu dễ hiểu hơn và chia sẻ cho A.
3. A xử lý công việc nhanh hơn dù không được bật tính năng.

Không nhất thiết có lỗi phần mềm ở đây. Đây có thể chính là giá trị của sản phẩm. Nếu cố “làm sạch” bằng cách loại A từng nhận tài liệu từ B, nhóm có thể loại bỏ một phần cơ chế mà họ muốn đo.

### 1.3. Hiệu ứng mạng lưới không đồng nghĩa với mọi dạng nhiễu

Hiệu ứng mạng lưới là trường hợp giá trị sản phẩm đối với một người phụ thuộc vào sự tham gia hoặc hành vi của người khác. Nó có thể là:

- **Cùng phía:** thêm đồng nghiệp tham gia làm công cụ cộng tác hữu ích hơn.
- **Khác phía:** thêm người bán tạo lựa chọn cho người mua; thêm người mua làm nền tảng hấp dẫn hơn với người bán.
- **Tích cực:** nội dung, thanh khoản hoặc sự phối hợp được cải thiện.
- **Tiêu cực:** tắc nghẽn, cạnh tranh tài nguyên, tranh giành đơn hàng hoặc tăng thời gian chờ.

Một bản cập nhật chậm hoặc một chiến dịch marketing diễn ra cùng lúc có thể ảnh hưởng cả hai nhóm nhưng không phải lúc nào cũng là hiệu ứng mạng lưới. Cần mô tả đường tác động cụ thể thay vì gom mọi sai lệch vào nhãn “network effect”.

| Hiện tượng | Ví dụ | Hướng xử lý chính |
|---|---|---|
| Một người thấy hai biến thể | Đăng xuất rồi đăng nhập làm đổi nhóm | Nhận diện ổn định, gán nhóm bền vững |
| Người A nhận tác động từ người B | B chia sẻ tài liệu tốt hơn cho A | Chọn đơn vị ngẫu nhiên hóa và mô hình lan truyền |
| Hai nhóm tranh cùng nguồn lực | B nhận ưu tiên nên A có ít cơ hội ghép cặp | Thiết kế theo thị trường hoặc thời gian, đo cả hệ thống |
| Cả hai nhóm chịu cú sốc ngoài | Mất điện ở một vùng | Thiết kế chặn/phân tầng, kiểm tra dữ liệu và bối cảnh |

## 2. Vì sao A/B theo người dùng có thể trả lời sai câu hỏi?

### 2.1. Giả định “kết quả chỉ phụ thuộc nhóm của chính mình”

Trong mô hình A/B đơn giản, kết quả tiềm năng của người dùng i được viết là `Y_i(z_i)`, với `z_i = 0` cho đối chứng và `z_i = 1` cho can thiệp. Cách viết này ngầm bỏ qua việc người khác thuộc nhóm nào.

Khi có tương tác, cần nghĩ theo dạng:

```text
Y_i(z_i, z_-i)

z_i:   nhóm của người i
z_-i:  cách phân nhóm những người khác có thể ảnh hưởng đến i
```

Giả định không có tương tác giữa các đơn vị thường được nhắc đến như một phần của SUTVA. Một phần khác của SUTVA liên quan đến việc can thiệp có được xác định rõ, không có các phiên bản ẩn mang ý nghĩa khác nhau hay không. “Không nhiễm chéo” vì vậy không chỉ là một kiểm tra chia nhóm ngẫu nhiên.

A/B cấp người dùng vẫn có thể ước lượng một tương phản có ý nghĩa dưới cơ chế phân nhóm cụ thể. Sai lầm là coi tương phản đó mặc nhiên bằng hiệu quả của chính sách “bật cho tất cả”.

### 2.2. Hai nguồn sai lệch cần tách riêng

**Sai mục tiêu đo lường:** tỷ lệ bật 50% tạo môi trường tương tác khác tỷ lệ bật 100%. Một tính năng có lợi khi ít người dùng chưa chắc có lợi khi tất cả cùng dùng.

**Sai độ bất định:** người dùng trong cùng nhóm làm việc, hộ gia đình hoặc thị trường có kết quả tương quan. Phân tích họ như các quan sát độc lập có thể tạo khoảng tin cậy quá hẹp.

Tăng số sự kiện không tự sửa được cả hai vấn đề. Một thử nghiệm có hàng triệu lượt xem nhưng chỉ vài thị trường độc lập vẫn có thể có ít thông tin để so sánh ở cấp thị trường.

### 2.3. Nhiễm chéo không phải lúc nào cũng làm hiệu ứng nhỏ đi

Nếu can thiệp giúp B và lan lợi ích sang A, chênh lệch B trừ A có thể bị thu hẹp so với đối chứng hoàn toàn không được tiếp xúc. Nhưng đây không phải quy luật chung.

- B được ưu tiên ghép cặp có thể làm kết quả A xấu đi, khiến chênh lệch nhìn có vẻ lớn.
- B tạo thêm nhu cầu có thể làm tắc nghẽn toàn hệ thống, ảnh hưởng ngược lại cả B.
- Tính năng cộng tác có thể chỉ hữu ích khi đủ nhiều thành viên cùng có, khiến A/B cá nhân bỏ sót giá trị của triển khai toàn nhóm.

Không nên “hiệu chỉnh” kết quả bằng một hệ số nhiễm chéo tùy ý hoặc mặc định kết quả hiện tại là ước lượng bảo thủ.

## 3. Viết câu hỏi quyết định trước khi chọn thiết kế

Trước khi chạy thử nghiệm, PM cần thống nhất với nhóm dữ liệu và kỹ thuật bốn điều.

### 3.1. Quyết định cần được hỗ trợ

Các câu hỏi dưới đây không tương đương:

- Một người được bật tính năng có làm tốt hơn người chưa được bật khi khoảng một nửa đồng nghiệp có tính năng không?
- Bật cho cả nhóm làm việc có cải thiện kết quả của toàn nhóm không?
- Tăng tỷ lệ người được dùng từ 25% lên 75% tạo thêm lợi ích hay tắc nghẽn?
- Bật cho tất cả người mua và người bán trong một thị trường có cải thiện tổng giá trị giao dịch không?

Câu hỏi đầu có thể cần tác động trực tiếp. Các câu hỏi sau cần hiệu quả chính sách ở cấp nhóm hoặc hệ thống.

### 3.2. Định nghĩa can thiệp và đối chứng

Mô tả rõ:

- Tính năng được bật ở tài khoản, không gian làm việc, cửa hàng hay toàn thị trường.
- Ai đủ điều kiện trước khi chia nhóm.
- Việc bật có thay đổi nội dung được tạo, giá, quyền truy cập, thứ tự ưu tiên hay nguồn cung không.
- Người chưa được bật có thể nhận nội dung hoặc lợi ích từ người được bật qua đường nào.
- Thời điểm bắt đầu, thời gian ổn định và kỳ đo kết quả.

“Nút mới” có thể tạo một tài liệu tồn tại lâu dài. Tác động không kết thúc chỉ vì người dùng đóng màn hình.

### 3.3. Chọn đại lượng tác động cần ước lượng

Một số đại lượng hữu ích:

| Đại lượng | So sánh về ý tưởng | Câu hỏi sản phẩm |
|---|---|---|
| Tác động trực tiếp | Người được bật và chưa bật trong cùng môi trường tiếp xúc xác định | Quyền dùng tính năng giúp người nhận thêm bao nhiêu? |
| Tác động lan truyền lên người chưa bật | Người chưa bật trong môi trường có can thiệp và người chưa bật trong môi trường không can thiệp | Có lợi ích hoặc tổn hại gián tiếp không? |
| Tác động tổng thể của chính sách | Kết quả trung bình của toàn bộ quần thể dưới hai chính sách bật khác nhau | Triển khai chính sách nào có lợi hơn? |
| Tác động lên người được bật so với đối chứng thuần | Người được bật trong một môi trường tiếp xúc và người chưa bật trong môi trường không can thiệp | Người nhận hưởng cả tác động trực tiếp và môi trường khác biệt ra sao? |

Tên gọi trong tài liệu nghiên cứu có thể khác nhau. Đừng chỉ ghi “total effect”. Hãy viết cả nhóm nào, môi trường nào và mẫu số nào được so sánh.

### 3.4. Chọn trọng số phù hợp với quyết định

Trung bình trên người dùng khác trung bình trên nhóm. Một tổ chức 1.000 người và một tổ chức 10 người không nên mặc nhiên có trọng số giống nhau nếu câu hỏi là lợi ích trung bình mỗi người. Ngược lại, nếu quyết định liên quan đến tỷ lệ tổ chức thành công, đơn vị tổ chức có thể là mục tiêu đúng.

Cách chọn mẫu, ngẫu nhiên hóa, tổng hợp và ước lượng phải cùng phục vụ mục tiêu đã chọn. Kích thước nhóm chênh lệch lớn cần được xử lý trong thiết kế và phân tích, không chỉ thêm một cột vào báo cáo cuối.

## 4. Lập bản đồ đường lan truyền

### 4.1. Bắt đầu từ hành trình sản phẩm

Vẽ một chuỗi ngắn:

```mermaid
flowchart TD
    A["Gán can thiệp cho đơn vị B"] --> B["Thay đổi trải nghiệm hoặc hành vi của B"]
    B --> C["Nội dung, thông báo hoặc tài nguyên thay đổi"]
    C --> D["Đơn vị A tiếp xúc qua chia sẻ"]
    C --> E["A và B cạnh tranh nguồn lực dùng chung"]
    D --> F["Kết quả của A thay đổi dù vẫn thấy phiên bản A"]
    E --> F
    B --> G["Kết quả trực tiếp của B thay đổi"]
    F --> H["Kết quả toàn hệ thống theo chính sách độ phủ"]
    G --> H
```

Ví dụ, tính năng gợi ý lịch họp có thể ảnh hưởng người tổ chức, người được mời, phòng họp dùng chung và các cuộc họp khác bị dời lịch. “Người dùng” không còn là biên tách tự nhiên.

### 4.2. Chọn dữ liệu quan hệ có trước can thiệp

Nguồn quan hệ có thể là thành viên nhóm, giao dịch trước đây, lời mời, khu vực phục vụ hoặc quan hệ chia sẻ. Chỉ lấy mức dữ liệu cần thiết cho thiết kế và tuân thủ quyền truy cập.

Ưu tiên quan hệ được xác định trước khi thử nghiệm. Nếu tính năng làm tăng số bạn bè hoặc số giao dịch, dùng mạng quan hệ phát sinh sau can thiệp để định nghĩa lại nhóm có thể gây sai lệch lựa chọn.

Một người có thể thuộc nhiều không gian làm việc. Khi đó cần biết:

- Họ có mang kiến thức hoặc nội dung từ nhóm này sang nhóm khác không?
- Can thiệp có tách được theo từng không gian hay chỉ theo tài khoản?
- Có nên dùng một cụm bao gồm các nhóm liên thông, hay chọn một thiết kế khác?

Không có quy tắc “random theo workspace” đúng cho mọi sản phẩm B2B.

### 4.3. Những chỉ báo chẩn đoán nên có

- Tỷ lệ đơn vị nhận sai phiên bản so với nhóm đã gán.
- Tỷ lệ tài khoản hoặc thiết bị xuất hiện ở nhiều biến thể.
- Tỷ lệ tương tác đi qua biên giữa các cụm khác nhóm.
- Tỷ lệ người đối chứng nhận nội dung, lời mời hoặc dịch vụ được tạo từ can thiệp.
- Tỷ lệ người đi qua nhiều thị trường hoặc khu vực thử nghiệm.
- Phân bố mức tiếp xúc theo nhóm, không chỉ một số trung bình.

Với mạng vô hướng và cạnh có trọng số xác định trước, một chỉ báo có thể là:

```text
Tỷ trọng tương tác cắt biên =
  tổng trọng số cạnh nối hai cụm khác nhóm
  / tổng trọng số cạnh trong mạng được quan sát
```

Chỉ báo này là chẩn đoán thiết kế, không phải hệ số để sửa hiệu ứng. Mạng có thể bỏ sót tương tác ngoài ứng dụng; một cạnh hiếm nhưng rất quan trọng vẫn có thể gây lan truyền lớn. Ngưỡng chấp nhận phải dựa trên cơ chế sản phẩm, không lấy một tỷ lệ cố định áp cho mọi thử nghiệm.

## 5. Ngăn nhiễm chéo do triển khai trước

### 5.1. Gán nhóm ổn định tại đúng cấp

- Dùng định danh bền vững tương ứng với đơn vị thử nghiệm.
- Gán nhóm một lần theo cơ chế ngẫu nhiên hóa đã thiết kế, rồi lưu hoặc tái tạo nhất quán.
- Đồng bộ quyết định giữa website, ứng dụng, dịch vụ nền và các bề mặt liên quan.
- Xác định trước chính sách cho người chưa đăng nhập rồi đăng nhập.
- Không đổi nhóm vì người dùng vừa trở nên tích cực hoặc vừa đạt một kết quả tốt.

Có thể dùng phép băm ổn định kết hợp mã thử nghiệm để phân nhóm. Tuy nhiên, một hàm băm không tự giải quyết danh tính trùng, tài khoản dùng chung hay mối quan hệ giữa các đơn vị.

### 5.2. Tách ba lớp dữ liệu

1. **Assignment:** đơn vị được gán nhóm nào, thời điểm nào, phiên bản quy tắc nào.
2. **Delivery/exposure:** hệ thống đã phân phối biến thể gì, người dùng thực sự tiếp xúc ra sao.
3. **Outcome:** kết quả được đo theo định nghĩa nào và cửa sổ thời gian nào.

Giữ ba lớp riêng giúp phân biệt “được gán B nhưng chưa mở tính năng” với “được gán A nhưng nhận nhầm B”. Việc không dùng tính năng sau khi được gán không phải lý do tự động loại khỏi phân tích.

### 5.3. Kiểm tra trước khi đo tác động

Dùng môi trường kiểm thử và, khi phù hợp, một giai đoạn A/A để xác nhận:

- Một đơn vị không bị đổi nhóm bất thường.
- Cờ tính năng và nhật ký phân nhóm khớp nhau.
- Đăng nhập, đổi thiết bị, cập nhật ứng dụng và đường dẫn chia sẻ không làm sai chính sách.
- Phân bổ cụm và quy mô cụm đúng thiết kế.
- Mẫu số và mã sự kiện không thay đổi khác nhau giữa A và B.

A/A có thể phát hiện lỗi hệ thống hoặc phân tích, nhưng không chứng minh một tính năng thật sẽ không tạo hiệu ứng mạng lưới. Tính năng chưa bật thì đường lan truyền của nó có thể chưa xuất hiện.

## 6. Chọn thiết kế theo cơ chế tương tác

### 6.1. Ngẫu nhiên hóa theo cụm tự nhiên

Gán toàn bộ nhóm làm việc, tổ chức, hộ gia đình, trường học hoặc cửa hàng vào cùng biến thể.

**Phù hợp khi:** phần lớn tương tác diễn ra trong cụm và ít ảnh hưởng giữa các cụm.

**Lợi ích:** đo được tác động của chính sách bật cho cả cụm; giảm tương tác cắt biên.

**Đánh đổi:** ít đơn vị độc lập hơn, kích thước cụm không đều, khó cân bằng và cần cỡ mẫu lớn hơn ở cấp cụm.

Nên tạo cụm từ dữ liệu trước thử nghiệm, cân bằng hoặc phân tầng theo quy mô, mức sử dụng trước đó và đặc điểm quan trọng. Chính sách cho người mới tham gia cụm cần được định trước. Không chuyển người sang cụm khác để làm đẹp kết quả sau khi quan sát dữ liệu.

### 6.2. Ngẫu nhiên hóa theo cụm mạng quan hệ

Khi không có biên tổ chức rõ, có thể phân mạng quan hệ thành các cụm để giảm số cạnh cắt biên rồi ngẫu nhiên hóa các cụm.

Thiết kế tốt cần cân bằng nhiều mục tiêu:

- Ít quan hệ quan trọng đi qua biên.
- Đủ số cụm cho suy luận.
- Không để một cụm chiếm gần hết mẫu.
- Quy mô và đặc điểm cụm có thể so sánh.
- Cơ chế tạo cụm được cố định trước khi quan sát kết quả thử nghiệm.

Cắt ít cạnh không có nghĩa là không còn lan truyền. Nếu một người có ảnh hưởng lớn kết nối mọi cụm hoặc nội dung lan rộng qua đề xuất toàn hệ thống, thiết kế này có thể không đủ.

### 6.3. Thử nghiệm độ phủ với ngẫu nhiên hóa hai tầng

Để đo việc tỷ lệ người được bật ảnh hưởng thế nào đến cả người nhận và người chưa nhận, có thể:

1. Ngẫu nhiên hóa các cụm vào những mức độ phủ, ví dụ 0%, 50% và 100%.
2. Trong cụm 50%, ngẫu nhiên hóa người đủ điều kiện để chọn ai được bật.
3. So sánh kết quả theo nhóm chính sách và trạng thái nhận can thiệp đã thiết kế.

Ở mức 50%, có cả người được bật và chưa bật để đánh giá tác động trực tiếp trong môi trường đó. Ở mức 0%, có đối chứng thuần. Ở mức 100%, đo được chính sách bật toàn cụm, nhưng không có người chưa bật trong cùng cụm để ước lượng trực tiếp tác động riêng tại độ phủ 100% bằng một chênh lệch đơn giản.

Thiết kế này tốn mẫu và vận hành hơn A/B thông thường. Chỉ nên dùng khi câu hỏi độ phủ thực sự ảnh hưởng quyết định sản phẩm và có đủ cụm độc lập.

### 6.4. Ngẫu nhiên hóa theo thị trường hoặc địa lý

Phù hợp khi nguồn cung, nhu cầu, giá hoặc năng lực phục vụ được chia theo thị trường tương đối tách biệt.

Ví dụ, thử cơ chế ghép cặp mới trong một số vùng và giữ vùng khác làm đối chứng. Toàn bộ hai phía liên quan trong một thị trường có thể cần cùng chính sách. Chỉ chia người mua mà giữ chung nguồn người bán chưa chắc ngăn được ảnh hưởng chéo.

Cần kiểm tra:

- Người bán, tài xế hoặc người mua có hoạt động ở nhiều vùng không.
- Hệ thống định giá, phân bổ ngân sách hoặc tồn kho có dùng chung toàn nền tảng không.
- Có quá ít thị trường hoặc các thị trường quá khác nhau không.
- Ranh giới địa lý có thực sự tương ứng với ranh giới cạnh tranh và phục vụ không.

Ghép cặp thị trường theo dữ liệu trước thử nghiệm rồi ngẫu nhiên hóa trong cặp có thể cải thiện cân bằng. Không nên lựa chọn cặp bằng kết quả sau can thiệp.

### 6.5. Switchback: luân phiên chính sách theo thời gian

Trong một thị trường dùng chung nguồn lực, có thể cho toàn thị trường luân phiên A/B theo các khối thời gian được ngẫu nhiên hóa, thay vì cho người dùng A và B cạnh tranh đồng thời.

**Hữu ích khi:** không thể tạo nhiều thị trường độc lập và tác động có thể đảo ngược đủ nhanh.

**Điều kiện quan trọng:**

- Khối đủ dài để hệ thống phản ứng và đo được kết quả cần thiết.
- Lịch A/B cân bằng theo giờ, ngày trong tuần hoặc chu kỳ nhu cầu liên quan.
- Có kế hoạch cho độ trễ, tác động tồn lưu và tương quan theo thời gian.
- Có khoảng chuyển tiếp hoặc washout nếu cần, được xác định trước dựa trên cơ chế sản phẩm.
- Kết quả phát sinh muộn được gắn với chính sách và cửa sổ đo đã định, không tùy ý gán theo thời điểm sự kiện xuất hiện.

Không chỉ luân phiên A vào buổi sáng, B vào buổi tối rồi coi đó là ngẫu nhiên. Cũng không mặc định mỗi đơn hàng trong một khối là quan sát độc lập.

Switchback thường không phù hợp cho can thiệp làm người dùng học kỹ năng mới, thay đổi quan hệ bền vững hoặc tạo nội dung lưu lại lâu dài. Tắt cờ tính năng không xóa được những tác động này. Thời gian washout cần kiểm chứng, không phải cứ bỏ một số phút cố định là đủ.

### 6.6. Bảng quyết định ngắn

| Cơ chế chính | Thiết kế nên cân nhắc | Điều phải kiểm tra |
|---|---|---|
| Nhận diện không nhất quán giữa thiết bị | Sửa phân phối trước, sau đó mới chạy A/B | Một đơn vị có nhận nhiều biến thể không? |
| Tương tác chủ yếu trong nhóm làm việc | Ngẫu nhiên hóa theo nhóm/tổ chức | Thành viên có thuộc nhiều nhóm không? |
| Quan hệ giao tiếp không theo tổ chức | Cụm theo mạng quan hệ | Cạnh cắt biên và cụm quá lớn |
| Cần biết giá trị tăng theo độ phủ | Ngẫu nhiên hóa hai tầng | Có đủ cụm ở mỗi mức độ phủ không? |
| Cung cầu cạnh tranh trong từng vùng | Ngẫu nhiên hóa theo thị trường | Nguồn lực có chuyển vùng hoặc dùng chung không? |
| Một thị trường, tác động ngắn và đảo ngược | Switchback | Tồn lưu, chu kỳ thời gian và đơn vị suy luận |

Nếu không có cách tạo đối chứng đáng tin cậy trong nguồn lực hiện tại, cần nói rõ giới hạn và đổi kế hoạch thu thập bằng chứng. Một A/B rất lớn nhưng sai đơn vị không tự trở thành bằng chứng tốt.

## 7. Sản phẩm mẫu: tính năng hỗ trợ viết trong nhóm cộng tác

### 7.1. Bối cảnh và giả thuyết

Một sản phẩm quản lý công việc muốn bật trợ lý giúp viết yêu cầu rõ hơn. Giả thuyết là yêu cầu tốt hơn giúp nhóm hoàn thành việc đúng hạn. Người đọc có thể hưởng lợi dù không tự dùng trợ lý.

Nếu chia từng người trong cùng nhóm vào A/B, chỉ số “tỷ lệ công việc hoàn tất đúng hạn của người được bật so với người chưa bật” có thể bỏ sót lợi ích lan truyền. Nhóm quyết định kiểm tra thêm độ phủ ở cấp nhóm làm việc.

Giả sử có đủ nhóm để ngẫu nhiên hóa vào ba chính sách 0%, 50% và 100%. Thành viên, điều kiện đủ và mạng quan hệ được xác định trước. Các nhóm tương đối tách biệt; tương tác qua biên vẫn được ghi nhận để kiểm tra giới hạn giả định.

### 7.2. Bảng số minh họa

Các tỷ lệ dưới đây chỉ phục vụ học tập, chưa có khoảng tin cậy và không đủ để kết luận một thử nghiệm thật.

| Chính sách của nhóm | Trạng thái thành viên | Tỷ lệ hoàn tất đúng hạn |
|---|---|---:|
| Độ phủ 0% | Chưa bật | 20% |
| Độ phủ 50% | Chưa bật | 24% |
| Độ phủ 50% | Được bật | 30% |
| Độ phủ 100% | Được bật | 33% |

Giả sử ở chính sách 50%, số thành viên được bật và chưa bật bằng nhau theo mục tiêu lấy trung bình, ta có:

- Chênh lệch trực tiếp tại độ phủ 50%: `30% − 24% = 6 điểm phần trăm`.
- Lan truyền lên người chưa bật: `24% − 20% = 4 điểm phần trăm`.
- Trung bình toàn bộ thành viên dưới chính sách 50%: `(30% + 24%) / 2 = 27%`.
- Chênh lệch của chính sách 50% so với 0%: `27% − 20% = 7 điểm phần trăm`.
- Chênh lệch của chính sách 100% so với 0%: `33% − 20% = 13 điểm phần trăm`.
- Người được bật ở độ phủ 50% so với đối chứng thuần: `30% − 20% = 10 điểm phần trăm`.

Các con số 6, 7, 10 và 13 đều có thể đúng nhưng trả lời các câu hỏi khác nhau. Việc gọi tất cả là “uplift của tính năng” sẽ khiến quyết định triển khai bị nhập nhằng.

Không lấy `6 + 4 = 10` rồi nói chính sách 50% tăng trung bình 10 điểm phần trăm. Chỉ một nửa thành viên nhận trực tiếp trong ví dụ này; trung bình chính sách là 7 điểm. Cũng không suy tuyến tính rằng tăng độ phủ gấp đôi thì hiệu quả gấp đôi.

### 7.3. Từ số liệu sang quyết định

PM cần xem thêm:

- Khoảng tin cậy theo thiết kế ngẫu nhiên hóa hai tầng, không chỉ theo từng người.
- Khối lượng công việc, độ khó và định nghĩa hoàn tất có bị thay đổi không.
- Chi phí sử dụng trợ lý và chất lượng nội dung, không chỉ số lượng việc hoàn tất.
- Nhóm lớn, nhóm nhỏ và nhóm có nhiều tương tác ngoài cụm có phản ứng khác nhau không; các phân tích này nên được dự kiến trước hoặc gắn nhãn khám phá.
- Tác động ở độ phủ 100% trong các nhóm thử nghiệm có thể khác triển khai toàn nền tảng nếu vẫn còn tài nguyên hoặc mạng lưới dùng chung ngoài nhóm.

Nếu dữ liệu ủng hộ, kết luận phù hợp là “chính sách bật toàn nhóm cải thiện kết quả trong các nhóm và thời gian đã thử nghiệm”, không phải “đã chứng minh mọi người dùng ở mọi quy mô đều được lợi”.

### 7.4. Đầu ra hoàn chỉnh: bản chốt thiết kế và biên bản quyết định

Để biến ví dụ thành sản phẩm làm việc của PM, dùng bộ dữ kiện giả định sau. Có **360 nhóm, mỗi nhóm 20 thành viên đủ điều kiện**; mỗi thành viên có đúng 10 công việc đã ghi nhận trước khi gán nhóm, với hạn hoàn tất nằm trong kỳ đo 28 ngày. Không có tài khoản thuộc nhiều nhóm trong quần thể này theo dữ liệu trước thử nghiệm. Đây là số để thực hành, **không phải kết quả tính cỡ mẫu đủ lực thống kê**; trước khi chạy thật, nhóm dữ liệu phải kiểm tra ICC, độ biến thiên và số cụm cần thiết.

| Thành phần đặc tả | Nội dung chốt trước khi chạy |
|---|---|
| Quyết định | Có nên bật trợ lý cho toàn nhóm đủ điều kiện hay chưa? So sánh chính là chính sách 100% với 0%; mức 50% giúp tách các tương phản trực tiếp và lan truyền |
| Quần thể và kỳ đo | 7.200 thành viên cố định trong 360 nhóm; theo dõi 28 ngày từ lúc gán. Danh sách thành viên và 10 công việc mỗi người được chốt trước gán |
| Gán hai tầng | Ngẫu nhiên 120 nhóm vào mỗi chính sách 0%, 50%, 100%. Trong mỗi nhóm 50%, chọn ngẫu nhiên đúng 10/20 thành viên được bật; lưu phiên bản quy tắc và danh sách gán |
| Chỉ số chính và trọng số | Với mỗi người, tỷ lệ 10 công việc nền được hoàn tất không muộn hơn hạn đã chốt. Lấy trung bình trên các thành viên đã gán; nhóm đều 20 người nên trung bình nhóm và trung bình người trùng nhau trong ví dụ này |
| Công việc phát sinh hoặc đổi hạn | Không đổi mẫu số chính; ghi thành chỉ số phụ. Công việc nền bị xóa hoặc hủy vẫn trong mẫu số, không được tự động tính là hoàn tất đúng hạn |
| Chỉ số bảo vệ | Tỷ lệ công việc nền bị người nhận trả lại vì yêu cầu không rõ; chi phí trợ lý bình quân trên mỗi thành viên được gán vào chính sách, không chỉ trên người có dùng |
| Ghi nhận | Assignment chứa mã thử nghiệm, mã nhóm/thành viên, chính sách, cờ được bật và thời điểm; exposure ghi biến thể thực nhận và lỗi phân phối; outcome ghi trạng thái, hạn nền và thời điểm hoàn tất. Chỉ lưu quan hệ chia sẻ cần thiết, không sao chép nội dung công việc để đo lan truyền |
| Suy luận | ITT trên quần thể đã gán; ước lượng khoảng tin cậy theo thiết kế hai tầng. Chẩn đoán tương tác vượt biên bằng quan hệ trước thử nghiệm và nhật ký chia sẻ trong kỳ, không lọc người đã tiếp xúc khỏi đối chứng |
| Điều kiện ra quyết định | Ngưỡng minh họa được chốt trước: cận dưới khoảng tin cậy 95% của chênh lệch 100% so với 0% phải vượt +5 điểm phần trăm; cận trên mức tăng tỷ lệ bị trả lại không vượt +1 điểm phần trăm; chi phí chính sách 100% không vượt 20.000 đồng/người/28 ngày. Lỗi toàn vẹn chưa giải quyết chặn quyết định bất kể uplift |
| Chủ sở hữu | PM chốt ngưỡng giá trị và quyết định; kỹ thuật chịu trách nhiệm gán/phân phối; dữ liệu kiểm tra thiết kế, ghi nhận và khoảng tin cậy trước khi ký biên bản |

Các ngưỡng trên chỉ minh họa một quy tắc quyết định có thể kiểm tra, không phải chuẩn mặc định cho sản phẩm khác. Nếu thực tế nhóm có kích thước khác nhau hoặc không phải ai cũng có công việc nền, phải chốt lại quần thể, trọng số và công thức trước khi gán, không sửa hồi cứu theo kết quả.

**Tiêu chí nghiệm thu vận hành dạng Given–When–Then:**

| Given — Điều kiện | When — Sự kiện | Then — Kết quả bắt buộc |
|---|---|---|
| Thành viên được gán chưa bật trong nhóm 50% | Đăng nhập trên website rồi ứng dụng | Giữ nguyên quyền chưa bật và cùng mã assignment; không gán lại theo thiết bị |
| Người chưa bật đọc yêu cầu do người được bật tạo | Hệ thống ghi nhận lượt chia sẻ | Ghi exposure gián tiếp nhưng giữ nguyên assignment và thành viên trong ITT |
| Công việc nền đổi hạn sau khi gán | Tính tỷ lệ đúng hạn | Dùng hạn nền đã chốt; báo cáo đổi hạn ở chỉ số phụ, không làm đẹp kết quả chính |
| Người mới gia nhập nhóm sau khi gán | Xin quyền dùng trợ lý | Áp dụng quy tắc triển khai đã chốt: kế thừa chính sách nhóm; trong nhóm 50% dùng băm ổn định với xác suất 50%. Ghi riêng và không thêm người mới vào quần thể chính cố định |
| Không lấy được trạng thái công việc do lỗi nhật ký | Chuẩn bị báo cáo | Đánh dấu dữ liệu thiếu, đối soát nguồn và phân tích độ nhạy theo kế hoạch; không coi sự kiện thiếu là thành công hoặc âm thầm bỏ mẫu số |

Quy tắc cho người mới là một phần can thiệp ngay từ đầu; họ vẫn có thể ảnh hưởng người nền qua chia sẻ. Cần ghi nhận quy mô gia nhập và nêu rõ tác động chính sách đo được bao gồm môi trường gia nhập đó.

**Bốn lựa chọn thiết kế và lý do:**

1. Gán chính sách ở cấp nhóm trước vì tài liệu tạo ra có thể giúp đồng nghiệp; chỉ chia cá nhân sẽ không có nhóm đối chứng thuần để đo lan truyền.
2. Giữ mức 50% và gán người nhận ngẫu nhiên trong nhóm để tránh so sánh người tự chọn dùng với người không dùng. Tương phản trực tiếp chỉ được diễn giải tại môi trường độ phủ đã thiết kế.
3. Cố định quần thể, công việc và hạn nền để thay đổi số người tham gia, tạo thêm việc hoặc dời hạn không tự làm tỷ lệ chính tăng lên.
4. Phân tích theo cả hai tầng gán, đồng thời kiểm tra chi phí và chất lượng, vì nhiều người dùng không thay thế được nhiều cụm và hoàn tất nhanh hơn chưa chắc tạo giá trị ròng.

**Nhánh ngoại lệ:** Trước khi gán, nếu phát hiện tài khoản thuộc nhiều nhóm, không tùy tiện tách tài khoản thành hai người. Nhóm thiết kế phải quyết định gộp thành phần liên thông, giới hạn quần thể bằng điều kiện trước thử nghiệm hoặc đổi thiết kế rồi kiểm tra lại cỡ mẫu. Nếu chỉ phát hiện tương tác vượt biên sau khi chạy, giữ ITT, báo rõ giới hạn và đánh giá độ nhạy; không xóa đối chứng nhận tài liệu để khôi phục giả định trên giấy. Nếu lỗi máy chủ phân phối B cho người được gán A, tạm dừng theo quy tắc toàn vẹn, ghi phạm vi lỗi và quyết định chạy lại thay vì gộp giai đoạn lỗi như dữ liệu hợp lệ.

**Biên bản kết thúc với bảng số mục 7.2:** Tác động chính sách 100% so với 0% có ước lượng điểm +13 điểm phần trăm; chính sách 50% là +7 điểm; trực tiếp tại 50% là +6 điểm; lan truyền lên người chưa bật là +4 điểm. Trạng thái quyết định là **CHƯA ĐỦ BẰNG CHỨNG ĐỂ TRIỂN KHAI** vì bảng chưa có khoảng tin cậy, kết quả chỉ số bảo vệ, chi phí và kiểm tra toàn vẹn. Nhóm dữ liệu hoàn tất các mục này trước buổi quyết định; không gọi +13 điểm là chứng minh vượt ngưỡng chỉ dựa vào ước lượng điểm.

## 8. Phân tích đúng đơn vị và đúng cơ chế phân nhóm

### 8.1. Ưu tiên phân tích theo nhóm được gán

Phân tích intention-to-treat, viết tắt ITT, giữ đơn vị trong nhóm được gán ban đầu. Nó phản ánh tác động của việc cung cấp chính sách theo thiết kế, bao gồm việc một số người không dùng tính năng.

So sánh riêng người đã dùng với người chưa dùng thường bị sai lệch tự lựa chọn: người tích cực hoặc có nhu cầu cao có thể vừa dùng nhiều vừa đạt kết quả khác. Khi có lan truyền, điều kiện “đã tiếp xúc” còn có thể là hệ quả của can thiệp.

Có thể báo cáo tỷ lệ sử dụng và mức tiếp xúc như chẩn đoán, nhưng không đổi phân tích chính chỉ vì một cách lọc làm chênh lệch lớn hơn.

### 8.2. Không loại người “bị nhiễm” sau khi xem kết quả

Người đối chứng nhận tài liệu từ B có thể khác hẳn người đối chứng không nhận: họ có nhiều kết nối hơn, làm việc nhiều hơn hoặc thuộc nhóm hoạt động tốt hơn. Loại họ sau can thiệp có thể phá vỡ tính so sánh ngẫu nhiên.

Nếu muốn một quần thể ít tương tác chéo, hãy định nghĩa bằng thông tin trước thử nghiệm và hiểu rằng kết luận chỉ áp dụng cho quần thể đó. Nếu muốn ước lượng theo mức tiếp xúc mạng, cần một ánh xạ tiếp xúc xác định rõ cùng phương pháp suy luận dựa trên thiết kế. Chỉ phân nhóm hồi cứu thành “tiếp xúc cao/thấp” rồi so trung bình không tự xác định tác động nhân quả.

### 8.3. Độ bất định phải phản ánh cụm và thời gian

Với thử nghiệm gán theo nhóm, có thể dùng phân tích tổng hợp ở cấp cụm hoặc phương pháp sai số chuẩn điều chỉnh theo cụm, phù hợp với mục tiêu trọng số. Với ít cụm, các xấp xỉ thông thường có thể kém tin cậy; cần phương pháp cho mẫu nhỏ hoặc suy luận dựa trên phép ngẫu nhiên hóa thực tế.

Với thiết kế phân tầng hoặc ghép cặp, phân tích cần giữ cấu trúc đó. Với ngẫu nhiên hóa hai tầng, phải phản ánh cả hai tầng gán nhóm. Với switchback, phải tính tương quan theo thời gian và lịch ngẫu nhiên hóa; không dùng số giao dịch làm số lần ngẫu nhiên hóa độc lập.

Một cách ước lượng sơ bộ độ phình phương sai trong thiết kế cụm đơn giản là:

```text
DE ≈ 1 + (m − 1) × ρ

m: số đơn vị trung bình trong cụm
ρ: hệ số tương quan nội cụm, còn gọi là ICC
DE: hệ số thiết kế
```

Ví dụ, với cụm có khoảng 40 người và `ρ = 0,05`, ta có `DE ≈ 2,95`. Trong điều kiện xấp xỉ phù hợp, cần nhiều quan sát hơn đáng kể so với chia ngẫu nhiên độc lập từng người để đạt cùng độ chính xác.

Đây chỉ là công cụ lập kế hoạch cho những giả định đơn giản như quy mô cụm gần nhau và tương quan phù hợp. Nó không xử lý đầy đủ cụm không đều, vài cụm rất lớn, lan truyền giữa cụm hoặc switchback. Không dùng `N / DE` để quên rằng số cụm độc lập vẫn là một giới hạn quan trọng. Nên lập cỡ mẫu hoặc mô phỏng thiết kế từ dữ liệu trước thử nghiệm với người phụ trách thống kê.

### 8.4. Tỷ lệ phân bổ bất thường và quy mô cụm

Trong chia nhóm theo cụm, số người A/B có thể lệch dù số cụm đúng thiết kế. Không áp máy móc kiểm định lệch tỷ lệ mẫu ở cấp người theo giả định từng người được gán độc lập 50/50.

Kiểm tra riêng:

- Số cụm được gán so với cơ chế ngẫu nhiên hóa.
- Kích thước cụm trước can thiệp và cách phân tầng.
- Tỷ lệ đủ điều kiện, ghi nhận và thất thoát dữ liệu sau khi gán.
- Các thay đổi bất thường có thể do can thiệp hoặc lỗi đo lường.

Một sự lệch không phải lúc nào cũng là lỗi, nhưng phải có giải thích từ thiết kế thay vì bỏ qua.

## 9. Quy trình phối hợp của PM, kỹ thuật và dữ liệu

### Trước thử nghiệm

**PM** viết quyết định cần hỗ trợ, giá trị người dùng kỳ vọng và rủi ro phân phối lợi ích. **Kỹ thuật** mô tả nơi bật tính năng, định danh, đường chia sẻ và nguồn lực dùng chung. **Nhóm dữ liệu** thiết kế ngẫu nhiên hóa, cỡ mẫu, đại lượng tác động và phương pháp suy luận.

Cả nhóm chốt một bản thiết kế gồm:

1. Quần thể đủ điều kiện và đơn vị gán nhóm.
2. Can thiệp, đối chứng và chính sách độ phủ.
3. Sơ đồ đường lan truyền dự kiến, kể cả tác động tiêu cực.
4. Chỉ số chính, chỉ số bảo vệ và mẫu số.
5. Cơ chế ngẫu nhiên hóa, phân tầng và phiên bản lịch gán.
6. Cửa sổ đo, độ trễ, tồn lưu và quy tắc chuyển tiếp.
7. Cách ghi assignment, exposure, tương tác chéo và outcome.
8. Cách phân tích cụm, trọng số, khoảng tin cậy và dữ liệu thiếu.
9. Quy tắc tạm dừng vì an toàn, lỗi triển khai hoặc dữ liệu không dùng được.
10. Phạm vi có thể suy rộng và những câu hỏi thử nghiệm chưa trả lời.

### Trong thử nghiệm

Theo dõi tính toàn vẹn trước khi diễn giải uplift: phiên bản sai, đổi nhóm, cụm mất dữ liệu, tương tác vượt biên, di chuyển nguồn lực và chỉ số bảo vệ. Không thay biên cụm hoặc lịch phân nhóm giữa chừng để xử lý một kết quả không như mong đợi.

Nếu lỗi làm thay đổi bản chất can thiệp, hãy dừng hoặc sửa theo quy tắc đã thống nhất, ghi lại thời điểm và đánh giá có cần chạy lại. Không gộp tùy ý giai đoạn lỗi với giai đoạn đã sửa như một thử nghiệm đồng nhất.

### Sau thử nghiệm

Báo cáo cả kết quả chính sách và dấu hiệu lan truyền. Phân biệt:

- Dữ liệu cho thấy tính năng không có lợi trong môi trường đã thử.
- Dữ liệu quá nhiễu để phân biệt lợi ích có ý nghĩa.
- Thiết kế không tách được tác động trực tiếp và tác động mạng lưới.
- Lỗi phân phối hoặc ghi nhận khiến phép so sánh không còn đáng tin.

Bốn kết luận này dẫn đến các hành động khác nhau. “Không có ý nghĩa thống kê” không tự động cho biết tính năng vô ích hoặc nhiễm chéo là nguyên nhân.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| “Chia ngẫu nhiên từng người là đủ”, dù đồng nghiệp chia sẻ tài liệu | Ngẫu nhiên hóa không xóa tương tác; A hưởng lợi từ B nên chênh lệch cá nhân không đo đúng chính sách bật toàn nhóm | Sai: báo B trừ A là hiệu quả toàn nhóm. Đúng: lập bản đồ chia sẻ, chọn gán cụm hoặc hai tầng theo câu hỏi và viết rõ tương phản cần đo |
| “Cho cả công ty vào một nhánh là hết lan truyền” | Nhân viên có thể làm với đối tác ngoài cụm hoặc dùng hạ tầng chung; biên công ty không nhất thiết là biên ảnh hưởng | Kiểm tra thành viên đa nhóm và quan hệ trước thử nghiệm; cân nhắc gộp cụm hoặc đổi thiết kế. Ghi nhận cạnh cắt biên và giới hạn kết luận, không tuyên bố cụm kín tuyệt đối |
| “Hàng triệu giao dịch bù được chỉ bốn thị trường” | Giao dịch trong cùng thị trường không phải lần gán độc lập; sai số chuẩn cá nhân có thể quá nhỏ | Lập kế hoạch ở cấp thị trường, giữ ghép cặp/phân tầng trong phân tích và dùng suy luận phù hợp khi ít cụm; tăng số thị trường nếu có thể, không chỉ tăng giao dịch |
| “Loại đối chứng đã nhận nội dung của B để lấy hiệu ứng sạch” | Tiếp xúc sau can thiệp gắn với mức hoạt động và quan hệ; lọc hồi cứu có thể phá vỡ tính so sánh ngẫu nhiên | Giữ ITT; nếu cần quần thể ít tương tác thì định nghĩa bằng dữ liệu trước gán. Phân tích tiếp xúc chỉ dùng phương pháp nhận diện đã thiết kế, không thêm bộ lọc tiện tay |
| “Switchback luôn khử hiệu ứng mạng”, đổi A/B mỗi nửa giờ | Tồn lưu gây nhiễm chéo qua thời gian; lịch A ban ngày, B ban đêm còn lẫn tác động chu kỳ | Ước lượng thời gian tồn lưu và độ trễ, ngẫu nhiên hóa lịch có cân bằng chu kỳ; chốt khối, cửa sổ đo và washout theo cơ chế. Bỏ phương án switchback ngắn nếu can thiệp tạo học tập hoặc tài nguyên tồn tại lâu |
| “Kết quả ở 10% sẽ giữ nguyên ở 100%” | Độ phủ thay đổi thanh khoản, cạnh tranh, chi phí và năng lực phục vụ; mở rộng có thể đảo chiều lợi ích | Thử các chính sách độ phủ đủ liên quan đến quyết định, đo chỉ số toàn hệ thống và bảo vệ. Triển khai từng nấc có mục tiêu học rõ, không tự coi xu hướng khi tăng dần là bằng chứng nhân quả |

## 11. Bài thực hành

Các tình huống dưới đây độc lập; mọi số liệu đều giả định để học, không gộp mẫu giữa các bài.

### Bài 1 — Chẩn đoán trước khi đọc uplift

Ứng dụng cộng tác gán theo tài khoản. Trong 10.000 tài khoản có 200 tài khoản được gán A nhưng nhận giao diện B trên website do bộ nhớ đệm. Riêng 600 tài khoản A khác luôn nhận đúng giao diện A nhưng đọc tài liệu của đồng nghiệp B. Chưa có kết quả kinh doanh.

**Đầu ra:** Phân loại hai hiện tượng, tính tỷ lệ nhận sai phiên bản trên toàn bộ tài khoản; viết hai hành động riêng cho kỹ thuật và thiết kế thử nghiệm. Nêu có nên xóa cả 800 tài khoản khỏi phân tích chính hay không và vì sao.

### Bài 2 — Tính đúng đại lượng độ phủ

Một thử nghiệm hai tầng có các nhóm cùng quy mô và quần thể cố định. Tại chính sách 0%, tỷ lệ thành công là 40%. Tại chính sách 50%, người chưa bật đạt 42%, người được bật đạt 48%, hai nhóm người có số lượng bằng nhau. Tại chính sách 100%, tỷ lệ là 52%. Chưa có khoảng tin cậy.

**Đầu ra:** Tính tác động trực tiếp tại 50%, lan truyền lên người chưa bật, trung bình chính sách 50%, tác động chính sách 50% và 100% so với 0%, cùng chênh lệch người được bật tại 50% so với đối chứng thuần. Phản biện câu “triển khai 50% tăng trung bình 8 điểm phần trăm, vì trực tiếp cộng lan truyền”; nêu một kết luận chưa được phép đưa ra.

### Bài 3 — Xử lý tồn lưu trong switchback

Một hệ thống thuê xe đạp chỉ có một thị trường dùng chung đội xe. Nhóm muốn thử cơ chế phân bổ xe bằng cách đổi A/B toàn thị trường mỗi 30 phút trong bảy ngày và phân tích từng lượt thuê như quan sát độc lập. Dữ liệu trước thử nghiệm cho thấy 90% xe được trả trong sáu giờ, 10% còn lại lâu hơn một ngày. Chưa biết cơ chế mới có thay đổi thời gian thuê, vị trí trả hay nhu cầu ngày sau không.

**Đầu ra:** Nêu hai lý do không duyệt kế hoạch hiện tại; đề xuất ba dữ liệu/kiểm chứng cần có để xem lại switchback và đơn vị mà phân tích phải phản ánh. Giải thích vì sao tự chọn washout sáu giờ vẫn chưa đủ căn cứ; không bắt buộc đưa ra một thiết kế thay thế khi thiếu dữ kiện.

### Bài 4 — Thiết kế tổng hợp cho thị trường gia sư

Một nền tảng đặt lịch gia sư muốn thử tính năng ưu tiên hiển thị học viên có khả năng thanh toán cao. Dự kiến chia học viên 50/50 theo tài khoản. Gia sư và khung giờ trống được dùng chung; một số gia sư dạy ở nhiều khu vực. Tính năng có thể làm học viên B đặt lịch nhanh hơn nhưng chiếm các giờ thuận tiện trước học viên A.

**Đầu ra:** Viết một bản đề xuất ngắn trả lời đủ năm ý:

1. Đây chỉ là nguy cơ một người thấy hai phiên bản hay còn có tương tác nào khác?
2. Vì sao tỷ lệ đặt lịch của B trừ A có thể đánh giá quá cao lợi ích toàn nền tảng?
3. Cần kiểm tra thông tin gì trước khi chọn ngẫu nhiên hóa theo khu vực?
4. Nếu cân nhắc switchback, những dạng tồn lưu nào cần xem xét?
5. Đề xuất một đại lượng tác động chính sách, hai chỉ số bảo vệ và một giới hạn kết luận.

Dữ kiện chưa đủ để chọn dứt khoát một thiết kế. Không tự bịa rằng khu vực độc lập hay thời gian tồn lưu chỉ vài phút.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Hai trăm tài khoản nhận sai B là nhiễm chéo triển khai; tỷ lệ trên toàn bộ tài khoản là `200 / 10.000 = 2%`. Đây không phải tỷ lệ riêng trong A vì đề chưa cho tổng số tài khoản A. Sáu trăm người đọc tài liệu là lan truyền dù giao diện đúng. Kỹ thuật cần sửa khóa bộ nhớ đệm/cách phân phối để tuân thủ assignment rồi kiểm thử xuyên thiết bị; nhóm thiết kế cần lập bản đồ chia sẻ và xem lại gán cấp nhóm hoặc hai tầng theo mục tiêu. Không xóa cả 800 người: với nhóm nhận nhầm phải đánh giá tính hợp lệ, phạm vi lỗi và có cần chạy lại; với nhóm nhận nội dung phải giữ ITT và xem đó là cơ chế ảnh hưởng cần đo. Một bộ lọc sau can thiệp không sửa được hai vấn đề khác nhau này.

**Bài 2.** Trực tiếp tại 50%: `48% − 42% = 6 điểm phần trăm`; lan truyền: `42% − 40% = 2 điểm`; trung bình chính sách 50%: `(48% + 42%) / 2 = 45%`; tác động chính sách 50%: `45% − 40% = 5 điểm`; chính sách 100%: `52% − 40% = 12 điểm`. Người được bật ở 50% so với đối chứng thuần: `48% − 40% = 8 điểm`. Tám điểm bằng trực tiếp cộng lan truyền nhưng không phải trung bình chính sách 50%, vì chỉ một nửa được bật trực tiếp. Chưa thể tuyên bố chính sách 100% chắc chắn tốt hơn hoặc đạt ngưỡng triển khai: thiếu độ bất định, kiểm tra toàn vẹn và chỉ số bảo vệ.

**Bài 3.** Không duyệt vì tồn lưu của xe kéo dài qua nhiều khối 30 phút, và mỗi lượt thuê không phải một lần ngẫu nhiên hóa độc lập. Bảy ngày cũng không tự bảo đảm đủ khối hữu ích sau khi xét tồn lưu và chu kỳ. Cần: (1) phân bố đầy đủ thời gian thuê/vị trí trả và thời gian đội xe phục hồi; (2) kiểm chứng cơ chế mới có làm thay đổi tồn lưu hoặc nhu cầu tương lai không; (3) dữ liệu chu kỳ giờ/ngày, phương sai và tương quan thời gian để lập lịch ngẫu nhiên, cỡ mẫu và cửa sổ đo. Phân tích phải phản ánh thị trường, lịch gán theo khối và phụ thuộc theo thời gian, không chỉ lượt thuê. Sáu giờ chỉ bao phủ 90% dữ liệu nền và không loại tác động của 10% còn lại hoặc hành vi do can thiệp tạo ra; cần mô hình tồn lưu, độ nhạy và khả năng thu thập đủ dữ liệu trước khi chọn washout. Nếu chưa có căn cứ về khả năng đảo ngược, hoãn switchback thay vì hứa một lịch mới sẽ giải quyết được.

**Bài 4.**

1. Ngoài lỗi nhận diện có thể xảy ra, còn có cạnh tranh khung giờ và tác động qua phía gia sư. A vẫn thấy đúng giao diện A nhưng bị ảnh hưởng bởi B.
2. Một phần lịch đặt của B có thể là chuyển từ A sang B chứ không phải lịch tăng thêm. Chênh lệch cá nhân có thể lớn trong khi tổng số buổi học không tăng hoặc chất lượng phân phối xấu đi.
3. Cần biết mức độ gia sư phục vụ nhiều khu vực, học viên tìm kiếm xuyên vùng, nguồn cung giờ học dùng chung, quy mô và số khu vực, cùng biến động nhu cầu trước thử nghiệm. Chỉ chọn gán thị trường nếu đường dùng chung nguồn lực được xử lý đủ cho giả định và có đủ đơn vị độc lập.
4. Lịch đã đặt làm thay đổi tồn kho tương lai; gia sư có thể đổi thời gian rảnh; học viên có thể ghi nhớ gợi ý hoặc quay lại sau. Nếu các tác động này dài, switchback ngắn là không phù hợp.
5. Ví dụ đại lượng chính sách: chênh lệch số buổi học hoàn thành trung bình trên mỗi thị trường trong kỳ đo giữa chính sách bật và không bật. Cần định rõ trọng số thị trường hay người dùng. Chỉ số bảo vệ có thể là tỷ lệ học viên không tìm được giờ phù hợp và tỷ lệ hủy buổi, với mẫu số/cửa sổ chốt trước. Giới hạn: kết quả ngắn hạn ở các thị trường thử nghiệm chưa chứng minh tác động dài hạn lên nguồn cung gia sư hoặc toàn bộ thị trường khác. Nên theo dõi phân phối cơ hội giữa các nhóm học viên để tránh lợi ích tổng che khuất tổn hại tập trung.

</details>

## 12. Câu hỏi tự kiểm tra

1. A/A phân phối và ghi nhận đúng có chứng minh một tính năng cộng tác mới không có lan truyền không? Vì sao?
2. Assignment, exposure và outcome khác nhau thế nào? Người được gán B nhưng chưa sử dụng có tự động trở thành đối chứng không?
3. Khi các cụm có kích thước khác nhau, trung bình trên người và trung bình trên cụm trả lời hai câu hỏi nào?
4. Vì sao tại độ phủ 100% không thể lấy chênh lệch người được bật và chưa bật trong cùng cụm để đo tác động trực tiếp?
5. Tại sao tỷ lệ số người A/B lệch 50/50 chưa đủ để kết luận lỗi phân bổ khi ngẫu nhiên hóa theo cụm?
6. Nếu chênh lệch B trừ A nhỏ và không có ý nghĩa thống kê, có được kết luận “chắc chắn do lan truyền tích cực” không? Cần phân biệt những khả năng nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** A/A kiểm tra hệ thống khi chưa có khác biệt can thiệp; đường lan truyền từ nội dung hay hành vi mới có thể chỉ xuất hiện khi bật tính năng thật.
2. **Assignment là gán ban đầu; exposure là thực nhận/tiếp xúc; outcome là kết quả theo cửa sổ đo.** Người được gán B nhưng không dùng vẫn thuộc B trong ITT, vì đổi sang A sẽ tạo so sánh theo hành vi sau gán và đánh mất ý nghĩa của ngẫu nhiên hóa.
3. **Trung bình người** nhắm tới lợi ích mỗi người trong quần thể; cụm đông đóng góp nhiều hơn. **Trung bình cụm** nhắm tới một cụm điển hình với các cụm có trọng số bằng nhau. Kích thước cụm và hiệu quả có thể liên quan nên phải chọn theo quyết định trước khi xem kết quả.
4. **Không có thành viên chưa bật tại 100%.** Vì thiếu nhóm so sánh đó trong cùng môi trường, so 100% với 0% đo một tương phản chính sách chứ không tách riêng trực tiếp ở 100% bằng phép trừ đơn giản.
5. **Đơn vị được gán là cụm, không phải từng người.** Cụm đông/nhỏ có thể làm số người lệch ngay cả khi số cụm đúng; phải kiểm tra cơ chế gán, kích thước nền và thất thoát dữ liệu trước khi áp dụng kiểm định tỷ lệ mẫu phù hợp.
6. **Không.** Có thể tính năng thực sự ít lợi ích, phép đo quá nhiễu, thiết kế không tách được lan truyền hoặc có lỗi phân phối/ghi nhận. Cần đọc khoảng tin cậy, chẩn đoán tiếp xúc và toàn vẹn theo thiết kế; một kết quả không có ý nghĩa thống kê không tự xác định cơ chế gây ra nó.

</details>

## 13. Checklist nghiệm thu

- [ ] Quyết định triển khai được viết thành phép so sánh giữa hai chính sách cụ thể, không chỉ ghi “đo uplift”.
- [ ] Quần thể, đơn vị gán và phiên bản nhận diện được chốt; đã thử đổi thiết bị, đăng nhập và đường dẫn chia sẻ mà không đổi nhóm ngoài thiết kế.
- [ ] Có bản đồ đường chia sẻ/cạnh tranh nguồn lực và dữ liệu quan hệ trước can thiệp; đã kiểm tra tài khoản đa nhóm hoặc hoạt động xuyên thị trường.
- [ ] Cụm hoặc lịch switchback được xác định trước kết quả; số đơn vị độc lập và cỡ mẫu được xem xét theo ICC hoặc tương quan thời gian phù hợp.
- [ ] Đại lượng trực tiếp, lan truyền và chính sách có nhóm so sánh, trọng số, mẫu số và cửa sổ đo riêng, không dùng lẫn tên gọi.
- [ ] Assignment, exposure và outcome có trường đối soát; người không sử dụng và đối chứng tiếp xúc gián tiếp không bị tự động đổi nhóm hoặc loại khỏi ITT.
- [ ] Chỉ số chính, chỉ số bảo vệ, ngưỡng ra quyết định và quy tắc tạm dừng vì lỗi đã được chốt trước khi đọc kết quả.
- [ ] Có quy tắc cho người mới, người chuyển cụm, dữ liệu thiếu và công việc/sự kiện phát sinh muộn; quy tắc không được thay theo nhánh có kết quả đẹp hơn.
- [ ] Nếu dùng switchback, thời gian tồn lưu, washout, chu kỳ nhu cầu và cách gắn kết quả muộn đã được kiểm chứng thay vì chọn tùy ý.
- [ ] Ước lượng và khoảng tin cậy phản ánh đúng tầng gán, cụm, ghép cặp/phân tầng hoặc lịch thời gian; không coi mọi sự kiện là độc lập.
- [ ] Báo cáo có kiểm tra phân phối sai và tương tác cắt biên; lỗi làm thay đổi can thiệp không bị gộp âm thầm với giai đoạn hợp lệ.
- [ ] Biên bản nêu rõ điều kiện tiếp tục/dừng, người phụ trách phần bằng chứng còn thiếu và giới hạn khi suy từ độ phủ thử nghiệm sang toàn nền tảng.

## 14. Kết luận

Ngăn nhiễm chéo bắt đầu bằng nhận diện và phân phối trải nghiệm nhất quán, nhưng không kết thúc ở đó. Khi người dùng tác động lẫn nhau hoặc tranh cùng nguồn lực, đối chứng có thể chịu ảnh hưởng dù hệ thống không hề phân phối sai phiên bản.

PM cần nối liền ba lựa chọn: **quyết định sản phẩm muốn đưa ra, đơn vị ngẫu nhiên hóa và đại lượng tác động được báo cáo**. Hãy giảm tương tác chéo khi nó làm hỏng phép so sánh, đồng thời giữ và đo nó khi đó chính là cơ chế tạo giá trị. Một thử nghiệm đáng tin không chỉ có chênh lệch rõ ràng, mà còn giải thích được chênh lệch ấy nói gì về chính sách sẽ triển khai.

## 15. Tài liệu tham khảo

1. [Hudgens & Halloran — Toward Causal Inference With Interference, JASA (2008), bản tác giả trên NIH PubMed Central](https://pmc.ncbi.nlm.nih.gov/articles/PMC2600548/). Tra cứu định nghĩa các tác động trực tiếp, gián tiếp, tổng và trung bình chính sách cùng thiết kế ngẫu nhiên hóa hai tầng.
2. [Ugander, Karrer, Backstrom & Kleinberg — Graph cluster randomization: network exposure to multiple universes, arXiv (2013)](https://arxiv.org/abs/1305.6979). Tra cứu ngẫu nhiên hóa cụm mạng, định nghĩa tiếp xúc theo mạng và vai trò của mô hình tiếp xúc trong ước lượng tác động.
3. [Bojinov, Simchi-Levi & Zhao — Design and Analysis of Switchback Experiments, arXiv](https://arxiv.org/abs/2009.00148). Tra cứu thiết kế switchback theo giả định tồn lưu, suy luận dựa trên ngẫu nhiên hóa và rủi ro xác định sai độ dài tồn lưu.
