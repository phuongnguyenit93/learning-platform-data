# Bàn giao quỹ, kiểm kê và chênh lệch cuối ca

Cuối ca giao dịch, ngân hàng phải xác định được số tiền mặt thực tế do từng giao dịch viên, quỹ chính và đơn vị vận chuyển đang quản lý; đối chiếu số tiền đó với sổ quỹ và sổ kế toán; đồng thời bàn giao trách nhiệm giữ tiền cho người nhận. Một ca chỉ được đóng khi tiền vật lý, chứng từ thu chi, các khoản tiền đang chờ xử lý và số liệu hạch toán đã được đối chiếu, hoặc mọi chênh lệch còn tồn tại đã được ghi nhận thành hồ sơ có người chịu trách nhiệm.

Không thể kết luận quỹ đúng chỉ vì tổng số tiền trên phần mềm khớp với một con số kiểm đếm. Cần đối chiếu theo từng ngăn quỹ/người giữ tiền, mệnh giá, giao dịch, phiếu điều chuyển và trạng thái hạch toán. Chênh lệch thừa ở quầy này không được tự bù thiếu ở quầy khác; tiền đang vận chuyển không được tính là tiền đã nằm trong két; giao dịch đã nhập nhưng chưa nhận hoặc chưa giao tiền không được coi là giao dịch tiền mặt đã hoàn tất.

Bài này tập trung vào nghiệp vụ quỹ tiền mặt tại chi nhánh: nhận và chi tiền tại quầy, quỹ đầu ca, luân chuyển tiền giữa giao dịch viên và két, kiểm đếm, bàn giao, đối chiếu cuối ca và xử lý thừa/thiếu. Tên tài khoản kế toán cụ thể, hạn mức kiểm đếm hai người, ngưỡng phê duyệt và quy trình xử lý tiền nghi giả phải theo chính sách ngân hàng và quy định hiện hành.

## 1. Phân biệt tiền vật lý, sổ quỹ và số dư kế toán

### 1.1. Tiền vật lý đang được giữ

Tiền vật lý là tiền mặt thực tế đang nằm trong ngăn kéo quỹ của giao dịch viên, két của thủ quỹ, két/vault của chi nhánh hoặc đang được bàn giao cho đơn vị vận chuyển có trách nhiệm. Tiền chỉ thuộc một vị trí lưu giữ tại một thời điểm. Khi chuyển từ giao dịch viên sang két, quyền giữ tiền thay đổi; tổng tiền mặt của chi nhánh không đổi.

Tiền đang được khách hàng đưa ra nhưng giao dịch viên chưa chấp nhận/kiểm đếm xong chưa nhất thiết thuộc quỹ ngân hàng. Tiền đã nhận, đếm, xác nhận và đưa vào khu vực kiểm soát của ngân hàng phải được ghi nhận trong quy trình nhận tiền, kể cả khi bút toán vào tài khoản khách hàng còn chờ xử lý. Tiền nghi giả, tiền bị từ chối hoặc tiền khách hàng chưa giao hẳn phải được quản lý riêng theo quy trình, không trộn vào tiền quỹ đã chấp nhận.

### 1.2. Sổ quỹ theo người giữ tiền

Sổ quỹ phản ánh số tiền mà một người hoặc một đơn vị chịu trách nhiệm quản lý. Sổ quỹ cần thể hiện số dư đầu ca, các khoản thu, các khoản chi, tiền nhận từ két, tiền nộp lại két, điều chỉnh được phê duyệt và số dư cuối ca.

Mỗi ngăn quỹ hoặc vị trí lưu giữ cần có định danh riêng. Không dùng một số dư tổng của chi nhánh để thay cho trách nhiệm của từng giao dịch viên. Nếu tiền được chuyển giao giữa hai người, phải có phiếu hoặc sự kiện bàn giao ghi rõ người giao, người nhận, thời điểm, số tiền, mệnh giá và xác nhận của hai bên.

### 1.3. Số dư tiền mặt trên sổ kế toán

Sổ kế toán ghi nhận tài sản tiền mặt của ngân hàng và các nghĩa vụ liên quan. Số dư kế toán có thể được phân theo quỹ giao dịch viên, quỹ chính, tiền đang vận chuyển hoặc tài khoản chờ xử lý. Cách phân loại tùy hệ thống tài khoản và chế độ kế toán của ngân hàng.

Một khoản tiền có thể đã được nhận vật lý nhưng chưa được ghi có vào tài khoản khách hàng. Khi đó, ngân hàng vẫn phải theo dõi tiền đã nhận và nghĩa vụ chờ xử lý tương ứng. Ngược lại, không được ghi Có tiền gửi khách hàng nếu ngân hàng chưa thực sự nhận tiền hoặc chưa có căn cứ ghi nhận hợp lệ.

### 1.4. Các khái niệm không được đánh đồng

| Khái niệm | Phản ánh điều gì? | Ví dụ |
|---|---|---|
| Tiền vật lý | Tiền đang nằm ở đâu và ai giữ | 20 triệu đồng trong ngăn kéo giao dịch viên A |
| Sổ quỹ | Trách nhiệm quản lý tiền theo người/vị trí | Sổ quỹ A dự kiến còn 20 triệu đồng |
| Sổ kế toán | Giá trị tài sản tiền mặt và nghĩa vụ tương ứng đã ghi nhận | Tài khoản tiền mặt tại quầy còn 20 triệu đồng |
| Tiền đang vận chuyển | Tiền đã rời nơi giao nhưng chưa được nơi nhận xác nhận | Túi tiền đã niêm phong, đang trên đường tới kho tiền |
| Khoản chờ xử lý | Tiền đã nhận nhưng chưa thể phân bổ vào giao dịch/tài khoản cuối cùng | Tiền mặt nhận được nhưng lệnh ghi có đang chờ xác minh |
| Chênh lệch quỹ | Chênh giữa tiền kiểm đếm và số tiền dự kiến theo sổ | Thực tế thiếu 100.000 đồng so với sổ quỹ |

## 2. Cấu trúc quỹ và trách nhiệm giữ tiền

### 2.1. Quỹ giao dịch viên

Quỹ giao dịch viên là lượng tiền được giao cho một nhân viên để thực hiện giao dịch thu/chi tại quầy trong hạn mức được cấp. Quỹ phải có số dư đầu ca được xác nhận, giới hạn tồn quỹ và danh sách mệnh giá. Giao dịch viên chịu trách nhiệm quản lý tiền trong phạm vi được giao và tuân thủ các bước kiểm đếm, bảo quản, giao nhận.

