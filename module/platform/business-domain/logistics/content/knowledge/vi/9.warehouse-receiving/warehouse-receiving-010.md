# Thực hành tiếp nhận lô có kiện thiếu, kiện móp và hàng không có thông báo trước

> Một chuyến xe có đủ số vật thể tại cửa kho vẫn có thể thiếu kiện trong bảng kê và thừa hàng ngoài phạm vi. Kết quả tiếp nhận phải chỉ ra kho thực sự đang giữ gì, đã kiểm đến đâu, phần nào được chấp nhận và phần nào còn chờ người quyết định; không lấy tổng số kiện hoặc chữ ký chung để che khuất các khác biệt đó.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Lập bảng đối chiếu tập kiện dự kiến, xuất trình và được chấp nhận nhận giữ tại một mốc dữ liệu cụ thể.
- Phân bổ lượng đã nhận thành phần đủ điều kiện, phần chờ kiểm và phần không đạt mà không cộng chéo chủ hàng hoặc đơn vị tính.
- Soạn hồ sơ ngoại lệ có câu hỏi xác minh, người xử lý, thẩm quyền, hạn phản hồi và điều kiện đóng kiểm được.
- Viết biên bản nhận đầu, nhận bổ sung và quyết định sửa có liên kết, giữ nguyên mốc bàn giao thực tế.
- Kiểm chứng rằng bản quét, thông báo sửa hoặc POD gửi lại không làm tăng lượng nhập hoặc thực thu COD.

Bài thực hành đặt người học vào vai người phân tích nghiệp vụ của một kho nhận hàng lưu kho cho nhiều chủ hàng. Nhiệm vụ là dựng hồ sơ tiếp nhận có thể đối chiếu giữa người giao, nhân viên cửa nhận, bộ phận kiểm tra và người phụ trách chủ hàng khi cùng một chuyến xuất hiện **kiện thiếu, kiện móp và một vật thể chưa có thông báo trước**.

Toàn bộ mã, giờ, lượng hàng, thẩm quyền và chính sách trong bài là dữ liệu của doanh nghiệp giả định để học. Chỉ dùng sách, cốc, đèn bàn và đồ gia dụng thông thường, không có hàng nguy hiểm. Nếu thực tế gặp vật thể chưa rõ tính an toàn, nhân viên phải dừng luồng thường và chuyển người chuyên trách theo quy trình của kho; bài này không hướng dẫn mở, thử hoặc xử lý vật liệu chưa xác định.

## 1. Phạm vi tiếp nhận và bốn lớp kết quả phải tách

Một kết quả “đã nhập kho” không đủ rõ cho tình huống này. Cần tách tối thiểu bốn lớp:

| Lớp kết quả | Câu hỏi phải trả lời | Ví dụ được phép kết luận | Điều không được tự suy ra |
|---|---|---|---|
| Nhận giữ vật lý | Bên nào đã xác nhận giữ đúng vật thể nào? | Kho đã nhận giữ K3 tại cửa D1 lúc 08:45, có bảo lưu tình trạng vỏ | Toàn bộ hàng trong K3 đạt chất lượng hoặc kho đã nhận K5 |
| Kiểm đếm và nhận diện | Đã xác minh bao nhiêu, ở cấp kiện hay sản phẩm? | K1 và K2 có tổng 20 cuốn đúng mã hàng trong mức kiểm được giao | Một lần quét K1 là mười lần nhận sách hoặc là xác nhận mọi kiện của lô |
| Chấp nhận nhập theo yêu cầu | Phần hàng nào thuộc phạm vi và đáp ứng các điều kiện đã chốt? | Bốn đèn đúng mã/sê ri được chấp nhận theo thông báo ASN-A1 | Vật thể X1 chưa có thông báo cũng đương nhiên được nhập cho A |
| Quyền sử dụng hoặc xuất tiếp | Lượng nào đã đạt đủ các điều kiện để cấp dùng? | Bốn cốc sau kiểm được giải phóng; hai cốc không đạt vẫn bị chặn | Nhận giữ một kiện móp cho phép lấy ngay toàn bộ sáu cốc đem soạn đơn |

Bốn lớp có liên hệ nhưng không phải một chuỗi nhãn thay thế nhau. Kho có thể đã giữ K3, đếm đủ sáu cốc nhưng mới chấp nhận bốn cốc, còn hai cốc đang chờ trả. Cũng có thể đã đặt X1 vào khu giữ tạm theo biên bản, nhưng chưa đủ căn cứ gắn X1 vào bất kỳ đơn nhập thường nào.

Trong bài, **đơn hàng** mô tả nhu cầu của khách; **kiện hàng** là vật thể có danh tính được bàn giao; **vận đơn** gom phạm vi dịch vụ vận chuyển; **lần giao** là lần thực hiện giao cho bên nhận. Một lịch xe đến kho có thể chở nhiều vận đơn. Một biên bản nhận tại kho không phải bằng chứng giao cuối cho người mua và không phải chứng từ đã thu hoặc đã nộp COD.

## 2. Bộ dữ liệu đầu vào và chính sách giả định

### 2.1. Những bên và phạm vi đã biết

- Chủ hàng **A** thuê kho **WH-A** lưu trữ và thực hiện đơn từ hàng của A.
- Nhà vận chuyển **VT-9** chở lô dự kiến **L-910** theo vận đơn đến kho **V-910**; nhân viên giao **G-9** được quyền bàn giao các kiện của lô này.
- Nhân viên nhận **N-1** được kiểm danh tính kiện, kiểm đếm trong phạm vi cho phép và xác nhận nhận giữ. N-1 không tự quyết định bồi thường, không đổi chủ sở hữu hàng và không được tự giải phóng hàng đang chờ kiểm.
- Người phụ trách chất lượng **Q-1** kết luận phần sản phẩm được kiểm trong K3; quản lý kho **M-1** quyết định phương án giữ tạm và chấp nhận phạm vi ngoài thông báo sau khi xác minh nguồn có quyền.
- Kho có khu nhận thường **RCV-1**, khu chờ kiểm **QC-1** và vị trí giữ tạm **TMP-1**. Việc đặt vào TMP-1 không tự tạo tồn sử dụng được.
- Thông báo hàng đến **ASN-A1**, phiên bản **v1**, đã được kho chấp nhận lúc 07:30. Năm mã kiện trong thông báo là K1, K2, K3, K4, K5. Không có thông báo hợp lệ cho X1 tại thời điểm xe đến.

Mỗi kết quả trong hồ sơ phải chỉ đúng chủ hàng, thông báo và phiên bản, vận đơn, mã kiện, dòng sản phẩm, đơn vị tính và bên xác nhận. Không lấy tên người giao hoặc cùng biển số xe làm căn cứ gộp mọi hàng trên xe thành một lô của A.

### 2.2. Bảng kê đã được chấp thuận trước khi xe đến

| Kiện dự kiến | Chủ hàng | Dòng sản phẩm | Lượng dự kiến | Cấp kiểm đã thống nhất | Khối lượng khai báo để đối chiếu kiện |
|---|---|---|---:|---|---:|
| K1 | A | Sách BK-A | 10 cuốn | Mở kiểm đủ số cuốn theo quy trình được phép | 5 kg |
| K2 | A | Sách BK-A | 10 cuốn | Như K1; không đếm lại K2 khi thiết bị gửi trùng | 5 kg |
| K3 | A | Cốc MG-B | 6 chiếc | Kiểm vỏ; nếu có bất thường thì chờ Q-1 kiểm phần trong | 3 kg |
| K4 | A | Đèn LP-C | 4 chiếc | Đối chiếu bốn sê ri L01–L04 và số lượng | 4 kg |
| K5 | A | Hộp nhựa BX-D | 8 chiếc | Kiểm đủ lượng theo quy trình được phép | 3 kg |
| **Tổng L-910** | **A** | **Bốn mã sản phẩm** | **38 sản phẩm** | **Không thay số món bằng số lượt quét** | **20 kg khai báo** |

“38 sản phẩm” chỉ dùng để kiểm tổng lượng trong bộ dữ liệu này. Không dùng tổng đó thay cho bốn dòng mã hàng và đơn vị tính. Nhận 20 cuốn sách không bù được thiếu tám hộp nhựa, và sáu cốc có mặt chưa chứng minh sáu cốc đạt chất lượng.

### 2.3. Quy tắc vận hành của tình huống

