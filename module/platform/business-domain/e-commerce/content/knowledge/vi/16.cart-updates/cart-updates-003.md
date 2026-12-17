# Tính lại giỏ khi khách thay đổi địa chỉ hoặc kênh giao

> **Trọng tâm bài học:** Tính lại đúng khả năng phục vụ, giá, quyền và phí của tập hàng khi nơi hoặc cách nhận thay đổi, rồi gắn sự đồng ý với chính bản kết quả ấy. **Nguyên tắc cốt lõi:** Báo giá mới không tự là cam kết mới; nguồn hàng, kết quả đặt và tiền hoàn phải theo đúng lựa chọn đã chấp nhận, không theo địa chỉ hiện tại hay phản hồi về sau cùng.

## Mục tiêu học tập

- Phân biệt địa chỉ hồ sơ, nơi nhận của tập mua và điểm thực hiện của đơn để xác định đúng phạm vi thay đổi.
- Thiết kế ma trận tái xét phục vụ, giá, mã, hỗ trợ giao, điểm và phương thức trả theo vùng hoặc phương án nhận.
- Tính và giải thích chênh lệch Q0/Q1/S1, gồm phân bổ tiền từng đơn vị và từng cấu phần phí.
- Đặc tả bản chấp thuận, xử lý phản hồi cũ, thay giữ và yêu cầu đặt chưa rõ kết quả mà không nhân cam kết.
- Kiểm chứng hàng cuối, thu muộn và hoàn một phần bằng sổ tiền, lượng cùng bộ Given–When–Then có thể bàn giao.

## 1. Đổi nơi nhận hoặc cách nhận là đổi điều kiện của ý định mua

Khách có thể thêm hàng khi đang xem địa chỉ nội thành, sau đó chọn một nơi nhận ở xa hơn. Họ cũng có thể bỏ phương án giao tận nơi để nhận tại cửa hàng. Cả hai thao tác đều có vẻ chỉ thay một ô trên màn hình, nhưng có thể làm thay đổi khả năng phục vụ, nguồn hàng, giá theo kênh, điều kiện dùng mã, hỗ trợ phí giao và phương thức thanh toán được chấp nhận. Nếu chỉ thay phí giao trên tổng cũ, hệ thống có thể nhận một đơn không giao được hoặc thu sai quyền lợi đã hứa.

Bài này dùng **kênh giao** theo nghĩa phương án nhận hàng: giao tận nơi tiêu chuẩn, giao nhanh hoặc nhận tại điểm. Không đồng nhất nó với kênh bán như website, ứng dụng hay sàn. Một chương trình có thể xét đồng thời hai chiều: mua trên ứng dụng nhưng nhận tại cửa hàng. Khi đặc tả cần ghi rõ chiều nào thực sự thay đổi, không dùng một trường “kênh” cho mọi nghĩa.

Đơn vị phân tích là một **tập hàng khách đang chọn mua** trong một phiên bản giỏ. Địa chỉ nhận hoặc điểm nhận là đầu vào để xét khả năng thực hiện tập hàng ấy. Thay địa chỉ không phải sự đồng ý bỏ món không giao được, tăng giá, đổi nhà bán hay dùng điểm khác. Thay phương án nhận cũng không phải một đơn mới đã được chấp nhận.

Một kết quả tính lại đạt yêu cầu phải trả lời được bốn câu hỏi:

- Còn có thể mua đúng những món, cấu hình và số lượng đã chọn hay không?
- Mỗi dòng được định giá và hưởng ưu đãi nào theo điều kiện mới?
- Phần phí nào khách phải trả, phần nào được hỗ trợ và còn điều gì chưa xác định?
- Khách đã đồng ý **bản điều kiện nào**, và bản ấy còn có thể chuyển thành cam kết khi đặt hay không?

Phải tách ba mức: **ý định được lưu**, **báo giá có điều kiện** và **cam kết đã chấp nhận**. Một giỏ vừa tính lại vẫn có thể mất món cuối trước lúc giữ hàng. Ngược lại, một đơn đã được chấp nhận không bị tự động tính lại chỉ vì khách đổi địa chỉ mặc định trong hồ sơ.

## 2. Xác định chính xác đầu vào bị thay đổi

### 2.1. Địa chỉ có nhiều vai trò

Trong cùng hành trình có thể có địa chỉ mặc định của tài khoản, địa chỉ giao cho lần mua này, địa chỉ xuất chứng từ và thông tin liên hệ. Chỉ đầu vào được chương trình quy định mới tác động đến tính giỏ. Không được lấy thay đổi địa chỉ xuất chứng từ để đổi vùng giao, hoặc thay đổi địa chỉ mặc định rồi âm thầm sửa một lần mua đang chờ xác nhận.

Dữ liệu địa chỉ cần đủ để xác định vùng phục vụ và báo giá, nhưng không cần thu mọi thông tin ngay từ lúc xem giỏ. Có thể dùng địa bàn mẫu để ước tính, sau đó yêu cầu địa chỉ đủ chính xác trước chấp nhận. Kết quả ước tính phải được ghi đúng là ước tính. Không dùng một địa chỉ thiếu dữ kiện để khẳng định chắc chắn “giao được” hay “miễn phí”.

| Đối tượng | Ý nghĩa | Tác động cần xác định |
|---|---|---|
| Địa chỉ đang lưu trong tài khoản | Lựa chọn có thể dùng cho các lần sau | Không tự sửa cam kết của đơn hoặc lựa chọn khác đang mở |
| Nơi nhận của tập mua hiện tại | Đầu vào quyết định phục vụ lần này | Tái xét vùng, dịch vụ, nguồn đáp ứng và các điều kiện liên quan |
| Điểm nhận tại cửa hàng | Địa điểm thực hiện khi chọn nhận tại điểm | Xét tồn có thể phục vụ tại điểm hoặc quy tắc điều chuyển đã công bố |
| Thông tin liên hệ | Người được báo hoặc nhận hàng | Có thể cần kiểm tra lại, nhưng không mặc định làm đổi bảng giá |
| Địa chỉ chứng từ | Mục đích chứng từ | Chỉ tính lại khi chính sách thực sự dùng trường này |

### 2.2. Đổi nội dung và đổi biểu diễn không phải một việc

Hai chuỗi khác nhau có thể chỉ cùng một nơi: viết tắt tên đường, sửa khoảng trắng hoặc chuẩn hóa tên địa bàn. Ngược lại, giữ nguyên tên người nhận nhưng đổi điểm nhận sang địa bàn khác là thay đổi có ý nghĩa. Cần định nghĩa một **định danh nơi nhận đã chuẩn hóa**, phiên bản dữ kiện và phiên bản bản đồ vùng được dùng.

Chuẩn hóa không được làm mất số nhà, đơn vị giao hoặc lựa chọn có ý nghĩa. Nếu việc đối chiếu địa bàn chưa chắc chắn, yêu cầu khách xác nhận nơi đã chọn; không tự chọn vùng rẻ hơn hoặc gần nhất. Cùng một nơi nhưng bản đồ vùng mới có thể thay kết quả phục vụ. Khi ấy vẫn cần bản tính mới, dù chuỗi hiển thị không đổi.

### 2.3. Phương án nhận phải đủ cụ thể

“Giao tận nơi” chưa đủ nếu có tiêu chuẩn và nhanh với tập hàng, thời gian hoặc nguồn khác nhau. “Nhận tại cửa hàng” chưa đủ nếu chưa chọn cửa hàng. Đầu vào nên thể hiện ít nhất loại nhận, điểm hoặc vùng, dịch vụ được chọn và các điều kiện cần thiết để báo giá. Nếu có khung nhận hàng hữu hạn, phải phân biệt “khung đang hiển thị” với “khung đã được giữ”.

Một thay đổi địa chỉ vẫn có thể khiến dịch vụ cũ không còn phù hợp. Hệ thống có thể giới thiệu lựa chọn khác, nhưng chỉ dùng phương án khác sau khi khách chọn hoặc khi có quy tắc mặc định rõ ràng đã được họ chấp nhận. Không coi giao nhanh và giao tiêu chuẩn là hai tên của cùng một lời hứa.

## 3. Lập ma trận tác động thay vì tính lại mọi thứ một cách mù quáng

Tính lại không có nghĩa xóa toàn bộ giỏ rồi dựng giỏ mới. Nên giữ ý định mua và tái đánh giá đúng các kết quả phụ thuộc. Mỗi trường cần biết nguồn, phạm vi và lý do phải đổi.

| Nhóm dữ liệu | Giữ lại điều gì? | Kiểm tra hoặc tính lại điều gì? |
|---|---|---|
| Dòng hàng | Định danh dòng, hàng/cấu hình/nhà bán khách chọn | Còn được bán và được phục vụ bằng phương án mới không |
| Số lượng | Lượng khách yêu cầu, phần được chọn mua | Lượng có thể đáp ứng chung cho mọi dòng cùng dùng một nguồn |
| Giá hàng | Giá cũ làm căn cứ giải thích thay đổi | Bảng giá áp dụng theo vùng/kênh nếu chính sách có quy định |
| Mã giảm | Chuỗi mã và ý định dùng mã của khách | Phạm vi vùng, phương án nhận, nền xét, hạn và lượt còn lại |
| Giảm tự động | Dấu vết chương trình cũ | Chương trình nào áp dụng, thứ tự, tập dòng và phân bổ mới |
| Hạng và quyền giao | Chủ thể hưởng và dữ kiện hạng có căn cứ | Hiệu lực tại mốc xét, vùng, trần hỗ trợ, nền tiền và lượt |
| Điểm đổi/số dư | Yêu cầu sử dụng và liên kết chỗ giữ đang có | Còn được dùng với phương án mới, lượng cần giữ, tác động đến tiền |
| Nhóm giao | Mối liên hệ với từng đơn vị mua | Nguồn, kiện, dịch vụ và phí theo phương án mới |
| Phương thức trả tiền | Lựa chọn khách đã bày tỏ | Còn được hỗ trợ ở nơi/kênh mới và có cần chọn lại không |
| Kết quả đặt trước đó | Định danh yêu cầu, trạng thái và đơn nếu có | Phải đối chiếu, không tự xóa để bắt đầu lại |

