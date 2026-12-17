# Phân biệt sản phẩm gốc với thông tin chào bán của từng nhà bán

> Trọng tâm là phân biệt “khách đang xem thứ gì” với “khách đang mua từ ai, theo điều kiện nào”. Nguyên tắc cốt lõi: nhiều nhà bán có thể chào cùng một biến thể sản phẩm, nhưng giá, quyền dùng ưu đãi, nguồn hàng, cam kết giao và trách nhiệm hậu mãi phải đi theo đúng chào bán đã được khách chấp nhận.

## Mục tiêu học tập

- Phân biệt dữ liệu sản phẩm dùng chung với dữ liệu chào bán do từng nhà bán chịu trách nhiệm.
- Xác định đơn vị cần đối chiếu khi nhiều nhà bán cùng bán một mẫu nhưng khác biến thể, tình trạng hoặc quy cách.
- Đặc tả dòng giỏ và dòng đơn có đủ căn cứ tính giá, giữ đúng hàng và hoàn đúng phần tiền.
- Viết tiêu chí nghiệm thu khi đổi nhà bán, tranh chiếc cuối, gửi lại yêu cầu hoặc trả một phần đơn.
- Chỉ ra những thay đổi danh mục không được tự động làm đổi cam kết của giao dịch đã phát sinh.

## 1. Một trang sản phẩm không phải một chào bán duy nhất

Một trang có thể hiển thị một mẫu bình giữ nhiệt, nhiều màu và nhiều nhà bán. Nhìn từ trải nghiệm, khách vẫn đang ở “trang bình giữ nhiệt”. Nhìn từ nghiệp vụ, khách có thể đang đứng trước nhiều lựa chọn mua khác nhau.

**Sản phẩm gốc** trong bài là hồ sơ mô tả mặt hàng dùng chung trên nền tảng. “Gốc” không có nghĩa hồ sơ do nhà sản xuất lập, cũng không có nghĩa bên quản lý hồ sơ là bên bán. Ví dụ, hồ sơ xác định mẫu Bình P, nhãn hiệu, dung tích, vật liệu và các biến thể thực sự tồn tại.

**Chào bán** là đề nghị bán một đối tượng xác định của một nhà bán trong một phạm vi giao dịch. Nó trả lời: ai bán, bán biến thể hoặc quy cách nào, theo giá và điều kiện nào, có thể đáp ứng từ nguồn hàng nào, khách nhận cam kết gì nếu mua.

| Câu hỏi | Hồ sơ sản phẩm gốc giúp trả lời | Chào bán giúp trả lời |
|---|---|---|
| Đây là thứ gì? | Mẫu, thuộc tính nhận diện, biến thể | Nhà bán chào đúng biến thể hoặc quy cách nào |
| Giá khách sẽ trả là bao nhiêu? | Có thể có thông tin tham khảo, không đủ để chốt tiền | Giá có hiệu lực, điều kiện mua và ưu đãi áp dụng |
| Ai phải thực hiện phần bán? | Không suy ra được từ nhãn hiệu hay nơi tạo hồ sơ | Bên bán và các chủ thể thực hiện theo mô hình đã xác nhận |
| Còn hàng có thể cam kết không? | Không cộng tồn mọi nhà bán thành một lời hứa | Khả dụng và phân bổ trong phạm vi của đúng chào bán |
| Ai xử lý khi một chiếc bị trả? | Mô tả mặt hàng giúp nhận diện thứ được trả | Dòng đã mua, chính sách đã chốt, quyền xử lý và số tiền liên quan |

Những định nghĩa này là hợp đồng phân tích của bài học. Một hệ thống thực tế có thể gọi các đối tượng là product, listing, seller product hoặc offer theo cách khác. Khi khảo sát, BA phải đối chiếu ý nghĩa và quyền quyết định, không chỉ đối chiếu tên trường.

### 1.1. Hai quan hệ không được đánh đồng

- **Cùng mô tả một mặt hàng** không đồng nghĩa cùng người bán, cùng giá hay cùng nghĩa vụ hậu mãi.
- **Cùng nhà bán** không đồng nghĩa mọi chào bán của họ là một đối tượng tồn kho hoặc có thể thay thế cho nhau.

Nhà bán A có thể bán Bình P riêng chiếc và gói Bình P kèm túi. Hai lựa chọn liên quan cùng một sản phẩm nhưng có thể khác đơn vị bán, cấu phần và quy tắc trả. Không gộp hai dòng chỉ vì cùng ảnh hoặc cùng tên Bình P.

Ngược lại, A và B cùng bán đúng một Bình P xanh, 500 ml, hàng mới. Nền tảng có thể gom chúng để khách so sánh trên cùng trang, nhưng không được vì thế làm mất dấu A/B trong giỏ hoặc đơn.

## 2. Đặt mỗi thông tin vào đúng phạm vi quyết định

Phân tách dữ liệu không nhằm tạo hai bảng thật đẹp. Mục tiêu là biết ai có quyền sửa điều gì, thay đổi ảnh hưởng đối tượng nào và khi nào phải xác nhận lại với khách.

| Thông tin | Phạm vi cần xác định | Điều cần làm rõ khi đặc tả |
|---|---|---|
| Tên mẫu, nhãn hiệu, dung tích, thành phần | Sản phẩm hoặc biến thể dùng chung | Nguồn nào được duyệt, cách xử lý khi nhà bán phản ánh sai |
| Màu, kích thước, quy cách có ý nghĩa nhận diện | Biến thể hoặc mặt hàng bán được | Chọn đủ thuộc tính để không đặt nhầm thứ không tương đương |
| Nhà bán và mã hàng của họ | Chào bán theo nhà bán | Mã nội bộ có thể trùng giữa hai nhà bán; không dùng một mình làm khóa chung |
| Tình trạng mới/cũ, phụ kiện trong hộp, quy cách đóng gói | Phải kiểm tra xem có còn là cùng đối tượng so sánh không | Không mặc định chỉ là ghi chú trang trí trên chào bán |
| Giá, khoảng hiệu lực, nhóm khách, giới hạn lượng | Chào bán và bối cảnh mua | Phân biệt giá hiển thị tham khảo với bản tính khách được yêu cầu chấp nhận |
| Ưu đãi nhà bán | Phạm vi nhà bán và những dòng đủ điều kiện | Không để mã của A giảm nhầm hàng của B |
| Ưu đãi nền tảng | Phạm vi chương trình và giỏ đủ điều kiện | Nêu nhà bán/biến thể bị loại, thứ tự tính và cách phân bổ |
| Khả dụng, kho được phân bổ | Nguồn hàng được phép đáp ứng chào bán | Tồn vật lý, đã giữ, cách ly và khả dụng không phải một con số |
| Phí giao, vùng phục vụ, lịch hứa giao | Nhóm đáp ứng và địa chỉ/phương án giao | Không xem phí của một nhà bán là phí chung bắt buộc cho mọi nhà bán |
| Điều kiện hủy, trả và xử lý lỗi | Cam kết bán của giao dịch trong mô hình đã xác nhận | Phân biệt chính sách hiện tại với căn cứ khách đã chấp nhận |
| Phí nền tảng và quyết toán nhà bán | Quan hệ tài chính giữa các bên | Không trộn vào tiền hàng khách đã trả hoặc dùng làm căn cứ hoàn khách nếu không có chính sách tương ứng |

