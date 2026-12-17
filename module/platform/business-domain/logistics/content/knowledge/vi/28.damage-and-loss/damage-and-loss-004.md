# Khoanh vùng điểm kiểm đếm cuối cùng có bằng chứng đáng tin cậy

> **Trọng tâm bài học:** Khoanh vùng đúng mốc kiểm đếm cuối có bằng chứng cho từng kiện hoặc tập kiện, rồi xác định đoạn bàn giao cần điều tra khi phát hiện chênh lệch. **Nguyên tắc cốt lõi:** Chỉ kết luận trong phạm vi đối tượng, số lượng và thời gian mà bằng chứng thực sự chứng minh; không lấy giờ cập nhật mới nhất, tổng COD hoặc chữ ký chung để thay thế kiểm đếm thực tế.

## Mục tiêu học tập

- Phân biệt mốc kiểm đếm đủ một tập kiện, mốc hiện diện của một kiện và mốc hoàn tất bàn giao.
- Đối chiếu tập dự kiến với tập thực đếm theo mã kiện, loại tác động của quét trùng mà vẫn giữ dữ liệu gốc.
- Xác định mốc A, mốc B và phạm vi ưu tiên điều tra khi dữ liệu ngoại tuyến đến muộn hoặc thiếu liên kết kiện–bao.
- Đánh giá giới hạn của nhật ký quét, biên bản, bằng chứng giao hàng và bảng kê COD trong một kết luận thiếu kiện.
- Viết bản kết luận và tiêu chí nghiệm thu có xử lý giao một phần, mâu thuẫn bằng chứng và tìm thấy kiện sau khi báo thiếu.

## 1. Câu hỏi cần trả lời khi xuất hiện thiếu kiện

Một vận đơn được báo thiếu tại kho đích. Màn hình theo dõi lại có một lần quét mới hơn tại kho đi. Nếu chỉ chọn bản ghi có thời gian cập nhật gần nhất, người xử lý có thể tìm sai nơi, yêu cầu kiểm đếm lại cả mạng lưới hoặc quy trách nhiệm nhầm cho bên nhận.

Trong phân tích nghiệp vụ logistics, cần trả lời một câu hỏi cụ thể hơn:

> Với đúng kiện hoặc tập kiện đang điều tra, lần kiểm đếm nào gần nhất trên tuyến di chuyển thực tế còn chứng minh được hàng hiện diện và số lượng khớp, dựa trên bằng chứng đủ tin cậy cho phạm vi cần kết luận?

Kết quả không chỉ là tên kho. Một kết luận dùng được phải chỉ ra:

- Đối tượng đã được kiểm đếm và cấp độ số lượng được chứng minh.
- Địa điểm, thời điểm nghiệp vụ hoặc khoảng thời gian có thể xác định.
- Bằng chứng gốc và cách xác nhận lần kiểm đếm đó.
- Mốc đầu tiên xác nhận có chênh lệch, nếu đã có.
- Những đoạn bàn giao, phương tiện hoặc vị trí cần tiếp tục kiểm tra.
- Điều chưa biết và giới hạn của kết luận.

**Điểm kiểm đếm cuối cùng đáng tin cậy là mốc khoanh vùng điều tra, không tự động là nơi gây thất lạc hoặc bên phải bồi thường.** Trách nhiệm phải được xem xét theo phạm vi bàn giao thực tế, ngoại lệ đã ghi nhận và quy trình đã thỏa thuận.

Bài học này sử dụng hàng hóa thông thường, không nguy hiểm, không sinh học. Các tình huống là dữ liệu học tập giả định; việc kiểm tra hàng và khai thác bằng chứng phải nằm trong quyền hạn của đơn vị xử lý.

## 2. Xác định đúng đơn vị trước khi tìm mốc

### 2.1. Bốn đối tượng không được gộp làm một

| Đối tượng | Ý nghĩa trong việc điều tra | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại; có thể được đóng thành nhiều kiện, giao nhiều đợt | Thấy đơn đã có người nhận rồi kết luận mọi kiện đều đã giao |
| Kiện hàng | Đơn vị vật lý được nhận diện và di chuyển qua kho, trung chuyển, giao nhận | Gộp số lần quét thành số kiện thực tế |
| Vận đơn | Hồ sơ vận chuyển theo cách quản lý của dịch vụ; quan hệ với kiện phải được xác định rõ | Mặc định một vận đơn luôn chỉ có một kiện |
| Lần giao | Một lần thực hiện giao cho người nhận; có thể giao thành công một phần hoặc không giao được | Dùng kết quả của một lần giao để đóng toàn bộ lịch sử vận chuyển |

Trước khi phân tích, BA phải xác nhận quan hệ mà dịch vụ đang sử dụng: một vận đơn có thể có nhiều kiện hay không; một đơn hàng được chia sang bao nhiêu vận đơn; kiện thay nhãn hoặc đóng gói lại được nối với mã cũ như thế nào. Không suy ra cấu trúc này chỉ từ cách màn hình hiển thị.

Ví dụ, đơn ĐH-21 có ba kiện K1, K2, K3. Bằng chứng giao hàng chỉ ghi nhận K1 và K2. Khi đó:

- Có thể xác nhận hai kiện đã được giao nếu bằng chứng đủ điều kiện.
- Chưa thể xác nhận K3 được giao.
- Không được dùng trạng thái chung “đã giao” của đơn để thay thế bằng chứng cho K3.
- Mốc kiểm đếm cuối cùng của K3 có thể nằm ở một kho trước đó, dù hai kiện còn lại đã giao thành công.

### 2.2. Đếm kiện khác với đếm hàng bên trong

Một biên bản nhận hai thùng nguyên vẹn có thể chứng minh nhận **hai thùng**, nhưng không tự chứng minh đủ từng sản phẩm bên trong. Nếu khiếu nại là thiếu một sản phẩm trong thùng, cần tìm mốc kiểm đếm ở cấp sản phẩm, chẳng hạn lần đóng gói có ghi nhận số lượng thực tế theo quy trình của đơn vị.

Phải ghi rõ phạm vi:

- “Đã xác nhận có kiện K3 tại cửa xuất kho” khác “đã xác nhận đủ hàng bên trong K3”.
- “Nhận một bao niêm phong” khác “nhận đủ 20 kiện thành viên trong bao”.
- “Đủ bốn kiện theo số lượng tổng” khác “đúng bốn mã kiện dự kiến”.

Nếu không có bằng chứng ở cấp độ được khiếu nại, kết luận phù hợp là **chưa đủ cơ sở ở cấp độ đó**, không phải nâng giá trị của bằng chứng lên để lấp khoảng trống.

### 2.3. Giữ quan hệ nhận dạng qua thay nhãn và chia tách

Một kiện có thể đổi nhãn do nhãn hỏng; một bao có thể được mở để chia tuyến; hàng hoàn có thể được gán hồ sơ hành trình mới. Khi đó, cần giữ liên kết hợp lệ giữa đối tượng trước và sau thay đổi.

Một lần kiểm đếm sau đóng lại chỉ nối được với lịch sử trước đó nếu biết:

1. Những đối tượng nào đi vào thao tác.
2. Những đối tượng nào đi ra.
3. Ai thực hiện, ở đâu và khi nào.
4. Ngoại lệ nào đã được ghi nhận.

Nếu không xác định được liên kết, không ghép hai lịch sử chỉ vì chúng dùng lại cùng số vận đơn hoặc có số lượng tương đương. Số lượng bằng nhau không chứng minh đó là cùng một tập hàng.

## 3. Một mốc kiểm đếm đáng tin cậy cần chứng minh điều gì?

### 3.1. Tách số lượng dự kiến khỏi số lượng thực đếm

Một bảng kê có thể chứa 40 kiện được lên kế hoạch xuất. Dòng tổng “40” không chứng minh xe đã nhận 40 kiện. Cần phân biệt ít nhất:

- **Tập dự kiến:** các kiện được phân công cho chuyến, tuyến hoặc bên nhận.
- **Tập thực nhận/thực giao:** các kiện đã được kiểm tra theo phương thức đã thống nhất.
- **Chênh lệch:** kiện thiếu, thừa, sai tuyến, chưa nhận dạng hoặc không đọc được mã.
- **Tình trạng:** hư hỏng, rách bao, niêm phong bất thường hoặc ngoại lệ khác tại mốc đó.

Với dữ liệu ở cấp kiện, nên so sánh tập mã kiện chuẩn hóa thay vì chỉ so sánh tổng số:

```text
Thiếu so với dự kiến = Tập dự kiến - Tập thực đếm
Thừa so với dự kiến  = Tập thực đếm - Tập dự kiến
Số kiện thực đếm     = Số phần tử của tập thực đếm đã xác minh
```

Hai tập có cùng số lượng vẫn có thể khác thành phần. Ví dụ, dự kiến K1, K2, K3 nhưng thực nhận K1, K2, K9: tổng đều bằng ba, song K3 vẫn thiếu và K9 là kiện ngoài danh sách.

### 3.2. Các thành phần của hồ sơ kiểm đếm

| Thành phần | Câu hỏi kiểm tra | Giới hạn nếu thiếu |
|---|---|---|
| Đối tượng và phạm vi | Đếm mã kiện nào, bao nào, hàng bên trong hay chỉ tổng kiện? | Không biết kết luận áp dụng cho ai hoặc cho cấp nào |
| Kết quả thực tế | Có danh sách thực đếm hay chỉ lấy số từ kế hoạch? | Chưa chứng minh được hàng thực sự hiện diện |
| Địa điểm và công đoạn | Hàng ở khu nhận, khu chia chọn, cửa xuất hay đã lên xe? | Không khoanh được đoạn vận hành cần kiểm tra |
| Thời gian nghiệp vụ | Thao tác xảy ra khi nào, sai số hoặc độ trễ đã biết là gì? | Không sắp thứ tự chắc chắn với các lần bàn giao khác |
| Người/đơn vị thực hiện | Ai đếm, ai giao, ai nhận, có quyền thực hiện không? | Khó xác minh nguồn và phạm vi xác nhận |
| Cách xác nhận | Quét từng kiện, đếm trực tiếp, đối chiếu danh sách hay xác nhận bao nguyên niêm phong? | Không biết số lượng được chứng minh bằng cách nào |
| Ngoại lệ tại mốc | Có thiếu, thừa, mã trùng, nhận có điều kiện, bao rách không? | Một chữ ký có thể bị hiểu nhầm là chấp nhận đầy đủ |
| Nguồn gốc và thay đổi | Bản gốc nằm ở đâu, được sửa lúc nào, lý do sửa là gì? | Không phân biệt sự kiện ban đầu với nội dung bổ sung sau khi phát hiện thiếu |

Không phải mọi công đoạn đều bắt buộc hai người ký hoặc có camera. Điều kiện chấp nhận phải phù hợp quy trình vận hành đã thống nhất. Tuy nhiên, không thể coi một hồ sơ là đáng tin cậy chỉ vì có đủ ô thông tin: nội dung các ô vẫn cần nhất quán với hàng và các mốc liên quan.

### 3.3. Độ tin cậy phụ thuộc vào kết luận đang cần đưa ra

Có thể phân loại bằng chứng theo khả năng hỗ trợ kết luận, thay vì gán một điểm số tùy ý:

- **Đủ cho phạm vi kết luận:** xác định đúng đối tượng, có kiểm đếm thực tế theo quy trình, nguồn kiểm tra được, không có mâu thuẫn trọng yếu chưa giải quyết.
- **Hỗ trợ khoanh vùng:** cho thấy có khả năng hàng đi qua một khu vực hoặc công đoạn, nhưng còn thiếu thành phần để xác nhận đủ số lượng hay hoàn tất bàn giao.
- **Chưa đủ hoặc đang mâu thuẫn:** dữ liệu kế hoạch, sự kiện không rõ nguồn, nhận dạng chưa chắc chắn hoặc có mâu thuẫn ảnh hưởng trực tiếp đến kết luận.

Một ảnh nhìn rõ K3 trên băng chuyền có thể hỗ trợ việc K3 hiện diện ở khu vực đó, nhưng chưa chứng minh tài xế đã nhận kiện. Một biên bản ghi nhận có ba kiện trong khi danh sách kèm theo có bốn mã cần được làm rõ, không được tùy chọn phần phù hợp với giả thuyết sẵn có.

## 4. Đọc đúng từng loại bằng chứng vận hành

### 4.1. Nhật ký quét mã

Nhật ký quét có ích khi liên kết được mã kiện, thiết bị, người thao tác, công đoạn và thời gian. Nhưng một bản ghi quét có thể phát sinh từ:

- Quét trực tiếp trên kiện đang có tại vị trí thao tác.
- Quét lại để kiểm tra vì lần trước phản hồi chậm.
- Thiết bị gửi lại sự kiện đã tạo do mất kết nối.
- Nhập tay mã khi nhãn không đọc được.
- Quét nhãn rời, nhầm nhãn hoặc nhận dạng sai đối tượng.

Vì vậy, **mã sự kiện duy nhất** giúp tránh xử lý lại cùng một lần gửi, còn **mã kiện chuẩn** giúp không đếm một kiện nhiều lần trong cùng phiên kiểm đếm. Hai việc này khác nhau. Hai sự kiện khác mã nhưng cùng một kiện vẫn không tạo thành hai kiện; hai kiện vật lý cùng mang một nhãn lại là một ngoại lệ nhận dạng, không được âm thầm gộp thành một kiện đúng.

Không xóa dấu vết quét trùng khỏi nguồn gốc. Hệ thống có thể loại trùng khi tính kết quả và giữ liên kết các bản ghi để người xử lý hiểu vì sao số lần quét khác số kiện được xác nhận.

### 4.2. Thời điểm xảy ra khác thời điểm hệ thống nhận dữ liệu

Cần giữ ít nhất hai khái niệm:

- **Thời điểm nghiệp vụ:** lúc kiểm đếm, quét hoặc bàn giao xảy ra.
- **Thời điểm tiếp nhận:** lúc máy chủ nhận được bản ghi.

Một thiết bị mất mạng có thể gửi dữ liệu sau khi xe đã tới kho đích. Bản ghi đến muộn không tự biến thành lần kiểm đếm mới hơn, nhưng cũng không tự trở nên vô giá trị. Phải xác minh nguồn, công đoạn, thời gian thiết bị và mối liên hệ với phiên làm việc.

Khi đồng hồ không đáng tin cậy, nên ghi khoảng thời gian hoặc thứ tự được chứng minh thay vì một giờ chính xác giả tạo. Có thể biết một lần quét xảy ra trước khi đóng phiên xuất kho dù chưa biết chính xác phút nào. Nếu hai khoảng thời gian chồng nhau và không có căn cứ khác để sắp thứ tự, báo rõ **chưa xác định được mốc nào sau mốc nào**.

### 4.3. Biên bản bàn giao và bảng kê

Một hồ sơ bàn giao mạnh phải làm rõ cả bên giao lẫn bên nhận đang xác nhận điều gì:

- Xác nhận kế hoạch hay số hàng thực đếm?
- Xác nhận một bao nguyên niêm phong hay từng kiện thành viên?
- Danh sách đính kèm là phiên bản nào?
- Có nhận thiếu, nhận có điều kiện hoặc bảo lưu tình trạng không?
- Việc xác nhận xảy ra tại cửa kho, khi lên xe hay sau khi nhận đủ vào khu lưu trữ?

Không diễn giải chữ ký trên bảng kê như sự chấp nhận mọi kiện nếu quy trình hoặc phần ngoại lệ cho thấy điều ngược lại. Việc sửa danh sách sau ký phải có lịch sử và cách xác nhận bổ sung, không làm mất bản đã dùng khi bàn giao.