Không phải mọi hệ thống đều có giá theo vùng. Nếu giá niêm yết thống nhất, đổi địa chỉ không phải lý do hợp lệ để đổi đơn giá hàng. Ngược lại, nếu nhận tại điểm có bảng giá riêng và điều kiện đã công bố, phải thể hiện rõ phần thay đổi đó, không gọi toàn bộ chênh lệch là “phí vận chuyển”.

Các nghĩa vụ về thuế hoặc chứng từ, nếu có trong bài toán thực tế, phải dựa trên quy tắc của dự án đã được xác nhận. Không tự suy rằng đổi địa bàn luôn làm tăng một loại thuế. Các ví dụ của bài này quy ước giá đã gồm các khoản phải tính trong giá hàng, không có một khoản thuế cộng thêm ngoài bảng. Đây là dữ kiện học tập, không phải kết luận áp dụng cho mọi nơi.

Một ma trận tốt còn chỉ ra **đầu vào chưa đủ**. Ví dụ chưa có vùng phục vụ hoặc chưa xác định điểm nhận thì không thể chốt phí. Kết quả đúng là “chưa xác định, chưa thể chấp nhận”, không phải số 0. Giữ bản cũ để đối chiếu không đồng nghĩa vẫn được dùng bản cũ để thu tiền.

## 4. Tái xét khả năng phục vụ và nguồn hàng trước khi chốt tiền

### 4.1. Phân biệt không giao được với không có hàng

Một món có hàng trong hệ thống nhưng không được giao tới nơi mới. Món khác có thể được phục vụ ở vùng ấy nhưng nguồn được phép dùng đã hết. Món thứ ba còn hàng và giao được theo tiêu chuẩn, nhưng không đủ điều kiện giao nhanh. Ba kết quả cần thông báo và nghiệm thu khác nhau.

| Kết quả kiểm tra | Điều khách cần biết | Hành động không được làm ngầm |
|---|---|---|
| Ngoài vùng phục vụ | Không thể thực hiện phương án đã chọn | Tự đổi địa chỉ sang vùng lân cận |
| Không có dịch vụ đã chọn | Có thể cần chọn dịch vụ khác | Tự hạ giao nhanh xuống tiêu chuẩn mà vẫn giữ lời hứa cũ |
| Thiếu lượng tại nguồn phù hợp | Mua được ít hơn hoặc cần phương án khác | Giảm lượng rồi đặt mà chưa có sự đồng ý |
| Nhận tại điểm chưa đủ hàng | Cần điểm khác/điều chuyển có điều kiện | Gọi hàng ở kho xa là hàng sẵn tại điểm |
| Phụ thuộc combo/quà không đủ | Chưa đáp ứng trọn cam kết | Bỏ quà hoặc thành phần bắt buộc như thể không ảnh hưởng |
| Chưa có kết quả kiểm tra | Đang xác minh | Hiển thị chắc chắn đủ và cho đặt theo tổng cũ |

### 4.2. Tính trên nhu cầu gộp của nguồn, không trên từng dòng độc lập

Giỏ có thể chứa hai dòng cùng SKU do khác cấu hình, vai trò mua và tặng, hoặc nguồn chào bán. Nếu chúng cùng tiêu một nguồn vật lý, kiểm tra riêng “mỗi dòng cần một, nguồn còn một” sẽ cho cả hai qua sai. Phải cộng nhu cầu theo nguồn, đơn vị quy đổi và phương án trước khi kết luận đủ.

Đổi nơi nhận cũng có thể chuyển nguồn phục vụ từ W1 sang W2. Phần lượng ở W1 không tự trở thành phần lượng ở W2. Nếu có giữ tạm theo chính sách, cần chuyển hoặc thay giữ sao cho không để lại hai cam kết cùng tồn tại. Không giải phóng chỗ giữ cũ rồi vẫn trình bày khách đã được bảo đảm ở phương án mới khi giữ mới chưa thành công.

### 4.3. Giới thiệu phương án khác không phải sửa tập mua

Có thể đề xuất giao tách, nhận ở điểm khác hoặc mua phần đủ hàng. Mỗi phương án phải nói rõ tập hàng, phí, thời gian và phần không thực hiện. Khách chọn phương án nào mới tính bản tương ứng. Nếu dự án cho phép mặc định chia kiện nhưng không làm đổi giá hay thời gian cam kết, cần nêu rõ phạm vi; không suy rộng thành quyền tự chia nhà bán hoặc tự tăng phí.

Một giỏ được lưu đầy đủ vẫn có thể có dòng không mua được. Giữ dòng để khách xem lại là hợp lệ; đưa dòng ấy vào nền nhận giảm hoặc tổng cần thu như thể vẫn mua là không hợp lệ. Chuyển sang mua một phần là một quyết định khác, phải xác định lại ngưỡng và quà trên chính phần được chọn.

## 5. Tính lại giá, ưu đãi và phí theo đúng thứ tự và phạm vi

### 5.1. Một chuỗi tính có thể giải thích

Một trình tự minh họa cho bài này:

1. Chốt tập hàng, lượng và nơi/kênh nhận đang xét; chưa coi là cam kết giữ.
2. Kiểm tra phục vụ và phương án nguồn đủ cho toàn tập.
3. Áp bảng giá đúng theo chính sách; giữ riêng giá cũ để so sánh.
4. Tính giảm cấp dòng, bộ hoặc chương trình tự động theo thứ tự đã quy định.
5. Kiểm tra mã trên nền và phạm vi thích hợp, sau đó phân bổ khoản giảm xuống dòng/đơn vị cần theo dõi.
6. Tính phí của phương án, các cấu phần phụ và phần hỗ trợ được phép trừ.
7. Kiểm tra lựa chọn trả tiền và quyền khác bị phụ thuộc; đưa ra tổng cùng trạng thái đủ/chưa đủ dữ kiện.
8. So bản trước với bản mới, lấy chấp thuận nếu điều kiện thay đổi, rồi tái kiểm tra tại mốc chấp nhận.

Thứ tự cụ thể do chính sách quyết định. Không tự dùng trình tự này để sửa một hệ thống có hợp đồng khác. Điều bắt buộc là biết nền của mỗi điều kiện, tránh vòng tính không có điểm chốt và không cộng một khoản hai lần.

### 5.2. Phí gốc, hỗ trợ và phí khách trả phải tách

Trong các ví dụ, dùng quy ước:

```text
Tiền hàng ròng = Tổng giá hàng - Tổng giảm trên hàng
Phí khách trả = Phí tiêu chuẩn + Phụ phí được chấp thuận - Hỗ trợ được phép
Tổng cần thu = Tiền hàng ròng + Phí khách trả
```

Hỗ trợ không được lớn hơn cấu phần phí mà nó được phép trừ. Nếu chương trình chỉ hỗ trợ phí tiêu chuẩn, không tự lấy phần dư để xóa phụ phí vùng xa hay dịch vụ đặc biệt. “Hỗ trợ tối đa 30.000đ” không có nghĩa khách được nhận tiền khi phí tiêu chuẩn chỉ là 20.000đ.

Nếu giá phí được tính cho toàn lần mua, tách thành ba kiện không tự nhân ba trần hỗ trợ. Nếu phí tính theo nhóm nhà bán hoặc kiện, phải thể hiện từng phạm vi và quy tắc gộp trước khi cộng tổng. Đổi nhóm hiển thị không tạo thêm một khoản phí thật.

### 5.3. Giữ ý định dùng mã nhưng không giữ kết quả áp mã giả

Mã mất điều kiện do vùng mới có thể vẫn được lưu để giải thích. Phải hiển thị nó không còn được áp, lý do và số giảm bằng 0. Không vừa báo mất mã vừa trừ tiếp khoản giảm cũ. Nếu địa chỉ lại quay về vùng đủ điều kiện, kiểm tra lại tại thời điểm ấy; không hứa khôi phục lượt đã hết hoặc hạn đã qua.

Tổng không đổi chưa chắc điều kiện không đổi. Giá hàng có thể tăng 20.000đ trong khi phí giảm 20.000đ, hoặc tiền giảm chuyển từ B sang A. Cần so cả phân bổ theo đơn vị, loại dịch vụ, nguồn quyền và điều kiện trả hàng liên quan. Không dùng phép so `tổng cũ = tổng mới` làm bằng chứng khách đã đồng ý cùng một cam kết.

## 6. Ví dụ hoàn chỉnh: đổi địa chỉ rồi so với nhận tại điểm

### 6.1. Dữ kiện chung và giới hạn giả định

Khách K-31 chọn mua hai A, một B và một C. Không có dòng bỏ chọn hay quà trong ca chính. A là bình nước, B là túi giữ nhiệt, C là hộp đựng. Một đơn vị tương ứng một món; không có chuyển đổi ngoại tệ hay khoản thu thêm ngoài bảng.

| Dòng | Lượng chọn | Giá giao tận nơi mỗi đơn vị | Thành tiền trước giảm |
|---|---:|---:|---:|
| L-A | 2 | 300.000đ | 600.000đ |
| L-B | 1 | 400.000đ | 400.000đ |
| L-C | 1 | 200.000đ | 200.000đ |
| Tổng | 4 | — | 1.200.000đ |

Chính sách học tập được chốt như sau:

- M120 giảm đúng 120.000đ cho hàng A và B khi tổng A+B trước mã từ 900.000đ. Mã chỉ dùng cho **giao tận nơi tiêu chuẩn tới vùng Z1**, không áp C và không cộng hưởng giảm khác trên cùng nền trong ví dụ.
- Hỗ trợ giao H30 áp cho Z1/tiêu chuẩn, khi tổng hàng ròng cả tập mua từ 1.000.000đ; hỗ trợ tối đa 30.000đ phí tiêu chuẩn, không trừ phụ phí.
- Giao tiêu chuẩn Z1 có phí 40.000đ, không phụ phí. Giao tiêu chuẩn Z2 có phí 70.000đ và phụ phí vùng 20.000đ; M120 và H30 đều không áp Z2.
- Giao nhanh Z2 có phí 100.000đ cộng phụ phí 20.000đ, nhưng C không được nhận theo dịch vụ này. Không được xem tổng của ba món như một báo giá mua đủ bốn đơn vị hợp lệ.
- Nhận tại điểm S1 dùng bảng giá riêng đã công bố: A 290.000đ, B 400.000đ, C 200.000đ. Phí nhận tại điểm 0đ; M120 và H30 không áp. S1 có đủ A:2, B:1, C:1 cho nhánh so sánh này.
- Trước chấp nhận, mọi kết quả tồn đều là kiểm tra tại mốc, chưa giữ. Khi đặt, chỉ chấp nhận toàn tập nếu giữ được đầy đủ lượng cùng điều kiện đã đồng ý.