Không dùng chung một ngăn kéo hoặc mã truy cập quỹ cho nhiều người nếu không có cơ chế ghi nhận riêng người chịu trách nhiệm tại từng thời điểm. Khi thay người giữa ca, phải thực hiện bàn giao và kiểm đếm trước khi người nhận tiếp quản.

### 2.2. Quỹ chính/két của chi nhánh

Quỹ chính giữ lượng tiền dự trữ để cấp tiền cho giao dịch viên, nhận tiền nộp lại, chuẩn bị tiền cho vận chuyển hoặc điều phối cơ cấu mệnh giá. Thủ quỹ và người kiểm soát có thể phải cùng thực hiện mở két, xuất/nhập tiền và kiểm kê theo nguyên tắc kiểm soát kép.

Quỹ chính cần quản lý tổng tiền và cơ cấu mệnh giá, hạn mức tồn két, tiền bó/niêm phong, tiền chờ kiểm đếm và tiền không đủ tiêu chuẩn lưu thông theo quy định. Tiền trong két phải được phân khu để phân biệt tiền đủ điều kiện giao dịch, tiền chờ kiểm tra, tiền nghi giả và tiền chờ bàn giao.

### 2.3. Tiền đang vận chuyển

Khi tiền rời két hoặc chi nhánh để chuyển tới địa điểm khác, trách nhiệm bảo quản chuyển theo biên bản bàn giao và quy trình vận chuyển tiền. Phải có số niêm phong, số túi/kiện, số tiền, mệnh giá, người giao, người nhận, đơn vị vận chuyển và các mốc thời gian.

Tiền đã bàn giao cho đơn vị vận chuyển nhưng chưa được nơi nhận kiểm đếm/xác nhận không được cộng vào tiền vật lý tại quỹ đích. Trên sổ kế toán, ngân hàng có thể theo dõi ở tài khoản tiền đang vận chuyển; khi nơi nhận xác nhận, chuyển sang quỹ đích theo quy trình. Nếu niêm phong sai lệch hoặc số tiền không khớp, lập hồ sơ ngoại lệ ngay.

### 2.4. Phân định trách nhiệm

| Vai trò | Trách nhiệm chính |
|---|---|
| Giao dịch viên | Nhận/chi tiền, kiểm đếm, bảo quản quỹ được giao, ghi nhận đúng giao dịch và bàn giao đủ tiền |
| Thủ quỹ | Quản lý két/quỹ chính, cấp và nhận tiền từ giao dịch viên, kiểm kê và quản lý mệnh giá |
| Kiểm soát viên | Kiểm tra chứng từ, phê duyệt giao dịch theo hạn mức, giám sát bàn giao/kiểm kê theo phân quyền |
| Trưởng đơn vị/bộ phận vận hành | Phê duyệt ngoại lệ trong thẩm quyền, tổ chức xử lý chênh lệch và bảo đảm báo cáo đúng hạn |
| Kế toán/đối soát | Đối chiếu sổ quỹ, sổ kế toán, chứng từ, giao dịch chờ và các tài khoản tiền đang vận chuyển/chờ xử lý |
| Đơn vị vận chuyển tiền | Tiếp nhận, bảo quản và bàn giao tiền theo hợp đồng, niêm phong và biên bản |

Một người có thể đảm nhiệm nhiều vai trò theo cơ cấu chi nhánh, nhưng các bước kiểm soát kép và phê duyệt độc lập phải được giữ đúng chính sách. Người kiểm đếm và người xác nhận không được ký thay cho nhau.

## 3. Xác định số tiền dự kiến cuối ca

### 3.1. Công thức sổ quỹ giao dịch viên

Đối với một ngăn quỹ, có thể tính số dư dự kiến cuối ca như sau:

```text
Số dư quỹ dự kiến cuối ca
  = Số dư quỹ đầu ca
  + Tiền mặt đã nhận và được ghi nhận vào quỹ
  + Tiền nhận từ quỹ khác
  - Tiền mặt đã giao cho khách hàng
  - Tiền đã nộp/chuyển sang quỹ khác
  +/- Điều chỉnh quỹ được phê duyệt
```

Phải xác định rõ giao dịch nào đã làm thay đổi tiền vật lý và giao dịch nào mới ở trạng thái nhập liệu/chờ phê duyệt. Không cộng một khoản tiền khách hàng mới đưa nhưng ngân hàng chưa chấp nhận; không trừ một khoản tiền chưa thực sự giao khỏi quỹ. Điều chỉnh chỉ được đưa vào công thức khi có chứng từ, lý do và phê duyệt hợp lệ.

### 3.2. Tính theo mệnh giá

Kiểm kê cần ghi số lượng từng mệnh giá và thành tiền. Ví dụ:

| Mệnh giá | Số tờ | Thành tiền |
|---:|---:|---:|
| 500.000 VND | 30 | 15.000.000 VND |
| 200.000 VND | 40 | 8.000.000 VND |
| 100.000 VND | 50 | 5.000.000 VND |
| 50.000 VND | 20 | 1.000.000 VND |
| 20.000 VND | 10 | 200.000 VND |
| **Tổng** | **150** | **29.200.000 VND** |

Tổng tiền phải được tính từ số lượng thực đếm nhân với mệnh giá, không nhập trực tiếp một con số tổng rồi bỏ qua bảng mệnh giá. Nếu bó tiền có tem niêm phong hoặc số lượng chuẩn, phải kiểm tra điều kiện cho phép tin cậy bó niêm phong; khi kiểm kê theo yêu cầu hoặc có dấu hiệu bất thường, mở bó và đếm lại theo quy trình.

### 3.3. Không gộp các vị trí giữ tiền

Chi nhánh có thể có 3 ngăn quỹ giao dịch viên, 1 két chính và 1 túi tiền đang vận chuyển. Mỗi vị trí phải có số dư dự kiến và số kiểm đếm riêng. Chỉ sau khi đối chiếu từng vị trí mới tổng hợp số tiền toàn chi nhánh.

Ví dụ: quỹ giao dịch viên A dự kiến 20 triệu, quỹ B dự kiến 15 triệu, két chính dự kiến 100 triệu, tiền đang vận chuyển 50 triệu. Tổng tài sản tiền mặt có thể được theo dõi là 185 triệu theo phân loại kế toán, nhưng tiền vật lý tại chi nhánh chỉ là 135 triệu. Không cộng 50 triệu đang vận chuyển vào số kiểm đếm tại két.

## 4. Thu và chi tiền trong ca

### 4.1. Nhận tiền từ khách hàng

Giao dịch viên cần xác định loại giao dịch, tài khoản nhận, số tiền, loại tiền, mục đích và chứng từ cần thiết. Tiền được nhận theo quy trình kiểm đếm, xác định tình trạng tiền và xác nhận số tiền khách hàng giao. Sau khi hai bên thống nhất, giao dịch viên hoàn tất chứng từ/biên nhận và hạch toán theo luồng được phê duyệt.