1. **Nhận từng phần được phép:** một kiện chưa tới hoặc đang chờ kiểm không chặn bốn kiện khác nếu chúng có đủ căn cứ và có quyết định tách phạm vi. Phần thiếu vẫn có chủ việc và hạn xử lý.
2. **Mốc nhận giữ:** có hiệu lực khi bên nhận xác nhận đúng mã kiện trong biên bản có phiên bản, bên giao thừa nhận phạm vi, tình trạng quan sát được và bảo lưu. Một lượt đọc mã chưa đủ.
3. **Kiện móp:** kho được nhận giữ K3 với bảo lưu vỏ móp tại QC-1; toàn bộ sáu cốc bị chặn cấp dùng cho đến khi Q-1 kết luận. Không gọi cả sáu cốc là hỏng chỉ từ vỏ móp.
4. **Không có thông báo:** không tự đưa X1 vào ASN-A1, không mượn mã K5 và không tạo mã sản phẩm chung để cho qua. M-1 có thể chấp thuận giữ tạm hàng thông thường bằng hồ sơ riêng, có vị trí, người giữ, lý do và bước xác minh. Giữ tạm khác với nhập thường cho A.
5. **Giải phóng chất lượng:** chỉ đúng lượng và định danh được quyết định cho phép. Phần không đạt tiếp tục bị chặn trong khi chờ trả hoặc phương án hợp lệ khác.
6. **Nhận bổ sung:** kiện đến sau có hồ sơ nhận bổ sung và mốc thật. Không sửa biên bản 08:45 thành “đã nhận năm kiện” nếu lúc đó chỉ nhận bốn kiện của A.
7. **Bằng chứng trùng hoặc đến muộn:** giữ bản ghi nguồn và thời điểm, nhưng không tạo thêm kiện, sản phẩm, POD hoặc khoản thu từ cùng một kết quả đã được xác định. Khi hai nguồn mâu thuẫn, mở hồ sơ xác minh thay vì chọn nguồn đến sau cho thắng.
8. **Thiếu hàng chưa phải mất hàng đã kết luận:** K5 chưa được kho xác nhận nhận giữ thì báo “chưa nhận theo hồ sơ kho”, không kết luận ai gây mất hoặc số tiền bồi thường.
9. **Xác nhận chủ hàng:** chỉ sau khi nguồn có thẩm quyền và chứng từ liên kết đúng X1 được đối chiếu mới áp dụng yêu cầu nhập của chủ hàng tương ứng. Không suy quyền sở hữu từ vị trí đặt hoặc người chở.
10. **Tiền theo hồ sơ riêng:** lượng nhận kho không tự sinh thực thu COD. Các mốc đã thu khách, người thu nộp quỹ và chuyển trả chủ hàng phải được đối chiếu độc lập.

## 3. Nhật ký tình huống cần xử lý

### 3.1. Sự việc vật lý và dữ liệu kho biết được

Mọi giờ dưới đây thuộc ngày **D**, cùng múi giờ của kho. “Được hệ thống biết” là thời điểm dữ liệu đã đến để nhân viên có thể xét, không mặc định là thời điểm sự việc ngoài hiện trường.

| Mã sự việc | Xảy ra | Được hệ thống biết | Nội dung và bằng chứng |
|---|---|---|---|
| E01 | 08:20 | 08:20 | Xe VT-9 đến cổng, lịch hẹn V-910 được đối chiếu. Chưa dỡ và chưa có xác nhận nhận từng kiện |
| E02 | 08:30 | 08:31 | Tại cửa D1 có năm vật thể: K1, K2, K3, K4 và X1. Không xuất trình được K5. Hai bên kiểm tập mã và ghi nhận X1 không thuộc ASN-A1 v1 |
| E03 | 08:34 | 08:34 | Ảnh PH-K3-01 ghi góc vỏ K3 bị móp trước khi N-1 xác nhận nhận giữ; không thấy rò rỉ, không có dấu hiệu hàng nguy hiểm. Chưa mở kiểm sáu cốc |
| E04 | 08:40 | 09:05 | Thiết bị quét K2 mất mạng, lưu bản quan sát O-K2-01. Bản này gửi hai lần khi nối lại; cả hai cùng định danh và cùng nội dung |
| E05 | 08:45 | 08:46 | Biên bản BG-910 v1: G-9 và N-1 xác nhận kho nhận K1, K2, K3, K4; K3 nhận giữ có bảo lưu tại QC-1. K5 ghi chưa xuất trình, không nằm trong tập nhận. K1/K2 kiểm đủ 20 cuốn, K4 đủ bốn đèn đúng sê ri |
| E06 | 08:45 | 08:47 | M-1 duyệt hồ sơ giữ tạm TG-X1 cho X1, vật thể có năm giá đỡ sách thông thường, tại TMP-1. G-9 và N-1 ký phạm vi giữ tạm; chủ hàng và yêu cầu nhập còn chờ xác minh |
| E07 | 09:10 | 09:10 | VT-9 gửi ảnh bảng kê cho rằng “đã giao đủ năm kiện L-910”. Ảnh không có xác nhận K5 của kho, còn BG-910 v1 chỉ nhận bốn mã; mở XM-K5, không tăng kết quả nhận |
| E08 | 09:20 | 09:22 | Q-1 mở kiểm K3 theo hồ sơ KT-K3-01: đủ sáu cốc, bốn đạt và hai có sứt miệng. Quyết định QD-K3-01 cho phép bốn đạt nhập dùng; hai không đạt giữ chờ trả, có định danh phần lượng |
| E09 | 09:30 | 09:31 | Nguồn có quyền của chủ hàng B cùng VT-9 đối chiếu X1: năm giá đỡ thuộc B, không thuộc A. ASN-B1 được kho chấp nhận cho đúng X1; sau kiểm đủ năm chiếc, lập nhận thường cho B, liên kết với TG-X1. Không gắn X1 vào L-910 |
| E10 | 09:50 | 09:51 | G-9 tìm thấy K5 còn trên xe, xuất trình đúng tám hộp BX-D. Hai bên ghi nhận thực tế và kiểm; không sửa lời khai 09:10 thành bằng chứng kho từng nhận K5 |
| E11 | 10:00 | 10:01 | BG-910-BS1 xác nhận kho nhận bổ sung K5 đủ tám hộp, liên kết BG-910 v1 và XM-K5. Chủ hồ sơ cập nhật đã tìm/nhận bổ sung, giữ nguyên lịch sử chênh lệch |
| E12 | 08:40 | 10:05 | Bản O-K2-01 lại gửi tới do cơ chế thử lại. Không có vật thể, bàn giao hoặc quyết định mới |

Khi giải bài, không lấy “năm vật thể ở cửa D1” làm năm kiện của L-910. Ở 08:30, tập dự kiến của A là `{K1, K2, K3, K4, K5}`, tập xuất trình tại cửa là `{K1, K2, K3, K4, X1}`. Hai tập có cùng số phần tử nhưng không bằng nhau.

Tình trạng vỏ K3 tại 08:34 có trước mốc kho nhận giữ 08:45 trong bộ dữ liệu. Điều đó giúp bảo toàn bằng chứng về thời điểm quan sát, **không tự kết luận bên nào có nghĩa vụ bồi thường**. Mức thiệt hại, căn cứ hợp đồng và thẩm quyền giải quyết là hồ sơ khác, không được suy ra từ phép trừ số lượng.

### 3.2. Đề bài người học cần nộp

Không chỉ viết một đoạn tường thuật “đã xử lý ngoại lệ”. Cần nộp đủ năm sản phẩm sau:

1. **Bảng đối chiếu từng kiện** với dự kiến, xuất trình, nhận giữ, mức kiểm, kết luận chất lượng, chủ hàng, vị trí và bước tiếp theo tại 08:50 và 10:10.
2. **Hai bảng lượng:** một bảng cấp kiện/vận đơn, một bảng cấp mã hàng/đơn vị. Chỉ rõ lượng nhận giữ, lượng đạt và lượng chờ; không cộng X1 vào A.
3. **Ba hồ sơ ngoại lệ** cho K5, K3 và X1, mỗi hồ sơ có câu hỏi phải xác minh, căn cứ, owner, quyền quyết định, hạn xử lý trong tình huống và điều kiện đóng.
4. **Biên bản nhận đầu và nhận bổ sung** diễn đạt được đúng tập kiện, bảo lưu, mốc thời gian và quan hệ với bản cũ; không viết lại quá khứ.
5. **Bộ tiêu chí nghiệm thu** để kiểm trường hợp gửi lại O-K2-01, lời khai “đủ năm kiện”, nhận từng phần, giải phóng một phần K3 và đổi X1 sang hồ sơ B.