Các nhánh địa chỉ/kênh dưới đây là **phương án thay thế**, không phải ba đơn cộng dồn. Một lượt thử xem Z2 hoặc S1 không tự tạo đơn, tiêu lượt hay thu tiền.

### 6.2. Q0: giao tiêu chuẩn tới Z1

Nền mã A+B = 600.000 + 400.000 = 1.000.000đ, đủ ngưỡng. Phân bổ M120 theo tỷ trọng trước mã của hai dòng:

| Đơn vị/nhóm | Trước mã | Giảm M120 | Tiền hàng ròng |
|---|---:|---:|---:|
| A-1 | 300.000đ | 36.000đ | 264.000đ |
| A-2 | 300.000đ | 36.000đ | 264.000đ |
| B-1 | 400.000đ | 48.000đ | 352.000đ |
| C-1 | 200.000đ | 0đ | 200.000đ |
| Tổng | 1.200.000đ | 120.000đ | 1.080.000đ |

Tổng ròng 1.080.000đ đủ ngưỡng H30. Phí tiêu chuẩn 40.000đ trừ hỗ trợ 30.000đ còn 10.000đ khách trả. **Q0 = 1.090.000đ**. Q0 phải mang phiên bản giỏ, vùng Z1, phương án tiêu chuẩn và các phiên bản chính sách liên quan, không chỉ mang tổng.

### 6.3. Q1: khách đổi nơi nhận sang Z2, vẫn giao tiêu chuẩn

Giữ nguyên bốn đơn vị khách đã chọn. Nguồn mới có thể lấy A:2 và C:1 từ W2, B:1 từ W3; giả định tại lần kiểm tra này đủ cả tập. Giá giao tận nơi vẫn như cũ. Vì vùng đổi, M120 không còn áp và H30 cũng không còn áp.

| Khoản | Q0: Z1 tiêu chuẩn | Q1: Z2 tiêu chuẩn | Lý do chênh lệch |
|---|---:|---:|---|
| Hàng trước giảm | 1.200.000đ | 1.200.000đ | Bảng giá giao tận nơi không đổi |
| Giảm M120 | 120.000đ | 0đ | Vùng Z2 ngoài phạm vi mã |
| Hàng ròng | 1.080.000đ | 1.200.000đ | Mất khoản giảm trên A/B |
| Phí tiêu chuẩn | 40.000đ | 70.000đ | Bảng phí của vùng mới |
| Phụ phí | 0đ | 20.000đ | Có cấu phần phụ phí vùng |
| Hỗ trợ H30 | 30.000đ | 0đ | Không áp vùng Z2 |
| Phí khách trả | 10.000đ | 90.000đ | 70.000 + 20.000 |
| Tổng cần thu | 1.090.000đ | 1.290.000đ | Tăng 200.000đ |

Chênh lệch 200.000đ gồm 120.000đ mất mã và 80.000đ tăng phí ròng. Không được chỉ nói “phí giao tăng 200.000đ”. Lúc này A-1/A-2/B-1/C-1 có tiền hàng ròng 300.000/300.000/400.000/200.000đ. Phân bổ Q0 không được lẫn vào Q1.

Khách có thể đồng ý Q1, quay về Z1, chọn phương án khác hoặc chưa mua. **Chưa đồng ý Q1 thì chưa được thu 1.290.000đ**. Q0 chỉ còn là bản cũ để giải thích, không được dùng để đặt tới Z2.

### 6.4. Nhánh nhận tại S1: cùng hàng nhưng đổi kênh nhận

Đây là phương án thay thế từ tập hàng ban đầu, chưa có đơn nào được chấp nhận. Tại S1, tiền hàng = 2 × 290.000 + 400.000 + 200.000 = **1.180.000đ**. Không có M120, không có phí giao và không áp H30 để trừ vào tiền hàng. Tổng bằng 1.180.000đ.

Nhận tại điểm không mặc định rẻ hơn Q0: dù không trả phí giao, khách mất mã 120.000đ và được giảm giá A tổng 20.000đ, nên phải trả nhiều hơn Q0 90.000đ. So với Q1, phương án S1 thấp hơn 110.000đ. Những con số này là kết quả của chính sách mẫu, không phải đặc tính chung của nhận tại cửa hàng.

Phải lưu điểm S1 là nơi thực hiện. Địa chỉ Z2 vừa chọn có thể được giữ như ý định giao tận nơi để khách quay lại, nhưng không được dùng để tính phụ phí cho đơn nhận tại S1. Nếu khách đổi S1 sang S2, cần kiểm tra lại nguồn và giá theo quy tắc áp dụng; không cho rằng mọi điểm đều có cùng tồn.

### 6.5. Nhánh giao nhanh Z2: không có tổng hợp lệ cho toàn tập

Nếu chỉ cộng 1.200.000đ hàng với 100.000đ phí và 20.000đ phụ phí sẽ ra 1.320.000đ. **Đó không phải báo giá được phép chấp nhận cho cả tập**, vì C không được phục vụ bằng giao nhanh Z2. Hệ thống phải chỉ ra C đang chặn, cùng các lựa chọn nếu có: chuyển về tiêu chuẩn hoặc để khách chọn lại tập hàng.

Không tự loại C để thu 1.120.000đ cho A+B. Nếu khách chủ động bỏ C và xác nhận tập A+B, đó là bản mới; nền quyền, nhóm giao và tổng cần tính lại. Trong chính sách mẫu, A+B giao nhanh Z2 không có mã/hỗ trợ và có tổng 1.120.000đ, nhưng chỉ có ý nghĩa sau lựa chọn rõ ràng và kiểm tra đủ nguồn của chính tập ấy.

### 6.6. Sản phẩm bàn giao TP-G31: từ lựa chọn vùng đến quyết toán B

**Phạm vi sản phẩm:** bộ quyết định TP-G31 gồm bản so sánh Q0/Q1, bản khách đồng ý, sổ cam kết theo nguồn, sổ thu/hoàn và tám tiêu chí kiểm chứng dưới đây. Nó dùng nguyên dữ kiện mục 6.1–6.5, không phải thiết kế API bắt buộc. Chọn nhánh chính **giao tiêu chuẩn Z2**, không cộng tiền S1 hoặc nhanh Z2 vào O-31.

Bổ sung mốc để đóng kín ca chính: 09:00 G-31 v11 đang xem Q0; 09:01 khách chọn D-Z2 v3 và nhận G-31 v12/Q1. Trước đặt, nguồn có thể phục vụ là W2 A:2/C:1 và W3 B:1, chưa có giữ nào. 09:03 khách đồng ý Q1 và gửi I-31; chính sách mẫu giữ chờ thu 15 phút từ chấp nhận, theo cửa sổ **[09:03, 09:18), tức trước 09:18**. Thu đủ được xác nhận 09:05; sau đó cam kết chuyển sang thực hiện, đồng hồ chờ thu cũ không còn là căn cứ giải phóng. Ca chính giao đủ trước khi R-B31 được chấp nhận nhận trả B. Đối với bài toán thực tế, hạn và mốc chuyển phải được chủ chính sách chốt, không suy ra từ tên màn hình.

| Thành phần TP-G31 | Giá trị hoàn chỉnh của ca chính | Điều kiện để dùng |
|---|---|---|
| Tập mua và phiên bản | G-31 v12; L-A A-1/A-2, L-B B-1, L-C C-1 | Không lấy v11 hoặc bản S1 để thay một phần |
| Nơi/phương án | D-Z2 v3 đã chuẩn hóa; Z2; giao tiêu chuẩn | Kết quả phục vụ/phí gắn cùng nơi và phương án |
| Giá và quyền | A-1 300.000đ; A-2 300.000đ; B-1 400.000đ; C-1 200.000đ; M120/H30 không áp | So với Q0 giảm bằng 0 phải có lý do mất vùng |
| Phí và tổng | Phí chuẩn 70.000đ; phụ phí 20.000đ; hỗ trợ 0đ; cần thu 1.290.000đ | Không gọi chênh 200.000đ là toàn bộ phí giao |
| Sự đồng ý | K-31 đồng ý Q1/v12/D-Z2 v3 lúc 09:03 | Giữ liên kết với điều kiện, không chỉ một ô xác nhận tổng |
| Chấp nhận và nguồn | I-31 → một O-31; giữ W2 A:2/C:1, W3 B:1 một lần | Chỉ chấp nhận khi toàn tập giữ đủ và bản còn hợp lệ |
| Chuyển thực hiện | Thu đủ 1.290.000đ lúc 09:05; lượng vẫn được dành cho O-31 | Đổi loại nghĩa vụ không cộng thêm nhu cầu hoặc trừ vật lý lần hai |
| Nhận trả và hoàn | R-B31 gắn B-1 của O-31; duyệt 400.000đ; RF-B31 thực hiện một lần | B nhận kiểm tra không tự thành tồn hứa bán; hoàn chờ chiếm quyền |

Bộ này phải cho phép giải thích cùng một kết quả ở màn hình khách, kho và đối soát. Nhật ký dùng định danh D-Z2 v3 với quyền xem phù hợp; không cần sao chép toàn bộ địa chỉ thật vào mỗi sự kiện thử nghiệm.