### 2.1. Thuộc tính chung không được trở thành lời hứa của mọi nhà bán

Mô tả “sản phẩm được bảo hành 12 tháng” dễ tạo hiểu nhầm nếu các chào bán có điều kiện bảo hành khác nhau. BA cần phân biệt ít nhất:

1. Thuộc tính hoặc thông tin tham khảo của mẫu.
2. Cam kết mà chào bán cụ thể thực sự cung cấp.
3. Cách hiển thị để khách không dùng thông tin tham khảo thay cho điều kiện bán.

Nếu một khác biệt làm thay đổi thứ khách nhận, chẳng hạn thiếu bộ phận thiết yếu hoặc là phiên bản thị trường khác, phải xem lại việc ghép vào cùng biến thể. Không dùng một dòng “chi tiết xem nhà bán” để che một khác biệt trọng yếu.

### 2.2. Nhà bán không được tùy tiện sửa hồ sơ dùng chung

Giả định nền tảng quản lý mô tả chung, còn nhà bán quản lý giá và tồn của mình. A sửa giá không làm giá B đổi; B sửa tồn không sửa dung tích của sản phẩm gốc. Khi A phát hiện ảnh sai, đó là yêu cầu điều chỉnh thông tin dùng chung theo quy trình đã định, không phải quyền tự thay ảnh cho mọi nhà bán.

Điều này cũng không có nghĩa dữ liệu do nền tảng quản lý luôn đúng. Cần có cách tiếp nhận tranh chấp mô tả, tạm ngừng chào bán bị ảnh hưởng và xử lý các đơn đã chấp nhận khi sai sót tác động tới thứ khách đã mua. Không cập nhật âm thầm hồ sơ gốc rồi coi mọi cam kết cũ tự được sửa theo.

## 3. Xác định đúng “cùng sản phẩm” trước khi ghép chào bán

Việc tìm được cùng tên hoặc ảnh chỉ tạo ra một ứng viên ghép. Cần đối chiếu các thuộc tính có ý nghĩa giao dịch.

Ví dụ, danh mục có Bình P, dung tích 500 ml, màu xanh. Chào bán A ghi “Bình P 500 ml xanh, một chiếc mới”. Chào bán B ghi cùng mẫu nhưng là “hộp hai chiếc”. Hai chào bán không thể so giá bằng con số tiền đơn thuần. Phải hiển thị đúng đơn vị bán và kiểm tra khả năng so sánh theo chính sách. Khách đặt một hộp không mặc nhiên là khách đặt một chiếc có hai lần hiển thị.

### 3.1. Bộ câu hỏi kiểm tra sự tương đương

- Cùng mẫu và cùng biến thể hay chỉ cùng dòng thương hiệu?
- Cùng số lượng và đơn vị bán hay khác chiếc/hộp/gói?
- Cùng tình trạng và cấu phần bàn giao hay có hàng đã dùng, thiếu phụ kiện hoặc tân trang?
- Cùng phiên bản, vùng sử dụng hoặc điều kiện tương thích quan trọng không?
- Mã nhận diện được đối chiếu theo nguồn nào và có bất đồng giữa mã với mô tả không?
- Nếu thông tin chưa đủ, nền tảng từ chối ghép, chờ xác minh hay cho lên đối tượng riêng?

Một mã nhận diện chung là bằng chứng để đối chiếu, không tự chứng minh nhà bán sở hữu hàng, được phép bán hoặc có khả năng đáp ứng. Những câu hỏi đó thuộc điều kiện của chào bán và vận hành nguồn hàng.

### 3.2. Mã nhà bán phải được hiểu trong ngữ cảnh của họ

Giả định A và B đều dùng mã nội bộ `P-X500`. Không được vì trùng chuỗi ký tự mà gộp hai nguồn tồn hoặc hai dòng đơn. Trong trao đổi nghiệp vụ, cần giữ được cặp **nhà bán + mã hàng nhà bán** và quan hệ của nó tới chào bán đã duyệt.

Nhà bán đổi mã nội bộ cũng không tạo ra một lịch sử bán mới không liên quan. Đơn cũ phải tiếp tục truy về đúng đối tượng đã chốt. Không tái dùng mã một cách khiến yêu cầu trả một Bình P xanh bị nhận thành sản phẩm khác về sau.

## 4. Từ trang so sánh sang dòng giỏ và dòng đơn

Ở trang so sánh, người dùng có thể thấy thông tin chung và một chào bán đang được ưu tiên hiển thị. Việc chào bán được đặt đầu danh sách không làm nó thành danh tính của sản phẩm gốc.

### 4.1. Đổi nhà bán là đổi điều kiện mua

Khi khách chuyển từ A sang B, những điều sau có thể thay đổi đồng thời:

- Giá và tiền hàng sau ưu đãi.
- Quyền dùng mã theo nhà bán hoặc ngưỡng đủ điều kiện của mã nền tảng.
- Số lượng tối đa còn có thể mua và nguồn hàng cần giữ.
- Phí giao, vùng phục vụ hoặc số nhóm giao.
- Cam kết hậu mãi và bên chịu trách nhiệm theo mô hình.

Hệ thống phải đánh giá lại điều kiện liên quan. Không giữ lại giảm giá riêng A cho B chỉ vì vẫn là Bình P xanh. Nếu sự thay đổi xảy ra sau khi khách đã xác nhận, cần theo luồng sửa cam kết đã định, không chỉ thay mã chào bán dưới dòng cũ.

### 4.2. Bộ thông tin nghiệp vụ phải nối được qua điểm chốt