Nếu tiền đã được ngân hàng chấp nhận nhưng lệnh ghi có chưa hoàn tất do thiếu xác minh, phải quản lý khoản tiền ở trạng thái chờ phù hợp và vẫn tính vào tiền vật lý do ngân hàng đang giữ. Không ghi có vào tài khoản khách hàng khi chưa đủ điều kiện; cũng không để tiền đã nhận nằm ngoài sổ quỹ hoặc không có chứng từ.

### 4.2. Chi tiền cho khách hàng

Trước khi giao tiền, ngân hàng kiểm tra tài khoản, quyền rút, số dư khả dụng, hạn mức, chữ ký/xác thực và phê duyệt cần thiết. Tiền được đếm theo mệnh giá, xác nhận với khách hàng và bàn giao theo quy trình.

Điểm kiểm soát quan trọng là mốc ghi nợ và mốc giao tiền phải khớp. Nếu ngân hàng ghi nợ trước, phải có cơ chế giữ/ủy quyền để không để khách hàng bị trừ tiền khi giao dịch chưa được chi trả. Nếu tiền đã giao mà bút toán chưa hoàn tất, phải có trạng thái giao dịch và tài khoản chờ được kiểm soát để tránh thiếu quỹ không giải thích được.

### 4.3. Giao dịch bị hủy hoặc thay đổi số tiền tại quầy

Nếu khách hàng thay đổi số tiền trước khi ngân hàng nhận tiền hoặc trước khi giao tiền, chứng từ phải được cập nhật và xác nhận lại. Nếu giao dịch đã ghi nhận hoặc đã phát sinh bút toán, việc hủy/điều chỉnh phải tham chiếu giao dịch gốc và có phê duyệt theo thẩm quyền.

Không sửa trực tiếp số tiền trên chứng từ đã ký hoặc xóa giao dịch đã hạch toán. Nếu khách hàng nộp 10.000.000 VND nhưng sau kiểm đếm hai bên thống nhất chỉ nhận 9.900.000 VND, chứng từ và bút toán phải thể hiện số thực nhận; 100.000 VND không được ghi nhận là tiền ngân hàng đã nhận.

### 4.4. Kiểm tra tiền nghi giả, rách hoặc không đủ tiêu chuẩn

Tiền nghi giả hoặc không đủ điều kiện lưu thông phải được xử lý theo quy trình pháp luật và ngân hàng. Giao dịch viên không tự trả lại, giữ lại hoặc tiêu hủy tiền ngoài thẩm quyền. Phải lập biên bản/phiếu xử lý, ghi số lượng, mệnh giá, đặc điểm nhận diện, thời điểm và người tiếp nhận theo quy trình.

Tiền bị từ chối không được tính vào số tiền đã nhận của khách hàng. Nếu tiền đã được tiếp nhận để xác minh theo quy định, phải theo dõi riêng trong túi/khu vực niêm phong, không trộn với quỹ tiền đủ tiêu chuẩn. Việc hoàn tiền cho khách hàng hoặc chuyển cơ quan có thẩm quyền cần căn cứ kết quả xác minh.

## 5. Cấp quỹ, nộp quỹ và điều chuyển giữa các vị trí

### 5.1. Cấp quỹ đầu ca

Thủ quỹ xuất tiền cho giao dịch viên theo hạn mức và cơ cấu mệnh giá. Hai bên kiểm đếm, lập phiếu giao quỹ, xác nhận số lượng mệnh giá, tổng tiền, thời điểm và chữ ký. Số dư đầu ca của giao dịch viên chỉ được xác lập sau khi việc bàn giao vật lý hoàn tất.

Nếu hai bên phát hiện thiếu/thừa ngay khi nhận, phải dừng bàn giao, kiểm đếm lại và lập biên bản trước khi giao dịch viên bắt đầu phục vụ khách hàng. Không đưa một số dư đầu ca sai vào sổ rồi chờ cuối ngày bù trừ.

### 5.2. Nộp bớt tiền về quỹ chính

Khi quỹ giao dịch viên vượt hạn mức hoặc cần đổi mệnh giá, giao dịch viên lập yêu cầu nộp quỹ. Tiền được kiểm đếm và bàn giao cho thủ quỹ; hai bên xác nhận số tiền thực nhận. Sổ quỹ giao dịch viên giảm và sổ quỹ chính tăng đúng cùng số tiền.

Ví dụ giao dịch viên A nộp 20.000.000 VND về két. Sau bàn giao thành công:

| Vị trí | Thay đổi số quỹ |
|---|---:|
| Quỹ giao dịch viên A | -20.000.000 VND |
| Quỹ chính | +20.000.000 VND |
| Tổng tiền mặt chi nhánh | 0 VND thay đổi |

Nếu tiền đã rời ngăn A nhưng két chưa xác nhận nhận, phải theo dõi trạng thái đang bàn giao/tiền trung chuyển nội bộ. Không đồng thời ghi giảm quỹ A và tăng quỹ chính khi chưa có bằng chứng nhận tiền; cũng không để tiền nằm giữa hai vị trí mà không có người chịu trách nhiệm.

### 5.3. Cấp thêm tiền trong ca

Khi giao dịch viên thiếu tiền hoặc cần cơ cấu mệnh giá, thủ quỹ cấp thêm theo yêu cầu được phê duyệt. Tiền chỉ được ghi tăng quỹ giao dịch viên khi đã đếm và nhận đủ. Nếu yêu cầu bị hủy hoặc chỉ giao một phần, số liệu phải phản ánh đúng số tiền thực bàn giao.

### 5.4. Điều chuyển giữa hai giao dịch viên

Điều chuyển trực tiếp giữa giao dịch viên A và B cần có sự chấp thuận theo chính sách, phiếu điều chuyển và kiểm đếm hai bên. Không dùng việc A đưa tiền cho B rồi B xác nhận sau như một quy trình mặc định. Nếu chi nhánh không cho phép chuyển trực tiếp, phải nộp về quỹ chính rồi cấp lại cho B để bảo đảm chuỗi kiểm soát.

### 5.5. Điều chuyển ra khỏi chi nhánh

Khi chuyển tiền tới ngân hàng trung tâm/kho tiền/đơn vị vận chuyển, lập chứng từ xuất quỹ, danh sách mệnh giá, túi/kiện, niêm phong, người giao/nhận và lịch trình. Khi bàn giao cho đơn vị vận chuyển, tiền được chuyển sang trạng thái đang vận chuyển theo quy trình. Chỉ khi đơn vị nhận xác nhận số tiền thực tế, giao dịch điều chuyển mới được tất toán.