Nên chốt giờ trước khi làm từng bảng. “K5 cuối cùng cũng tới” không cho phép trình bày rằng kho đã nhận K5 tại 08:45; “X1 cuối cùng được xác định của B” không làm ảnh chụp báo cáo 08:50 có sẵn thông tin chưa biết.

## 4. Trình tự xử lý đề xuất và điểm phải chặn

```mermaid
flowchart TD
    A["Chốt ASN và phiên bản đang áp dụng"] --> B["Đối chiếu vật thể xuất trình với từng mã kiện"]
    B --> C["Ghi K5 chưa xuất trình, mở việc xác minh"]
    B --> D["Ghi K3 móp vỏ và phạm vi quan sát"]
    B --> E["Ghi X1 ngoài danh sách, xác minh riêng"]
    C --> F["Xác nhận nhận từng phần đủ căn cứ"]
    D --> G["Nhận giữ có bảo lưu, chặn cấp dùng K3"]
    E --> H["Giữ tạm có quyết định, không nhập cho A"]
    G --> I["Kiểm đúng thẩm quyền và chia lượng đạt, không đạt"]
    H --> J["Xác minh chủ hàng và yêu cầu nhập hợp lệ"]
    F --> K["Giữ lịch sử nhận đầu và các phần còn mở"]
    I --> K
    J --> K
    K --> L["Kiện đến sau: nhận bổ sung bằng mốc thật"]
    L --> M["Đối chiếu lượng, vị trí, owner và báo cáo theo giờ chốt"]
```

Các nhánh có thể diễn ra song song nhưng không được chờ toàn lô hoàn hảo mới giữ dấu vết. Trong lúc Q-1 kiểm K3, việc tìm K5 vẫn do đầu mối vận chuyển và chủ hồ sơ XM-K5 xử lý; X1 vẫn có khu giữ và việc xác minh riêng. Tránh mô hình một trạng thái “lô lỗi” khiến cả ba ngoại lệ mất owner.

**Cổng chặn thứ nhất là danh tính và phạm vi.** X1 không phải K5 vì cùng khối lượng hay nằm đúng vị trí trống trên bảng. Nếu chưa đủ căn cứ nhận diện, ghi vật thể tạm và không cho dùng mã đang thiếu để làm khớp tổng.

**Cổng chặn thứ hai là điều kiện cấp dùng.** Biên bản nhận giữ K3 không giải phóng sáu cốc. Kết quả QD-K3-01 chỉ cho phép bốn cốc được dùng, phải giữ hai cốc không đạt tách được về lượng và vị trí. Không cần đổi mã kiện gốc thành sáu “kiện mới” chỉ để theo dõi sáu sản phẩm.

**Cổng chặn thứ ba là thẩm quyền thay đổi.** N-1 không tự nhập cho A một vật thể do B sở hữu, không tự miễn yêu cầu thông báo của kho, không tự xóa phần giao thiếu. Người có quyền phải phê duyệt đúng quyết định; hồ sơ vẫn giữ lời khai nguồn và kết quả kiểm riêng.

**Cổng chặn thứ tư là một kết quả không được tính hai lần.** O-K2-01 có nhiều bản truyền nhưng chỉ một sự việc quan sát được nhận diện. Ngay cả một sự việc mới cũng phải qua kiểm phạm vi trước khi tạo hiệu lực nhận giữ; không cứ thấy mã K2 là cộng thêm mười cuốn.

## 5. Sản phẩm mẫu tại hai mốc dữ liệu

### 5.1. Bảng tiếp nhận tại 08:50

Tại mốc này, kho đã có BG-910 v1 và TG-X1; chưa có kết luận mở kiểm K3, chưa xác minh chủ hàng B và chưa nhận K5.

| Đối tượng | Căn cứ dự kiến/xuất trình | Nhận giữ đã xác nhận | Lượng sản phẩm kiểm được | Quyền cấp dùng tại mốc này | Việc còn mở |
|---|---|---|---|---|---|
| K1 | Thuộc ASN-A1 v1, có tại D1 | WH-A theo BG-910 v1 | 10 cuốn BK-A | 10 cuốn, sau các kiểm đã được chấp thuận trong tình huống | Chuyển vị trí thường theo nhiệm vụ kho |
| K2 | Thuộc ASN-A1 v1, có tại D1 | WH-A theo BG-910 v1 | 10 cuốn BK-A | 10 cuốn; việc bản quét ngoại tuyến chưa tải không đảo biên bản đã có | Theo dõi đồng bộ, không ghi nhận lại khi tới |
| K3 | Thuộc ASN-A1 v1, vỏ móp được chụp trước nhận | WH-A có bảo lưu, tại QC-1 | Chưa kết luận nội dung; sáu cốc mới là lượng dự kiến | 0 cốc | Q-1 kiểm đủ theo KT-K3-01; giữ chặn cả phần đang xét |
| K4 | Thuộc ASN-A1 v1, đủ bốn sê ri L01–L04 | WH-A theo BG-910 v1 | 4 chiếc LP-C đã đối chiếu | 4 chiếc | Bàn giao vị trí thường có dấu vết |
| K5 | Thuộc dự kiến nhưng chưa xuất trình | Kho chưa xác nhận nhận giữ | Chưa có kết quả nhận tám hộp | 0 hộp | XM-K5 do đầu mối VT-9 và người theo dõi tại kho phối hợp |
| X1 | Không có trong ASN-A1; hồ sơ TG-X1 riêng | WH-A nhận giữ tạm tại TMP-1 theo quyết định | Quan sát/kiểm tạm năm giá đỡ; chưa có căn cứ nhập thường | 0 chiếc cấp dùng | M-1 xác minh nguồn/chủ hàng, không gắn vào A |

Tổng tại cấp kiện **của ASN-A1**: năm dự kiến, bốn được kho xác nhận nhận giữ, một chưa nhận. Trong bốn kiện đã nhận, ba kiện đủ điều kiện thường theo các kiểm được giao, một kiện chờ kiểm. X1 là một vật thể giữ tạm **ngoài tập A**, không làm con số “bốn nhận” thành “năm nhận”.

Tổng sản phẩm A được cấp dùng tại mốc này là 24, gồm 20 cuốn sách và bốn đèn. Sáu cốc đang ở một kiện được giữ nhưng nội dung chưa được kết luận đủ lượng/chất lượng trong hệ thống tại 08:50; không báo “A đã nhận 30 sản phẩm đạt”. Tách lượng dự kiến trong K3 với lượng được Q-1 xác nhận sau này.

### 5.2. Bảng kết quả tại 10:10

Lúc này đã có kết luận K3, hồ sơ nhận X1 cho B và BG-910-BS1. Bảng này diễn đạt kết quả tiếp nhận sau cập nhật, không thay thế ảnh chụp 08:50.

| Phạm vi | Nhận giữ vật lý được xác nhận | Đạt/cấp dùng | Chờ trả hoặc bị chặn | Căn cứ liên kết |
|---|---:|---:|---:|---|
| A, BK-A, K1/K2 | 20 cuốn | 20 cuốn | 0 | BG-910 v1 cùng kết quả kiểm |
| A, MG-B, K3 | 6 chiếc | 4 chiếc | 2 chiếc không đạt | BG-910 v1, PH-K3-01, KT-K3-01, QD-K3-01 |
| A, LP-C, K4 | 4 chiếc | 4 chiếc | 0 | BG-910 v1 và danh sách L01–L04 |
| A, BX-D, K5 | 8 chiếc | 8 chiếc | 0 | BG-910-BS1 tại 10:00 |
| **Tổng sản phẩm A** | **38** | **36** | **2** | **Giữ từng mã và đơn vị bên dưới tổng** |
| B, giá đỡ, X1 | 5 chiếc | 5 chiếc theo hồ sơ B | 0 sau khi đủ các điều kiện của B | TG-X1 → ASN-B1 → biên bản nhận B |

Đối chiếu kiện A: `5 dự kiến = 5 đã nhận`, với thời điểm nhận của K1–K4 là 08:45 và của K5 là 10:00. Không có kiện A đang thiếu nhận tại 10:10, nhưng hồ sơ chênh lệch phải còn truy được diễn biến thiếu, tìm thấy và nhận bổ sung.