### 4.4. Bằng chứng giao hàng và bảng kê COD

Bằng chứng giao hàng (POD) cần được đọc theo số kiện được người nhận xác nhận và lần giao cụ thể. Trường hợp giao một phần, ảnh hoặc chữ ký của lần giao đầu không bao phủ phần còn lại, trừ khi nội dung bằng chứng chứng minh rõ điều đó theo quy trình đã chấp thuận.

Bảng kê thu hộ COD chứng minh thông tin thu và nộp tiền trong phạm vi được đối soát. Nó không tự chứng minh đã giao đủ kiện. Các tình huống phải tách biệt:

- Giao đủ kiện nhưng thu thiếu tiền.
- Giao một phần và thu theo số tiền được phép của phần đã giao.
- Đã thu tiền nhưng chưa có bằng chứng đầy đủ cho mọi kiện.
- Đã giao có bằng chứng nhưng tiền chưa được nộp hoặc ghi nhận đúng.

Không dùng việc “COD đã khớp” để xóa nghi vấn thiếu kiện, cũng không dùng việc “COD lệch” để kết luận hàng mất. Nếu cần đối chiếu, liên kết tiền với đúng đơn, vận đơn, phần giao và lần giao; chỉ khai thác các thông tin cần thiết cho vụ việc.

### 4.5. Ảnh, camera và dấu niêm phong

Ảnh và camera có thể giúp xác nhận hàng xuất hiện tại một vị trí hoặc tình trạng bao bì. Khả năng hỗ trợ phụ thuộc góc nhìn, khả năng nhận dạng, độ liên tục của đoạn ghi và độ tin cậy của thời gian. Hình ảnh có một thùng không đọc được mã không đủ chứng minh đó là kiện đang thiếu.

Mã niêm phong và tình trạng niêm phong giúp xác định tính liên tục của đơn vị chứa khi được ghi nhận đúng ở các đầu bàn giao. Niêm phong nguyên vẹn không tự chứng minh nội dung ban đầu đã đủ; dấu bất thường cũng không tự chứng minh người nào đã gây thiếu.

Chỉ yêu cầu trích xuất, xem và chia sẻ bằng chứng trong phạm vi được phép. Ghi tham chiếu nguồn và phần liên quan, tránh sao chép tràn lan dữ liệu người nhận hoặc hình ảnh không phục vụ xác minh.

## 5. Quy trình khoanh vùng theo chuỗi bàn giao

### Bước 1: Chốt câu hỏi điều tra và thời điểm chốt dữ liệu

Ghi nhận mã vụ việc, kiện nghi thiếu, cấp độ thiếu, nơi phát hiện, số lượng dự kiến, số lượng thực đếm và căn cứ báo thiếu. Tách thông tin báo cáo ban đầu khỏi thông tin đã được xác minh.

Chẳng hạn, “kho N báo thiếu một kiện” chưa đủ rõ. Câu hỏi tốt hơn là: “Kiện K04 thuộc vận đơn VD-A có được xác nhận thực nhận tại kho N trong phiên nhận PN-N không; mốc gần nhất trước đó nào chứng minh K04 hiện diện?”

Chốt dữ liệu đến một thời điểm cụ thể để kết luận có thể được tái hiện. Bằng chứng đến sau vẫn được tiếp nhận, nhưng cần ghi nhận việc bổ sung và lý do cập nhật kết luận.

### Bước 2: Dựng đường đi thực tế của đúng đối tượng

Tập hợp các mốc tiếp nhận, lưu kho, chia chọn, đóng bao, xuất kho, trung chuyển, giao, giao lại và hoàn hàng liên quan. Dùng liên kết bàn giao và quan hệ kiện–bao–chuyến để nối mốc, không chỉ sắp mọi dòng theo thời gian.

Khi một đơn được chia tuyến, phải phân tích riêng từng nhánh. Mốc cuối của K1 trên tuyến giao thành công không phải mốc cuối của K4 trên tuyến còn lại. Khi hàng quay lại kho sau một lần giao thất bại, mốc nhận hoàn có thể là bằng chứng mới hơn trên chính hành trình của kiện đó.

### Bước 3: Chuẩn hóa mà không làm mất dữ liệu gốc

Đối với mỗi bằng chứng:

1. Gắn đúng mã đối tượng và phạm vi kiểm đếm.
2. Ghi riêng dự kiến và thực tế.
3. Phân biệt giờ nghiệp vụ, giờ tiếp nhận và thông tin về sai số thời gian.
4. Loại tác động của gửi lại hoặc quét lặp trong kết quả tính toán.
5. Giữ cách đối chiếu về bản ghi gốc, người sửa và lý do sửa.
6. Đánh dấu các nguồn phụ thuộc nhau.

Ba báo cáo cùng lấy dữ liệu từ một lần quét không phải ba bằng chứng độc lập. Ngược lại, không phải cứ hai nguồn khác nhau là chắc chắn đúng: cả hai có thể dùng cùng danh sách kế hoạch thay cho thực đếm.

### Bước 4: Tìm hai mốc bao quanh chênh lệch

- **Mốc A:** lần kiểm đếm đáng tin cậy gần nhất trên chuỗi liên quan còn xác nhận đủ đối tượng đang xét.
- **Mốc B:** lần kiểm đếm đáng tin cậy đầu tiên sau A xác nhận đối tượng thiếu hoặc có chênh lệch so với phạm vi được bàn giao.

Nếu có cả A và B, khoảng từ A đến B là phạm vi ưu tiên điều tra. Phải liệt kê các lần di chuyển, lưu giữ và bàn giao nằm giữa hai mốc; không chỉ lấy tên hai kho.

Nếu chỉ có A mà chưa có B đáng tin cậy, có thể báo mốc hiện diện cuối đã xác minh, nhưng chưa được coi một lần “không thấy quét” là bằng chứng thất lạc. Nếu chỉ có B mà không có A, báo chưa xác định được mốc đầy đủ trước chênh lệch. Không tự suy ra kho nguồn đã nhận đủ chỉ từ đơn đăng ký lấy hàng.

### Bước 5: Xử lý mâu thuẫn trước khi thu hẹp thêm

Ví dụ, kho đi có biên bản giao bốn kiện nhưng kho đến ghi nhận ba; một camera lại dường như chỉ có ba kiện lên xe. Cần kiểm tra:

- Ba nguồn có nói về cùng chuyến, cùng cửa và cùng phiên không?
- Biên bản xác nhận thực đếm hay mặc định theo kế hoạch?
- Góc quay có bao phủ toàn bộ thời gian lên hàng không?
- Có kiện chuyển lên xe ở lượt khác hoặc bị giữ lại do ngoại lệ không?
- Danh sách có bị sửa sau xác nhận không?

Khi chưa giải quyết được mâu thuẫn ảnh hưởng đến mốc A, giữ các giả thuyết cạnh tranh và mở rộng phạm vi cần xác minh. Không giữ mốc A chỉ vì nó thuận tiện hoặc có chữ ký.

### Bước 6: Đưa ra kết luận có giới hạn và việc cần làm tiếp

Một kết luận nghiệp vụ nên có dạng:

```text
Đối tượng: [mã kiện/tập kiện, cấp độ số lượng]
Mốc hiện diện/đủ gần nhất đã xác minh: [phiên, vị trí, thời gian]
Căn cứ: [tham chiếu bằng chứng, nội dung thực sự được xác nhận]
Mốc chênh lệch đầu tiên đã xác minh: [phiên, vị trí, thời gian hoặc chưa có]
Phạm vi ưu tiên kiểm tra: [các khâu giữa hai mốc]
Chưa thể kết luận: [các giới hạn, mâu thuẫn, phần chưa có bằng chứng]
Việc tiếp theo: [bộ phận, nội dung cần xác minh, điều kiện cập nhật kết quả]
```