## 6. Quy trình bàn giao cuối ca

### 6.1. Khóa giao dịch tại thời điểm chốt ca

Chi nhánh xác định giờ chốt và quy tắc xử lý giao dịch đang thực hiện. Giao dịch đã nhận tiền nhưng chưa hạch toán, lệnh đã phê duyệt nhưng chưa giao tiền, giao dịch hủy, khoản tiền nghi giả và phiếu điều chuyển đang đi phải được liệt kê riêng.

Không đóng ca bằng cách chỉ in báo cáo rồi để giao dịch viên tiếp tục thu/chi mà không ghi nhận. Nếu có giao dịch sau giờ chốt, phải thuộc ca tiếp theo hoặc được xử lý theo cơ chế giao dịch ngoài giờ đã phê duyệt.

### 6.2. In và đối chiếu sổ quỹ

Giao dịch viên in/tra cứu sổ quỹ từ thời điểm đầu ca đến giờ chốt. Đối chiếu số dư đầu ca, tất cả khoản thu, khoản chi, điều chuyển, điều chỉnh và số dư dự kiến. Mỗi dòng phải có mã giao dịch hoặc mã chứng từ để truy vết.

Các khoản không có mã tham chiếu, giao dịch đang chờ, giao dịch bị hủy nhưng chưa đảo và phiếu điều chuyển chưa được xác nhận phải được đưa vào danh sách ngoại lệ trước khi kiểm đếm.

### 6.3. Kiểm đếm tiền theo mệnh giá

Giao dịch viên phân loại tiền theo mệnh giá, đếm số tờ/tiền xu nếu có, ghi vào bảng kiểm kê và tính tổng. Tiền bó/niêm phong được xử lý theo quy tắc; nếu cần mở bó, phải ghi nhận việc mở và người chứng kiến. Không ước lượng số tiền dựa trên số bó hoặc độ dày.

Với số tiền lớn hoặc kiểm kê theo yêu cầu, người kiểm soát/thủ quỹ cùng kiểm đếm độc lập. Nếu hai kết quả khác nhau, đếm lại từ đầu theo từng mệnh giá; không chọn con số thuận tiện hoặc sửa bảng kiểm kê trước khi xác định nguyên nhân.

### 6.4. So sánh tiền thực tế với số dư dự kiến

Tính:

```text
Chênh lệch quỹ = Tiền mặt kiểm đếm thực tế - Số dư quỹ dự kiến theo sổ
```

- Kết quả bằng 0: quỹ khớp theo số tổng; vẫn phải hoàn tất kiểm tra chứng từ và giao nhận.
- Kết quả dương: thừa quỹ, cần xác định nguồn và ghi nhận theo quy trình.
- Kết quả âm: thiếu quỹ, cần kiểm đếm lại, rà soát giao dịch và lập hồ sơ chênh lệch.

Phải so sánh cả số tổng và chi tiết mệnh giá. Tổng tiền có thể khớp nhưng cơ cấu mệnh giá sai so với phiếu giao nhận; sai lệch đó vẫn cần được xác minh nếu ảnh hưởng trách nhiệm hoặc điều chuyển.

### 6.5. Bàn giao cho người nhận/két chính

Sau khi kiểm đếm và đối chiếu, giao dịch viên bàn giao tiền, chứng từ và danh sách ngoại lệ cho thủ quỹ/người nhận. Hai bên xác nhận số tiền thực tế, cơ cấu mệnh giá, tình trạng niêm phong, số dư sổ quỹ, chênh lệch (nếu có), thời điểm và chữ ký.

Người nhận chỉ ký nhận số tiền đã kiểm đếm hoặc đã chấp nhận theo quy trình niêm phong. Nếu có chênh lệch, ghi rõ số tiền và tình trạng trước khi tiếp quản; không ký xác nhận khớp rồi xử lý chênh lệch ngoài sổ sau đó.

### 6.6. Khóa quyền và kết thúc ca

Sau khi bàn giao, quyền truy cập ngăn quỹ/két và thiết bị xác thực phải được thu hồi hoặc khóa theo quy trình. Người giao không tiếp tục sử dụng quỹ sau khi trách nhiệm đã chuyển. Các báo cáo, phiếu giao nhận, biên bản chênh lệch và giao dịch chờ được lưu theo hồ sơ ca.

## 7. Xử lý chênh lệch thừa hoặc thiếu

### 7.1. Nguyên tắc xử lý

Khi phát hiện chênh lệch, dừng việc tự điều chỉnh và bảo toàn chứng từ, bảng kiểm kê, dữ liệu giao dịch, túi tiền và dấu vết liên quan. Kiểm đếm lại bởi người thứ hai, sau đó đối chiếu sổ quỹ, phiếu thu/chi, phiếu điều chuyển, giao dịch hủy/đảo, khoản pending và các lần bàn giao trong ca.

Không dùng tiền cá nhân để bù thiếu, không lấy tiền thừa ở quầy khác bù thiếu, không sửa số liệu đầu ca/cuối ca để làm mất chênh lệch và không ghi nhận khoản thừa là thu nhập ngay khi chưa xác định nguyên nhân. Việc quy trách nhiệm cá nhân chỉ thực hiện sau điều tra và theo chính sách/pháp luật; bản thân chênh lệch không đủ để kết luận lỗi hoặc nghĩa vụ bồi hoàn của một nhân viên.

### 7.2. Các bước điều tra chênh lệch

1. Kiểm đếm lại toàn bộ tiền theo mệnh giá, gồm cả tiền bó, tiền lẻ và khu vực lưu giữ được phép.
2. Xác nhận số dư đầu ca và mọi lần cấp/nộp/điều chuyển quỹ trong ca.
3. Đối chiếu từng giao dịch thu tiền: số tiền khách hàng giao, số tiền xác nhận, số tiền hạch toán và biên nhận.
4. Đối chiếu từng giao dịch chi tiền: số tiền ghi nợ, số tiền thực giao, chứng từ nhận tiền và trạng thái giao dịch.
5. Kiểm tra giao dịch bị hủy, đảo, nhập lại, giao dịch đang chờ và các lần retry cùng mã.
6. Kiểm tra phiếu bàn giao, niêm phong, người nhận tiền và mốc thời gian.
7. Lập biên bản thừa/thiếu, ghi số tiền, mệnh giá, người liên quan, nguyên nhân đã xác định/chưa xác định và biện pháp tạm thời.
8. Chuyển cấp có thẩm quyền phê duyệt bút toán xử lý và quyết định điều tra tiếp.

### 7.3. Chênh lệch thừa quỹ