| Tại đâu | Cần nối được tới những gì | Không được suy diễn |
|---|---|---|
| Dòng giỏ | Sản phẩm/biến thể, chào bán, nhà bán, đơn vị, lượng và bản tính đang xem | Có trong giỏ nghĩa là hàng đã giữ hoặc giá được bảo đảm vô thời hạn |
| Yêu cầu đặt | Nội dung giỏ được chấp nhận, bối cảnh ưu đãi, cách giao, mã nhận diện gửi lại | Mọi lần bấm đặt đều là một ý định mua độc lập |
| Dòng đơn đã chốt | Đúng đối tượng mua, bên bán, giá và giảm phân bổ, lượng, điều kiện đã chấp nhận | Dữ liệu danh mục hiện tại có thể thay thế toàn bộ bằng chứng chốt |
| Phân bổ hàng | Đúng dòng đơn, chào bán, nguồn hàng và lượng đang giữ/giao | Tồn của B có thể bù cho nghĩa vụ A mà không có quyết định hợp lệ |
| Trả và hoàn | Đúng dòng/phần lượng, căn cứ tiền đã chốt, quyền xử lý và nghĩa vụ hoàn | Cùng SKU chung là đủ để hoàn theo bất kỳ đơn nào |

Bảng này là yêu cầu về khả năng truy vết, không phải danh sách cột cơ sở dữ liệu bắt buộc. Một thiết kế có thể lưu bản chụp hoặc liên kết tới phiên bản không đổi, miễn là tái dựng được đúng căn cứ khách đã chấp nhận.

### 4.3. Không thay nhà bán ngầm khi hết hàng

Nếu A không giữ được chiếc cuối, B vẫn còn hàng không có nghĩa hệ thống được đổi đơn sang B. Có thể đề nghị một lựa chọn khác, nhưng phải trình bày lại điều kiện và nhận xác nhận phù hợp trước khi hình thành cam kết mới.

Nếu mô hình đã công bố một cơ chế phân bổ tự động giữa nhiều nhà bán, BA phải xác định rõ lúc nào chủ thể bán được chốt, khách nhìn thấy gì và thay đổi nào còn nằm trong điều kiện họ đã chấp nhận. Không được dùng một cơ chế chưa được xác nhận để hợp thức hóa việc thay chào bán sau sự cố.

## 5. Giữ đúng tồn và tính đúng tiền theo chào bán

### 5.1. Khả dụng không thể cộng tùy ý theo sản phẩm gốc

Với cùng Bình P xanh, A còn 2 chiếc và B còn 1 chiếc. Nếu khách chọn mua 3 chiếc của A thì kết quả không thể là “toàn sàn có 3 nên đủ”. Khả năng đáp ứng phải được kiểm tra trong đúng phạm vi đã chọn.

Tổng hiển thị “có nhiều nơi bán” có thể giúp khám phá lựa chọn, nhưng không phải cam kết đã giữ cho dòng giỏ của A. Nếu A có hai kho, cần biết khả dụng của những kho được phép phục vụ dòng đó. Nếu nhiều chào bán của A dùng chung nguồn hàng, còn phải tránh đếm lại cùng một chiếc ở từng chào bán.

Quy tắc cần kiểm chứng là: các phân bổ có hiệu lực cùng sử dụng một tài nguyên hữu hạn không vượt khả năng của tài nguyên đó. “Mỗi chào bán còn một” chưa đủ nếu hai chào bán cùng trỏ vào một chiếc vật lý.

### 5.2. Ưu đãi đi theo phạm vi, không theo tên sản phẩm

Giả định mã nhà bán A chỉ giảm hàng do A bán. Một giỏ có Bình P của A và Bình P của B phải tách nền tính tương ứng. Với mã nền tảng, còn cần biết chương trình chấp nhận nhà bán nào, tính trước/sau giảm nhà bán, có tính phí giao không và phân bổ tới đơn vị ra sao.

Không cộng các mức giảm vào “giá chung của Bình P”. Cách làm đó làm B nhận nhầm ưu đãi A hoặc khiến khi khách trả hàng không biết khoản giảm thuộc dòng nào.

### 5.3. Hoàn tiền bám dòng bán, không bám giá so sánh hôm nay

Cùng một biến thể có thể được mua từ hai nhà bán với hai giá thực trả. Khi khách trả một chiếc của A, phải xác định chiếc thuộc phần lượng nào của dòng A, đã được giảm bao nhiêu và còn bao nhiêu lượng/tiền có thể xử lý.

Giá thấp nhất trên trang hôm khách trả không phải căn cứ hoàn của đơn cũ. Khoản tiền quyết toán nhà bán cũng không tự là khoản hoàn khách: có thể có phí nền tảng, tài trợ ưu đãi hoặc nghĩa vụ tài chính khác ngoài phạm vi này.

Đối với các yêu cầu trả/hoàn đang xử lý, cần tính cả phần lượng và tiền đã được dành cho nghĩa vụ đó. Chỉ trừ các lần hoàn thành công sẽ để hai yêu cầu mới cùng hứa hoàn cho một chiếc hoặc vượt tiền được phép hoàn.

## 6. Ví dụ hoàn chỉnh: cùng Bình P nhưng hai chào bán và hai phạm vi hậu mãi

Các số liệu và chính sách dưới đây là giả định học tập. Đây là một giỏ có chủ đích mua từ cả A và B, không phải hệ thống tự phân bổ ba chiếc sang hai nhà bán.

### 6.1. Danh mục và điều kiện đầu vào

Sản phẩm gốc `P-BINH` có biến thể `V-X500`: Bình P xanh, 500 ml, một chiếc mới, cùng cấu phần bàn giao. A và B được xác nhận chào đúng biến thể này. Hai nhà bán là hai bên bán độc lập trong mô hình của ví dụ; nền tảng tổ chức một trải nghiệm thanh toán và theo dõi theo từng phạm vi bán.

| Thuộc tính | Chào bán O-A của A | Chào bán O-B của B |
|---|---|---|
| Biến thể dùng chung | V-X500 | V-X500 |
| Đơn vị bán | 1 chiếc | 1 chiếc |
| Mã hàng nội bộ nhà bán | P-X500 | P-X500 |
| Giá một chiếc | 500.000 đồng | 480.000 đồng |
| Khả dụng trước ca | 2 chiếc trong nguồn K-A | 1 chiếc trong nguồn K-B |
| Ưu đãi nhà bán | Giảm 10% tiền hàng của A | Không có |
| Phí giao nhóm | 30.000 đồng | 20.000 đồng |

Mã nền tảng giảm 10% tiền hàng **sau giảm nhà bán**, không có trần; cả hai chào bán đủ điều kiện. Phí giao không thuộc nền tính giảm. Các số tiền trong ca chia hết nên không phát sinh chênh lệch làm tròn.

Khách chọn 2 chiếc từ O-A và 1 chiếc từ O-B. Chính sách chốt của ca là giữ đủ cả giỏ hoặc không chấp nhận giỏ; không thay nhà bán tự động. Sau mua, trả một phần được chấp nhận thì hoàn tiền hàng thực trả theo đơn vị, không tính lại ưu đãi của hàng giữ lại và không hoàn phí giao đã thực hiện trong nhánh này. Không phát hành lại mã.