| Mốc/sự kiện | Lượng và mức cam kết | Sổ tiền/quyền sau sự kiện |
|---|---|---|
| CS00 — xem Q0 rồi đổi Z2 | Chưa giữ; v12/Q1 thay bản đang xem, không tạo đơn | Chưa thu; cần khách đồng ý 1.290.000đ thay 1.090.000đ |
| CS01 — I-31 được chấp nhận 09:03 | W2 A:2/C:1, W3 B:1 được giữ; khả dụng phần nguồn mẫu còn 0 | Một nghĩa vụ 1.290.000đ; không có khoản giảm Q0 |
| CS02 — mất phản hồi rồi gửi lại I-31 | Cùng O-31 và cùng các giữ; không lấy thêm B | Thực thu vẫn 0 cho tới khi thu thành công; nghĩa vụ không nhân |
| CS03 — thu đủ 09:05; tới 09:18 | Chuyển phần giữ sang thực hiện; tác vụ hết chờ thu không giải phóng | Thực thu 1.290.000đ; chưa hoàn; thay địa chỉ hồ sơ không đổi tiền |
| CS04 — giao đủ | Xuất đúng A:2/B:1/C:1; không còn giữ cho lượng đã xuất | Thực thu ròng 1.290.000đ, phí đã thực hiện 90.000đ |
| CS05 — nhận B-1 và duyệt R-B31 | Một B vào nơi kiểm tra; chưa tăng khả dụng hứa bán | Tổng quyền hoàn 400.000đ; RF-B31 đang chờ chiếm 400.000đ; chưa ghi hoàn thành công |
| CS06 — RF-B31 thành công, thông báo đến lại | Không phát sinh lần nhận B hay thay nguồn mới | Hoàn thành công lũy kế 400.000đ; chờ 0đ; ròng 890.000đ = A 600.000 + C 200.000 + phí 90.000 |

**Bốn lựa chọn thiết kế và lý do:**

1. **Khóa sự đồng ý theo tập/nơi/phương án/phân bổ:** thay một đầu vào có thể giữ nguyên tổng nhưng đổi phục vụ hoặc tiền hoàn. Chỉ lưu số 1.290.000đ không chứng minh khách đồng ý Z2 tiêu chuẩn.
2. **Tách kiểm tra đủ khỏi giữ đủ:** Q1 dùng thông tin tại một mốc, còn I-31 phải phân xử B cuối. Điều này ngăn nhãn “đủ hàng” của giỏ bị hiểu thành quyền lấy B của khách khác.
3. **Đối chiếu yêu cầu trước khi coi đổi nơi là giao dịch mới:** một phản hồi chậm có thể đã có O-31. Nếu lập ngay đơn S1, người mua bị nhân cam kết dù chỉ định đổi cách nhận.
4. **Giữ sổ tiền lịch sử độc lập với nơi nhận/trả hiện tại:** R-B31 căn cứ 400.000đ của Q1, không dùng 352.000đ của Q0 hay giá của S1. Tách hoàn chờ khỏi thành công ngăn hai hồ sơ cùng tiêu một quyền.

**Nhánh biên độc lập:** nếu B ở W3 đã thuộc khách khác trước CS01, toàn tập chưa được chấp nhận; phần giữ dở A/C phải được giải quyết, không trả thành công cho đơn thiếu B. Nhánh khác thay CS03 trở đi: O-31 chưa thu tới 09:18, giữ hết hạn được giải phóng hợp lệ, B đã sang giao dịch khác; khoản thực nhận muộn 1.290.000đ có một nghĩa vụ hoàn toàn bộ, theo mục 9.3. Sau khi hoàn thành công, ròng nhánh này bằng 0đ. Không cộng khoản hoàn muộn này với 400.000đ của ca chính.

| Mã | Given — điều kiện | When — sự kiện | Then — kết quả nghiệm thu |
|---|---|---|---|
| TP-G1 | G-31 v11/Q0 và K-31 chọn D-Z2 v3 | Tính lại đủ toàn tập | Q1/v12 tổng 1.290.000đ; tăng do mã 120.000đ và phí ròng 80.000đ; chưa thu/chưa giữ |
| TP-G2 | Q1 hợp lệ nhưng chưa có đồng ý | Gửi chấp thuận cũ Q0 hoặc thử thu theo Q1 | Không dùng Q0 cho Z2 và không thực hiện theo sự đồng ý chưa có của Q1 |
| TP-G3 | K-31 đồng ý Q1, W2/W3 đủ nguồn | Chấp nhận I-31 lúc 09:03, rồi gửi lại đúng nội dung | Chỉ O-31 và đúng A:2/B:1/C:1; không nhân nghĩa vụ hoặc giữ |
| TP-G4 | O-31 đã nhận nhưng trình duyệt chưa biết | Tab khác chọn S1; hoặc cùng I-31 đổi nội dung | Đối chiếu O-31, báo xung đột nội dung khi phù hợp; không tự chuyển đơn hay tạo thêm đơn S1 |
| TP-G5 | O-31 thu đủ lúc 09:05 trong hạn | Tác vụ hết chờ thu cũ chạy lúc 09:18 | Không giải phóng lượng đang thực hiện và không thu lần hai |
| TP-G6 | CS04; B-1 được nhận trả, RF-B31 đang chờ | Gửi lại R-B31 hoặc hồ sơ khác nhắm cùng B-1 | Giữ đúng một quyền 400.000đ đã chiếm; không tạo quyền hoàn toàn phần thứ hai |
| TP-G7 | RF-B31 đang chờ | Hai xác nhận thành công cùng giao dịch tới | Hoàn thành công 400.000đ một lần; ròng 890.000đ; B kiểm tra chưa tự tăng khả dụng |
| TP-G8 | Nhánh độc lập hết giữ hợp lệ trước thu, thiếu B, không tiếp tục | Thực nhận muộn và xác nhận lặp | Ghi thu 1.290.000đ một lần, một nghĩa vụ hoàn toàn bộ; không hồi sinh B hay tự đổi sang Z1/S1 |

Các bảng là **sản phẩm yêu cầu có kết quả mong đợi**, không phải báo cáo đã chạy thử một hệ thống. Khi bàn giao dự án, từng dòng còn cần gắn bằng chứng thực thi tương ứng.

## 7. Lưu phiên bản và xin chấp thuận đúng bản thay đổi

### 7.1. Một báo giá phải gắn với tập điều kiện cụ thể

Bản Q1 nên đủ để chỉ ra: giỏ nào, phiên bản nào, phần nào được mua, nơi nhận đã chuẩn hóa nào, phương án dịch vụ nào, kết quả phục vụ nào và tiền theo từng dòng nào. Dữ liệu cụ thể có thể khác giữa dự án, nhưng các bên phải tái dựng được kết quả.

| Thành phần | Ví dụ cần giữ | Lý do |
|---|---|---|
| Phạm vi | G-31 v12; A:2/B:1/C:1 | Không đồng ý nhầm báo giá của tập hàng khác |
| Nơi và cách nhận | Địa điểm D-Z2 v3; tiêu chuẩn | Không lấy tiền của Z1 cho Z2 hoặc nhanh cho tiêu chuẩn |
| Kết quả phục vụ | Đủ tập tại mốc kiểm tra; W2/W3 là phương án | Không nói đã giữ khi mới đánh giá |
| Sổ hàng | A:600.000/B:400.000/C:200.000; giảm 0 | Giải thích số tiền và cơ sở theo đơn vị |
| Sổ phí | Tiêu chuẩn 70.000; phụ phí 20.000; hỗ trợ 0 | Không giấu cấu phần hoặc phạm vi hỗ trợ |
| Điều kiện hiệu lực | Thời hạn nếu có; điều kiện cần tái kiểm tra | Không biến một thời hạn báo giá thành bảo đảm tồn |
| Chấp thuận | Q1 và người/thời điểm đồng ý | Truy vết điều khách đã xác nhận |
| Kết quả chấp nhận | I-31, đơn O-31 hoặc lý do chưa nhận | Nhận biết yêu cầu lặp, không tạo thêm đơn |

Nếu tổng mới giảm, vẫn có thể thay dịch vụ, điểm nhận hoặc phân bổ nên phải áp đúng quy tắc chấp thuận của dự án. Không mặc định “rẻ hơn nên được quyền thay mọi thứ”. Đặc biệt không đổi nhà bán hoặc địa điểm nhận chỉ vì có tổng thấp hơn.

### 7.2. Thay đổi liên tiếp và phản hồi cũ

Khách chọn Z2 rồi ngay sau đó chọn S1. Kiểm tra Z2 có thể trả kết quả sau kiểm tra S1. Màn hình và kết quả được dùng để đặt phải theo lựa chọn hiện hành, không theo phản hồi về sau cùng. Một kết quả cũ có thể được lưu để đối chiếu nhưng không được ghi đè bản đang dùng.

Nếu khách sửa lượng sau khi đồng ý Q1, chấp thuận cũ không còn bao phủ tập mới. Tương tự, đổi Z2 sang địa điểm khác trong cùng vùng có thể không đổi tiền nhưng thay khả năng phục vụ; cần biết bản nào được xác nhận. Quy tắc không nên chỉ dựa vào việc con số có đổi.

### 7.3. Trạng thái chưa xác định phải nhìn thấy

Khi tính phí thất bại hoặc nguồn chưa trả kết quả, có thể giữ các dòng cùng bản trước cho khách xem. Tuy nhiên nút đặt không được dựa trên tiền cũ nếu đầu vào đã thay. Hiển thị “đang tính”, “cần chọn lại” hoặc “chưa thể chấp nhận” đúng nguyên nhân. Không thay lỗi tính phí bằng phí 0, không mất dữ liệu khách đã nhập chỉ vì một phép tính phụ chưa xong.

## 8. Chuyển phương án cũ sang mới mà không nhân hoặc mất cam kết

### 8.1. Giỏ chưa có giữ

Trong ca chính, Q0/Q1/S1 đều là các phương án dự kiến cho tới khi đặt. Xem lần lượt chúng không tiêu tồn, không dùng lượt mã và không trừ điểm. Khi khách đồng ý Q1 và gửi I-31, cần tái kiểm tra mọi điều kiện được quy định tại mốc chấp nhận, rồi giữ A:2/C:1 ở W2 và B:1 ở W3 đúng một lần.

Nếu B cuối đã được người khác giữ, không được giữ riêng A/C rồi báo toàn đơn thành công. Theo chính sách toàn tập của ví dụ, trả kết quả chưa chấp nhận và giải quyết các phần giữ dở nếu có. Giữ ý định khách ở giỏ để họ chọn lại, không tạo đơn thiếu B ngầm định.

### 8.2. Hệ thống có giữ tạm trước khi đặt

Một dự án có thể giữ hàng hoặc điểm ngay khi vào bước xác nhận. Khi đổi phương án, phải chỉ ra số phận từng chỗ giữ: phần nào dùng lại được, phần nào cần thay, phần nào phải giải phóng. Không áp quy tắc “luôn giải phóng hết” nếu có nguy cơ mất quyền hợp lệ, cũng không giữ song song vô hạn để tránh khó xử lý.