Thừa quỹ xảy ra khi tiền thực tế nhiều hơn số dư dự kiến. Nguyên nhân có thể là khách hàng giao thừa nhưng chứng từ ghi thiếu, ngân hàng đã nhận tiền nhưng chưa hạch toán, giao dịch thu bị nhập thiếu, tiền được cấp thêm nhưng chưa ghi nhận hoặc nhầm lẫn mệnh giá.

Nếu chưa xác định được chủ sở hữu/nguồn tiền, ngân hàng phải ghi nhận theo tài khoản chờ xử lý/thừa quỹ phù hợp, không tự tăng số dư khách hàng hoặc thu nhập. Nếu xác định được giao dịch gốc, điều chỉnh đúng giao dịch và tài khoản liên quan theo phê duyệt.

### 7.4. Chênh lệch thiếu quỹ

Thiếu quỹ xảy ra khi tiền thực tế thấp hơn số dư dự kiến. Nguyên nhân có thể là giao tiền thừa cho khách hàng, thu tiền nhưng không ghi nhận đúng, ghi nhận thu/chi hai lần, bàn giao thiếu, sai mệnh giá hoặc sai số liệu điều chuyển.

Ngân hàng phải xác định khoản thiếu thuộc giao dịch nào, thời điểm nào và người giữ tiền tại thời điểm đó. Nếu chưa rõ, ghi nhận chênh lệch thiếu theo tài khoản kế toán chờ xử lý/đối tượng phải thu theo chính sách, không tự động ghi giảm tiền gửi khách hàng hoặc ghi nợ nhân viên. Chỉ ghi nhận trách nhiệm bồi hoàn sau khi có căn cứ và phê duyệt.

### 7.5. Không bù trừ thừa thiếu giữa các quỹ

Ví dụ quỹ A thiếu 100.000 VND và quỹ B thừa 100.000 VND. Tổng tiền mặt chi nhánh có thể khớp nhưng cả hai quỹ đều có chênh lệch. Không được bù trừ để kết luận không có sai lệch, vì trách nhiệm giữ tiền và nguyên nhân có thể khác nhau. Ghi nhận riêng từng quỹ và điều tra từng khoản. Nếu xác định đó là một lần bàn giao sai giữa A và B, sửa theo quy trình điều chỉnh có chứng từ, giữ lịch sử chênh lệch ban đầu.

### 7.6. Chênh lệch phát hiện sau khi đã bàn giao

Nếu người nhận phát hiện thiếu/thừa sau khi ký nhận, cần xác định thời điểm và phạm vi kiểm soát: tiền đã được đếm chung chưa, niêm phong có nguyên vẹn không, ai giữ chìa khóa/mã truy cập và có bao nhiêu lần mở túi/két. Không tự quy trách nhiệm cho người giao hoặc người nhận chỉ dựa trên thời điểm phát hiện. Lập biên bản ngay và bảo toàn chuỗi bàn giao.

## 8. Bút toán và tác động đến số dư khách hàng

### 8.1. Khách hàng nộp tiền mặt vào tài khoản

Khi ngân hàng nhận đủ 5.000.000 VND và chấp nhận ghi có vào tài khoản khách hàng, bút toán khái niệm:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền mặt tại quỹ | 5.000.000 VND | |
| Tiền gửi phải trả khách hàng | | 5.000.000 VND |

Tiền vật lý tại quỹ tăng 5.000.000 VND; số dư tiền gửi khách hàng tăng 5.000.000 VND. Nếu tiền đã nhận nhưng hồ sơ giao dịch đang chờ xác minh, có thể cần tài khoản chờ xử lý thay cho ghi có ngay; khi được phê duyệt, chuyển nghĩa vụ từ tài khoản chờ sang tiền gửi khách hàng.

### 8.2. Khách hàng rút tiền mặt

Khi ngân hàng ghi nợ tài khoản và giao 3.000.000 VND cho khách hàng, bút toán khái niệm:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng | 3.000.000 VND | |
| Tiền mặt tại quỹ | | 3.000.000 VND |

Tiền vật lý tại quỹ giảm 3.000.000 VND; số dư tiền gửi khách hàng giảm 3.000.000 VND. Nếu giao dịch bị hủy trước khi giao tiền, ngân hàng không để số dư khách hàng giảm cuối cùng; nếu đã ghi nợ thì thực hiện bút toán đảo/hoàn phù hợp.

### 8.3. Điều chuyển tiền giữa quỹ giao dịch viên và quỹ chính

Điều chuyển nội bộ không làm thay đổi tổng tài sản tiền mặt của chi nhánh. Có thể ghi giảm tài khoản quỹ giao dịch viên và ghi tăng tài khoản quỹ chính (hoặc cập nhật sổ phụ vị trí giữ tiền) cùng số tiền. Ví dụ điều chuyển 20.000.000 VND từ A về két: quỹ A giảm 20 triệu, quỹ chính tăng 20 triệu, tổng tiền mặt chi nhánh không đổi.

### 8.4. Chênh lệch quỹ chưa rõ nguyên nhân

Tên tài khoản kế toán xử lý chênh lệch tùy chính sách. Về nguyên tắc, khi thiếu quỹ đã được xác nhận nhưng chưa rõ nguyên nhân, ngân hàng phải phản ánh giảm tài sản tiền mặt và ghi nhận khoản chênh lệch chờ xử lý/đối tượng phải thu theo quy trình. Khi thừa quỹ, phản ánh tăng tiền mặt và ghi nhận khoản phải trả/chờ xác định tương ứng. Không kết chuyển thẳng vào thu nhập/chi phí hoặc ghi nhận nghĩa vụ của nhân viên trước khi có phê duyệt và kết luận.

## 9. Giao dịch lặp, giao dịch độc lập và tải cao tại quầy

### 9.1. Một giao dịch được gửi lại do timeout

Nếu giao dịch viên nhấn xác nhận thu/chi nhưng màn hình không nhận được phản hồi, ứng dụng có thể gửi lại cùng mã giao dịch. Ngân hàng phải tra cứu mã gốc và trả trạng thái đã có. Không ghi nhận thu tiền, chi tiền, ghi có hoặc ghi nợ lần thứ hai chỉ vì cùng yêu cầu được gửi lại.

Ví dụ giao dịch thu 2.000.000 VND có mã `CASH-001`. Sau lần gửi đầu, bút toán đã ghi nhận nhưng màn hình bị timeout. Lần gửi lại `CASH-001` phải trả lại kết quả giao dịch gốc; không tăng quỹ thêm 2.000.000 VND và không ghi có khách hàng thêm 2.000.000 VND.

### 9.2. Hai giao dịch tiền mặt độc lập