Trạng thái vụ việc có thể đi từ “chờ xác minh bằng chứng” sang “đã khoanh vùng chênh lệch”, rồi “đã tìm thấy và đối chiếu” hoặc sang quy trình xử lý thất lạc được phê duyệt. Đây là trạng thái xử lý sự cố, không nhất thiết thay thế trạng thái vận chuyển của kiện. Không tự chuyển sang “mất hàng” hoặc “đã giao đủ” chỉ từ việc tính ra một mốc gần nhất.

### Sơ đồ khoanh vùng và điểm dừng kết luận

```mermaid
flowchart TD
    A["Chốt kiện hoặc tập kiện và cấp độ cần xác minh"] --> B["Dựng chuỗi kiện, bao, chuyến và bàn giao liên quan"]
    B --> C["Chuẩn hóa mã, phạm vi đếm và hai loại thời gian"]
    C --> D["Kiểm tra nguồn gốc và mâu thuẫn trọng yếu"]
    D --> E{"Bằng chứng đủ cho phạm vi kết luận?"}
    E -->|Chưa đủ| F["Ghi giới hạn, giữ giả thuyết và yêu cầu xác minh"]
    F --> D
    E -->|Đủ| G["Chọn mốc A hiện diện hoặc đủ gần nhất"]
    G --> H{"Có mốc B xác nhận chênh lệch sau A?"}
    H -->|Có| I["Liệt kê các khâu giữa A và B để ưu tiên kiểm tra"]
    H -->|Chưa có| J["Báo mốc cuối đã xác minh, chưa kết luận thất lạc"]
    I --> K["Lưu kết luận, căn cứ, giới hạn và việc tiếp theo"]
    J --> K
    K --> L["Bổ sung bằng chứng mới và lưu phiên bản kết luận"]
```

Nhánh “chưa đủ” không cho phép bỏ qua hồ sơ khó kiểm chứng. Nếu chưa có bằng chứng mới, vụ việc dừng ở kết luận có giới hạn và danh sách việc chờ xác minh; không tự lặp để tạo ra một kết luận chắc chắn giả tạo.

## 6. Ví dụ hoàn chỉnh: bản ghi đến muộn không phải mốc mới nhất

### 6.1. Dữ kiện

Đơn ĐH-31 có sáu kiện K01–K06. Theo quy ước của tình huống:

- Vận đơn VD-A gồm K01–K04, đi từ kho M tới kho N trên chuyến CX-1.
- Vận đơn VD-B gồm K05–K06, đi tuyến khác và không nằm trong vụ thiếu của VD-A.
- Mỗi mã nhận diện một kiện vật lý; chưa có bằng chứng kiểm đếm sản phẩm bên trong.
- Các thời gian dưới đây cùng ngày, cùng múi giờ. Giờ trên biên bản xuất và nhận đã được đối chiếu; thiết bị quét ngoại tuyến có sai số đã xác minh không quá một phút.

| Mốc nghiệp vụ | Dữ kiện và bằng chứng | Thời điểm hệ thống nhận |
|---|---|---|
| 08:10 tại kho M | Phiên nhận PN-M xác nhận thực đếm K01–K06, đủ sáu kiện, không ghi nhận ngoại lệ | 08:11 |
| 09:02 tại khu chờ xuất kho M | Thiết bị ngoại tuyến quét K04; phiên và người thao tác được xác minh | 11:18 |
| 09:05 tại cửa xuất kho M | Biên bản BG-17 xác nhận thực giao và thực nhận K01–K04 cho CX-1; hai bên xác nhận đúng danh sách, không có ngoại lệ | 09:06 |
| 09:20 | Trạng thái chuyến “đã xuất”, số lượng bốn lấy từ BG-17, không có lần đếm độc lập mới | 09:20 |
| 11:00 tại kho N | Phiên nhận PN-N hoàn tất: dự kiến K01–K04, thực đếm K01–K03; kiểm tra lại khu nhận xác nhận chưa thấy K04, ngoại lệ thiếu K04 được ghi nhận | 11:03 |
| 11:00 tại kho N | K03 có hai sự kiện quét do thao tác lặp; kiểm tra xác nhận chỉ có một kiện K03 | 11:03 |

Quy trình của tình huống coi BG-17 là kiểm đếm thực tế theo từng mã và là xác nhận nhận hàng của bên vận chuyển tại cửa xuất. Các bản gốc đã được kiểm tra; chưa có mâu thuẫn làm mất giá trị của BG-17 hoặc PN-N tại thời điểm xem xét.

### 6.2. Phân tích

**Đối tượng cần tìm:** K04, không phải toàn bộ ĐH-31 và không phải sản phẩm bên trong K04.

**Mốc A:** BG-17 lúc 09:05 tại cửa xuất kho M. Đây là lần xác nhận thực tế gần nhất còn bao gồm K04 trên chuỗi của VD-A. PN-M lúc 08:10 cũng có giá trị, nhưng đã có mốc đáng tin cậy mới hơn.

**Vì sao không chọn bản ghi nhận lúc 11:18?** Đó là lúc hệ thống nhận sự kiện quét nghiệp vụ 09:02. Với sai số không quá một phút, sự kiện vẫn xảy ra trước mốc 09:05. Nó hỗ trợ lịch sử K04 tại kho M, không chứng minh K04 quay về kho M sau khi đến N.

**Vì sao không chọn 09:20 làm mốc kiểm đếm mới?** Trạng thái xuất chuyến kế thừa số lượng từ BG-17. Nó có ích cho tiến trình vận chuyển nhưng không phải một lần đếm độc lập sau 09:05.

**Mốc B:** PN-N lúc 11:00. Tập thực đếm là {K01, K02, K03}; hai sự kiện K03 không tạo thêm một phần tử. Tập thiếu là {K04}.

**Phạm vi ưu tiên:** từ bàn giao tại cửa xuất M lúc 09:05 đến lần nhận N lúc 11:00, gồm luồng từ cửa xuất lên xe, quá trình lưu giữ/vận chuyển trên CX-1 và quá trình dỡ, nhận tại N theo các mốc thực tế của chuyến. Cần kiểm tra các bàn giao hoặc điểm dừng nằm trong đoạn này nếu có.

**Chưa thể kết luận:** K04 bị mất vĩnh viễn, người nào gây mất, hoặc hàng bên trong thiếu. Cũng không có cơ sở lôi nhánh VD-B vào vùng chênh lệch chỉ vì cùng một đơn hàng.

### 6.3. Bản kết luận mẫu

> K04 được xác nhận thực giao và thực nhận gần nhất tại cửa xuất kho M lúc 09:05 theo BG-17. Phiên nhận PN-N lúc 11:00 xác nhận chỉ có K01–K03 trong phạm vi nhận của VD-A và ghi ngoại lệ thiếu K04. Ưu tiên xác minh các khâu từ bàn giao BG-17 đến nhận PN-N trên CX-1. Sự kiện K04 gửi lên lúc 11:18 là bản ghi ngoại tuyến của thao tác 09:02, không phải hiện diện mới tại kho M. Kết luận hiện tại khoanh vùng chênh lệch, chưa xác định nguyên nhân hoặc trách nhiệm cuối cùng.

Nếu sau đó tìm thấy K04 ở vị trí hàng ngoại lệ tại N và đối chiếu đúng kiện, phải bổ sung bằng chứng tìm thấy, cập nhật diễn giải chênh lệch và việc giao tiếp theo. Không xóa PN-N hoặc sửa BG-17 để làm lịch sử trông như chưa từng có sự cố.

### 6.4. Sản phẩm quy tắc và nghiệm thu cho vụ VD-A

Bộ đầu ra dưới đây đi cùng bản kết luận ở mục 6.3, dùng cho màn hình điều tra của chính tình huống VD-A, không phải quy tắc bồi thường chung cho mọi dịch vụ.