Một yêu cầu thay giữ có thể được mô tả theo kết quả nghiệp vụ: hoặc có đủ cam kết mới và đóng phần cũ đúng quy tắc, hoặc chưa chuyển và biết rõ phần nào còn hiệu lực. Nếu chuyển thất bại, màn hình không được vừa hiển thị S1 vừa khẳng định hàng đang giữ cho giao Z1. Chính sách trả lại phương án cũ, chờ khách chọn lại hay giải phóng toàn bộ cần được xác định trước.

Điểm đổi và số dư có vòng đời riêng. Thay phương án khiến số điểm được phép đổi giảm phải dẫn đến thay giữ đúng chênh lệch, không tạo một giữ thứ hai rồi quên giữ đầu. Nếu đã trừ khi đơn được chấp nhận, trả lại điểm là nghiệp vụ điều chỉnh sau chấp nhận, không gọi là giải phóng điểm của giỏ.

### 8.3. Chấp nhận đã xảy ra hoặc chưa biết kết quả

Sau khi I-31 đã được chấp nhận, thao tác đổi nơi giao không còn là phép tính giỏ thông thường. Nó thuộc yêu cầu sửa đơn với các giới hạn riêng. Bản Q0 từng hiện ở giỏ không phải quyền tự lấy lại giảm giá cho O-31. Địa chỉ mặc định mới cũng không viết lại nơi nhận của O-31.

Nếu trình duyệt chưa biết I-31 thành công hay thất bại, phải đối chiếu chính I-31 trước khi nhận một yêu cầu khác cho cùng ý định. Không coi hết thời gian chờ là bằng chứng chưa có đơn. Một phản hồi thành công đến sau khi khách chọn địa chỉ mới phải dẫn tới hiển thị đúng đơn đã chấp nhận và hướng xử lý sửa đơn, không tạo thêm đơn ở địa chỉ mới.

## 9. Đồng thời, giữ món cuối và tiền đến muộn

Sơ đồ sau biểu diễn quyết định nghiệp vụ, không mặc định một cách triển khai kỹ thuật cụ thể:

```mermaid
flowchart TD
    A["Khách đổi nơi hoặc phương án nhận"] --> B{"Ý định đặt trước đó đã có kết quả?"}
    B -- "Đã có đơn" --> C["Đối chiếu đơn; xử lý sửa đơn riêng"]
    B -- "Chưa rõ" --> D["Tra cứu đúng yêu cầu; chưa tạo ý định lặp"]
    B -- "Chưa đặt hoặc đã xác nhận không nhận" --> E["Giữ lựa chọn hàng; lập phiên bản mới"]
    E --> F["Kiểm tra vùng, dịch vụ và toàn bộ nhu cầu"]
    F --> G{"Đủ điều kiện để báo giá?"}
    G -- "Không" --> H["Nêu dòng chặn hoặc dữ kiện thiếu"]
    G -- "Có" --> I["Tính giá, phân bổ giảm và phí theo phạm vi"]
    I --> J["So với bản cũ; xin đồng ý đúng phiên bản"]
    J --> K["Tái kiểm tra và giữ toàn tập khi chấp nhận"]
    K --> M{"Giữ đủ và bản còn hợp lệ?"}
    M -- "Không" --> N["Giải quyết giữ dở; chưa chấp nhận toàn tập"]
    M -- "Có" --> L["Lưu kết quả một yêu cầu và cam kết của đơn"]
```

### 9.1. Gửi lại và thay đổi nội dung

Gửi lại I-31 với đúng nội dung phải dẫn đến O-31 hoặc cùng kết quả đang xử lý, không tạo O-32, giữ thêm B hay thu thêm tiền. Cùng định danh I-31 nhưng đổi địa chỉ hoặc tập hàng là xung đột nội dung, không phải một cách cập nhật yêu cầu cũ. Cần một quyết định mới có phiên bản sau khi số phận yêu cầu cũ đã rõ.

Nếu hai tab cùng đặt B cuối ở hai nơi nhận khác nhau, nguồn vật lý chỉ được cam kết một lần nếu thật sự chỉ còn một đơn vị dùng chung. Tách hai vùng phục vụ hoặc hai màn hình không nhân tồn. Ngược lại, không gom hai nguồn độc lập thành một chỉ vì trùng SKU. Tiêu chí phải nêu nguồn và nhu cầu cụ thể mới kiểm chứng được.

### 9.2. Giới hạn của thời hạn báo giá và thời hạn giữ

Báo giá còn hạn không tự bảo đảm còn hàng nếu chính sách không giữ. Chỗ giữ còn hạn không tự bảo đảm mọi trường giá được bảo lưu nếu hợp đồng chỉ giữ hàng. Phải chỉ ra từng quyền được bảo lưu và mốc quyết định. Sau khi thu đủ trong thời hạn theo chính sách và cam kết chuyển sang thực hiện, tác vụ hết hạn cũ không được giải phóng hàng như thể đơn chưa thu.

### 9.3. Khoản thu sau khi phương án không còn được thực hiện

Nhánh độc lập của ví dụ: O-31 chưa thu, giữ chờ thu đã hết hạn và được giải phóng hợp lệ; B đã cam kết cho người khác. Chính sách nhánh này không tiếp tục đơn khi thiếu B. Một khoản thực nhận muộn 1.290.000đ phải được ghi nhận và có nghĩa vụ hoàn tương ứng, không bị bỏ qua vì đơn đã hết hạn. Thông báo thu lặp không làm tăng thực thu và thông báo hoàn lặp không làm tăng hoàn.

Không tự lấy Q0 1.090.000đ để biến khoản thu muộn thành đơn Z1, không tự chuyển sang S1, không giao A/C rồi hoàn B nếu khách chưa đồng ý. Nếu dự án có phương án tiếp tục sau tiền muộn, phải kiểm tra lại đủ điều kiện và xin chấp thuận thích hợp; đó là nhánh khác, không cộng lẫn vào nhánh hoàn toàn bộ.

## 10. Theo tiếp đến hủy và trả một phần để bảo vệ bản chốt

Giả định khách đã đồng ý Q1, I-31 được nhận, thu đủ 1.290.000đ rồi giao đủ A:2/B:1/C:1. Chính sách mẫu của ca trả này bảo lưu giá các món giữ lại, không hoàn 90.000đ phí giao đã thực hiện, không có khoản thu hồi ưu đãi vì Q1 không dùng M120/H30. B được chấp nhận trả do lỗi bên bán.

| Khoản đối chiếu | Trước trả | Sau khi hoàn B thành công |
|---|---:|---:|
| Tiền A khách giữ | 600.000đ | 600.000đ |
| Tiền B | 400.000đ | 0đ |
| Tiền C khách giữ | 200.000đ | 200.000đ |
| Phí đã thực hiện, không hoàn trong ca | 90.000đ | 90.000đ |
| Hoàn thành công lũy kế | 0đ | 400.000đ |
| Thực thu trừ hoàn | 1.290.000đ | 890.000đ |

**B được hoàn 400.000đ**, không phải 352.000đ theo bản Q0 cũ. 890.000đ còn giữ khớp A 600.000 + C 200.000 + phí 90.000. B nhận lại vào nơi kiểm tra theo quy trình trả; không tự cộng ngay vào lượng có thể bán.

Nếu khoản hoàn 400.000đ đang chờ, nó vẫn chiếm phần quyền hoàn tương ứng. Một hồ sơ khác nhắm cùng B phải đối chiếu phần đã và đang xử lý, không cấp thêm toàn bộ quyền. Chỉ khi có kết quả xác định thất bại hoặc hủy theo quy tắc mới được xử lý lại đúng phần còn chưa thực hiện; “chưa thấy phản hồi” không phải đã thất bại.

Độc lập với ca trên, một O-32 nhận tại S1 có giá A 290.000đ/chiếc phải dùng bản chốt S1 khi trả. Không lấy cùng SKU A của O-31 giá 300.000đ để tính tiền cho O-32. Nơi trả hàng thực tế cũng không tự thay bảng giá gốc. Đổi địa chỉ hồ sơ sau khi mua không làm món đã mua đổi tiền thực trả.

Nếu khách đề nghị đổi nơi giao sau khi đã chấp nhận nhưng trước bàn giao, cần hồ sơ sửa đơn chỉ rõ phần đã giao/chưa giao, khả năng giữ nguồn mới, chênh lệch phí/ưu đãi và đồng ý của khách. Không dùng chức năng “tính lại giỏ” để xóa các khoản đã thu hoặc viết lại lịch sử. Hủy trước thu hoặc COD chưa thu chỉ điều chỉnh nghĩa vụ còn phải thu và giải quyết giữ; không ghi hoàn tiền mặt chưa từng nhận.

## 11. Dữ liệu bàn giao và 24 tình huống nghiệm thu

Đặc tả cần đủ để người mua, kho và đối soát cùng giải thích một bản thay đổi. Không cần ghi mọi dữ liệu cá nhân vào nhật ký. Chỉ giữ định danh nơi nhận và căn cứ cần thiết với phạm vi truy cập phù hợp; tránh sao chép nội dung riêng tư vào các thông báo lỗi hoặc bằng chứng kiểm thử không cần đến nó.

Một bộ đầu ra tối thiểu có: tập mua và phiên bản; nơi/phương án cũ và mới; kết quả phục vụ theo dòng; căn cứ giá/quyền; tiền theo đơn vị; từng cấu phần phí; lý do chênh lệch; trạng thái chấp thuận; liên kết giữ/yêu cầu đặt/đơn nếu có. Mỗi lỗi phải phân biệt thiếu dữ kiện, ngoài phạm vi, thiếu nguồn, bản cũ và kết quả chưa rõ, thay vì gộp tất cả thành “không thể cập nhật”.

Các ca sau dùng dữ kiện mục 6 nếu không nêu một nhánh độc lập khác. Kết quả là tiêu chí quan sát được, chưa phải tuyên bố đã chạy nghiệm thu trên một hệ thống thật.