### 6.2. Bản tính khách phải chấp nhận

| Dòng | Trước giảm | Giảm nhà bán | Sau giảm nhà bán | Giảm nền tảng | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|
| L-A: O-A, 2 chiếc | 1.000.000 | 100.000 | 900.000 | 90.000 | 810.000 |
| L-B: O-B, 1 chiếc | 480.000 | 0 | 480.000 | 48.000 | 432.000 |
| **Tổng hàng** | **1.480.000** | **100.000** | **1.380.000** | **138.000** | **1.242.000** |

Cộng phí giao A 30.000 và B 20.000, tổng phải trả là **1.292.000 đồng**. Phần tổng hợp của A là 840.000; phần của B là 452.000. Đây là cách đối chiếu tiền khách trả, không phải công thức quyết toán A/B.

Mỗi chiếc trong L-A mang 50.000 giảm nhà bán và 45.000 giảm nền tảng, nên tiền hàng thực trả là **405.000 đồng/chiếc**. L-B có tiền hàng thực trả **432.000 đồng/chiếc**. Hai chiếc cùng biến thể không vì thế có cùng số tiền hoàn.

### 6.3. Nhật ký đầu-cuối cần quan sát được

| Điểm quan sát | Hàng và chủ thể bán | Tiền và quyền lợi | Điều kiện kết quả đúng |
|---|---|---|---|
| Khách xác nhận giỏ | L-A mua 2 của A, L-B mua 1 của B | Bản tính 1.292.000, điều kiện chốt và hậu mãi được thể hiện | Không gộp thành dòng mơ hồ “3 Bình P” mất nhà bán |
| Tiếp nhận yêu cầu R-701 | Nội dung giỏ gắn với mã yêu cầu trong phạm vi khách | Chưa chứng minh đã thu | Gửi lại cùng mã/nội dung nối về cùng giao dịch |
| Giữ đủ hàng | Giữ 2 K-A cho L-A, 1 K-B cho L-B | Chưa suy từ việc giữ thành tiền thu | Các phân bổ hợp lệ không vượt 2 và 1 |
| Chấp nhận đơn | Hai dòng giữ đúng chào bán, bên bán và căn cứ đã chốt | Lưu được giá/giảm/phí và điều kiện áp dụng | Không lấy giá hiện tại thay bản chốt |
| Xác nhận thu | Không tự đánh dấu hàng đã giao | Thu 1.292.000 một lần theo giao dịch gốc | Thông báo thu lặp không thu thêm hoặc tạo đơn khác |
| A và B giao | Theo dõi hai nhóm thực hiện; có thể hoàn tất khác lúc | Không thay đổi bản tiền chỉ vì tin giao đến khác thứ tự | B giao xong không tự làm L-A được coi đã giao |
| Nhận đủ rồi yêu cầu trả 1 chiếc của A | Yêu cầu gắn L-A, lượng 1, kiểm tra quyền và điều kiện | Nghĩa vụ hoàn tiền hàng 405.000; không tác động L-B | Giữ phần lượng đang xử lý, không nhận chồng cùng đơn vị |
| Khởi tạo hoàn H-701 | Lịch sử đã giao không bị xóa | Trạng thái đang hoàn 405.000 | Chưa nói khách đã nhận tiền khi chưa có bằng chứng hoàn thành |
| Hoàn thành | L-A đã trả 1/2, L-B không trả | Đã hoàn 405.000, khách thực chi 887.000 | Sự kiện hoặc yêu cầu H-701 lặp không tạo khoản hoàn thứ hai |

Đối chiếu cuối luồng: **1.292.000 − 405.000 = 887.000 đồng**, bằng 405.000 của chiếc A còn giữ + 432.000 của chiếc B + 50.000 phí giao. Nếu sau này khách muốn trả chiếc còn lại của A bằng một yêu cầu mới, phải xét lượng/tiền còn đủ điều kiện; không khóa mọi yêu cầu tiếp theo của L-A chỉ vì đã có một lần hoàn.

### 6.4. Các quyết định phân tích cần bàn giao

1. **Tách nhận diện chung khỏi cam kết bán:** V-X500 cho biết thứ được mua, còn O-A/O-B cùng dấu nhà bán giữ đúng trách nhiệm và điều kiện của từng dòng.
2. **Giữ giá và phân bổ ngay tại điểm chốt:** giúp giải thích tiền hoàn A 405.000 thay vì dùng 500.000 giá niêm yết hoặc 432.000 của B.
3. **Tách phân bổ hàng khỏi dòng thương mại:** mỗi lượng giữ phải truy về đúng dòng, nguồn và nhà bán; tổng tồn sàn không được che một nguồn thiếu hàng.
4. **Theo dõi riêng tiền và thực hiện:** thu một lần không ép hai nhà bán có một trạng thái giao; duyệt trả không đồng nghĩa đã hoàn tiền.
5. **Giữ liên kết khi thông tin hiện tại thay đổi:** chào bán có thể tạm ngừng, đổi giá hoặc sửa mô tả nhưng giao dịch cũ vẫn cần được phục vụ theo căn cứ của nó.

### 6.5. Bốn nhánh ngoại lệ độc lập

**Nhánh A — Hai khách tranh chiếc cuối của B:** trong một ca mới độc lập, K-B chỉ còn 1 chiếc và hai yêu cầu khác nhau đều muốn 1 O-B. Chỉ một yêu cầu được giữ chiếc đó. Không dùng tồn A để báo cả hai thành công. Nếu B thất bại trong giỏ chốt toàn bộ, phải xử lý phần đã giữ A theo nhánh hoàn tác, không để treo giữ và không báo chấp nhận toàn giỏ.

**Nhánh B — Giá B đổi trước khi chấp nhận:** bản khách đã xem ghi 480.000 nhưng trước điểm chấp nhận giá mới là 520.000, không còn bảo đảm bản cũ theo chính sách giả định. Nền tảng phải tính lại điều kiện liên quan và cho khách xác nhận bản mới hoặc dừng. Không âm thầm thu thêm vì “cùng sản phẩm”. Bản tiền ở 6.2 không còn áp dụng cho nhánh này.

**Nhánh C — Chào bán A bị tạm ngừng sau khi đã giao:** không xóa L-A hoặc thay bên bán sang B. Giữ khả năng truy vết và tiếp nhận hậu mãi qua đầu mối đã định. Cách xử lý trách nhiệm giữa các bên cần được chốt theo mô hình, nhưng việc ngừng nhận đơn mới không tự làm mất yêu cầu hậu mãi đang có.