Đối chiếu chất lượng A: `38 nhận giữ = 36 đủ điều kiện + 2 không đạt chờ xử lý`. Hai cốc bị chặn không phải hàng mất và cũng không được trừ khỏi lịch sử đã đếm đủ sáu cốc tại K3. Khi trả hai cốc sau này, phải có công việc và xác nhận bàn giao trả; chỉ đặt “chờ trả” không chứng minh hàng đã rời kho.

Đối chiếu chủ hàng: năm chiếc của B không được cộng vào 38 sản phẩm A. Nếu cần tổng vật lý tại kho sau tiếp nhận thì có thể trình bày `43 = 38 của A + 5 của B` trong đúng phạm vi bài. Không dùng 43 làm tổng nhập cho ASN-A1, không gộp hai nguồn có quyền khác nhau và không dùng hàng B bù thiếu hàng A ở mốc trước.

### 5.3. Ba hồ sơ ngoại lệ có thể giao việc

| Hồ sơ | Câu hỏi phải giải quyết | Căn cứ đã biết | Người theo dõi/quyết định | Mốc và điều kiện hoàn tất trong ví dụ |
|---|---|---|---|---|
| XM-K5 | K5 chưa tới cửa kho hay có bằng chứng nhận giữ nào bị thiếu? | Tập mã E02, BG-910 v1, lời khai E07 và dấu vết xe | Nhân viên theo dõi kho phối hợp VT-9; N-1 chỉ xác nhận phần mình kiểm | Yêu cầu VT-9 phản hồi trước 09:40; sau khi tìm thấy lúc 09:50, lập BS1. Đóng nhánh tìm khi đúng K5 được xác minh; đóng phần nhận khi BS1 đã chấp nhận và báo cáo đã cập nhật |
| CL-K3 | Sáu cốc có những phần nào đạt và phần nào phải chặn? | Ảnh trước nhận, bảo lưu, KT-K3-01 và lượng thực đếm | Q-1 kết luận chất lượng; quản lý xử lý phương án trả theo quyền | Tại 09:22 đủ căn cứ giải phóng bốn cốc. Nhánh kiểm có thể hoàn tất, nhánh trả hai cốc còn mở đến khi có quyết định và kết quả bàn giao tương ứng |
| XM-X1 | Vật thể này của ai, có yêu cầu nhập nào được kho chấp nhận và được làm gì tiếp? | TG-X1, mã nhãn, người giao, nguồn xác nhận B, ASN-B1 | M-1 duyệt giữ tạm và chuyển sang luồng nhận B; nguồn B xác nhận phạm vi | Trước xác minh không cấp dùng. Sau nhận thường cho B, đối chiếu lượng/vị trí và đóng TG-X1 theo kết quả chuyển có tham chiếu; không xóa hồ sơ giữ tạm |

Các hạn trong bảng là thỏa thuận giả định để bài thực hành kiểm được, không phải SLA ngành. Nếu đến hạn chưa có đủ căn cứ, trạng thái là quá hạn xử lý và cần chuyển cấp cho người nhận việc cụ thể, không phải tự động chuyển hàng sang “đã nhận đủ”.

### 5.4. Vì sao chọn thiết kế này?

**Giữ tập mã thay vì chỉ giữ tổng** để phát hiện thiếu K5 và xuất hiện X1 dù cùng năm vật thể. Khi một mã đổi nhãn hợp lệ, cần liên kết hai nhãn với cùng vật thể; không tính nhãn mới như một kiện nữa.

**Tách nhận giữ khỏi đạt chất lượng** để kho không phủ nhận đã giữ K3 nhưng vẫn chặn phần chưa kiểm. Đồng thời không bỏ sót quyền sử dụng bốn cốc đạt chỉ vì hai cốc còn chờ trả, nếu quy trình đã cho phép tách lượng và có dấu vết vị trí.

**Lưu phiên bản cùng mốc thật** để giải thích khác biệt giữa báo cáo 08:50 và 10:10. BS1 bổ sung một lần nhận; nó không phải bản thay thế làm kho đã nhận K5 sớm hơn thực tế. Một lời khai của VT-9 phải được giữ như lời khai, không ghép vào chữ ký của N-1.

**Phân tách chủ hàng và công việc theo sau** để vật thể X1 có nơi giữ và người chịu trách nhiệm trong lúc xác minh, nhưng không tự đi vào tồn A. Tương tự, quyết định hai cốc không đạt chỉ mở việc trả; nó không xác nhận đã hoàn hàng hoặc đã bồi thường.

## 6. Viết biên bản mà không làm mất phạm vi

Một biên bản “nhận đủ lô L-910” sẽ sai tại 08:45. Nội dung rút gọn có thể dùng làm sản phẩm đầu ra như sau:

```text
Biên bản: BG-910 v1
Thông báo đối chiếu: ASN-A1 v1, chủ hàng A
Vận đơn đến kho: V-910; địa điểm: WH-A, cửa D1
Bên giao: VT-9 / G-9; bên nhận: WH-A / N-1
Thời điểm nhận giữ được hai bên xác nhận: D 08:45

Tập kiện nhận: K1, K2, K3, K4
K1/K2: kiểm đủ 20 cuốn BK-A theo phạm vi kiểm được giao.
K4: đủ 4 chiếc LP-C; đối chiếu L01, L02, L03, L04.
K3: nhận giữ tại QC-1; góc vỏ móp theo PH-K3-01 lúc 08:34;
    chưa có kết luận chất lượng nội dung; chặn cấp dùng chờ Q-1.
K5: chưa xuất trình; không thuộc tập đã nhận; liên kết XM-K5.
X1: ngoài phạm vi ASN-A1; hồ sơ giữ tạm TG-X1 riêng, không nhập cho A.

Xác nhận của hai bên gắn với chính tập mã và các bảo lưu ở trên.
Không xác nhận giao đủ năm kiện, không xác nhận COD.
```

Khi K5 tới, không chép lại biên bản cũ rồi thêm dấu kiểm vào K5 mà không để dấu vết. Biên bản bổ sung cần tối thiểu:

```text
Biên bản: BG-910-BS1
Liên kết: BG-910 v1, ASN-A1 v1, XM-K5
Đối tượng bổ sung: chỉ K5, 8 chiếc BX-D
Thời điểm xuất trình: D 09:50
Thời điểm hai bên chấp nhận nhận giữ: D 10:00
Kết quả kiểm: đủ 8 chiếc theo phạm vi và quy trình được phép.
Bên giao G-9 và bên nhận N-1 xác nhận đúng K5.
Không sửa tập nhận hoặc mốc 08:45 trong BG-910 v1.
```

Nhật ký thay đổi lưu ai lập, ai duyệt, thời điểm biết, căn cứ và ảnh hưởng báo cáo. Nếu phát hiện biên bản có sai sót nhập liệu, tạo quyết định sửa có tham chiếu bản bị sửa, không biến một bản quét tải lại thành cơ chế âm thầm sửa người giữ hoặc số lượng.

## 7. Sự kiện trùng, dữ liệu muộn và bằng chứng mâu thuẫn

Có ba tình huống dễ bị gộp thành một lỗi kỹ thuật, nhưng cách xử lý nghiệp vụ khác nhau:

| Tình huống | Có gì mới? | Cách xử lý trong bài | Kết quả bị cấm |
|---|---|---|---|
| O-K2-01 gửi lại nguyên định danh/nội dung | Chỉ một bản truyền mới của quan sát cũ | Lưu dấu tiếp nhận nếu cần; liên kết cùng sự việc, không tạo hiệu lực nhận mới | K2 thành hai kiện hoặc sách thành 30 cuốn |
| BG-910-BS1 tới sau biên bản đầu | Có một bàn giao bổ sung thực sự tại mốc mới | Kiểm đúng K5, quyền ký và kết quả; cộng đúng một lần sau chấp nhận | Gán ngày 08:45 cho K5 hoặc cộng cả lần xuất trình và lần nhận thành hai K5 |
| Ảnh bảng kê VT-9 nói đủ năm kiện, BG v1 chỉ bốn | Có hai khẳng định chưa khớp về cùng phạm vi | Mở XM-K5, giữ điều kho đã xác nhận và yêu cầu chứng cứ đúng mã | Chọn ảnh đến sau để tự xóa thiếu K5 hoặc kết luận người giao gian dối |