| Mã | Điều kiện và thao tác | Kết quả cần quan sát |
|---|---|---|
| CU01 | Chọn Z1 tiêu chuẩn, đủ bốn đơn vị | Q0 hàng ròng 1.080.000đ, phí ròng 10.000đ, tổng 1.090.000đ |
| CU02 | Đổi Q0 sang Z2 tiêu chuẩn, nguồn đủ | Q1 1.290.000đ; giải thích mất 120.000đ mã và tăng 80.000đ phí ròng |
| CU03 | Xem chi tiết Q1 | A mỗi chiếc 300.000đ, B 400.000đ, C 200.000đ; không còn phân bổ M120 |
| CU04 | Q1 mới hiện nhưng khách chưa đồng ý | Chưa dùng Q1 để thu hoặc chấp nhận theo tổng mới |
| CU05 | Thử gửi Q0 cho nơi nhận Z2 | Không dùng tổng Z1; trả yêu cầu đối chiếu bản phù hợp |
| CU06 | Chọn nhận S1 từ tập ban đầu | Tổng 1.180.000đ, giá A 290.000đ; không phí giao/phụ phí Z2 hoặc H30 âm |
| CU07 | S1 thiếu một A trong nhánh độc lập | Không nhận đủ A:2; giữ ý định và nêu thiếu, không tự giảm còn A:1 |
| CU08 | Chọn giao nhanh Z2 cho cả tập | Nêu C không phục vụ; không chấp nhận tổng 1.320.000đ như tập hợp lệ |
| CU09 | Khách chủ động bỏ C rồi chọn nhanh Z2 | Lập bản tập A+B; nếu đủ nguồn, tổng mẫu 1.120.000đ; cần chấp thuận mới |
| CU10 | Địa chỉ chưa xác định được vùng | Phí chưa xác định, không ghi phí 0 và không cho đặt theo tiền cũ |
| CU11 | Sửa cách viết nhưng nơi chuẩn hóa và điều kiện không đổi | Không nhân giỏ/đơn/quyền; xử lý theo cùng nơi, vẫn lưu phiên bản cần thiết |
| CU12 | Đổi địa chỉ chứng từ, nơi giao không đổi | Không tự chuyển vùng giao hoặc tính phí khác khi chính sách không phụ thuộc |
| CU13 | Chọn Z2 rồi S1; phản hồi Z2 về sau S1 | Bản hiện hành vẫn S1; không ghi đè lựa chọn hoặc tổng bằng kết quả Z2 |
| CU14 | Đồng ý Q1 rồi sửa số lượng A | Chấp thuận cũ không bao phủ tập mới; tái tính và xác định bản cần đồng ý |
| CU15 | Hai dòng cùng dùng một B cuối tại nguồn mới | Tổng nhu cầu được xét chung; không cho hai dòng cùng dùng một đơn vị |
| CU16 | Q1 còn hạn nhưng B vừa được người khác giữ | Theo chính sách toàn tập, không chấp nhận thiếu B; không coi còn hạn là đã giữ |
| CU17 | I-31 được nhận, gửi lại đúng nội dung | Cùng O-31, cùng lượng giữ và nghĩa vụ 1.290.000đ; không có đơn/thu lặp |
| CU18 | Gửi cùng I-31 nhưng thay Z2 bằng S1 | Báo xung đột nội dung hoặc yêu cầu quyết định mới, không âm thầm sửa I-31 |
| CU19 | I-31 chưa rõ kết quả, khách thử đổi nơi nhận | Đối chiếu I-31 trước; không tạo thêm đơn cho cùng ý định |
| CU20 | O-31 đã thu đủ trong hạn, tác vụ hết giữ cũ tới | Không giải phóng A/B/C của cam kết đang thực hiện chỉ vì đồng hồ cũ |
| CU21 | Nhánh đã hết giữ, B thuộc người khác, thu muộn 1.290.000đ | Ghi thực nhận một lần và nghĩa vụ hoàn toàn bộ theo nhánh; không hồi sinh đơn thiếu B |
| CU22 | O-31 đã giao đủ, B được duyệt trả | Quyền hoàn B 400.000đ, không lấy 352.000đ của Q0 |
| CU23 | Hoàn B đang chờ, yêu cầu hoặc thông báo thành công đến lặp | Một nghĩa vụ/hoàn 400.000đ; sau thành công ròng 890.000đ, không hoàn lặp |
| CU24 | Đổi địa chỉ mặc định sau khi O-31 đã nhận | Cam kết nơi nhận, phân bổ và phí O-31 không tự bị viết lại; nếu cần thì mở sửa đơn riêng |

Bộ kiểm thử thực tế nên thêm biên ngưỡng bằng đúng/ngay dưới/ngay trên cho từng chương trình, địa bàn sát ranh vùng và cấu hình nhiều nguồn. Khi thêm biến thể, thay một giả định mỗi nhánh và nêu rõ không cộng tiền hoặc lượng giữa các ca độc lập.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả nghiệp vụ | Cách đặc tả đúng hơn |
|---|---|---|
| Chỉ thay phí trên tổng cũ | Q1 vẫn giữ mã Z1 nên thu thiếu 120.000đ | Tái xét các quyền phụ thuộc vùng, không chỉ phí |
| Mọi chênh lệch đều gọi là phí giao | Khách không biết mất mã hay đổi giá | Tách giá hàng, giảm, phí gốc, phụ phí và hỗ trợ |
| Địa chỉ mặc định chính là nơi giao của mọi giao dịch | Đơn đang xử lý bị chuyển nơi trái ý định | Lưu riêng lựa chọn của mỗi tập mua và cam kết đơn |
| Chưa xác định vùng thì dùng phí 0 | Báo miễn phí giả và nhận đơn sai | Biểu diễn chưa xác định và chặn chấp nhận thích hợp |
| Nhận tại điểm lấy toàn bộ tồn hệ thống | Khách tới điểm không có hàng | Xét nguồn có thể phục vụ đúng điểm và hạn điều chuyển đã hứa |
| Tự giảm lượng hoặc bỏ dòng không giao được | Khách nhận thiếu, ngưỡng mã/quà sai | Giữ ý định; đề nghị lựa chọn mới và tính lại sau đồng ý |
| Kiểm tra từng dòng không cộng nhu cầu nguồn chung | Cùng món cuối bị hứa nhiều lần | Gộp nhu cầu vật lý trước kiểm tra/giữ |
| Tách kiện làm nhân lượt hỗ trợ | Giảm quá mức hoặc phí không khớp | Chốt phạm vi phí/trần theo lần mua, nhà bán hoặc kiện |
| So tổng bằng nhau rồi bỏ qua thay đổi | Sai điểm nhận, dịch vụ hoặc quyền hoàn theo dòng | So cả điều kiện, phân bổ và nguồn quyền |
| Phản hồi về cuối luôn được coi mới nhất | Chọn S1 nhưng đặt theo Z2 | Đối chiếu phiên bản lựa chọn và tính còn hiệu lực |
| Giải phóng giữ cũ nhưng vẫn hiển thị cam kết mới đủ | Khách nghĩ đã có hàng trong khi chuyển giữ thất bại | Nêu kết quả thay giữ và trạng thái phần cũ/mới rõ ràng |
| Đổi nơi giao bằng cách gửi lại cùng yêu cầu đặt | Ghi đè nội dung hoặc sinh đơn lặp | Tách gửi lại cùng nội dung với quyết định mới sau đối chiếu |
| Thấy tiền muộn thì tự chuyển phương án cho đủ hàng | Thu tiền cho cam kết khách chưa chọn | Ghi tiền, xử lý đúng nhánh tiếp tục có chấp thuận hoặc hoàn |
| Hoàn theo giá hiện tại hoặc Q0 thay bản đã nhận | B của O-31 bị hoàn 352.000đ thay 400.000đ | Dùng bản chốt và lịch sử hoàn đúng đơn vị của chính đơn |

Những lỗi này không được giải bằng một thông báo chung “giỏ đã cập nhật”. Sản phẩm phân tích phải chỉ ra điều gì thay đổi, điều gì chưa thể cam kết và sự kiện nào cho phép tiến tới bước tiếp theo.

## Bài thực hành

### Bài 1. Giải thích một chênh lệch tổng tiền

Dùng đúng dữ kiện mục 6. Khách có A:2/B:1/C:1. Đầu tiên xem Q0 Z1 tiêu chuẩn, sau đó xem Q1 Z2 tiêu chuẩn và cuối cùng thử nhận S1. Chưa có lần đặt hay giữ nào. Ở một nhánh độc lập khác, khách thử giao nhanh Z2 cho toàn tập.

Yêu cầu:

1. Lập tiền hàng ròng, phí khách trả và tổng của ba phương án đủ điều kiện.
2. Giải thích Q1 tăng so với Q0 bằng các khoản cụ thể, không gọi mọi thứ là phí.
3. Tính S1 chênh so với Q0 và Q1; giải thích vì sao không thể nói nhận tại điểm luôn rẻ nhất.
4. Nêu kết quả của nhánh nhanh Z2 và điều cần xảy ra trước khi chỉ mua A+B.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Q0: hàng ròng 1.080.000đ, phí ròng 10.000đ, tổng 1.090.000đ. Q1: hàng ròng 1.200.000đ, phí 90.000đ, tổng 1.290.000đ. S1: hàng 1.180.000đ, phí 0đ, tổng 1.180.000đ. Không cộng ba tổng thành nghĩa vụ vì đây là ba lựa chọn thay thế.
2. Q1 tăng 200.000đ: mất 120.000đ M120 và phí khách trả từ 10.000 lên 90.000đ, tăng 80.000đ. Phần phí ròng ấy phản ánh cả phí chuẩn tăng, phụ phí mới và mất H30; giá giao tận nơi của hàng không đổi.
3. S1 cao hơn Q0 90.000đ, thấp hơn Q1 110.000đ. S1 giảm tổng giá A 20.000đ so với giao tận nơi và bỏ phí, nhưng không hưởng mã M120. Kết quả tùy hợp đồng giá/quyền, không chỉ tùy có vận chuyển hay không.
4. Nhanh Z2 có C không phục vụ nên không có báo giá hợp lệ cho toàn tập, dù phép cộng cơ học ra 1.320.000đ. Chỉ sau khi khách chủ động bỏ C, đồng ý tập A+B và đủ điều kiện/nguồn mới có bản 1.120.000đ; không tự loại C hay dùng chấp thuận của toàn tập.

</details>

### Bài 2. Chọn lại điểm nhận sau một báo giá vùng mới

Ca này độc lập với bài 1. Giỏ có X:2 giá 250.000đ/chiếc và Y:1 giá 300.000đ. M80 giảm 80.000đ trên toàn bộ hàng, ngưỡng trước mã 700.000đ, chỉ áp giao tận nơi Z1. Hỗ trợ giao tính trên **hàng ròng sau mã**.