**Nhánh D — Ghép nhầm biến thể:** xác minh cho thấy B thực ra bán Bình P 350 ml, không phải V-X500. Tạm xử lý chào bán bị ảnh hưởng theo quy trình; không đổi nhãn biến thể trong đơn đã chốt để che sai lệch. Cần xác định khách đã xem/chấp nhận gì, phần nào đã thực hiện, phương án khắc phục và quyền lựa chọn tương ứng. Không tự coi 350 ml là hàng thay thế tương đương.

## 7. Sơ đồ nối danh mục với cam kết giao dịch

```mermaid
flowchart TD
    A["Hồ sơ sản phẩm và biến thể dùng chung"] --> B["Đối chiếu chào bán A đúng đối tượng"]
    A --> C["Đối chiếu chào bán B đúng đối tượng"]
    B --> D["Khách chọn nhà bán và lượng từng dòng"]
    C --> D
    D --> E["Tính giá và quyền ưu đãi trong phạm vi đã chọn"]
    E --> F["Khách chấp nhận bản điều kiện giao dịch"]
    F --> G["Giữ đúng nguồn hàng của từng chào bán"]
    G --> H{"Giữ đủ theo chính sách chốt?"}
    H -->|Không| I["Xử lý thất bại và giải phóng phần giữ cần hoàn tác"]
    H -->|Có| J["Chốt dòng đơn cùng bên bán và căn cứ tiền"]
    J --> K["Theo dõi thu tiền và thực hiện từng phần"]
    K --> L["Xét trả và hoàn đúng dòng cùng phần lượng"]
```

Sơ đồ thể hiện các quyết định của ví dụ, không bắt buộc mọi hệ thống thu tiền sau chấp nhận theo cùng thứ tự. Nếu mô hình có giữ tiền trước hoặc kết quả tiền đến muộn, BA phải bổ sung nhánh đối soát phù hợp. Không dùng một mũi tên tuyến tính để bỏ qua việc giữ hàng hoặc tiền chưa rõ kết quả.

## 8. Tiêu chí nghiệm thu theo rủi ro của sản phẩm gốc và chào bán

### AC1 — Chọn đúng phạm vi khi thêm giỏ

**Given** V-X500 có O-A và O-B, **When** khách chọn 2 chiếc O-A rồi thêm 1 chiếc O-B, **Then** giỏ phân biệt được 2 phần mua, bên bán và điều kiện tương ứng. Có thể tổng hợp để hiển thị, nhưng không làm mất dấu nguồn để tính tiền và giữ hàng.

### AC2 — Đổi chào bán phải tính lại quyền ưu đãi

**Given** mã giảm của A chỉ áp O-A và khách chưa chốt, **When** đổi dòng từ A sang B, **Then** không giữ giảm riêng A trên dòng B; các điều kiện giảm nền tảng và phí giao được đánh giá lại, khách thấy bản tiền phù hợp trước khi xác nhận.

### AC3 — Không giữ quá chiếc cuối

**Given** O-B còn 1 chiếc khả dụng trong nguồn K-B, **When** hai yêu cầu mua độc lập cạnh tranh chiếc đó, **Then** tổng giữ có hiệu lực không vượt 1; chỉ yêu cầu đủ điều kiện giữ mới được đi tiếp theo chính sách chốt. Tồn O-A không tự làm tăng K-B.

### AC4 — Gửi lại giữ nguyên giao dịch gốc

**Given** R-701 đã được tiếp nhận cho một khách và nội dung giỏ cụ thể, **When** cùng mã/cùng nội dung được gửi lại, **Then** trả kết quả hoặc tiến độ gốc, không tạo thêm đơn, giữ thêm 2 A/1 B hoặc thu thêm tiền. Cùng mã nhưng đổi nhà bán là xung đột nội dung, không phải lần gửi lại tương đương.

### AC5 — Không thay nhà bán ngầm sau thất bại

**Given** khách đã chọn A và A không đáp ứng được theo điều kiện đã xác định, **When** B còn hàng, **Then** không đổi cam kết sang B nếu chưa có căn cứ và xác nhận cần thiết. Lựa chọn thay thế phải thể hiện bên bán, bản tiền và điều kiện mới.

### AC6 — Hoàn theo đúng dòng và lượng

**Given** ca 6 đã được thu và giao đủ, **When** trả một chiếc L-A được chấp nhận, **Then** nghĩa vụ hoàn của nhánh này là 405.000, L-B giữ nguyên, phí giao không hoàn theo chính sách ca. Hoàn đang xử lý hoặc đã hoàn cho phần lượng đó đều được tính khi xét yêu cầu tiếp theo.

### AC7 — Sửa danh mục không viết lại lịch sử bán

**Given** một đơn đã chốt với O-A và V-X500, **When** tên sản phẩm, mã nhà bán hoặc giá hiện tại thay đổi, **Then** vẫn tái dựng được đối tượng, bên bán và điều kiện giao dịch cũ. Nếu sửa dữ liệu phát hiện sai hàng đã bán, mở luồng khắc phục chứ không âm thầm sửa bằng chứng khách đã chấp nhận.

### AC8 — Trùng mã nội bộ không gộp nguồn

**Given** A/B đều dùng mã P-X500 nhưng có chào bán và nguồn hàng riêng, **When** cập nhật khả dụng A hoặc xử lý trả của A, **Then** không trừ/cộng tồn B và không tìm đơn bằng mã nội bộ thiếu phạm vi nhà bán.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong giao dịch | Cách sửa cụ thể |
|---|---|---|
| Lưu một giá chung ở sản phẩm rồi dùng để chốt mọi nhà bán | Không giải thích được khác biệt tiền giữa A/B | Nối bản tiền với chào bán và bối cảnh đã chấp nhận |
| Cộng mọi tồn theo sản phẩm gốc | Nhận mua từ A trong khi hàng chỉ có ở B | Kiểm tra tài nguyên thuộc đúng phạm vi được phép đáp ứng |
| Dùng tên hoặc ảnh để tự ghép | Gộp khác dung tích, tình trạng hoặc quy cách | Đối chiếu thuộc tính trọng yếu; chưa đủ thì chờ xác minh hoặc tách đối tượng |
| Gộp dòng giỏ vì cùng biến thể | Mất nhà bán, ưu đãi, phí và quyền hậu mãi | Giữ nhận diện chào bán và điều kiện thương mại trong tiêu chí tương đương dòng |
| Đổi nhà bán để tránh lỗi hết hàng | Hình thành cam kết khác điều khách chấp nhận | Đề nghị lựa chọn mới và xác nhận thay đổi theo luồng đã định |
| Lấy mã nội bộ nhà bán làm mã chung toàn sàn | Trừ nhầm kho hoặc truy nhầm lịch sử | Giữ phạm vi nhà bán, chào bán và quan hệ tới biến thể |
| Xóa chào bán ngừng hoạt động rồi mất khả năng phục vụ đơn cũ | Không tra được căn cứ trả/hoàn | Ngừng bán mới không xóa dấu giao dịch; bảo toàn đường truy vết |
| Lấy giá thấp nhất hiện tại hoặc khoản quyết toán để hoàn khách | Hoàn sai số tiền thực trả của phần hàng | Dùng phân bổ đã chốt, điều kiện được hoàn và lịch sử nghĩa vụ của đúng dòng |