Hai giao dịch có hai mã riêng và có hai lần nhận/giao tiền thực tế là hai nghiệp vụ độc lập, kể cả cùng khách hàng và cùng số tiền. Ví dụ khách hàng nộp hai lần, mỗi lần 2.000.000 VND, có hai phiếu thu và ngân hàng thực nhận tổng 4.000.000 VND. Cả hai phải được ghi nhận riêng.

Không gộp hai giao dịch hợp lệ chỉ vì số tiền và thời điểm gần nhau. Ngược lại, nếu chỉ nhận một lần tiền nhưng hệ thống tạo hai mã do retry, phải điều tra và điều chỉnh bản ghi trùng; không tạo thêm tài sản tiền mặt hoặc nghĩa vụ tiền gửi.

### 9.3. Phân biệt qua bằng chứng tiền vật lý

| Tình huống | Mã giao dịch | Bằng chứng tiền vật lý | Cách xử lý |
|---|---|---|---|
| Retry cùng giao dịch | Cùng mã tham chiếu | Chỉ một lần nhận/giao tiền | Một lần hạch toán; trả lại trạng thái gốc |
| Hai giao dịch độc lập | Hai mã riêng | Hai lần nhận/giao tiền được xác nhận | Hạch toán từng giao dịch |
| Một lần nhận tiền nhưng có hai mã khác nhau do lỗi | Hai mã | Chỉ một lần nhận tiền | Tra soát, giữ một giao dịch hợp lệ và điều chỉnh bản ghi trùng có phê duyệt |
| Hai lần nhận tiền nhưng cùng mã do lỗi cấp mã | Cùng mã | Có hai lần nhận thực tế | Dừng xử lý tự động, lập hai hồ sơ phân biệt bằng chứng và xin cấp tham chiếu/điều chỉnh theo quy trình |

Không chỉ dựa vào mã giao dịch để xác định số tiền vật lý. Cần đối chiếu phiếu thu/chi, biên nhận khách hàng, số tiền đã kiểm đếm và trạng thái bút toán.

### 9.4. Nhiều giao dịch viên cùng phục vụ giờ cao điểm

Khi lưu lượng tại quầy cao, số lượng giao dịch pending, phiếu chưa hạch toán và yêu cầu cấp quỹ có thể tăng. Mỗi giao dịch phải có mã duy nhất, trạng thái tiền đã nhận/đã giao và người đang giữ tiền. Một giao dịch viên không được dùng số dư quỹ của người khác để hoàn tất giao dịch nếu chưa có bàn giao hợp lệ.

Nếu khách hàng chờ lâu do kiểm đếm hoặc phê duyệt, trạng thái giao dịch phải thể hiện rõ đang chờ bước nào. Không bỏ qua kiểm đếm hai người đối với giao dịch vượt ngưỡng chỉ để tăng tốc độ phục vụ.

## 10. Đối soát cuối ca và cuối ngày

### 10.1. Đối chiếu ba chiều

Cuối ca cần đối chiếu ít nhất ba nguồn:

1. **Tiền vật lý:** số tờ/mệnh giá thực tế tại từng ngăn quỹ, két và túi tiền.
2. **Sổ quỹ/chứng từ:** số dư đầu ca, thu, chi, điều chuyển, bàn giao, giao dịch chờ và số dư dự kiến.
3. **Sổ kế toán/hệ thống giao dịch:** bút toán tiền mặt, tiền gửi khách hàng, tài khoản chờ, tài khoản tiền đang vận chuyển và trạng thái cuối của từng giao dịch.

Ba nguồn phải khớp theo từng vị trí và toàn chi nhánh. Nếu tiền vật lý khớp sổ quỹ nhưng sổ kế toán lệch, cần điều tra thời điểm ghi sổ/lô chưa hạch toán. Nếu sổ kế toán khớp nhưng tiền vật lý thiếu, cần điều tra việc giao nhận và chứng từ.

### 10.2. Đối soát giao dịch chờ

Danh sách pending cuối ca cần tách rõ:

- Đã nhận tiền mặt, đang chờ ghi có tài khoản khách hàng.
- Đã ghi nợ khách hàng, đang chờ giao tiền mặt hoặc xác nhận giao tiền.
- Đã lập phiếu điều chuyển, tiền đã rời nơi giao nhưng nơi nhận chưa xác nhận.
- Giao dịch bị timeout, chưa rõ đã ghi sổ hay chưa.
- Giao dịch đã hủy/đảo nhưng khoản tiền vật lý hoặc bút toán đối ứng chưa hoàn tất.
- Tiền nghi giả/không đủ tiêu chuẩn đang được niêm phong chờ xử lý.

Mỗi khoản phải có mã giao dịch, số tiền, người giữ, vị trí tiền, trạng thái, thời điểm, lý do và người chịu trách nhiệm. Không để giao dịch pending được tính đồng thời vào tiền đã bàn giao và tiền còn tại quỹ giao dịch viên.

### 10.3. Chốt tổng quỹ chi nhánh

Sau khi đối chiếu từng quỹ, tổng hợp tiền tại quỹ giao dịch viên, quỹ chính, tiền đang kiểm đếm và tiền đang vận chuyển. Tiền đang vận chuyển được trình bày riêng để tránh hiểu nhầm là tiền vật lý tại chi nhánh. Tổng tài sản tiền mặt trên sổ kế toán phải đối chiếu được với tổng tiền tại các vị trí và các khoản trung chuyển theo quy tắc.

Chênh lệch của từng quỹ phải giữ nguyên trong báo cáo tổng hợp, không bù trừ giữa các quỹ. Nếu đã xác định một giao dịch điều chuyển nội bộ bị ghi sai vị trí, lập điều chỉnh có tham chiếu và vẫn lưu dấu vết chênh lệch ban đầu.

## 11. Yêu cầu về độ trễ và tính đúng khi tải cao

### 11.1. Đo độ trễ theo mốc nghiệp vụ

Ngân hàng nên đo riêng:

- Thời gian kiểm đếm và xác nhận nhận tiền tại quầy.
- Thời gian từ khi nhận tiền đến khi hoàn tất bút toán ghi có.
- Thời gian từ khi xác minh quyền rút đến khi giao tiền và ghi nhận hoàn tất.
- Thời gian cấp/nộp/điều chuyển quỹ và thời gian xác nhận của bên nhận.
- Thời gian kiểm kê, đối chiếu sổ quỹ và xử lý chênh lệch cuối ca.
- Tuổi giao dịch pending và thời gian từ phát hiện đến khi đóng ngoại lệ.

Chỉ tiêu thông lượng đỉnh, p95/p99, tỷ lệ timeout, tỷ lệ giao dịch phải kiểm đếm lại và số khoản chờ quá hạn cần được quy định theo từng loại giao dịch/quầy. Không đặt một ngưỡng thời gian chung khi chưa có cam kết dịch vụ và quy trình kiểm soát được phê duyệt.