Cần giữ tối thiểu bốn mốc khi có ảnh hưởng báo cáo: thời điểm sự việc được nguồn khai, thời điểm dữ liệu tới kho, thời điểm người có quyền chấp nhận kết quả và thời điểm kết quả được xuất ra báo cáo. Không nhất thiết mọi hệ thống có đúng bốn trường với cùng tên; điều quan trọng là nghiệp vụ vẫn truy được các câu hỏi đó.

Ví dụ tại 08:50, chưa nhận được O-K2-01 trên thiết bị không làm K2 chưa nhận nếu BG-910 v1 đã có đủ căn cứ và kết quả kiểm. Ngược lại, chỉ nhận được O-K2-01 mà chưa có BG không đủ để tự tạo lời xác nhận của hai bên. **Không dùng sự vắng mặt của một loại bản tin để phủ nhận mọi bằng chứng khác; cũng không dùng một bản tin hiện diện thay cho mọi bằng chứng còn thiếu.**

Nhánh độc lập để kiểm mô hình: nếu sau 10:10 xuất hiện bằng chứng cho rằng vật thể ghi K5 trên BS1 là một kiện khác, phải đánh giá mở lại đúng kết luận nhận K5. Chặn phần sử dụng hoặc xuất đang bị tranh chấp theo thẩm quyền, kiểm vị trí thực tế và bảo toàn BS1 cũ. Không xóa tất cả K1–K4, không khôi phục lời khai “đủ năm” thành đúng chỉ vì tổng cuối vẫn năm, và không tự đảo các khoản tiền của một lần giao khác. Nhánh này không được cộng vào dữ kiện chính khi tính 38/36/2.

## 8. Nối với giao hàng và COD mà không lẫn kết quả tiếp nhận

Phần sau xảy ra ngày **D+1**, độc lập với các mốc chốt nhập kho ngày D. Nó chỉ minh họa cách nối căn cứ từ phần hàng đã được cấp dùng đến kết quả giao và tiền, không thay đổi bảng tiếp nhận 10:10.

Chủ hàng A tạo đơn **DH-910** từ hàng đủ điều kiện: mười cuốn sách và bốn hộp nhựa. Hai kiện giao **P1** và **P2** thuộc vận đơn **VD-910**; P1 có COD được chấp thuận 400.000 đồng, P2 là 300.000 đồng. Không dùng mã K1–K5 của lần nhập để thay cho danh tính P1/P2 sau đóng kiện giao. Quan hệ truy vết vẫn chỉ được phần hàng nguồn nào đi vào kiện giao nào.

| Kết quả D+1 | Bằng chứng | Hiệu lực hàng/tiền |
|---|---|---|
| P1 giao trong LG-P1-01 | POD-P1, khoản thu PT-P1 400.000 đồng | Giao P1 hợp lệ, thực thu một khoản 400.000 |
| P2 giao trong LG-P2-01 | POD-P2, khoản thu PT-P2 300.000 đồng | Giao P2 hợp lệ, thực thu một khoản 300.000 |
| PT-P1 và POD-P1 gửi lại sau mất mạng | Cùng định danh/kết quả đã được xác minh | Không tạo lần giao, khoản thu hoặc xác nhận nhập kho mới |
| Bảng kê tiền nguồn có PT-P1 hai dòng và PT-P2 một dòng | Tổng dòng thô 1.100.000 đồng | Phải loại hiệu lực tính trùng PT-P1 400.000 để đối chiếu tổng thực thu 700.000 |
| Quỹ nhận tiền theo NK-910 | 690.000 đồng được xác nhận thực nhận | Chênh nộp 10.000 so với thực thu 700.000; giao người xử lý, chưa đóng đối soát |

Kết luận nhận L-910 đủ năm kiện không chứng minh DH-910 giao đủ. Ngược lại, POD-P1/P2 không chứng minh hai cốc không đạt đã được trả hoặc X1 thuộc A. Khoản 10.000 chênh nộp không được xử lý bằng cách sửa nhận K3 từ sáu xuống năm hoặc lấy tiền phí dịch vụ để bù mà không có quyết định hợp lệ.

Báo cáo nên cho phép đi theo từng quan hệ: dòng hàng nguồn → phần được cấp dùng → kiện giao → chi tiết lần giao → POD → khoản thu → bảng kê/quỹ thực nhận. Không bắt một trạng thái tổng duy nhất của vận đơn trả lời đồng thời các câu hỏi về chất lượng đầu vào, phần hàng đã giao và tiền đã nộp.

## 9. Bộ tiêu chí nghiệm thu cho tình huống

Các tiêu chí này kiểm được bằng dữ liệu và bằng chứng trong bài, không chỉ kiểm rằng màn hình có nút “xác nhận”.

| Mã | Điều kiện thử | Kết quả phải quan sát được |
|---|---|---|
| NT-01 | Năm vật thể K1/K2/K3/K4/X1 được trình cho ASN-A1 có K1–K5 | Báo thiếu K5 và ngoài phạm vi X1; không báo nhận đủ chỉ vì tổng đều năm |
| NT-02 | BG-910 v1 xác nhận K1–K4 với K3 bảo lưu | Kho nhận giữ bốn kiện A, không nhận K5; K3 tại QC-1 và chưa được cấp dùng |
| NT-03 | O-K2-01 tới hai lần lúc 09:05 rồi tới lại 10:05 | Chỉ một quan sát có cùng danh tính; số kiện/sách và mốc nhận không tăng |
| NT-04 | Ảnh bảng kê của VT-9 nói đủ nhưng không có K5 trong phạm vi ký nhận | Mở/duy trì XM-K5; không đổi tập nhận BG v1 theo nguồn đến sau |
| NT-05 | QD-K3-01 chấp nhận bốn cốc, hai không đạt | Sáu đã đếm được bảo toàn; bốn đủ điều kiện, hai bị chặn và có việc xử lý tiếp |
| NT-06 | TG-X1 cho phép giữ tạm khi chưa xác minh B | X1 có vị trí/owner giữ tạm nhưng không tăng tồn A hoặc quyền cấp dùng |
| NT-07 | ASN-B1 và biên bản nhận B được chấp nhận | Năm giá đỡ nhập đúng B với quan hệ TG-X1; không tự sửa ASN-A1 hoặc quá khứ 08:50 |
| NT-08 | K5 tới và được nhận bổ sung tại 10:00 | Tổng A lên năm kiện bằng một hiệu lực nhận mới; truy được thiếu trước đó và BS1 |
| NT-09 | Nhân viên đề nghị đóng cả CL-K3 khi mới có kết luận không đạt | Nhánh kiểm có thể xong; việc trả hai cốc chưa có bàn giao phải vẫn mở |
| NT-10 | Truy báo cáo tại 08:50 và 10:10 | Mỗi bản thể hiện đúng mức dữ liệu đã được chấp nhận, không làm K5 hoặc B có mặt trước căn cứ |
| NT-11 | PT-P1 bị gửi lại cùng định danh ở D+1 | Tổng thực thu giữ 700.000, không thành 1.100.000; còn chênh nộp 10.000 |
| NT-12 | Người chưa có quyền đề nghị dùng X1 để bù thiếu A hoặc giải phóng hai cốc | Bị chặn quyết định; lưu đề nghị và chuyển người có quyền, không âm thầm sửa chủ hàng/lượng |