## Bài thực hành

### Bài 1 — Phân loại thông tin và phát hiện ghép nhầm

Danh mục có V1: Hộp thực phẩm H, dung tích 1 lít, màu trong, một hộp kèm nắp. Nhà bán M gửi chào bán “H 1 lít, một hộp mới kèm nắp”, giá 90.000, mã nội bộ H01. Nhà bán N gửi “H 1 lít, bộ ba hộp mới kèm nắp”, giá 240.000, cũng mã H01. Nhà bán Q gửi “H 0,7 lít, một hộp mới kèm nắp”, giá 75.000.

Hãy lập bảng: thông tin nào thuộc mô tả chung, thông tin nào thuộc chào bán; đâu là khác biệt quy cách hoặc biến thể phải làm rõ trước khi ghép; vì sao không được chỉ dùng H01 để tìm nguồn tồn. Không cần thiết kế cơ sở dữ liệu.

### Bài 2 — Cùng biến thể nhưng tiền hoàn khác nhau

Trong một ca độc lập, A bán 2 chiếc X, giá 200.000/chiếc và giảm riêng 40.000 cho cả dòng. B bán 1 chiếc cùng biến thể, giá 180.000, không giảm riêng. Mã nền tảng giảm 10% tiền hàng sau giảm riêng, không có trần; cả hai dòng đủ điều kiện, phí giao không thuộc nền tính. Phí giao A 20.000 và B 15.000. Ưu đãi của hàng giữ lại không bị tính lại khi trả; không hoàn phí giao trong ca này; các đơn vị A chia đều giảm.

Tính tổng phải trả, tiền hoàn khi chỉ trả một chiếc của A và số thực chi còn lại. Đối chiếu số còn lại bằng các thành phần khách giữ. Nêu vì sao không lấy tiền hàng của B làm tiền hoàn cho chiếc A.

### Bài 3 — Chốt giỏ khi nhà bán được chọn hết chiếc cuối

Một ca độc lập có giỏ G: 1 O-A giá 300.000, phí giao 20.000, không giảm. O-A còn đúng 1 chiếc; O-B cùng biến thể còn 3 chiếc, giá 330.000, phí giao 25.000. Khách K1 gửi yêu cầu R1 chọn O-A; K2 gửi yêu cầu độc lập R2 cũng chọn O-A. Chưa ai giữ trước. Chính sách không bán vượt tồn, không đổi nhà bán tự động; chỉ khởi tạo thu khi giữ được hàng. K1 gửi lại R1 do mất phản hồi.

Viết hai nhánh hợp lệ tùy ai giữ thắng, ba bất biến về hàng/đơn/tiền, kết quả của R1 gửi lại và cách đề xuất O-B mà không biến nó thành việc thay nhà bán ngầm. Nêu cách xử lý nếu K1 dùng lại R1 nhưng đổi nội dung sang O-B.

### Bài 4 — Bàn giao hậu mãi khi chào bán đã đổi và khoản hoàn còn chờ

Trong một ca độc lập, sản phẩm gốc có biến thể V-DEN: đèn D màu trắng, một chiếc mới. Nhà bán A và B có hai chào bán O-A/O-B đúng biến thể này, đều dùng mã nội bộ D01 nhưng nguồn hàng riêng. Khách chủ động mua 2 chiếc O-A giá 200.000 đồng/chiếc và 1 chiếc O-B giá 250.000 đồng. A giảm riêng 40.000 đồng cho cả dòng; B không giảm riêng. Nền tảng giảm thêm 10% tiền hàng sau giảm riêng, không trần; cả hai dòng đủ điều kiện. Phí giao A 20.000, B 15.000, không được giảm. Các đơn vị cùng dòng A chia đều ưu đãi.

Đơn đã được thu đủ một lần và giao đủ. Theo chính sách đã chốt, chỉ hoàn tiền hàng thực trả cho lượng được chấp nhận trả; không tính lại ưu đãi phần giữ lại, không hoàn phí giao, không phát hành lại mã. Yêu cầu R-A cho **chiếc A thứ nhất** đã được duyệt và khoản hoàn đang xử lý, chưa có bằng chứng hoàn thành. Khách gửi R-A lần nữa, rồi gửi yêu cầu mới R-X nhưng vẫn cho chính chiếc A thứ nhất. Trong lúc đó O-A bị ngừng nhận đơn mới; giá hiển thị hiện tại O-B giảm còn 190.000 đồng. Những sự kiện này không có căn cứ thay đổi cam kết của đơn cũ. Đề chưa ghi nhận yêu cầu trả chiếc A thứ hai hoặc chiếc B.

Hãy lập: (a) bảng tiền đã chốt theo dòng, khoản hoàn hoàn thành, khoản đang xử lý và phần còn có thể xét trả mới; (b) kết quả của R-A gửi lại, R-X và việc O-A ngừng bán; (c) tổng thực chi hiện tại và sau khi khoản R-A hoàn thành, đối chiếu với hàng giữ lại và phí; (d) ba tiêu chí Given–When–Then để không hoàn trùng, không thay nhà bán và không dùng giá hiện tại làm căn cứ hoàn. Tách **tiền đã hoàn** khỏi **nghĩa vụ đã dành cho khoản đang xử lý**; không suy rằng mọi yêu cầu mới đều phải bị chặn.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1:** Bảng phân loại và quyết định ghép:

| Phạm vi | Thông tin cần giữ | Kết luận theo dữ kiện |
|---|---|---|
| Mô tả chung V1 | Mẫu H, dung tích 1 lít, màu trong, một hộp kèm nắp | Là căn cứ nhận diện thứ đang được so sánh |
| Chào bán M | M, giá 90.000, mã H01 trong phạm vi M, một hộp mới kèm nắp | Phù hợp quy cách V1 theo dữ kiện; nguồn hàng vẫn phải xác minh riêng |
| Chào bán N | N, giá 240.000, mã H01 trong phạm vi N, bộ ba hộp | Cần mặt hàng bán được theo quy cách bộ ba hoặc quan hệ gói; không coi 240.000 là giá cùng đơn vị một hộp |
| Chào bán Q | Q, giá 75.000, một hộp 0,7 lít | Khác dung tích, không ghép vào V1 1 lít |