| Mã | Điều kiện đã xác minh | Kết quả nghiệp vụ phải lưu |
|---|---|---|
| Q1 | BG-17 thực giao/nhận theo mã, bao gồm K04; không có mâu thuẫn trọng yếu | Mốc A của K04 = cửa xuất M, 09:05, căn cứ BG-17; phạm vi xác nhận là kiện, không phải sản phẩm bên trong |
| Q2 | PN-N đóng phiên lúc 11:00 với tập thực đếm K01–K03 và ngoại lệ K04 | Mốc B = PN-N; thiếu = {K04}; số kiện thực đếm = 3; lưu dấu hai sự kiện K03 nhưng không cộng đôi |
| Q3 | Quét K04 có giờ nghiệp vụ 09:02, sai số không quá một phút, nhận 11:18 | Gắn vào lịch sử trước BG-17; không tạo hiện diện mới lúc 11:18 và không đảo trạng thái K04 về kho M |
| Q4 | Trạng thái xuất 09:20 chỉ lấy số từ BG-17 | Hiển thị quan hệ nguồn phụ thuộc; không chọn 09:20 làm lần kiểm đếm độc lập |
| Q5 | K04 được tìm thấy sau đó tại N, đối chiếu đúng mã và có phiên kiểm đếm được phép | Thêm mốc tìm thấy và phiên bản kết luận mới, giữ ngoại lệ PN-N; xử lý bước tiếp theo theo tình trạng thực tế thay vì tự đánh dấu đã giao |

**Ba quyết định thiết kế:** (1) Chọn theo phạm vi chứng minh và trình tự nghiệp vụ để người xử lý không phải chạy theo thứ tự dữ liệu về máy chủ. (2) Lưu tập mã và liên kết bản ghi gốc để có thể giải thích vì sao hai lượt quét K03 vẫn chỉ là một kiện. (3) Tách kết luận khoanh vùng khỏi trách nhiệm và trạng thái giao hàng để một phát hiện điều tra không tự gây đóng khiếu nại hoặc xác nhận giao sai.

**Tiêu chí nghiệm thu có thể kiểm chứng:**

1. **Given** đã xác minh toàn bộ dữ kiện VD-A và chốt dữ liệu sau 11:18, **When** người được phép mở báo cáo K04, **Then** báo cáo hiển thị A = BG-17 lúc 09:05, B = PN-N lúc 11:00, đoạn ưu tiên trên CX-1 và giới hạn chưa xác định nguyên nhân/trách nhiệm.
2. **Given** phiên PN-N có hai sự kiện K03 nhưng chỉ một kiện vật lý, **When** tính chênh lệch với K01–K04, **Then** kết quả vẫn thiếu K04 và không đóng phiên thành đủ bốn kiện nhờ lượt quét lặp.
3. **Given** quét ngoại tuyến 09:02 đến lúc 11:18, **When** bổ sung bằng chứng vào báo cáo đã có, **Then** không đổi A thành 11:18; báo cáo vẫn lưu giờ nghiệp vụ, giờ tiếp nhận và căn cứ sai số.
4. **Given** có bằng chứng mới tìm thấy K04 tại N, **When** người có quyền xác nhận đối chiếu kiện, **Then** hệ thống thêm phiên bản kết luận và mốc hiện diện mới, giữ bản cũ cùng dấu vết ngoại lệ, không tự tạo bằng chứng giao hàng.

Nếu BG-17 về sau bị phát hiện chỉ sao chép kế hoạch, điều kiện Q1 không còn đạt: phải hạ giá trị chứng minh của mốc 09:05, đánh giá lại mốc 09:02 và các mốc trước đó, đồng thời mở rộng đoạn điều tra theo phạm vi còn được chứng minh. Không giữ kết quả A cũ chỉ vì báo cáo đã được phát hành.

## 7. Chuyển phân tích thành quy tắc và tiêu chí nghiệm thu

### 7.1. Các quy tắc nghiệp vụ cần thống nhất

BA cần chốt với vận hành kho, điều phối, giao nhận và bộ phận xử lý sự cố:

1. Công đoạn nào được công nhận là kiểm đếm thực tế; điều kiện đóng phiên là gì.
2. Cấp độ nào được xác nhận tại mỗi mốc: bao, kiện hay hàng bên trong.
3. Khi nào xác nhận bàn giao có hiệu lực và cách ghi nhận bảo lưu.
4. Quy tắc xử lý mã trùng, nhãn thay thế, kiện không đọc được mã và số lượng thừa.
5. Cách xử lý giờ thiết bị, dữ liệu đến muộn và sửa bổ sung sau kiểm đếm.
6. Mức bằng chứng cần có để khoanh vùng, tìm thấy, đóng vụ việc hoặc đề nghị xử lý thất lạc.
7. Ai được xem bằng chứng, ai được bổ sung hoặc thay đổi kết luận và cách lưu lịch sử.

Không dùng một quy tắc “lấy sự kiện mới nhất” cho tất cả các câu hỏi. “Mới nhất” của trạng thái hiển thị, “mới nhất” của dữ liệu tiếp nhận và “gần nhất có kiểm đếm đáng tin cậy” là ba khái niệm khác nhau.

### 7.2. Tiêu chí nghiệm thu theo tình huống vận hành

| Tình huống | Điều kiện và kết quả cần nghiệm thu |
|---|---|
| Quét một kiện hai lần | Khi cùng K03 có hai sự kiện hợp lệ trong cùng phiên, kết quả chỉ tính một kiện K03; giữ khả năng xem hai sự kiện và lý do không cộng đôi |
| Gửi lại do mất kết nối | Khi một sự kiện được gửi lại, không sinh thêm kiểm đếm hay bàn giao mới; bản ghi gốc vẫn truy vết được |
| Dữ liệu đến sai thứ tự | Khi sự kiện 09:02 đến sau sự kiện 11:00, hệ thống không đưa mốc hiện diện cuối lên 11:18 chỉ vì giờ tiếp nhận mới hơn |
| Giờ thiết bị chưa xác minh | Khi thứ tự không thể xác định, kết luận hiển thị giới hạn về thời gian; không tự chọn một mốc sau bằng cách so sánh giờ thiết bị như thể chắc chắn |
| Nhận thiếu theo mã | Khi dự kiến K01–K04 nhưng thực nhận K01–K03, hệ thống chỉ rõ thiếu K04, không chỉ hiện “thiếu một” và không cho quét trùng K03 bù đủ tổng |
| Tổng đủ nhưng sai thành phần | Khi thực nhận K01, K02, K03, K09 thay cho K01–K04, vẫn ghi thiếu K04 và thừa K09; không đánh dấu bàn giao đúng chỉ vì tổng bằng bốn |
| Giao một phần | Khi lần giao chỉ có bằng chứng cho K01 và K02, không chuyển K03 sang đã giao; mốc kiểm đếm của K03 được xác định riêng |
| COD đã khớp nhưng thiếu bằng chứng kiện | Không dùng trạng thái đối soát tiền để kết luận đã giao đủ; sự cố hàng và chênh lệch tiền có liên kết nhưng được kiểm tra theo phạm vi riêng |
| Sửa hồ sơ sau khi báo thiếu | Giữ bản trước sửa, nội dung thay đổi, người sửa, thời gian và lý do; kết luận cập nhật phải dẫn tới bằng chứng mới hoặc căn cứ thay đổi |
| Hai nguồn mâu thuẫn | Không tự ghi đè mốc đáng tin cậy bằng nguồn đến sau; đưa vụ việc về trạng thái cần xác minh và nêu phần mâu thuẫn ảnh hưởng đến kết luận |
| Tìm thấy kiện sau khi khoanh vùng | Ghi nhận bằng chứng tìm thấy, đối chiếu nhận dạng, cập nhật vụ việc và hành trình theo quyền; không xóa dấu vết lần báo thiếu |