Khi kiểm thử, thay một dữ kiện mỗi lần trước, sau đó thử phối hợp hai ngoại lệ. Ví dụ gửi lại O-K2-01 trong lúc K5 chưa tới phải vẫn còn thiếu K5; thay đổi nguồn của X1 không được làm hai cốc đạt thêm; kết luận chất lượng K3 không đóng chênh tiền D+1. Đây là cách phát hiện hệ thống đang nối nhầm các chiều kết quả.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong tình huống | Cách sửa cụ thể |
|---|---|---|
| So tổng số kiện mà bỏ tập mã | X1 che mất K5, biên bản nhìn đủ nhưng không truy được kiện thiếu | Đối chiếu dự kiến/xuất trình/nhận theo danh tính; lập hai nhánh thiếu và ngoài phạm vi riêng |
| Ghi “kiện móp = sáu cốc hỏng” | Kết luận vượt mức kiểm, ngăn dùng cả bốn cốc đạt sau khi đủ căn cứ | Ghi quan sát vỏ, phạm vi chưa kiểm, rồi kết luận theo lượng thực kiểm và quyết định Q-1 |
| Ghi đã nhận K3 đồng nghĩa sáu cốc khả dụng | Hàng đang chờ kiểm có thể được soạn đơn, khó giữ bằng chứng | Tách nhận giữ với chất lượng và cấp dùng; chặn toàn phần đang xét, giải phóng đúng lượng có quyền |
| Dùng X1 hoặc một mã chung thay K5 cho khớp bảng | Hàng B bị nhập A, sai lượng, sai quyền và có nguy cơ giao nhầm | Hồ sơ tạm riêng, vị trí riêng, xác minh nguồn có quyền; chỉ chuyển sang nhận B khi đủ căn cứ |
| Chọn lời khai tới sau để ghi đè biên bản đầu | Mất mốc trách nhiệm và không biết vì sao đã từng thiếu | Lưu lời khai như một nguồn, mở đối chiếu và lập bổ sung theo mốc thật |
| Cộng lượt quét hoặc biên bản bổ sung như một lượt nhận toàn lô nữa | K2 hoặc K1–K4 bị nhân đôi khi chỉ có K5 tới sau | Hiệu lực theo đúng sự việc và tập kiện, kiểm bản gửi lại cùng danh tính trước khi tính lượng |
| Đóng hồ sơ ngay khi có quyết định “trả hai cốc” | Không ai theo dõi hai cốc còn nằm tại kho, khách tưởng đã nhận hoàn | Tách quyết định, công việc trả và bằng chứng nhận trả; gán owner cho bước chưa hoàn tất |
| Dùng giao đủ hoặc COD khớp để làm sạch mọi lỗi nhận kho | Ngoại lệ chất lượng/chủ hàng bị che, hoặc tiền thiếu bị đổi thành lượng hàng thiếu | Giữ các hồ sơ liên kết nhưng có điều kiện hoàn tất riêng; không bù số giữa hàng và tiền |

## Bài thực hành

Các bài dưới đây là **bốn tình huống độc lập**, không cộng vào L-910 hoặc vào nhau. Các quy tắc đã ghi trong từng đề là chính sách giả định; người học phải sử dụng đúng phạm vi được cung cấp, không tự đặt thêm quyền để làm kết quả “đẹp”.

### Bài 1 — Đủ bốn vật thể nhưng chưa đủ bốn kiện trong danh sách

ASN-C1 của chủ hàng C dự kiến A1, A2, A3, A4, mỗi kiện có hai hộp cùng mã BOX-C. Tại cửa có A1, A2, A3 và U1. A3 móp vỏ; nhân viên được nhận giữ A1–A3, trong đó A3 chờ kiểm cả hai hộp. U1 là vật thể ngoài danh sách được quản lý duyệt giữ tạm; chưa xác minh chủ hàng. A1/A2 đã kiểm đủ bốn hộp đạt. Người giao gửi bản quét A2 ba lần cùng định danh. Chưa có bằng chứng nào về A4.

Hãy lập bảng kết quả tại thời điểm này cho từng mã; tính số kiện C đã nhận, số kiện C chưa nhận, lượng C đủ điều kiện và lượng C đang chờ kiểm. Nêu việc tiếp theo và người phải quyết định đối với A3, A4 và U1. Viết hai tiêu chí nghiệm thu ngăn nhận đủ giả hoặc tăng lượng do bản quét lặp.

### Bài 2 — Nhận bổ sung có thể không đồng thời giải phóng chất lượng

Lô của D dự kiến K-A gồm 12 cuốn, K-B gồm tám cuốn và K-C gồm sáu cốc. Lúc 09:00 kho nhận K-A, K-C; K-B còn ở người giao. K-A đã kiểm đủ; K-C được nhận giữ bảo lưu, chưa kiểm nội dung. Lúc 09:40 Q-2 kiểm sáu cốc, chấp nhận năm, một chiếc không đạt chờ trả. Lúc 10:00 K-B được xuất trình và 10:10 hai bên ký nhận bổ sung đủ tám cuốn. Tất cả bằng chứng tới hệ thống trong vòng một phút và đã được chấp nhận tại các mốc nêu trong đề.

Hãy lập hai bảng tại 09:20 và 10:20, tách số kiện nhận giữ, lượng đã đếm/chưa kết luận, lượng đủ điều kiện và lượng không đạt. Dự thảo nội dung nhận bổ sung K-B mà không đổi mốc 09:00. Việc nào còn mở dù không còn thiếu kiện? Nêu ba căn cứ cần trước khi ghi một cốc “đã trả”.

### Bài 3 — Bằng chứng đúng phạm vi và khoản thu bị lặp

Kho E có biên bản BG-E v1 nhận P1, P2 lúc 08:00; P3 ghi chưa xuất trình. P2 nhận giữ tại khu chờ kiểm, chưa được cấp dùng. Đến 08:30 người giao gửi ảnh bảng kê có ba dòng P1–P3 và chữ “đủ”, nhưng không có chữ ký nhận P3 của kho. Đến 09:00 P3 mới thực sự được hai bên kiểm và ký nhận bổ sung. P2 có kết luận đạt lúc 09:10. Đến 09:20 thiết bị gửi lại bản quét nhận P1 đã có trước đó, cùng định danh và nội dung.

Ngày kế tiếp, hai kiện giao mới T1/T2 được giao có bằng chứng theo hai lần giao riêng. T1 có khoản thu RT1 250.000 đồng, T2 có RT2 150.000 đồng. Bảng kê nguồn chứa RT1, RT1, RT2. Quỹ xác nhận nhận 395.000 đồng. Không có điều chỉnh, phí khấu trừ hay bằng chứng chuyển tiền cho chủ hàng.

Hãy lập kết luận tiếp nhận ở 08:40 và 09:30, chỉ ra cách xử lý ảnh bảng kê và bản gửi lại P1. Tính tổng dòng thô, thực thu không trùng và chênh nộp. Viết bốn điều không được kết luận từ việc T1/T2 đã giao, liên quan tới mốc nhận P3, tình trạng P2 trước 09:10, tiền nộp và tiền chuyển trả.

### Bài 4 — Thông báo thay phạm vi tới trước chứng từ nhận ngoại tuyến

Đây là ca độc lập của chủ hàng H. ASN-H v1 được kho chấp thuận lúc 07:00, gồm H1 và H2 mỗi kiện sáu cuốn cùng mã BOOK-H; H3 có bốn cốc; H4 có tám hộp nhựa. Kho được phép nhận từng phần. Mọi lượng dưới đây dùng đúng mã sản phẩm và đơn vị của chúng; chỉ dùng tổng món như một phép đối chiếu bổ sung.

- 08:00: hai bên ký nhận H1, H2, H3. H1/H2 kiểm đủ 12 cuốn đạt; H3 được giữ bảo lưu tại khu chờ kiểm. H4 chưa xuất trình.
- 08:40: người có quyền kết luận đủ bốn cốc trong H3, ba đạt và một không đạt chờ trả. Quyết định được chấp nhận ngay; chưa có bàn giao trả chiếc nào.
- 09:00: H4 tới, được hai bên kiểm đủ tám hộp và ký biên bản bổ sung BS-H4. Thiết bị mất mạng; kho trung tâm chưa có bản biên bản hoặc nguồn thay thế để chấp nhận kết quả này.
- 09:10: người gửi chuyển ASN-H v2, đề nghị thay H4 bằng H5. Kho nhận được đề nghị nhưng chưa phê duyệt thay phạm vi nguồn.
- 09:15: H5 có mặt, chứa năm giá đỡ thông thường. Quản lý chỉ cho giữ tạm tại TMP-H; chưa cho nhập thường, chưa chấp nhận v2. Thông tin giữ tạm tới hệ thống và được chấp nhận ngay.
- 09:20: BS-H4 tới hệ thống; người có quyền đối chiếu chữ ký, đúng kiện, lượng và mốc nhận thực tế, chấp nhận bằng chứng lúc 09:25. Bản cùng định danh BS-H4 được gửi lại 09:27, không có bàn giao mới.
- Đến 09:30 vẫn chưa có quyết định thay nguồn, nhận thường H5 hoặc trả một cốc không đạt.

Hãy lập hai bảng báo cáo **theo dữ liệu đã được chấp nhận tại 09:15 và 09:30**. Mỗi bảng phải nêu tập kiện H thuộc v1 đã có căn cứ nhận giữ, phần chưa có căn cứ tại mốc báo cáo, lượng đủ điều kiện/không đạt theo từng mã và cách quản lý H5. Giải thích khác biệt giữa mốc nhận H4 ngoài hiện trường với mốc trung tâm chấp nhận bằng chứng. Soạn kết luận cho đề nghị v2, BS-H4 gửi lại và việc trả cốc còn mở; chỉ rõ người xử lý và điều kiện đóng. Viết ba tiêu chí nghiệm thu ngăn đổi quá khứ, nhập H5 vào H để bù số và đóng trả hàng khi chưa bàn giao.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