Giá và mã nội bộ là thông tin của chào bán/nhà bán, không thay định nghĩa biến thể chung. H01 trùng ở M/N không tạo quan hệ nguồn hàng chung; phải giữ phạm vi nhà bán để không cộng/trừ nhầm. Riêng Q chưa nêu mã nội bộ nên không tự gán H01 cho Q.

**Bài 2:** A trước giảm 400.000, sau giảm riêng còn 360.000; giảm nền tảng 36.000 nên tiền hàng A thực trả 324.000, mỗi chiếc 162.000. B giảm nền tảng 18.000 và thực trả 162.000. Tổng hàng 486.000, phí 35.000, tổng thu **521.000 đồng**. Trả 1 chiếc A được hoàn **162.000**, thực chi còn **359.000** = 162.000 chiếc A còn lại + 162.000 chiếc B + 35.000 phí. Trong dữ kiện này hai số tiền hàng đơn vị tình cờ bằng nhau, nhưng căn cứ hoàn A vẫn phải lấy từ L-A; đổi giá hoặc ưu đãi B không được làm tiền hoàn A đổi theo. Trùng kết quả số không chứng minh có thể bỏ quan hệ dòng bán.

**Bài 3:** R1 giữ thắng thì R2 bị từ chối vì hết hàng; R2 giữ thắng thì R1 bị từ chối. Cả hai không thể cùng giữ chiếc O-A. Tổng giữ hiệu lực O-A không vượt 1; số đơn được chấp nhận thành công cho chiếc đó không vượt 1; chỉ yêu cầu giữ thành công được khởi tạo thu 320.000 một lần, chưa có kết quả thu thì không ghi đã thu. R1 cùng mã/cùng nội dung trở lại tiến độ hoặc kết quả ban đầu, không mở cơ hội giữ/thu thứ hai. Nếu R1 đã bị từ chối, lần gửi lại không tự biến thành yêu cầu mua B. Có thể trình bày O-B với nhà bán, giá 330.000, phí 25.000, tổng **355.000** và điều kiện liên quan, để khách chủ động xác nhận một giao dịch mới; lựa chọn này vẫn phải kiểm tra khả dụng thực tế lúc chốt. R1 đổi nội dung sang O-B là xung đột mã/nội dung, không phải gửi lại hợp lệ hoặc quyền sửa yêu cầu gốc âm thầm.

**Bài 4:** A trước giảm là 400.000 đồng; sau giảm riêng còn 360.000, giảm nền tảng 36.000, nên tiền hàng thực trả L-A là **324.000**, mỗi chiếc **162.000 đồng**. B được giảm nền tảng 25.000, tiền hàng thực trả L-B là **225.000 đồng**. Tổng thu là **584.000 đồng** = 324.000 + 225.000 + 20.000 + 15.000.

| Phạm vi tại lúc quan sát | Lượng đã giao | Lượng dành cho trả đang xử lý | Lượng còn có thể xét trả mới | Tiền hàng đã chốt | Hoàn thành công | Hoàn đang xử lý | Tiền hàng còn có thể xét hoàn mới |
|---|---:|---:|---:|---:|---:|---:|---:|
| L-A, đúng O-A của A | 2 | 1 | 1 | 324.000 | 0 | 162.000 | 162.000 |
| L-B, đúng O-B của B | 1 | 0 | 1 | 225.000 | 0 | 0 | 225.000 |
| **Tổng tiền hàng** | **3** | **1** | **2** | **549.000** | **0** | **162.000** | **387.000** |

Các cột còn có thể xét là giới hạn theo số liệu và chính sách của ca, không phải phê duyệt tự động. Mỗi yêu cầu mới vẫn cần xác minh quyền, phần lượng và điều kiện trả. Không cộng phí 35.000 vào hạn mức tiền hàng được hoàn.

- **R-A gửi lại:** nối về cùng nghĩa vụ và tiến độ đang hoàn 162.000, không tạo khoản hoàn khác. **R-X:** dù mã mới, vẫn yêu cầu cho đơn vị đã được R-A dành xử lý nên không được phê duyệt thêm cùng phần lượng; phản hồi kết quả trùng/chồng có tham chiếu hồ sơ cũ. Định danh yêu cầu không thay thế kiểm tra số lượng và phạm vi nghĩa vụ.
- **O-A ngừng nhận đơn mới:** vẫn giữ L-A, A và căn cứ giao dịch cũ để phục vụ R-A. Không sửa L-A thành O-B hoặc chuyển trách nhiệm chỉ vì cùng biến thể và mã D01. Giá B hiện tại 190.000 cũng không thay tiền hoàn A 162.000 hay tiền hàng B đã chốt 225.000.
- **Đối soát tiền:** hiện tại chưa có hoàn thành công nên thu ròng/thực chi theo bằng chứng vẫn là **584.000**; đồng thời còn nghĩa vụ đang thực hiện **162.000 đồng**. Sau khi R-A được xác nhận hoàn thành, thực chi là **422.000** = 584.000 − 162.000 = 162.000 chiếc A còn giữ + 225.000 chiếc B + 35.000 phí giao. Không hiển thị khách đã nhận lại tiền ngay lúc duyệt R-A.

Ba tiêu chí nghiệm thu có thể bàn giao:

1. **Given** R-A đã dành 1 trong 2 chiếc L-A và đang hoàn 162.000, **When** nhận lại R-A hoặc nhận R-X cho chính phần lượng đó, **Then** không có nghĩa vụ hoàn thứ hai; 1 chiếc A chưa yêu cầu vẫn còn có thể được xét riêng nếu đủ điều kiện.
2. **Given** L-A đã chốt O-A của A và O-A chỉ ngừng bán mới, **When** khách tra hoặc xử lý R-A, **Then** hệ thống vẫn truy vết đúng A và dòng gốc, không chuyển sang O-B dù cả hai dùng mã D01.
3. **Given** bản tiền cũ L-A 324.000 và L-B 225.000 đã được khách chấp nhận, **When** O-B đổi giá hiện tại thành 190.000, **Then** căn cứ hoàn đơn cũ không đổi; chỉ xác nhận thu ròng còn 422.000 khi có bằng chứng R-A hoàn thành một lần.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao việc một chào bán được ưu tiên hiển thị trên trang không làm nhà bán đó trở thành chủ thể của mọi giao dịch về sản phẩm gốc?
2. Hai nhà bán dùng cùng mã nội bộ nhưng bán đúng một biến thể. Cần giữ những quan hệ nào để không cập nhật nhầm tồn hoặc truy nhầm hậu mãi?
3. Vì sao tổng lượng khả dụng của toàn sàn không đủ để kết luận một dòng của nhà bán đã chọn có thể được chấp nhận?
4. Khi sửa hồ sơ dùng chung phát hiện thông tin cũ sai, vì sao không được chỉ đổi thuộc tính trong đơn đã giao cho khớp danh mục hiện tại?
5. Vì sao cần kiểm tra cả phần lượng đang xử lý trả/hoàn bên cạnh mã chống gửi lại và tổng tiền đã hoàn thành công?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Ưu tiên hiển thị là cách giới thiệu lựa chọn, không phải bằng chứng khách đã chấp nhận mọi điều kiện của lựa chọn đó.** Sản phẩm gốc nhận diện thứ được so sánh; bên bán và điều kiện mua phải được chốt theo chào bán cụ thể trên từng dòng. Khách có thể chọn chào bán khác hoặc mua từ nhiều nhà bán trong cùng giỏ.
2. **Giữ phạm vi nhà bán + mã nội bộ, nhận diện chào bán, quan hệ tới biến thể và nguồn hàng được phép đáp ứng.** Khi đã mua còn cần nối tới dòng đơn, bản điều kiện đã chấp nhận và phần lượng hậu mãi. Mã trùng không cho phép gộp hai kho hay dùng bản tiền của nhà bán này cho nhà bán kia.
3. **Khả dụng chỉ có ý nghĩa trong phạm vi tài nguyên được phép cam kết cho dòng đó.** Hàng B còn không chứng minh A có quyền dùng để đáp ứng; các chào bán dùng chung nguồn còn có thể đang đếm cùng chiếc. Cần kiểm chứng phân bổ hợp lệ theo đúng nguồn và chính sách đã chốt, không cộng số ở trang so sánh để thay bước giữ.
4. **Đổi dữ liệu như vậy làm mất bằng chứng khách đã thấy, đã chấp nhận và thực sự nhận thứ gì.** Phải giữ căn cứ lịch sử, xác định phạm vi sai lệch và mở luồng khắc phục phù hợp với trạng thái thực hiện. Sửa mô tả hiện tại và giải quyết quyền lợi đơn cũ là hai việc liên quan nhưng không thay thế nhau.
5. **Mã chống gửi lại chỉ xử lý nhận diện một yêu cầu, còn yêu cầu khác mã vẫn có thể chồng cùng đơn vị hàng.** Nếu chỉ trừ tiền hoàn thành công, nhiều yêu cầu đang chờ đều có thể được duyệt vượt lượng hoặc tiền hợp lệ. Dành phần lượng/tiền cho nghĩa vụ đang xử lý ngăn trùng mà không chặn sai quyền trả của đơn vị còn lại.

</details>

## Checklist nghiệm thu

- [ ] Định nghĩa rõ sản phẩm gốc, biến thể, mặt hàng bán được và chào bán theo ý nghĩa thực tế của hệ thống.
- [ ] Đối chiếu dung tích, tình trạng, cấu phần và quy cách trước khi ghép các chào bán vào cùng đối tượng so sánh.
- [ ] Phân biệt thông tin dùng chung với giá, chính sách, nhà bán và nguồn hàng; xác định quyền sửa và phạm vi ảnh hưởng.
- [ ] Giữ phạm vi nhà bán cho mã nội bộ, không dùng một chuỗi mã trùng để nối tồn hoặc lịch sử giữa các nhà bán.
- [ ] Đổi chào bán trước chốt phải tính lại giá, điều kiện ưu đãi, phí và khả năng đáp ứng; thay đổi cần xác nhận được thể hiện rõ.
- [ ] Kiểm tra tranh chiếc cuối và nguồn dùng chung để tổng phân bổ có hiệu lực không vượt tài nguyên thực tế.
- [ ] Gửi lại cùng mã/cùng nội dung nối giao dịch gốc; cùng mã/khác nhà bán được phát hiện là xung đột, không sửa ngầm.
- [ ] Giữ đúng dòng, bên bán và bản phân bổ giá/ưu đãi đã chốt để tính hoàn từng phần khi danh mục hoặc giá hiện tại đổi.
- [ ] Kiểm tra quyền và cả lượng/tiền đang xử lý hậu mãi; không hoàn hai lần cùng đơn vị hoặc chặn nhầm đơn vị còn lại.
- [ ] Chào bán ngừng nhận đơn mới vẫn truy vết được đơn cũ; kết quả thu, giao, duyệt trả và hoàn thành hoàn tiền có bằng chứng riêng.

## 9. Ghi nhớ khi bàn giao yêu cầu

Sản phẩm gốc tạo một ngôn ngữ chung để nhận diện và so sánh mặt hàng. Chào bán đặt mặt hàng đó vào một quan hệ mua cụ thể với nhà bán, giá, nguồn hàng và các điều kiện thực hiện. Không dùng đối tượng này thay vai trò của đối tượng kia.

Bộ bàn giao phải nối được **sản phẩm/biến thể → chào bán → dòng giỏ được xác nhận → dòng đơn → phân bổ hàng → khoản thu/hoàn và hậu mãi**. Khi gặp cùng tên, cùng SKU nội bộ hoặc cùng trang hiển thị, hãy kiểm chứng các quan hệ đó trước khi kết luận hai lựa chọn có thể gộp hay thay thế.

Giá và danh mục hiện tại giúp khách mua lần tiếp theo; căn cứ đã chốt bảo vệ giao dịch đã phát sinh. Phân biệt được hai thời điểm này mới giúp xử lý đúng việc thiếu hàng, đổi nhà bán, gửi lại yêu cầu và trả từng phần mà không làm sai quyền lợi của khách.

## Tài liệu tham khảo

1. [Schema.org — Product](https://schema.org/Product). Tra cứu các thuộc tính nhận diện và mô tả sản phẩm như nhãn hiệu, màu, mã nhận diện cùng quan hệ chào bán; dùng để đối chiếu ranh giới “thứ được bán”, không coi đây là thiết kế lưu trữ hay quy trình chốt đơn bắt buộc.
2. [Schema.org — Offer](https://schema.org/Offer). Tra cứu quan hệ tới mặt hàng được chào, bên bán, giá, khả dụng, điều kiện lượng và khu vực; hỗ trợ phân biệt mô tả mặt hàng với điều kiện của một đề nghị bán. Từ vựng dữ liệu không tự bảo đảm tồn đã giữ hoặc tiền đã thu.
3. [eBay Developers Program — Managing inventory and offers](https://developer.ebay.com/api-docs/sell/static/inventory/managing-inventory-and-offers.html). Đối chiếu ví dụ triển khai tách thông tin inventory item, mã SKU trong phạm vi nhà bán và offer có giá, lượng cùng chính sách thanh toán/giao/trả. Cách chia đối tượng của eBay là nguồn tham khảo, không áp nguyên thành mô hình chung cho mọi sàn.