Các tiêu chí này mô tả kết quả vận hành cần đạt. Việc lựa chọn thiết bị, cơ sở dữ liệu hoặc cơ chế đồng bộ chỉ có ý nghĩa khi giúp kho và giao nhận thực hiện đúng những kết quả đó.

### 7.3. Màn hình hoặc báo cáo điều tra cần giúp người dùng quyết định

Một màn hình phù hợp nên đặt cạnh nhau:

- Dòng thời gian nghiệp vụ và thông tin dữ liệu đến muộn.
- Danh sách dự kiến, thực đếm, thiếu, thừa theo đúng cấp đối tượng.
- Mốc A, mốc B và căn cứ chọn hoặc chưa chọn được các mốc này.
- Bằng chứng gốc được phép xem, quan hệ giữa các nguồn và ngoại lệ.
- Các đoạn chưa có kiểm đếm đáng tin cậy, thay vì vẽ một hành trình có vẻ đầy đủ.
- Lịch sử kết luận và công việc xác minh đang chờ từng bộ phận.

Không cần đưa toàn bộ thông tin khách hàng lên mọi màn hình. Người kiểm tra bàn giao có thể chỉ cần mã kiện, chuyến, cửa kho và tham chiếu bằng chứng; dữ liệu người nhận hoặc COD chỉ hiển thị khi có liên quan và đúng quyền.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Chọn bản ghi nhận trên máy chủ lúc 11:18 làm mốc K04 có mặt ở M | Nhầm giờ tiếp nhận với giờ nghiệp vụ; kéo vùng điều tra về sai kho hoặc đảo trạng thái sau khi hàng đã đi | Sai: “K04 ở M lúc 11:18”. Đúng: “Quét 09:02, nhận 11:18”; chỉ chọn mốc sau khi kiểm tra sai số và chuỗi bàn giao |
| 2 | Thấy bốn lượt quét rồi đóng phiên đủ bốn kiện | Đếm sự kiện thay vì tập mã kiện; một lần quét lặp che mất kiện thiếu | Đối chiếu tập mã đã xác minh. K01, K02, K03, K03 chỉ có ba kiện; giữ cả hai sự kiện K03 để truy vết |
| 3 | Chữ ký nhận một bao được diễn giải thành nhận đủ mọi kiện dự kiến | Bỏ qua cấp độ bàn giao và thiếu hồ sơ đóng bao; quy trách nhiệm cho bên nhận bao khi chưa chứng minh nội dung | Ghi rõ “nhận một bao”; tìm danh sách đóng thực tế, liên kết kiện–bao và ngoại lệ. Nếu thiếu liên kết, báo chưa đủ căn cứ ở cấp kiện |
| 4 | Bốn mã thực nhận khác tập dự kiến nhưng vẫn coi là đủ vì tổng bằng nhau | Chỉ so tổng; hàng sai tuyến và hàng thiếu không được xử lý | Tính thiếu và thừa riêng: dự kiến K1–K4, thực tế K1, K2, K3, K9 thì thiếu K4 và thừa K9 |
| 5 | POD giao một phần hoặc COD khớp làm mọi kiện chuyển sang đã giao | Gộp đơn, vận đơn và lần giao; đóng nghi vấn với kiện chưa có bằng chứng | Gắn POD vào từng kiện của đúng lần giao; đối soát tiền riêng. Giao K1, K2 không xác nhận K3, dù tiền phần giao đã khớp |
| 6 | Hai bảng báo cáo sao chép một lần quét được coi là hai nguồn độc lập | Không lưu quan hệ nguồn; mức tin cậy bị thổi phồng khi nguồn gốc sai | Gắn cùng tham chiếu sự kiện gốc; chỉ gọi là kiểm chứng độc lập nếu có thao tác hoặc căn cứ độc lập thực sự |
| 7 | Thay hồ sơ sau khi tìm thấy hàng để lịch sử không còn báo thiếu | Muốn làm sạch màn hình; mất căn cứ tái hiện kết luận và đánh giá vận hành | Giữ PN-N, bổ sung mốc tìm thấy và phiên bản mới nêu người sửa, lý do, thời gian, bằng chứng; không xóa ngoại lệ cũ |

## Bài thực hành

Bốn bài sau là bốn ca độc lập, không cộng dồn với nhau hoặc với VD-A. Chỉ phân tích hàng hóa thông thường trong phạm vi xử lý được phép. Đầu ra phải nêu điều đã chứng minh và điều chưa đủ cơ sở, không tự gán trách nhiệm bồi thường.

### Bài 1. So sánh tập mã trong một phiên nhận

**Đầu vào:** Vận đơn VD-X dự kiến X1, X2, X3. Phiên nhận NX đã đóng và được xác minh thực quét trên kiện tại cùng cửa nhận, có bốn sự kiện: X1, X2, X2, X9. Kiểm tra lại xác nhận chỉ có một kiện X2; X9 là một kiện khác, chưa có liên kết đổi nhãn nào với X3.

**Yêu cầu đầu ra:** Lập một dòng kết quả gồm tập thực đếm, số kiện, tập thiếu, tập thừa; giải thích phiên này có chứng minh nhận đúng đủ VD-X hay không. Thêm một yêu cầu bảo toàn dữ liệu gốc khi loại tác động quét lặp.

### Bài 2. Phân biệt kiểm đếm đủ tập, hiện diện và nhận bao

**Đầu vào và yêu cầu đầu ra:**

Vận đơn VD-C gồm bốn kiện C1–C4. Tất cả dữ kiện dưới đây thuộc cùng một ca độc lập, không cộng với ví dụ VD-A. Giờ các thiết bị đã được xác minh, cùng ngày và cùng múi giờ.

| Thời gian nghiệp vụ | Dữ kiện |
|---|---|
| 07:40 | Kho P thực đếm C1–C4 trong phiên nhận, có danh sách và xác nhận hoàn tất không có ngoại lệ |
| 08:30 | Nhân viên tạo bảng kê xuất bốn kiện dự kiến; chưa thực hiện kiểm đếm xuất |
| 08:45 | Tài xế nhận một bao B7, niêm phong S7 nguyên vẹn. Biên bản chỉ xác nhận một bao, không có hồ sơ xác nhận tập kiện được đóng vào bao; danh sách C1–C4 là danh sách dự kiến |
| 10:20 | Kho Q nhận một bao B7, ghi niêm phong S7 nguyên vẹn; khi mở bao kiểm đếm thực tế C1, C2, C3 và hoàn tất ngoại lệ thiếu C4 |
| 10:25 | Hệ thống nhận sự kiện quét C4 tại P có giờ nghiệp vụ 08:10; bản ghi ngoại tuyến được xác minh đúng phiên và đúng kiện |
| 13:00 | Lần giao thứ nhất có bằng chứng giao C1, C2, C3; bảng kê COD ghi nhận số tiền thu khớp với số tiền được phép thu cho phần đã giao |

Yêu cầu:

1. Mốc nào là lần kiểm đếm gần nhất đáng tin cậy xác nhận đủ C1–C4? Mốc nào là hiện diện cuối đã xác minh riêng của C4?
2. Có thể dùng biên bản 08:45 làm bằng chứng tài xế nhận đủ bốn kiện không? Vì sao?
3. Phạm vi cần ưu tiên kiểm tra có bắt đầu tại 08:45 không?
4. Lần giao 13:00 và COD khớp có đóng được nghi vấn về C4 không?
5. Viết kết luận ngắn, chỉ rõ điều chưa đủ cơ sở.

### Bài 3. Nhãn chưa nối lịch sử và giờ thiết bị không chắc chắn

**Đầu vào:** VD-E dự kiến E1, E2. Mọi phiên dưới đây đã kiểm tra nguồn; chỉ thời gian của thiết bị ngoại tuyến có giới hạn như mô tả.