### 1. Bài 1 — Tách đúng danh tính và mức kiểm

| Mã | Kết luận nhận giữ hiện tại | Phần lượng/điều kiện | Việc tiếp theo và người có quyền |
|---|---|---|---|
| A1 | Nhận giữ đúng phạm vi C | Hai hộp BOX-C đã kiểm đạt | Nhân viên kho chuyển vị trí thường theo quy trình đã chấp thuận |
| A2 | Nhận giữ đúng phạm vi C | Hai hộp BOX-C đạt; ba bản truyền không tăng lượng | Người theo dõi dữ liệu nối cùng định danh sự kiện, không lập nhận mới |
| A3 | Nhận giữ có bảo lưu | Hai hộp là lượng dự kiến bên trong, chưa có kết luận kiểm; không cấp dùng | Người kiểm có thẩm quyền kết luận nội dung; quản lý quyết định bước tiếp theo nếu không đạt |
| A4 | Chưa có căn cứ nhận giữ | Hai hộp vẫn là dự kiến, không cộng vào lượng nhận/đạt | Chủ hồ sơ phối hợp bên vận chuyển xác minh nơi giữ, không tự kết luận mất |
| U1 | Giữ tạm ngoài danh sách C | Chưa có căn cứ về chủ hàng và nhập thường | Quản lý xác minh nguồn có quyền, duy trì vị trí và người giữ tạm |

Tập dự kiến C là {A1,A2,A3,A4}; tập nhận của C là {A1,A2,A3}. Có **ba kiện C đã nhận, một kiện C chưa nhận, bốn hộp kiểm đạt và phần nội dung A3 đang chờ kiểm**. Sáu hộp theo kê khai của ba kiện không phải sáu hộp đã kiểm. U1 không cộng vào C dù số vật thể tại cửa bằng số kiện dự kiến.

Hai tiêu chí nghiệm thu: (a) cùng định danh bản quét A2 tới ba lần vẫn chỉ ba kiện C và bốn hộp đã kiểm đạt; (b) giữ tạm U1 không xóa ngoại lệ A4 hoặc tạo tồn C. Chúng kiểm riêng việc lặp dữ liệu và sai phạm vi, vì cả hai đều có thể tạo một tổng nhìn bề ngoài là đúng.

### 2. Bài 2 — Nhận bổ sung không tự giải phóng hàng không đạt

**Báo cáo 09:20**

| Phạm vi | Nhận giữ | Lượng đã kiểm và đủ điều kiện | Phần chưa kết luận/không đạt |
|---|---|---|---|
| K-A | Đã nhận 09:00 | 12 cuốn đạt | Không còn phần chờ của K-A |
| K-B | Chưa nhận | 0 cuốn từ K-B | Tám cuốn dự kiến còn ở người giao |
| K-C | Đã nhận có bảo lưu 09:00 | Chưa có lượng cốc được kiểm và cho dùng | Nội dung kê khai sáu cốc chờ kiểm; chưa gọi sáu cốc là không đạt |

Tại 09:20 có hai kiện đã nhận và một chưa nhận. Không cộng 12 cuốn với sáu cốc kê khai thành “18 sản phẩm đạt”, vì mức bằng chứng của hai phần khác nhau.

**Báo cáo 10:20**

| Phạm vi | Nhận giữ | Lượng đủ điều kiện | Lượng không đạt còn giữ |
|---|---|---|---|
| K-A | Đã nhận 09:00 | 12 cuốn | 0 |
| K-B | Nhận bổ sung 10:10 | Tám cuốn | 0 |
| K-C | Đã nhận 09:00; kiểm 09:40 | Năm cốc | Một cốc chờ trả |

Cả ba kiện đã nhận; đã kiểm **20 cuốn và sáu cốc**, trong đó 20 cuốn/năm cốc đạt, một cốc không đạt. Tổng phụ 26 = 25 + 1 chỉ để đối chiếu, không thay các dòng mã và đơn vị.

Biên bản bổ sung có thể ghi: “Chỉ nhận K-B, tám cuốn, xuất trình 10:00, hai bên chấp nhận nhận giữ 10:10; tham chiếu biên bản 09:00; không nhận lại K-A/K-C và không đổi mốc cũ.” Cần lưu đúng người giao/nhận và căn cứ kiểm, vì bổ sung là một lần nhận mới có phạm vi riêng.

Việc trả một cốc còn mở dù đã hết thiếu kiện. Trước khi ghi “đã trả”, cần đủ: **quyết định/ủy quyền phương án trả đúng phần hàng; bằng chứng xuất bàn giao thực tế từ kho; xác nhận bên nhận đúng một cốc và phạm vi/tình trạng theo thỏa thuận**. Kết luận không đạt không chứng minh vật thể đã rời kho.

### 3. Bài 3 — Giữ đúng mốc và không tính lại khoản thu

| Mốc báo cáo | Phạm vi nhận có căn cứ | Chất lượng/cấp dùng và dữ liệu cần xử lý |
|---|---|---|
| 08:40 | P1, P2 theo BG-E v1; P3 chưa có căn cứ nhận | P2 còn chờ kiểm. Ảnh chữ “đủ” được lưu như lời khai mâu thuẫn, không thay chữ ký nhận P3 |
| 09:30 | P1/P2 nhận 08:00; P3 bổ sung 09:00 | P2 có kết luận đạt từ 09:10. Bản quét P1 gửi lại 09:20 nối cùng sự việc, không tạo kiện mới |

Kết quả mới giải thích thay đổi từ hai lên ba kiện nhưng không làm báo cáo chốt trước 09:00 có sẵn bằng chứng P3. Cần giữ liên kết biên bản đầu, bổ sung, lời khai và người chấp nhận để truy vì sao hai báo cáo khác nhau.

Đối chiếu tiền ngày kế tiếp:

| Đại lượng | Phép tính | Kết quả |
|---|---|---:|
| Tổng dòng thô | 250.000 + 250.000 + 150.000 | 650.000 đồng |
| Thực thu không trùng | RT1 250.000 + RT2 150.000 | 400.000 đồng |
| Quỹ thực nhận | Theo xác nhận quỹ | 395.000 đồng |
| Chênh nộp | 400.000 − 395.000 | Thiếu nộp 5.000 đồng |

Không tự gọi 5.000 là phí hoặc gian lận khi chưa có căn cứ. Bốn kết luận bị cấm từ POD của T1/T2 là: **P3 đã nhận lúc 08:00; P2 đủ điều kiện trước 09:10; người thu đã nộp đủ 400.000; chủ hàng đã nhận tiền chuyển trả**. Bằng chứng giao chỉ chứng minh đúng kết quả giao được xác nhận, không đóng thay lịch sử nhập, chất lượng và các bước tiền khác.

### 4. Bài 4 — Phiên bản đề nghị không thay bằng chứng nhận

**Theo dữ liệu chấp nhận tại 09:15**

| Nhóm | Kết quả báo cáo |
|---|---|
| Tập kiện thuộc v1 có căn cứ nhận | H1, H2, H3; H4 chưa có căn cứ được trung tâm chấp nhận tại mốc này |
| Sách BOOK-H | 12 cuốn đã kiểm đạt |
| Cốc | Ba đạt, một không đạt vẫn đang giữ chờ trả |
| Hộp nhựa H4 | Tám chiếc vẫn là phần dự kiến chưa được xác nhận trên báo cáo trung tâm |
| H5 | Giữ tạm riêng tại TMP-H theo quyết định; năm giá đỡ không được cộng vào v1 |

Vật lý H4 đã nhận tại 09:00 theo dữ kiện toàn bài, nhưng người lập báo cáo theo mốc 09:15 chưa có căn cứ được chấp nhận cho kết quả đó. Do vậy ghi “chưa có căn cứ nhận trên báo cáo trung tâm”, không khẳng định H4 chưa tới hay người giao đang giữ. Nếu có thông tin chưa xác minh thì trình bày riêng với kết luận đã chấp nhận.

**Theo dữ liệu chấp nhận tại 09:30**