- Z1 tiêu chuẩn: phí 35.000đ, hỗ trợ tối đa 25.000đ khi hàng ròng từ 700.000đ; không phụ phí.
- Z2 tiêu chuẩn: phí 55.000đ, phụ phí 15.000đ; không dùng M80. Có hỗ trợ riêng tối đa 20.000đ trên phí tiêu chuẩn nếu hàng ròng từ 750.000đ.
- Nhận P1: X 240.000đ/chiếc, Y 300.000đ; không mã hoặc phí. Tuy nhiên P1 chỉ có một X và một Y có thể phục vụ, không có điều chuyển trong ca này.

Khách chọn Z2 rồi ngay sau đó chọn P1. Kết quả Z2 về muộn hơn kết quả P1. Khách chưa đồng ý giảm lượng và chưa có yêu cầu đặt nào.

Yêu cầu:

1. Tính bản đủ điều kiện Z1 và Z2 cho toàn tập.
2. Nêu kết quả P1 cho X:2/Y:1. Có được lấy phép cộng hàng 780.000đ để cho đặt không?
3. Nếu khách chủ động giảm X còn một tại P1, tính bản mới và các điều kiện cần trước chấp nhận.
4. Nêu cách xử lý phản hồi Z2 đến muộn và cách giải thích cho khách mà không xóa ý định ban đầu.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Hàng trước giảm 800.000đ. Z1 trừ 80.000đ còn 720.000đ, đủ ngưỡng hỗ trợ; phí 35.000 − 25.000 = 10.000đ, tổng **730.000đ**. Z2 không mã nên hàng ròng 800.000đ, đủ ngưỡng 750.000đ; phí 55.000 + 15.000 − 20.000 = 50.000đ, tổng **850.000đ**. Hỗ trợ Z2 không trừ vượt phần chuẩn hoặc tự xóa phụ phí.
2. P1 thiếu một X, không đủ tập. 2 × 240.000 + 300.000 = 780.000đ chỉ là phép tính theo lượng yêu cầu, không chứng minh khả năng nhận tập ấy. Phải giữ yêu cầu X:2 và nêu lượng có thể phục vụ, không tự giảm một chiếc.
3. Tập mới X:1/Y:1 có hàng 240.000 + 300.000 = **540.000đ**, không mã, phí 0đ. Cần bản lựa chọn lượng/điểm mới được khách chấp nhận và kiểm tra đủ nguồn tại mốc chấp nhận; chỉ nhìn tồn trước đó không phải giữ.
4. Lựa chọn hiện hành vẫn P1 và trạng thái thiếu cho toàn tập hoặc bản 540.000đ nếu khách đã đổi lượng. Kết quả Z2 850.000đ không được ghi đè. Có thể giữ bản Z2 trong lịch sử so sánh, nhưng không coi khách đã quay về Z2. Ý định lượng hai X có thể được giữ trong bản trước hoặc phần chưa mua với trạng thái rõ, không biến thành một đơn hai X ở P1.

</details>

### Bài 3. Một yêu cầu chưa rõ kết quả và hai nơi nhận

Quay lại chính sách mẫu mục 6 nhưng dùng phiên mới độc lập G-61. Khách đã đồng ý bản Z2 tiêu chuẩn 1.290.000đ và gửi I-61. Trình duyệt chưa có kết quả. Khách đổi sang S1 trên tab thứ hai. Một thông tin sau đó xác nhận I-61 đã được chấp nhận trước khi yêu cầu đổi nơi nhận đến: O-61 giữ đủ A:2/B:1/C:1 cho giao Z2. O-61 thu đủ trong thời hạn, sau đó giao đủ. B được chấp nhận trả theo chính sách bảo lưu/không hoàn phí của mục 10.

Ở nhánh độc lập khác, I-62 đã được xác nhận không chấp nhận và không có đơn/chỗ giữ còn mở. Khi khách chọn lại S1, B cuối ở S1 đã thuộc người khác.

Yêu cầu:

1. Xác định việc đổi sang S1 ở nhánh I-61 thuộc giỏ mới hay sửa cam kết; có được tạo ngay đơn S1 không?
2. Viết kết quả cho lần gửi lại đúng I-61 và cho lần gửi I-61 nhưng đổi nội dung thành S1.
3. Tính quyền hoàn B, giới hạn trong khi hoàn chờ và số tiền còn giữ sau thành công lặp.
4. Với I-62, nêu kết quả chọn S1 và các bằng chứng cần có để xác nhận không mất hoặc nhân cam kết.
5. Đề xuất bốn tiêu chí nghiệm thu đầu-cuối từ các dữ kiện trên, mỗi tiêu chí nêu điều kiện, sự kiện và kết quả.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Phải đối chiếu I-61 trước, không coi chưa có phản hồi là chưa có đơn. Khi biết O-61 đã được nhận trước thay đổi, nơi giao Z2 và tiền 1.290.000đ là cam kết đã chốt. Đổi sang S1 thuộc xử lý sửa đơn riêng với phạm vi/chênh lệch/chấp thuận phù hợp, không tự nhận một đơn S1 thứ hai hoặc viết lại O-61.
2. Cùng I-61 đúng nội dung trả cùng O-61 và trạng thái hiện tại, không thêm giữ/thu. Cùng I-61 với nội dung S1 là xung đột nội dung, không cập nhật ngầm. Nếu muốn sửa cần hồ sơ thay đổi tách biệt; định danh chống lặp không phải quyền sửa mọi nội dung.
3. B của O-61 ròng 400.000đ. Khi khoản hoàn chờ, nó chiếm 400.000đ quyền tương ứng của B; không cấp thêm 400.000đ cho hồ sơ khác hoặc lần gửi lại. Thành công lặp chỉ ghi một lần. Thực thu ròng cuối là 1.290.000 − 400.000 = **890.000đ**, gồm A 600.000 + C 200.000 + phí 90.000. Không dùng B 352.000đ của Z1 và không làm hồi sinh mã.
4. Sau khi I-62 được xác nhận không nhận và không còn giữ mở, có thể đánh giá ý định mới, nhưng S1 thiếu B nên chưa được chấp nhận toàn tập. Không chuyển giữ của người khác hoặc tự giảm tập. Bằng chứng gồm kết quả I-62, trạng thái các giữ liên quan, phiên bản tập/nơi nhận mới, kết quả thiếu B ở nguồn S1 và không có đơn/thao tác thu mới ngoài phạm vi đã đồng ý.
5. Ví dụ: (a) I-61 chưa rõ, khi đổi nơi, thì đối chiếu yêu cầu và không tạo đơn thứ hai; (b) O-61 đã nhận Z2, khi gửi lại I-61, thì trả cùng đơn và giữ đúng lượng một lần; (c) B được duyệt trả và hoàn đang chờ, khi gửi lại hồ sơ/kết quả thành công, thì tổng hoàn tối đa 400.000đ và ròng 890.000đ sau thành công; (d) I-62 không nhận và B ở S1 đã bị người khác giữ, khi xin đặt toàn tập, thì báo chưa chấp nhận, không lấy B hoặc giữ dở như một cam kết thành công. Mỗi ca giữ độc lập với ca khác trừ chuỗi I-61 → O-61 → trả B đã nêu.

</details>

### Bài 4. Thiết kế bản đổi vùng, nguồn chung và hai nghĩa vụ hoàn

Ca này độc lập với ba bài trước. G-84 chọn X:2 giá giao tận nơi 200.000đ/chiếc và Y:1 giá 300.000đ; không quà, không điểm, không khoản cộng thêm ngoài phí nêu dưới.

- Z1 tiêu chuẩn: M70 giảm 70.000đ trên toàn tập khi hàng trước mã từ 700.000đ; phân bổ tỷ trọng trước mã. Phí chuẩn 40.000đ; H20 hỗ trợ tối đa 20.000đ chỉ khi **hàng ròng sau mã từ 650.000đ**.
- Z2 tiêu chuẩn: không M70; M50 giảm 50.000đ chỉ trên X, ngưỡng X trước mã từ 400.000đ; chia theo tỷ trọng giá trước mã của các đơn vị X. Phí chuẩn 60.000đ, phụ phí 10.000đ; H20 hỗ trợ tối đa 20.000đ phí chuẩn nếu hàng ròng toàn tập từ 650.000đ. Không cộng hai mã.
- Nhận P2: X 190.000đ/chiếc, Y 300.000đ; không mã, hỗ trợ hoặc phí. Chỉ là phương án so sánh, chưa có đơn P2.
- Khách chọn Z2 rồi nhận Q2, đồng ý và gửi I-84. Cả hai X cùng dùng nguồn WX, có ba chiếc ban đầu; Y có nguồn riêng đủ một. **Nhánh thiếu độc lập:** một khách khác giữ hai X trước I-84. **Nhánh chính:** không có giao dịch cạnh tranh, I-84 được nhận đầy đủ, thu/giao đủ theo Z2.
- Nhánh chính bảo lưu giá hàng còn giữ và không hoàn phí đã thực hiện. R-X nhận trả X-1 trước và lệnh hoàn còn chờ; sau đó R-Y hợp lệ nhận Y-1. Hai hồ sơ khác đơn vị. Không có khoản hoàn khác. Địa chỉ mặc định đổi về Z1 trong lúc chờ không sửa đơn.

Yêu cầu:

1. Lập tiền từng đơn vị, hỗ trợ phí và tổng của Z1/Z2/P2; giải thích vì sao cùng tên H20 nhưng Z1 không được hưởng, Z2 được hưởng.
2. Đề xuất bản quyết định tối thiểu cần khách đồng ý khi đổi từ Z1 sang Z2 và cách xử lý nếu kết quả P2 cũ về sau Q2. Nêu kết quả nhánh WX bị khách khác giữ hai chiếc.
3. Tính quyền hoàn X-1, phần quyền đã chiếm khi đang chờ và quyền tăng thêm cho Y-1. Đối chiếu hoàn thành công/chờ/tiền ròng khi X thành công trước, rồi Y thành công; giả định mỗi xác nhận thành công bị gửi lặp.
4. Nêu cách ngăn hai hồ sơ khác nhau cùng nhắm X-1 và cách xử lý việc địa chỉ mặc định về Z1. Không lấy phép tính giỏ mới thay sổ đơn.
5. Viết ít nhất bốn tiêu chí Given–When–Then cho bản thay đổi, nguồn chung, hoàn chờ và kết quả lặp; mỗi tiêu chí chỉ rõ kết quả tiền hoặc lượng.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Z1: hàng trước mã 700.000đ; X-1/X-2 mỗi chiếc giảm 20.000đ còn 180.000đ, Y giảm 30.000đ còn 270.000đ. Hàng ròng 630.000đ dưới ngưỡng 650.000đ nên hỗ trợ 0đ, phí 40.000đ, **tổng 670.000đ**. Z2: M50 chỉ chia cho X, mỗi X giảm 25.000đ còn 175.000đ; Y còn 300.000đ. Hàng ròng 650.000đ đúng ngưỡng, H20 giảm phí chuẩn 20.000đ; phí khách 60.000 + 10.000 − 20.000 = 50.000đ, **tổng 700.000đ**. P2: 190.000 × 2 + 300.000 = **680.000đ**, phí 0đ. Không dùng nền trước mã để cho Z1 thêm H20, không trừ hỗ trợ Z2 vào Y hoặc phụ phí.
2. Cần G-84/phiên bản, X-1/X-2/Y-1, nơi chuẩn hóa Z2/tiêu chuẩn, M50 và lý do M70 hết áp, phân bổ 175.000/175.000/300.000đ, phí 60.000/10.000/20.000đ, tổng 700.000đ, điều kiện hiệu lực/nguồn và liên kết đồng ý Q2. Tổng tăng 30.000đ không chỉ là phí: hàng tăng 20.000đ còn phí tăng 10.000đ. Phản hồi P2 cũ không ghi đè lựa chọn Z2 hoặc đồng ý Q2. Trong nhánh thiếu, WX khả dụng 3 − 2 = 1 < nhu cầu 2; chưa được chấp nhận toàn tập, không tự giảm còn một X hoặc nhận riêng Y. Cần giải quyết giữ dở và giữ lại ý định rõ trạng thái.
3. Hoàn X-1 **175.000đ**; lúc chờ chiếm 175.000đ của đúng X-1, hoàn thành công vẫn 0đ. Y-1 bổ sung một quyền **300.000đ** cho đơn vị khác, nên tổng quyền đang xử lý là 475.000đ, không phải thêm toàn bộ 475.000đ lên khoản X cũ. Khi X thành công trước: hoàn thành công 175.000đ, còn chờ Y 300.000đ; tiền thực thu trừ hoàn thành công là **525.000đ**. Sau Y thành công: hoàn lũy kế **475.000đ**, chờ 0đ, ròng **225.000đ = X-2 175.000 + phí 50.000**. Xác nhận trùng không thay các tổng này; chờ không được ghi như tiền đã hoàn xong.
4. Phải đối chiếu quyền hoàn theo đơn vị X-1 và các hồ sơ đã/đang chiếm trước khi cấp quyền. Gửi lại cùng R-X trả cùng trạng thái; hồ sơ khác cho X-1 không được cấp thêm 175.000đ. Đổi mặc định sang Z1 chỉ đổi hồ sơ hoặc ý định lần sau; không biến O-84 thành giá X 180.000đ, không phục hồi M70 và không sửa phí. Sửa cam kết cần quy trình riêng và căn cứ, không phải cập nhật giỏ.
5. Ví dụ: (a) đã chọn Z2, khi Q2 hoàn tất, thì tổng 700.000đ với mỗi X 175.000đ và chỉ dùng sau đồng ý đúng bản; (b) WX còn một trong nhánh thiếu, khi I-84 cần hai X, thì không chấp nhận toàn tập hoặc giữ hai chiếc; (c) R-X chiếm 175.000đ và R-Y hợp lệ, khi duyệt Y, thì quyền tăng thêm 300.000đ, chờ tổng 475.000đ nếu chưa khoản nào thành công; (d) X đã thành công, Y chờ 300.000đ, khi xác nhận X lặp rồi Y thành công lặp, thì cuối cùng chỉ hoàn 475.000đ, ròng 225.000đ. Có thể thêm ca phản hồi P2 cũ và hồ sơ khác nhắm X-1; không cộng kết quả nhánh thiếu vào ca chính.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đổi địa chỉ xuất chứng từ không mặc định buộc đổi phí giao của tập mua hiện tại?
2. Vì sao báo giá Q1 còn hạn vẫn có thể không chấp nhận được khi khách bấm đặt?
3. Khi tổng hai bản bằng nhau, có thể bỏ qua kiểm tra sự đồng ý mới không? Cần đối chiếu thêm gì?
4. Tại sao “chưa biết kết quả I-31” không thể được xử lý như “I-31 thất bại” khi khách chọn điểm nhận khác?
5. Nếu hai dòng khác vai trò cùng dùng một nguồn B cuối, phải kiểm chứng điều gì trước khi hứa đủ?
6. Vì sao trả B tại nơi khác hoặc đổi địa chỉ mặc định không làm tiền hoàn O-31 trở lại mức 352.000đ của Q0?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Hai địa chỉ có vai trò khác nhau. Nếu chính sách phí phụ thuộc nơi giao, thay chứng từ không đổi đầu vào ấy; phải kiểm tra quan hệ phụ thuộc thực sự thay vì dùng một địa chỉ chung cho mọi nghĩa.
2. Thời hạn Q1 quy định hiệu lực báo giá có điều kiện, không tự giữ nguồn. B có thể đã thuộc khách khác; tại chấp nhận phải tái kiểm tra và giữ đủ toàn tập theo bản đã đồng ý.
3. Không thể kết luận chỉ từ tổng. Cần so tập/đơn vị, nơi và dịch vụ nhận, nguồn quyền, phân bổ giảm/tiền theo dòng và điều kiện có ý nghĩa; áp chính sách chấp thuận phù hợp với thay đổi thật sự.
4. I-31 có thể đã tạo O-31 trong khi phản hồi bị chậm. Tạo ngay đơn ở điểm khác sẽ nhân cam kết; phải tra cứu chính yêu cầu rồi phân biệt gửi lại, ý định mới và sửa đơn đã nhận.
5. Cộng toàn bộ nhu cầu vật lý trên cùng nguồn, quy đổi đơn vị và phạm vi phục vụ. Một nguồn còn một B không đáp ứng hai dòng cần tổng hai B dù mỗi dòng xét riêng đều thấy một.
6. Bản O-31 đã chốt Q1 với B 400.000đ; Q0 chỉ là lịch sử phương án Z1 chưa được nhận. Nơi trả là thông tin thực hiện, không viết lại giá đã trả; phải trừ phần đã/đang hoàn của đúng đơn vị để không hoàn lặp.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được địa chỉ hồ sơ, nơi giao, điểm nhận và địa chỉ chứng từ; chỉ tính lại theo trường thật sự phụ thuộc.
- [ ] Giữ nguyên tập và lượng khách yêu cầu khi phương án mới thiếu; mọi bỏ dòng hoặc đổi dịch vụ đều có quyết định rõ.
- [ ] Kiểm chứng riêng ngoài vùng, thiếu nguồn, không có dịch vụ và chưa đủ dữ kiện; không dùng phí 0 thay lỗi.
- [ ] Cộng nhu cầu mọi dòng theo nguồn/đơn vị trước kiểm tra và giữ, kể cả nguồn dùng chung qua nhiều nơi nhận.
- [ ] So Q0/Q1/S1 cả tiền đơn vị, nền mã, cấu phần phí và hỗ trợ; Q1 tăng đúng 200.000đ chứ không gọi toàn bộ là phí.
- [ ] Chấp thuận gắn bản tập/nơi/phương án còn hiệu lực; kết quả cũ không ghi đè lựa chọn hiện hành.
- [ ] Kiểm tra đủ toàn tập tại chấp nhận; giữ dở hoặc thay giữ thất bại không được báo đã có cam kết mới đủ hàng.
- [ ] Gửi lại đúng yêu cầu trả cùng kết quả; cùng mã khác nơi hoặc tập phải được nhận diện xung đột, không sửa ngầm.
- [ ] Sau thu đủ trong hạn, tác vụ hết chờ thu cũ không giải phóng hàng đang thực hiện hoặc nhân nghĩa vụ giữ.
- [ ] Ca thu muộn độc lập ghi thực nhận và hoàn toàn bộ đúng một lần, không tự chuyển Z1/S1 để tiếp tục.
- [ ] Trả B của Q1 chỉ duyệt 400.000đ; hoàn chờ chiếm quyền và thành công lặp chỉ để lại ròng 890.000đ.
- [ ] Bằng chứng đối soát đủ tập/nơi/phương án/bản tiền/kết quả, nhưng không sao chép địa chỉ riêng tư vượt nhu cầu.

## Ghi nhớ

Tính lại giỏ khi đổi nơi hoặc kênh nhận chỉ đúng khi kết quả tiền, lượng và quyền cùng bám một phiên bản lựa chọn. Giữ ý định cho khách không có nghĩa bảo lưu mọi kết quả cũ; có bản mới không có nghĩa đã có cam kết. Khi ranh giới ấy rõ, thay đổi trước mua, sửa đơn sau chấp nhận và hoàn một phần mới không giẫm lên nhau.

## Tài liệu tham khảo

1. [commercetools — Carts](https://docs.commercetools.com/api/projects/carts). Tra cứu địa chỉ giao, phương thức giao và thao tác tính lại giỏ để xác định các đầu vào/kết quả liên quan; không coi quy tắc nền tảng là chính sách thương mại mặc định của bài.
2. [Shopify Storefront API — CartDeliveryGroup](https://shopify.dev/docs/api/storefront/latest/objects/CartDeliveryGroup). Đối chiếu quan hệ giữa dòng giỏ, nơi nhận, loại giao/nhận tại điểm và lựa chọn dịch vụ của từng nhóm.
3. [Shopify Storefront API — cartDeliveryAddressesUpdate](https://shopify.dev/docs/api/storefront/latest/mutations/cartDeliveryAddressesUpdate). Tra cứu cập nhật nơi nhận của giỏ, lựa chọn địa chỉ và kết quả lỗi/cảnh báo; dùng làm đầu mối đặc tả trạng thái chưa thể tiếp tục thay vì mặc định cập nhật luôn thành công.