| Mốc | Dữ kiện |
|---|---|
| 12:00 tại U | Phiên NU thực đếm E1, E2, hoàn tất đủ theo mã |
| 13:00 tại U | Dòng “đã xuất hai kiện” sao chép danh sách dự kiến, không phải kiểm đếm mới |
| 14:00 tại V | Phiên NV thực đếm E1, E9; đóng phiên, xác nhận thiếu E2 và có kiện ngoài danh sách E9 |
| Nhận lúc 14:10 | Sự kiện ngoại tuyến quét trực tiếp E2 tại U, đúng kiện; đồng hồ ghi 13:00 nhưng chưa xác minh. Hồ sơ phiên làm việc độc lập chỉ chứng minh thao tác nằm trong khoảng 12:40–13:20 |
| Lời báo tại V | Có người nói E9 có thể là E2 thay nhãn, nhưng chưa có hồ sơ nối mã hoặc đối chiếu vật lý được phê duyệt |

**Yêu cầu đầu ra:** (1) Ghi mốc kiểm đếm đủ tập gần nhất, mốc hiện diện riêng E2 với độ chính xác được phép, và mốc chênh lệch đầu tiên. (2) Viết kết luận ngắn không biến lời báo thay nhãn thành sự thật. (3) Nêu hai bằng chứng cần xác minh tiếp để thu hẹp khoảng điều tra.

### Bài 4. Tổng hợp giao một phần, nhận lại kiện và lệch COD

**Đầu vào:** VD-L gồm L1, L2, L3. Tất cả thời gian cùng ngày, cùng múi giờ và đã xác minh.

- 15:00, phiên GL tại cửa kho H xác nhận thực giao/nhận cả L1–L3 cho tuyến giao.
- 16:00, lần giao LG-1 có POD hợp lệ chỉ cho L1 và L2. Quy trình ca này cho phép giao một phần; số COD được phép thu cho phần đó là 600.000 đồng. Bảng kê của LG-1 ghi thực thu 550.000 đồng, chưa có điều chỉnh được duyệt.
- 17:00, một dòng trạng thái tổng “VD-L đã giao” được sinh tự động từ việc kết thúc tuyến, không có POD bổ sung cho L3 và không có kiểm đếm mới.
- 18:00, phiên RL tại kho H xác nhận thực nhận lại đúng L3, đối chiếu mã và tình trạng theo quy trình, chưa giao lại.

**Yêu cầu đầu ra:** (1) Lập báo cáo ngắn tại thời điểm sau 18:00 về mốc hiện diện cuối của L3, kết quả giao từng phần và chênh lệch COD. (2) Nêu vì sao chưa được chuyển L3 sang đã giao hoặc mất hàng. (3) Viết bốn tiêu chí Given–When–Then để kiểm tra phạm vi POD, dòng cập nhật tự động, mốc nhận lại và xử lý COD độc lập với hàng.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

### Bài 1

Tập thực đếm = {X1, X2, X9}; số kiện = 3; thiếu = {X3}; thừa = {X9}. Phiên NX không chứng minh nhận đúng đủ VD-X dù tổng mã duy nhất bằng ba, vì thành phần tập khác dự kiến. Giữ nguyên bốn sự kiện và liên kết hai sự kiện X2 với kết quả một kiện đã xác minh; không xóa sự kiện gốc hoặc tự coi X9 là X3 để khớp tổng.

### Bài 2

1. **Mốc kiểm đếm đủ tập C1–C4:** 07:40 tại kho P. **Mốc hiện diện riêng C4 mới hơn:** lần quét 08:10 tại P, được gửi lên 10:25. Hai mốc trả lời hai câu hỏi khác nhau: một lần quét C4 không phải lần kiểm đếm lại đầy đủ cả tập bốn kiện.
2. Không. Biên bản 08:45 xác nhận một bao B7 và niêm phong, không có bằng chứng đáng tin cậy chứng minh C4 đã được đóng vào bao. Tập dự kiến không thay cho tập đóng thực tế.
3. Không thể giới hạn vùng điều tra chỉ từ lúc tài xế nhận bao. Với C4, cần kiểm tra từ sau mốc hiện diện 08:10 tại P đến lúc kiểm đếm mở bao 10:20 tại Q, bao gồm khâu đóng bao và quan hệ C4–B7. Mốc 07:40 vẫn là căn cứ gần nhất về việc đủ cả tập. Niêm phong nguyên vẹn là thông tin cần đối chiếu, không tự chuyển mốc đủ bốn kiện sang 08:45.
4. Không. Bằng chứng 13:00 chỉ bao phủ C1–C3. Tiền thu khớp với phần giao được phép không chứng minh C4 đã được giao hoặc còn trong bao.
5. Kết luận có thể viết: “C4 được xác minh hiện diện tại P lúc 08:10; lần kiểm đếm đủ C1–C4 gần nhất là 07:40. Khi mở B7 tại Q lúc 10:20 chỉ ghi nhận C1–C3. Chưa đủ căn cứ xác nhận C4 đã được đóng vào B7 hoặc bàn giao cho tài xế lúc 08:45. Ưu tiên xác minh đóng bao, các bàn giao và tiếp nhận từ mốc hiện diện cuối đến kiểm đếm tại Q. Chưa xác định nguyên nhân và trách nhiệm cuối cùng.”

### Bài 3

1. Kiểm đếm đủ tập E1, E2 gần nhất: NU tại U lúc 12:00. Hiện diện riêng E2 mới hơn: tại U trong khoảng 12:40–13:20, nhận dữ liệu 14:10; không được ghi chắc chắn lúc 13:00. Mốc chênh lệch đầu tiên: NV tại V lúc 14:00, thiếu E2 và thừa E9. Dòng xuất 13:00 không nâng được mốc kiểm đếm vì không có đếm thực tế mới.
2. Kết luận phù hợp: “E2 được xác minh hiện diện tại U trong khoảng 12:40–13:20. NV lúc 14:00 ghi nhận E1, E9 và ngoại lệ thiếu E2. Ưu tiên kiểm tra các thao tác sau lần hiện diện này đến NV, nhưng chưa thể đặt ranh giới bắt đầu ở phút chính xác nào trong khoảng đã biết. Chưa đủ căn cứ nối E9 với E2 hoặc xác nhận E2 đã bàn giao cho chặng vận chuyển.” Khoảng thời gian phải được giữ vì giờ thiết bị không đáng tin cậy; lời báo không thay được liên kết nhận dạng.
3. Cần xác minh hồ sơ thay nhãn kèm đối chiếu vật lý E9–E2 theo quyền và hồ sơ thực giao/nhận tại U cùng liên kết chuyến, phiên, địa điểm. Nếu có căn cứ thời gian độc lập bổ sung, có thể thu hẹp khoảng 12:40–13:20; không sửa giờ gốc để tạo độ chính xác giả.

### Bài 4

1. Sau 18:00, mốc hiện diện/kiểm đếm riêng L3 gần nhất là RL tại H lúc 18:00, không phải GL lúc 15:00 hay dòng tổng 17:00. L1, L2 được POD LG-1 xác nhận đã giao; L3 đã nhận lại kho, chưa có bằng chứng giao. COD của phần giao thiếu 50.000 đồng so với mức được phép thu: 600.000 − 550.000. Mở đối soát theo LG-1, giữ tham chiếu POD và bảng kê, không tự bù trừ với giá trị L3.
2. L3 không được chuyển sang đã giao vì POD không bao phủ nó. Cũng chưa được kết luận mất hàng vì đã có RL chứng minh hiện diện ở kho; việc không giao tại LG-1 khác với thất lạc. Dòng tự động 17:00 phải được đánh dấu không đủ căn cứ xác nhận giao L3 và xử lý sai phạm vi trạng thái theo quyền, giữ lịch sử thay đổi.
3. Bốn tiêu chí có thể dùng:
   - **Given** POD LG-1 chỉ bao phủ L1, L2, **When** cập nhật kết quả lần giao, **Then** chỉ L1, L2 được xác nhận giao, L3 vẫn chưa có bằng chứng giao.
   - **Given** dòng tổng 17:00 chỉ phản ánh kết thúc tuyến, **When** người xử lý xem lịch sử L3, **Then** không coi đó là kiểm đếm hoặc POD; hiển thị nguồn của dòng tổng và phần mâu thuẫn cần sửa có lưu vết.
   - **Given** RL lúc 18:00 đã đối chiếu đúng L3, **When** tính mốc hiện diện cuối sau 18:00, **Then** chọn RL và hiển thị L3 đã nhận lại kho, không tự chuyển sang đã giao.
   - **Given** mức được phép thu là 600.000 đồng và bảng kê ghi 550.000 đồng, **When** đối soát LG-1, **Then** ghi chênh lệch thiếu 50.000 đồng và việc chờ xác minh tiền, không thay kết quả kiểm đếm hoặc trạng thái giao của L3.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phải ghi rõ đang tìm mốc “đủ tập kiện” hay “hiện diện riêng một kiện”?