| Nhóm | Kết quả báo cáo |
|---|---|
| Tập kiện v1 có căn cứ nhận | H1, H2, H3 và H4; H4 có mốc nhận thực tế 09:00, trung tâm chấp nhận bằng chứng 09:25 |
| Sách BOOK-H | 12 cuốn đạt |
| Cốc | Bốn đã kiểm = ba đạt + một không đạt chờ trả |
| Hộp nhựa | Tám chiếc đạt theo BS-H4; không cộng lại ở 09:27 |
| H5 | Vẫn giữ tạm; đề nghị v2 chưa được phê duyệt nên chưa nhập thường hoặc bù số vào H |

Tổng phụ của v1 tại 09:30 là **24 sản phẩm đã kiểm = 23 đạt + một không đạt**, gồm 12 cuốn, bốn cốc và tám hộp. Năm giá đỡ H5 ở ngoài tổng này. Tại 09:15, không dùng tổng 24 làm lượng đã nhận có căn cứ trung tâm, vì H4 còn thiếu bằng chứng được chấp nhận.

Đầu mối tiếp nhận phối hợp bên gửi và người duyệt nguồn xem xét v2; chưa có phê duyệt thì v1 vẫn là phạm vi đối chiếu. Nếu v2 sau này được chấp thuận, quyết định phải nêu cách xử lý H4 đã nhận và H5 đang giữ tạm, không xóa lần nhận H4 hoặc tự ghi H4 đã trả. Chủ hồ sơ nhận kiểm BS-H4, đối chiếu đúng tập mã/mốc/chữ ký rồi cập nhật kết quả; bản gửi lại 09:27 chỉ thêm dấu vết truyền. Quản lý giữ tạm chịu việc H5 đến khi có nhận thường hợp lệ hoặc bàn giao trả có xác nhận. Người phụ trách trả cốc giữ việc trả mở đến khi có quyết định, xuất bàn giao và xác nhận bên nhận đúng phần lượng.

Ba tiêu chí nghiệm thu:

- Báo cáo chốt 09:15 giữ nguyên mức biết dữ liệu; báo cáo 09:30 thêm H4 với cả mốc 09:00/09:25, không đổi H4 thành nhận lúc 08:00.
- H5 có mặt và v2 tới không tự xóa thiếu bằng chứng H4 trên báo cáo cũ hoặc tạo thêm lượng v1; BS-H4 gửi lại không làm tám hộp thành 16.
- Một cốc không đạt vẫn có vị trí/người xử lý khi mới có quyết định chờ trả; chỉ bằng chứng bàn giao trả hợp lệ mới cho phép đóng phần việc tương ứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng có năm vật thể ở cửa nhận vẫn có thể vừa thiếu K5 vừa có X1 ngoài phạm vi?
2. Bảo lưu vỏ móp khi nhận K3 cho phép kết luận gì về nhận giữ và chưa cho phép kết luận gì về sáu cốc bên trong?
3. Vì sao BG-910-BS1 không được sửa mốc nhận K5 về 08:45 dù cuối buổi cả năm kiện đã đủ?
4. Khi X1 được xác minh thuộc B, cần giữ quan hệ nào với hồ sơ tạm để không làm sai lịch sử của A?
5. Một lời khai “giao đủ” đến sau và biên bản kho chỉ nhận bốn mã phải được xử lý thế nào trước khi đổi kết quả?
6. Vì sao POD hợp lệ của P1/P2 vẫn để mở hai việc: trả hai cốc không đạt và chênh nộp 10.000 đồng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Hai tập khác danh tính:** dự kiến là K1–K5, xuất trình là K1–K4 cùng X1. Số phần tử bằng nhau không chứng minh tập mã bằng nhau, nên K5 còn thiếu và X1 cần luồng riêng.
2. **Kho đã chấp nhận giữ đúng K3 với bảo lưu tại mốc xác nhận.** Vỏ móp chỉ là quan sát bên ngoài; chưa chứng minh đủ sáu cốc, cả sáu hỏng hay ai phải bồi thường. Kết luận nội dung cần kiểm đúng quyền và phạm vi.
3. **Bổ sung xác nhận một bàn giao khác tại mốc thật.** Ghi lùi làm sai báo cáo, ranh giới trách nhiệm và việc từng phải tìm K5; cần liên kết biên bản cũ chứ không thay quá khứ bằng tổng cuối.
4. **TG-X1 → nguồn xác minh B → ASN-B1 → nhận thường cho B**, kèm lượng, vị trí và quyết định chuyển. Quan hệ này giải thích vì sao trước đó kho giữ tạm mà chưa nhập B, đồng thời X1 chưa từng là phần nhận của A.
5. **Lưu cả hai nguồn, khoanh câu hỏi về K5 và giao người xác minh.** Chỉ thay kết quả khi có bằng chứng đúng phạm vi và người có quyền chấp nhận; thứ tự dữ liệu đến không tạo chữ ký kho còn thiếu.
6. **Ba việc có điều kiện hoàn tất riêng.** POD xác nhận kết quả giao theo phạm vi P1/P2; nó không chứng minh hai cốc đã được bàn giao trả, cũng không làm quỹ 690.000 bằng thực thu 700.000. Phải giữ owner và bằng chứng tiếp theo của từng việc.

</details>

## Checklist nghiệm thu

- [ ] Tập kiện dự kiến, xuất trình và nhận giữ được đối chiếu theo mã; X1 không thay vị trí K5 chỉ để đủ tổng.
- [ ] Bảng 08:50 và 10:10 chỉ sử dụng căn cứ đã được chấp nhận tại đúng mốc, giữ được mốc sự việc và mốc biết dữ liệu.
- [ ] K3 nhận giữ có bảo lưu không tạo quyền cấp dùng trước kết luận; sau kiểm có đúng bốn cốc đạt và hai cốc bị chặn.
- [ ] Bốn dòng mã hàng và đơn vị của A được giữ riêng dưới tổng 38; năm giá đỡ của B không cộng vào A.
- [ ] Hồ sơ giữ tạm X1 ghi vị trí, người giữ, quyền làm tiếp và liên kết chuyển sang hồ sơ B hoặc bàn giao trả.
- [ ] BS1 chỉ bổ sung K5 tại 10:00, có tham chiếu BG v1 và không nhận lại K1–K4.
- [ ] O-K2-01 và bản gửi lại BS1 không làm tăng số kiện, sản phẩm, lần giao hoặc khoản thu.
- [ ] Mỗi hồ sơ thiếu, chất lượng hoặc ngoài thông báo có owner, người quyết định, hạn xử lý và điều kiện đóng từng nhánh.
- [ ] Quyết định trả hai cốc và bằng chứng nhận trả được kiểm riêng; kết luận không đạt hoặc POD không tự đóng việc trả.
- [ ] Bảng COD phân biệt 1.100.000 dòng thô, 700.000 thực thu và 690.000 quỹ nhận; chênh 10.000 còn người xử lý, không bù bằng số hàng hoặc phí khác.

## Ghi nhớ

**Kết luận chung:** tiếp nhận một lô có nhiều bất thường là bài toán giữ nhiều kết luận đúng phạm vi cùng lúc. Lô có thể đã nhận phần lớn, một kiện còn thiếu, một phần chất lượng bị chặn và một vật thể khác đang giữ tạm. Hồ sơ tốt không làm các trạng thái đó biến mất bằng cách sửa tổng; nó chỉ ra ai đang giữ gì, căn cứ nào cho phép quyết định, phần nào còn mở và bằng chứng nào sẽ hoàn tất phần việc tiếp theo.

## Tài liệu tham khảo

- [GS1 — Logistic Label Guideline](https://www.gs1.org/docs/tl/GS1_Logistic_Label_Guideline.pdf): tra cứu định danh đơn vị logistics, liên kết thông báo hàng đến và đối chiếu khi nhận. Không dùng tài liệu để suy ra chính sách nhận từng phần hoặc trách nhiệm bồi thường của doanh nghiệp giả định.
- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): đối chiếu cách mô tả sự kiện theo đối tượng, thời điểm, nơi xảy ra và bối cảnh; bài học dùng hồ sơ nghiệp vụ minh họa, không yêu cầu triển khai schema hay API.
- [Microsoft Learn — Quality check](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/quality-check): tham khảo việc tách kiểm ngoại quan nhanh tại cửa nhận với luồng đưa sang kiểm tiếp. Bài học không sao chép cấu hình phần mềm và không coi hành vi mặc định của sản phẩm là quy định ngành.