### 11.2. Không để số dư quỹ âm hoặc vượt hạn mức

Khi nhiều giao dịch chi tiền diễn ra đồng thời trên cùng ngăn quỹ, tổng tiền chi và tiền đang giữ phải nằm trong số dư quỹ có thể sử dụng. Giao dịch cần được kiểm tra và giữ số tiền tương ứng trước khi giao tiền, để hai giao dịch không cùng sử dụng một lượng tiền mặt.

Khi nhận tiền, số dư quỹ chỉ tăng theo số tiền thực nhận và đã được chấp nhận. Thông điệp nhập liệu hoặc phiếu thu chưa có tiền vật lý không được làm tăng quỹ. Khi giao tiền cho khách hàng, phải xác nhận số tiền thực giao; không chỉ dựa vào số tiền đã nhập trên màn hình.

### 11.3. Bàn giao và kiểm đếm có kiểm soát

Tải cao không được làm mất dấu người đang giữ tiền. Nếu giao dịch viên phải rời quầy, phải khóa ngăn quỹ hoặc bàn giao theo quy trình. Nếu nhiều túi tiền được kiểm đếm song song, mỗi túi có mã riêng, người kiểm đếm, người xác nhận và trạng thái niêm phong. Không gom tiền của nhiều người vào một bàn kiểm đếm mà không giữ dấu phân loại.

### 11.4. Đối soát các giao dịch chưa rõ kết quả

Nếu hệ thống timeout sau khi đã nhận/giao tiền, phải kiểm tra sổ quỹ, chứng từ và sổ kế toán theo cùng mã giao dịch trước khi retry. Nếu bút toán đã ghi nhưng phản hồi lỗi, chỉ gửi lại phản hồi/trạng thái. Nếu chưa ghi bút toán nhưng tiền đã nhận/giao, chuyển vào hàng đợi ngoại lệ và hoàn tất theo quy trình; không tạo giao dịch mới cùng mục đích.

## 12. Hồ sơ bàn giao và kiểm kê cần lưu

Mỗi ca và mỗi lần điều chuyển cần lưu các dữ liệu:

| Nhóm | Nội dung |
|---|---|
| Quỹ | Mã quỹ/ngăn/két, chi nhánh, người giữ, hạn mức và số dư đầu ca |
| Giao dịch | Mã giao dịch, loại thu/chi, khách hàng/tài khoản liên quan, số tiền, thời điểm và trạng thái |
| Mệnh giá | Số tờ từng mệnh giá, tổng số lượng, tổng thành tiền và tiền bó/niêm phong |
| Điều chuyển | Mã phiếu, nơi giao/nhận, người giao/nhận, số tiền, mệnh giá, thời điểm và xác nhận |
| Kiểm kê | Người đếm, người kiểm tra, thời điểm, số thực tế, số dự kiến và kết quả chênh lệch |
| Ngoại lệ | Thừa/thiếu, tiền nghi giả, giao dịch pending, lý do, biên bản, người xử lý và phê duyệt |
| Kế toán | Số bút toán, tài khoản Nợ/Có, tài khoản chờ, mã lô và trạng thái hạch toán |
| Bàn giao | Người giao, người nhận, chữ ký/xác thực, niêm phong, tình trạng và thời điểm chuyển trách nhiệm |

Hồ sơ phải cho phép tái dựng ai giữ tiền tại từng mốc, tiền đã đi qua những vị trí nào, giao dịch nào làm tăng/giảm quỹ và vì sao có chênh lệch. Không ghi đè bảng kiểm kê hoặc xóa biên bản ban đầu sau khi đã lập điều chỉnh.