2. Một phiên không có quét mã kiện có đủ chứng minh kiện đã mất không? Cần kiểm tra gì trước?
3. Mã sự kiện duy nhất và mã kiện chuẩn giải quyết hai vấn đề khác nhau như thế nào?
4. Nếu hai nguồn bằng chứng có khoảng thời gian chồng nhau, có được chọn nguồn đến máy chủ sau làm mốc nghiệp vụ sau không? Vì sao?
5. Nhận bao nguyên niêm phong cho phép kết luận gì và chưa cho phép kết luận gì về kiện thành viên?
6. Vì sao ba báo cáo lấy từ cùng một sự kiện gốc không phải ba kiểm chứng độc lập?
7. Khoanh vùng chênh lệch giữa A và B có đồng nghĩa đã xác định người gây mất hoặc đã được đóng vụ việc không?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–7</summary>

1. Hai câu hỏi cần phạm vi bằng chứng khác nhau. Một lần quét riêng K04 có thể mới hơn lần đếm đủ K01–K04 nhưng không chứng minh lại toàn bộ tập; lẫn hai phạm vi sẽ làm kết luận về số lượng vượt quá bằng chứng.
2. Không. Có thể thiếu quét, mất kết nối hoặc sai phạm vi phiên. Cần kiểm tra phiên đã đóng chưa, cách kiểm đếm, tập dự kiến/thực tế, dữ liệu chờ gửi và kết quả kiểm tra ngoại lệ; chỉ thiếu một sự kiện không tự chứng minh thiếu kiện vật lý.
3. Mã sự kiện giúp nhận biết một lần gửi lại của cùng sự kiện để không xử lý lặp. Mã kiện giúp nhận ra cùng kiện được quét nhiều lần trong một phiên; hai sự kiện khác mã vẫn có thể chỉ nói về một kiện. Trường hợp hai kiện vật lý mang cùng mã phải được tách thành ngoại lệ nhận dạng.
4. Không. Giờ tiếp nhận không giải quyết được thứ tự nghiệp vụ chưa chắc chắn. Phải tìm quan hệ phiên, bàn giao hoặc căn cứ thời gian độc lập; nếu chưa có thì giữ khoảng thời gian và nêu rõ chưa xếp được thứ tự.
5. Có thể kết luận đã nhận đúng đơn vị chứa và tình trạng niêm phong trong phạm vi biên bản. Chưa thể kết luận đủ từng kiện thành viên nếu không chứng minh được tập đóng thực tế và tính liên tục của liên kết; niêm phong không thay cho kiểm đếm ban đầu.
6. Cả ba phụ thuộc vào cùng nguồn nên cùng có thể mang một sai sót. Chúng chỉ là ba cách trình bày một căn cứ; phải giữ quan hệ nguồn để tránh tăng giả tạo mức tin cậy.
7. Không. A và B giúp ưu tiên các khâu cần xác minh giữa hai mốc. Trách nhiệm, nguyên nhân, điều kiện đóng vụ việc và xử lý bồi thường cần căn cứ bổ sung theo quy trình; kết luận khoanh vùng không tự thay thế các quyết định đó.

</details>

## Checklist nghiệm thu

- [ ] Ghi đúng mã kiện hoặc tập kiện cần điều tra; chỉ rõ cấp kiện, bao hay sản phẩm bên trong.
- [ ] Tách quan hệ đơn hàng, vận đơn và lần giao; không lấy kết quả nhánh khác thay bằng chứng của kiện đang xét.
- [ ] Tách tập dự kiến và tập thực đếm, chỉ ra thiếu/thừa theo mã ngay cả khi tổng số bằng nhau.
- [ ] Kiểm tra gửi lại sự kiện, quét trùng và mã trùng trên hai kiện vật lý; kết quả đếm không che ngoại lệ nhận dạng.
- [ ] Lưu giờ nghiệp vụ, giờ tiếp nhận và sai số hoặc khoảng thời gian được chứng minh; không xếp thứ tự chắc chắn khi thiếu căn cứ.
- [ ] Mỗi mốc A/B dẫn đến hồ sơ gốc, phạm vi xác nhận, địa điểm, công đoạn và ngoại lệ; nguồn sao chép được đánh dấu phụ thuộc.
- [ ] Biên bản nhận bao chỉ dùng ở cấp bao trừ khi đã xác minh tập đóng và liên kết kiện–bao; hồ sơ thay nhãn nối được lịch sử.
- [ ] Kết luận liệt kê các khâu giữa A và B hoặc ghi rõ chưa có A/B đáng tin cậy; không tự quy trách nhiệm từ mốc cuối.
- [ ] POD được giới hạn theo kiện và lần giao; chênh lệch COD có phép tính, căn cứ và việc xác minh riêng, không tự đổi trạng thái hàng.
- [ ] Bằng chứng mới hoặc kiện tìm thấy tạo phiên bản cập nhật có người, thời gian và lý do; không xóa dấu vết báo thiếu hoặc bản trước sửa.
- [ ] Bằng chứng chỉ được truy cập/chia sẻ đúng quyền và tối thiểu cần thiết; dữ liệu người nhận hoặc tiền không liên quan không bị sao chép vào báo cáo.

## 8. Điểm chốt

Khoanh vùng tốt không phải chọn dòng trạng thái mới nhất, mà là dựng lại chuỗi chứng minh đúng đối tượng. Luôn tách **kế hoạch và thực đếm**, **kiện và hàng bên trong**, **giờ nghiệp vụ và giờ tiếp nhận**, **hiện diện và bàn giao**, **chênh lệch hàng và chênh lệch COD**. Mốc đáng tin cậy càng có phạm vi rõ, việc tìm hàng càng tập trung và kết luận càng ít vượt quá bằng chứng.

## Tài liệu tham khảo

Các chuẩn dưới đây dùng để đối chiếu cách mô tả đối tượng, sự kiện và chuỗi truy xuất; không tự quy định mức bằng chứng đủ để bồi thường hoặc quy trách nhiệm. Những quy tắc chấp nhận trong bài là thiết kế nghiệp vụ cần được đơn vị vận hành thống nhất.

1. [GS1 EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/)  
   Tra cứu mô hình sự kiện truy xuất, đối tượng, địa điểm, bước nghiệp vụ và phân biệt thời gian sự kiện với thời gian ghi nhận để mô tả nhật ký bàn giao.
2. [GS1 Core Business Vocabulary (CBV) Standard, Release 2.0](https://ref.gs1.org/standards/cbv/)  
   Tra cứu từ vựng bước nghiệp vụ và tình trạng dùng cùng EPCIS để không gộp nhận, đóng gói, xuất và giao thành một trạng thái mơ hồ.
3. [GS1 Global Traceability Standard, Release 2.0](https://ref.gs1.org/standards/global-traceability/)  
   Tra cứu sự kiện truy xuất quan trọng, dữ liệu cần ghi và chuỗi nắm giữ hàng để thiết kế liên kết giữa đối tượng, bên giao/nhận và các mốc kiểm đếm.