## 13. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận việc bàn giao quỹ, kiểm kê và xử lý chênh lệch cuối ca chính xác. Hạn mức tồn quỹ, ngưỡng kiểm đếm hai người, thời gian xử lý và tài khoản kế toán cụ thể phải được cấu hình theo chính sách ngân hàng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-CASH-01 | Cấp quỹ đầu ca cho giao dịch viên | Có phiếu giao quỹ, số dư đầu ca, mệnh giá và xác nhận của hai bên |
| BANK-CASH-02 | Phát hiện thiếu tiền ngay khi nhận quỹ | Dừng bàn giao, kiểm đếm lại và lập biên bản trước khi giao dịch viên bắt đầu giao dịch |
| BANK-CASH-03 | Khách hàng nộp tiền mặt và giao dịch được chấp nhận | Tiền vật lý tăng đúng số nhận; bút toán ghi Nợ tiền mặt và ghi Có tiền gửi đúng số tiền |
| BANK-CASH-04 | Đã nhận tiền nhưng lệnh ghi có đang chờ xác minh | Tiền được theo dõi trong quỹ và tài khoản chờ phù hợp; không ghi Có khách hàng khi chưa đủ căn cứ |
| BANK-CASH-05 | Khách hàng rút tiền hợp lệ và đã nhận đủ tiền | Tiền quỹ giảm và tiền gửi khách hàng giảm cùng số tiền; có bằng chứng giao nhận |
| BANK-CASH-06 | Lệnh rút đã ghi nợ nhưng khách hàng chưa nhận tiền | Không chốt giao dịch như đã chi; thực hiện hủy/đảo hoặc trạng thái chờ có kiểm soát |
| BANK-CASH-07 | Giao dịch viên nộp 20.000.000 VND về quỹ chính | Quỹ giao dịch viên giảm và quỹ chính tăng cùng 20.000.000 VND; tổng quỹ chi nhánh không đổi |
| BANK-CASH-08 | Quỹ chính cấp thêm tiền nhưng chỉ giao một phần | Chỉ ghi tăng quỹ giao dịch viên theo số tiền thực nhận và xác nhận |
| BANK-CASH-09 | Điều chuyển tiền giữa hai giao dịch viên được phép | Có phiếu, mệnh giá, người giao/nhận và số dư hai quỹ cập nhật đối ứng |
| BANK-CASH-10 | Tiền được bàn giao cho đơn vị vận chuyển | Có số túi/niêm phong, số tiền, người giao/nhận và trạng thái tiền đang vận chuyển |
| BANK-CASH-11 | Nơi nhận chưa xác nhận túi tiền | Tiền chưa được cộng vào tiền vật lý của quỹ đích; khoản đang vận chuyển vẫn được theo dõi |
| BANK-CASH-12 | Kiểm kê tiền cuối ca theo mệnh giá | Tổng tiền được tính từ số lượng từng mệnh giá; lưu người đếm và người kiểm tra |
| BANK-CASH-13 | Số dư dự kiến 29.200.000 VND, tiền kiểm đếm 29.200.000 VND | Chênh lệch bằng 0; hoàn tất đối chiếu chứng từ và bàn giao |
| BANK-CASH-14 | Số dư dự kiến 29.200.000 VND, tiền thực tế 29.100.000 VND | Ghi nhận thiếu quỹ 100.000 VND; kiểm đếm lại, lập biên bản và chuyển xử lý |
| BANK-CASH-15 | Số dư dự kiến 29.200.000 VND, tiền thực tế 29.300.000 VND | Ghi nhận thừa quỹ 100.000 VND; không tự tăng tiền gửi khách hàng hoặc thu nhập |
| BANK-CASH-16 | Quỹ A thiếu 100.000 VND và quỹ B thừa 100.000 VND | Ghi nhận riêng hai chênh lệch; không bù trừ để kết luận toàn chi nhánh khớp |
| BANK-CASH-17 | Phát hiện chênh lệch sau khi người nhận đã ký bàn giao | Lập biên bản theo chuỗi kiểm soát và niêm phong; không tự quy trách nhiệm khi chưa điều tra |
| BANK-CASH-18 | Tiền nghi giả/không đủ tiêu chuẩn bị từ chối | Theo dõi riêng theo quy trình; không tính vào tiền quỹ đã chấp nhận hoặc tiền ghi có khách hàng |
| BANK-CASH-19 | Giao dịch thu 2.000.000 VND cùng mã bị gửi lại sau timeout | Chỉ một lần tăng quỹ và một lần ghi Có khách hàng; retry trả trạng thái gốc |
| BANK-CASH-20 | Hai lần nộp tiền độc lập, mỗi lần 2.000.000 VND, hai mã riêng | Ghi nhận hai lần thu; tổng tiền quỹ và tiền gửi tăng 4.000.000 VND |
| BANK-CASH-21 | Một lần nhận tiền nhưng hệ thống tạo hai mã do lỗi | Phát hiện chỉ có một bằng chứng tiền vật lý; điều chỉnh bản ghi trùng có phê duyệt |
| BANK-CASH-22 | Hai lần nhận tiền thực tế nhưng dùng chung mã do lỗi cấp mã | Dừng xử lý tự động; lập hồ sơ phân biệt và cấp tham chiếu/điều chỉnh theo quy trình |
| BANK-CASH-23 | Giao dịch hủy sau khi đã hạch toán | Có bút toán đảo/điều chỉnh tham chiếu giao dịch gốc; không xóa lịch sử |
| BANK-CASH-24 | Giao dịch pending tại thời điểm chốt ca | Có danh sách riêng, số tiền, người giữ, trạng thái, thời điểm và người phụ trách |
| BANK-CASH-25 | Đối chiếu sổ quỹ và sổ kế toán cuối ca | Khớp theo từng quỹ; chênh lệch được phân loại và có hồ sơ |
| BANK-CASH-26 | Tổng hợp tiền mặt chi nhánh có tiền đang vận chuyển | Tách tiền vật lý tại chi nhánh và tiền đang vận chuyển; không cộng nhầm vào kiểm đếm két |
| BANK-CASH-27 | Bàn giao quỹ cuối ca | Hai bên xác nhận số tiền thực tế, mệnh giá, chứng từ, ngoại lệ và thời điểm chuyển trách nhiệm |
| BANK-CASH-28 | Chốt ca khi có giao dịch sau giờ chốt | Giao dịch được gán đúng ca theo quy tắc; không bỏ sót hoặc ghi nhận hai ca |
| BANK-CASH-29 | Nhiều giao dịch chi tiền đồng thời trên một ngăn quỹ | Tổng tiền đã giao và đang được giữ không vượt số tiền có thể sử dụng |
| BANK-CASH-30 | Tải giao dịch đạt đỉnh đã thống nhất | Đạt độ trễ p95/p99 theo từng chặng; không mất giao dịch, nhân đôi thu/chi hoặc sai số dư quỹ |
| BANK-CASH-31 | Đối soát cuối ngày có chênh lệch chưa rõ nguyên nhân | Báo cáo có số tiền, quỹ, mệnh giá, tuổi khoản, biên bản, người xử lý và cấp phê duyệt |
| BANK-CASH-32 | Tra cứu lại một ca đã đóng | Tái dựng được số dư đầu/cuối, giao dịch, điều chuyển, kiểm đếm, chênh lệch và người bàn giao |

### Ví dụ kiểm tra tổng hợp

Giao dịch viên A nhận quỹ đầu ca 50.000.000 VND. Trong ca, A nhận tiền mặt của khách hàng 12.300.000 VND, chi tiền cho khách hàng 8.500.000 VND và nộp 10.000.000 VND về quỹ chính. Cuối ca, bảng kiểm đếm thực tế tại ngăn A là 43.700.000 VND. Không có giao dịch pending hoặc điều chỉnh khác.

Số dư quỹ dự kiến:

```text
50.000.000 + 12.300.000 - 8.500.000 - 10.000.000
= 43.800.000 VND
```

Kết quả cần quan sát:

1. Số dư thực tế 43.700.000 VND thấp hơn số dự kiến 43.800.000 VND, nên thiếu quỹ 100.000 VND.
2. Giao dịch viên và người kiểm tra đếm lại theo mệnh giá, đối chiếu phiếu thu 12.300.000 VND, phiếu chi 8.500.000 VND và phiếu nộp quỹ 10.000.000 VND.
3. Nếu vẫn thiếu, lập biên bản thiếu quỹ 100.000 VND, lưu chứng từ và chuyển người có thẩm quyền xử lý; không lấy tiền cá nhân hoặc tiền thừa quỹ khác bù vào.
4. Quỹ chính phải tăng đúng 10.000.000 VND theo phiếu nhận; nếu quỹ chính chỉ nhận 9.900.000 VND, cần ghi nhận thêm chênh lệch tại khâu bàn giao thay vì che bằng số dư tổng.
5. Bút toán thu/chi khách hàng phải khớp giao dịch thực tế; chênh lệch quỹ được theo dõi riêng, không sửa số tiền khách hàng đã nộp/rút để làm khớp quỹ.
6. Người nhận quỹ cuối ca ký xác nhận số tiền thực nhận và tình trạng chênh lệch; ca chỉ đóng theo trạng thái đã đối chiếu hoặc ngoại lệ đã được ghi nhận, giao người phụ trách.

Khi nghiệm thu, cần đối chiếu tiền vật lý theo mệnh giá, sổ quỹ A, sổ quỹ chính, chứng từ điều chuyển, bút toán thu/chi khách hàng và biên bản chênh lệch. Chỉ kiểm tra tổng tiền mặt toàn chi nhánh mà không truy được trách nhiệm từng ngăn quỹ là chưa đủ.
