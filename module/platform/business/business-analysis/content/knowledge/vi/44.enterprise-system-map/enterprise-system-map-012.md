# Thực hành nghiệm thu liên hệ thống từ giao dịch gốc đến số dư cuối kỳ

## 1. Mục tiêu và nguyên tắc nghiệm thu

Một màn hình báo “hoàn tất” chưa chứng minh giao dịch đã khép kín. Đơn hàng có thể đã giao nhưng kho chưa trừ, cổng đã thu nhưng ERP chưa ghi nhận, hoặc CRM báo đã hoàn trong khi tiền vẫn đang chờ xử lý.

Trong phạm vi BUSINESS_ANALYSIS, BA cần chuyển bản đồ hệ thống doanh nghiệp thành bộ tiêu chí có thể kiểm chứng: giao dịch nào phát sinh, hệ thống nào chịu trách nhiệm, dữ liệu nối bằng mã nào, tác động bao nhiêu và ai xác nhận. Bài này tập trung vào nghiệm thu một chuỗi bán hàng, thu tiền, trả hàng và hoàn tiền qua năm hệ thống, không phải nghiệm thu riêng từng màn hình.

Sau bài học, bạn có thể:

- Lần từ đơn và dòng hàng đến chứng từ kho, giao dịch cổng và số dư ERP.
- Tách sự kiện nhận nhiều lần khỏi tác động nghiệp vụ chỉ được ghi một lần.
- Đối chiếu lượng hàng, nghĩa vụ với khách, tiền thực thu ròng và công nợ tại cùng mốc chốt.
- Phân biệt độ trễ còn trong xử lý với sai lệch cần chặn nghiệm thu.
- Lập kết luận có bằng chứng, người chịu trách nhiệm và điều kiện đóng ngoại lệ.

**Nguyên tắc:** kết quả chỉ đạt khi đúng cả số lượng, số tiền, trạng thái, liên kết mã và quyền thao tác. Số dư đúng do hai lỗi bù nhau vẫn là không đạt.

## 2. Đề thực hành: DH42 qua năm hệ thống

### 2.1. Phạm vi và dữ kiện

Đây là dữ liệu giả lập. Cửa hàng bán hai bộ hàng X, mỗi bộ 450.000 đồng; tổng đơn là 900.000 đồng. Bỏ qua phí, thuế và chiết khấu. Tất cả thời điểm cùng một ngày, theo giờ Việt Nam.

| Mốc | Hệ thống, mã | Dữ kiện cần dùng |
|---|---|---|
| 08:55 | CRM: KH8, CH42 | Cơ hội của khách KH8 được chấp nhận. |
| 09:00 | Bán hàng: DH42, dòng L1 | Tạo đơn từ CH42, số lượng 2; hạn giữ đến 09:15. |
| 09:01 | Kho: GH42 | Có 3 bộ đạt đầu ngày; giữ 2 bộ cho DH42. |
| 09:05 và 09:06 | Cổng: GD42, sự kiện E7 | Thu đủ 900.000 đồng lúc 09:05; E7 được gửi lại lúc 09:06. Đây không phải lần thu thứ hai. |
| 10:00 và 11:00 | Kho: PX42; xác nhận của khách | Xuất 2 bộ cho L1 lúc 10:00; khách xác nhận nhận đủ lúc 11:00. |
| 11:02 | ERP: HD42, PT42 | Ghi nhận 900.000 đồng phải thu và đối trừ số đã thu. |
| 15:00 | Bán hàng: TR42; kho: NK42 | Khách trả 1 bộ; kho tiếp nhận, kiểm đạt rồi nhập lại. |
| 15:30 | ERP: DC42; cổng: HT42 | Giảm nghĩa vụ với khách 450.000 đồng và hoàn đủ số này. |

Ranh giới trách nhiệm:

- **CRM** quản lý khách và cơ hội, không xác nhận thay cổng rằng tiền đã về.
- **Bán hàng** xác định nghĩa vụ với khách: bán bao nhiêu, trả bao nhiêu, còn phải thực hiện gì.
- **Kho** quản lý hàng thực tế, hàng đạt, lượng giữ và tồn khả dụng.
- **Cổng thanh toán** xác nhận giao dịch thu, hoàn thực tế.
- **ERP** quản lý chứng từ, phân bổ thanh toán và công nợ.

Mỗi yêu cầu hoàn phải có người duyệt khác người đề nghị. Nhân viên kho xác nhận thực nhận; kế toán đối soát độc lập. Người bán không được tự ghi giao dịch cổng.

**Quy ước kỳ nghiệm thu:** theo dõi riêng DH42 từ khi tạo đơn đến hết mốc 15:30, bao gồm nghiệp vụ xác nhận tại đúng 15:30. Không có giao dịch khác trong nhánh chính ảnh hưởng ba bộ hàng này. Tiền và công nợ dưới đây là phần quy cho DH42, không phải số dư ngân hàng hay tổng công nợ doanh nghiệp. Dữ kiện không có giá vốn, vì vậy không tính lợi nhuận hoặc giá trị tồn kho bằng tiền.

### 2.2. Công việc người học cần nộp

1. Bảng nối mã từ CH42 đến kết quả cuối của DH42/L1, chỉ rõ nguồn bằng chứng.
2. Bảng đối chiếu tại 09:06, 11:02 và 15:30.
3. Bộ ca nghiệm thu có đầu vào, kết quả mong đợi, bằng chứng và người xác nhận.
4. Nhật ký ngoại lệ cho E7 gửi lại và tình huống CRM báo hoàn trước cổng.
5. Kết luận đạt, không đạt hoặc chưa đủ bằng chứng, tách riêng từng nhánh.

Không dùng câu “đã đồng bộ” làm bằng chứng. Cần chỉ ra bản ghi nào đã đến, tác động nào đã được ghi, bản ghi nào đang chờ.

## 3. Thiết kế đường truy vết trước khi chạy kiểm thử

### 3.1. Bảng nối mã nghiệp vụ

Không giả định mọi hệ thống dùng chung mã đơn hoặc lưu trực tiếp tất cả mã của nhau. Bảng nối dưới đây là yêu cầu truy vết; BA phải kiểm tra thực tế bằng trường tham chiếu, bảng ánh xạ hoặc nhật ký tích hợp được phép đọc.

| Quan hệ cần chứng minh | Mã nguồn → mã liên quan | Ý nghĩa và bằng chứng |
|---|---|---|
| Cơ hội thành đơn | KH8, CH42 → DH42 | Đúng khách và đúng cơ hội; không tạo hai đơn do chuyển cơ hội lặp. |
| Dòng đơn thành giữ hàng | DH42/L1 → GH42 | Giữ đúng 2 bộ X cho dòng L1, có hạn 09:15. |
| Dòng đơn thành xuất hàng | DH42/L1 → PX42 | Thực xuất 2 bộ; không coi thao tác giữ là thao tác xuất. |
| Khoản thu về đơn | GD42 → DH42; E7 → GD42 | Một giao dịch thu 900.000 đồng, dù có hai lượt nhận E7. |
| Khoản thu vào ERP | GD42 → PT42 → HD42 | Một khoản thu được phân bổ cho đúng khoản phải thu 900.000 đồng. |
| Trả hàng có thực nhận | TR42 → DH42/L1 → NK42 | Trả 1 bộ của dòng gốc; kho kiểm đạt trước khi tăng tồn khả dụng. |
| Điều chỉnh nghĩa vụ | TR42 → DC42 → HD42 | Giảm 450.000 đồng trên giao dịch gốc, không giảm lần thứ hai khi nhận lại thông báo. |
| Hoàn tiền có căn cứ | TR42, GD42 → HT42 | Hoàn 450.000 đồng của khoản thu gốc, có phê duyệt hợp lệ và xác nhận cuối từ cổng. |

Mã HD42 và PT42 đã được đề bài cung cấp. Đề bài không cung cấp mã chứng từ ERP riêng để tất toán khoản hoàn; không tự đặt một mã rồi coi đó là bằng chứng. Khi chạy nghiệm thu thực tế, phải lấy tham chiếu thật chứng minh ERP đã phản ánh HT42 và không còn khoản phải trả khách đang treo.

Có thể nhìn đường truy vết tối thiểu như sau:

~~~mermaid
flowchart LR
    C["CRM: KH8 / CH42"] --> S["Bán hàng: DH42 / L1"]
    S --> W["Kho: GH42 / PX42"]
    R["Trả hàng: TR42 / NK42"] --> S
    W --> R
    P["Cổng: GD42 / E7"] --> S
    S --> E["ERP: HD42 / PT42 / DC42"]
    S --> F["Hoàn: HT42"]
    F --> E
    P --> E
~~~

Đây là sơ đồ truy vết bằng chứng, không quy định kiến trúc gọi API hay thứ tự triển khai kỹ thuật.

### 3.2. Ba loại khóa không được nhầm

| Loại khóa | Dùng để trả lời | Áp dụng trong bài |
|---|---|---|
| Khóa nghiệp vụ | Tác động này thuộc đơn, dòng, yêu cầu nào? | DH42/L1 và TR42. |
| Khóa giao dịch tài chính | Có bao nhiêu lần thu hoặc hoàn thực sự? | GD42 và HT42, kèm định danh cổng. |
| Khóa sự kiện | Thông báo nào đã được tiếp nhận, xử lý? | Nguồn gửi và E7. |

E7 nhận hai lần không làm GD42 thành hai khoản thu. Ngược lại, chỉ khử trùng theo DH42 cũng sai: một đơn có thể có nhiều lần hoàn hợp lệ. Yêu cầu hoàn cần mã yêu cầu ổn định khi thử lại, liên kết với giao dịch hoàn của cổng; không tạo mã yêu cầu mới chỉ vì chưa thấy phản hồi.

Nhật ký nên lưu số lượt nhận, kết quả xử lý và tham chiếu tác động đã tạo. Giữ bằng chứng bản tin trùng nhưng không cộng nó vào tiền hoặc số chứng từ nghiệp vụ.

## 4. Xây bảng cân đối bằng đại lượng có nghĩa

### 4.1. Hàng hóa

Với dữ liệu của bài:

- Tồn đạt vật lý cuối = tồn đạt đầu − thực xuất + thực nhập lại đã kiểm đạt.
- Tồn khả dụng = tồn đạt vật lý − lượng đang giữ hợp lệ.
- Số bán ròng = số đã giao được khách xác nhận − số trả đã được chấp nhận.

Hai bộ đang giữ vẫn nằm trong ba bộ vật lý lúc 09:06. Không lấy 3 − 2 giữ − 2 xuất để tính tồn cuối nếu giữ đã được giải phóng khi xuất; cách đó trừ cùng lượng hàng hai lần.

Hàng trả chỉ làm tăng tồn khả dụng sau kiểm đạt và nhập lại. Với dữ kiện NK42 đã kiểm đạt, cuối nhánh chính được cộng lại 1 bộ. Một yêu cầu trả trên màn hình bán hàng, tự nó, chưa đủ để cộng kho.

### 4.2. Tiền, nghĩa vụ và công nợ

Dùng số tiền VND nguyên, không dùng số thông báo làm số giao dịch:

- Nghĩa vụ tiền còn lại của khách = giá trị bán gốc − giá trị trả được chấp nhận.
- Tiền thu ròng đã xác nhận = tổng thu thành công duy nhất − tổng hoàn thành công duy nhất.
- Vị thế công nợ ròng của đơn = nghĩa vụ tiền còn lại − tiền thu ròng đã được ghi nhận, phân bổ.

Trong mô hình đối chiếu này, vị thế dương là khách còn phải trả; vị thế âm là doanh nghiệp còn phải hoàn hoặc phân bổ khoản dư. Đây là đại lượng kiểm tra nghiệp vụ, không ép mọi ERP phải trình bày khoản phải thu và khoản phải trả trên cùng một tài khoản.

Tại cuối nhánh chính:

~~~text
Nghĩa vụ còn lại = 2 × 450.000 − 1 × 450.000 = 450.000 đồng
Thu ròng        = 900.000 − 450.000             = 450.000 đồng
Công nợ ròng    = 450.000 − 450.000             = 0 đồng
~~~

Một đối chiếu biến động tương đương là:

~~~text
0 + 900.000 bán − 900.000 thu − 450.000 điều chỉnh + 450.000 hoàn = 0
~~~

Dấu cộng của khoản hoàn ở công thức thứ hai có nghĩa tiền đã thu được trả lại, không có nghĩa tạo thêm doanh thu. Nếu ERP đã ghi giảm 450.000 đồng nhưng chưa phản ánh việc hoàn, có thể còn khoản phải trả khách 450.000 đồng. Không chỉ nhìn “phải thu = 0” rồi kết luận toàn bộ quan hệ với khách đã sạch.

**Không đồng nhất số đã phát sinh ở cổng với số đã ghi sổ.** Lúc 09:06 cổng có khoản thu, nhưng HD42 và PT42 đến 11:02 mới được ghi nhận. Sổ chưa ghi không có nghĩa cổng chưa thu; cổng đã thu cũng không chứng minh ERP đã đối trừ.

### 4.3. Cùng mốc chốt và cùng trạng thái cuối

Mỗi trích xuất cần ghi ít nhất: ngày, giờ chốt, múi giờ, bộ lọc đơn/dòng, trạng thái được tính và thời điểm lấy dữ liệu. Phân biệt:

- Thời điểm nghiệp vụ xảy ra tại nguồn.
- Thời điểm hệ thống nhận thông báo.
- Thời điểm ghi nhận hoặc phân bổ vào ERP.

Không dùng giờ nhận thông báo để tự suy giờ thực thu. Nếu sự kiện đến sau giờ chốt nhưng thuộc giao dịch trước đó, ghi thành ngoại lệ đến muộn và xử lý theo quy tắc chốt đã thống nhất; không âm thầm sửa ảnh chụp kết quả cũ.

## 5. Gợi ý tự đối chiếu nhánh chính

Hãy hoàn thành bài trước khi đọc các bảng kết quả này.

### 5.1. Trạng thái theo hệ thống

| Hệ thống | 09:06 | 11:02 | 15:30 |
|---|---|---|---|
| CRM | KH8, CH42 đã chuyển thành đơn có liên kết DH42. | Giữ liên kết khách/cơ hội với đơn; thông tin hoàn thành chỉ là dữ liệu được đồng bộ. | Thông tin trả/hoàn, nếu hiển thị, phải chỉ về TR42/HT42; không thay xác nhận của cổng. |
| Bán hàng | DH42/L1: đặt 2 bộ, đang có giữ; ghi nhận một khoản thu GD42; chưa giao. | Đã giao và khách nhận đủ 2 bộ; không còn nghĩa vụ giao trong nhánh chính. | Chấp nhận trả 1 bộ; bán ròng 1 bộ; hoàn 450.000 đồng đã xác nhận. |
| Kho | 3 bộ đạt vật lý; giữ 2 qua GH42; khả dụng 1. | Đã xuất 2 qua PX42; vật lý 1, giữ 0, khả dụng 1. | NK42 nhận lại 1 bộ đạt; vật lý 2, giữ 0, khả dụng 2. |
| Cổng | Một GD42 thu 900.000 đồng; E7 được nhận hai lượt, không thu gấp đôi. | Thu 900.000 đồng; chưa có hoàn theo dữ kiện. | GD42 thu 900.000 đồng; HT42 hoàn 450.000 đồng; thu ròng 450.000 đồng. |
| ERP | HD42/PT42 chưa đến mốc ghi nhận; cần theo dõi khoản thu chờ đối soát, không gán nhãn đã tất toán. | HD42 phải thu 900.000 đồng; PT42 đối trừ 900.000 đồng; công nợ bằng 0. | DC42 giảm nghĩa vụ 450.000 đồng; phản ánh khoản hoàn HT42; công nợ ròng và khoản còn phải hoàn đều bằng 0. |

Tên trạng thái như “đã giao” hay “đã hoàn” là diễn giải nghiệp vụ. Khi áp dụng vào sản phẩm thật, lập bảng ánh xạ sang mã trạng thái của từng hệ thống; không tự giả định chúng dùng cùng tên.

### 5.2. Bảng kiểm soát lượng và tiền

| Đại lượng | 09:06 | 11:02 | 15:30 |
|---|---:|---:|---:|
| Tồn đạt vật lý | 3 bộ | 1 bộ | 2 bộ |
| Lượng đang giữ | 2 bộ | 0 bộ | 0 bộ |
| Tồn khả dụng | 1 bộ | 1 bộ | 2 bộ |
| Đã giao được xác nhận | 0 bộ | 2 bộ | 2 bộ |
| Đã trả được chấp nhận | 0 bộ | 0 bộ | 1 bộ |
| Bán ròng theo giao và trả | 0 bộ | 2 bộ | 1 bộ |
| Thu thành công duy nhất | 900.000 đồng | 900.000 đồng | 900.000 đồng |
| Hoàn thành công duy nhất | 0 đồng | 0 đồng | 450.000 đồng |
| Thu ròng đã xác nhận | 900.000 đồng | 900.000 đồng | 450.000 đồng |
| Nghĩa vụ tiền của đơn sau trả | 900.000 đồng | 900.000 đồng | 450.000 đồng |
| Tình trạng công nợ ERP | Chưa ghi HD42/PT42 | Đã đối trừ, 0 đồng | Đã phản ánh thu, giảm và hoàn, 0 đồng |

“Bán ròng” ở bảng này là lượng đã giao trừ lượng trả, không phải lượng đặt. Vì vậy 09:06 bán ròng theo định nghĩa này bằng 0 dù đơn đặt 2 bộ và đã thu đủ.

Các tổng kiểm soát cuối cần cùng đúng:

- Hàng: 3 − 2 + 1 = 2 bộ đạt; bán ròng 2 − 1 = 1 bộ.
- Tiền: chỉ một khoản thu 900.000 đồng và một khoản hoàn 450.000 đồng.
- Nghĩa vụ: 900.000 − 450.000 = 450.000 đồng.
- Đối chiếu: nghĩa vụ 450.000 đồng khớp thu ròng 450.000 đồng.
- Chứng từ: E7 gửi lại không sinh thêm PT42 hoặc một phiếu thu khác cho cùng GD42.
- Trách nhiệm: người duyệt hoàn khác người đề nghị; số lượng NK42 do kho xác nhận; kế toán kiểm tra độc lập.

## 6. Bộ ca nghiệm thu có thể thực thi

Trước khi chạy, thống nhất môi trường kiểm thử, dữ liệu khởi đầu, tài khoản theo vai trò và bằng chứng cần lưu. Các hành động dưới đây là thao tác trong tình huống giả lập, không phải chỉ thị liên hệ khách hoặc thực hiện giao dịch thật.

| Mã | Thiết lập và hành động | Kết quả mong đợi | Bằng chứng tối thiểu |
|---|---|---|---|
| AT-01 | Theo nhánh chính đến 09:06; tiếp nhận E7 lần đầu rồi lần gửi lại. | Chỉ GD42 thu 900.000 đồng; hai lượt nhận không tạo hai tác động; kho vẫn 3 vật lý, giữ 2, khả dụng 1. | Nhật ký hai lượt E7, kết quả khử trùng và tham chiếu GD42; ảnh chụp kho cùng mốc. |
| AT-02 | Theo PX42 và xác nhận nhận đủ, sau đó chạy đến 11:02. | L1 giao 2; kho còn 1; HD42 và PT42 cùng thuộc DH42; phân bổ đúng 900.000 đồng; công nợ 0. | PX42, xác nhận của khách, HD42, PT42 và chi tiết phân bổ. |
| AT-03 | Xử lý TR42, kiểm đạt NK42; hoàn qua quy trình duyệt hợp lệ. | Nhập lại đúng 1; DC42 giảm đúng 450.000 đồng; HT42 hoàn thành đúng 450.000 đồng; số cuối khớp mục 5. | Phiếu kho, người đề nghị/duyệt, phạm vi ủy quyền, trạng thái cuối HT42, phản ánh ERP. |
| AT-04 | Thử lại cùng yêu cầu hoàn khi chưa nhận phản hồi cuối. | Không tạo yêu cầu nghiệp vụ thứ hai hoặc thêm khoản hoàn; tra cứu yêu cầu hiện có trước khi quyết định xử lý tiếp. | Mã yêu cầu ổn định, lịch sử thử lại, giao dịch cổng liên quan và tổng hoàn. |
| AT-05 | CRM hiển thị đã hoàn nhưng HT42 ở cổng còn chờ. | Không kết luận đã hoàn; giữ ngoại lệ chờ xác minh, không phát lệnh hoàn thứ hai chỉ để “làm khớp” CRM. | Trạng thái trực tiếp HT42, thời điểm kiểm tra, người phụ trách và hạn xử lý đã thống nhất. |
| AT-06 | Người đề nghị thử tự duyệt; người bán thử tự ghi giao dịch cổng. | Cả hai hành động bị từ chối; không phát sinh tác động tiền hoặc chứng từ nghiệp vụ từ yêu cầu bị chặn. | Kết quả từ chối, người dùng, quyền tại thời điểm thao tác và nhật ký không phát sinh tác động. |
| AT-07 | Bỏ bằng chứng thực nhận NK42 hoặc bỏ liên kết HT42 với GD42/TR42 trong bộ hồ sơ thử. | Không ký đạt ca trả/hoàn; ghi rõ thiếu liên kết hay thiếu chứng cứ. Không tự bù bằng lời xác nhận chung. | Dòng ngoại lệ gắn đúng đối tượng và yêu cầu bổ sung bằng chứng. |

Với AT-04, “không tạo thêm khoản hoàn” không có nghĩa cấm mọi lần hoàn tiếp theo. Chỉ cấm nhân đôi cùng yêu cầu; một yêu cầu mới có căn cứ, được duyệt và nằm trong số tiền còn được hoàn vẫn cần được phân biệt.

### Kiểm tra đầu vào và hồ sơ

Số tiền của một yêu cầu hoàn phải là số nguyên dương theo VND; giá trị rỗng, bằng 0, âm hoặc có phần lẻ không hợp lệ. Kiểm tra này trước các điều kiện tiếp theo. Khi số tiền hợp lệ nhưng thiếu chứng từ bắt buộc, trả hồ sơ để bổ sung trước khi chọn người duyệt.

Không đồng nhất các hạn mức của phiếu duyệt ở bài khác với quyền hoàn tiền của DH42. Đối với ca này, cần chứng minh đúng phạm vi ủy quyền đang có hiệu lực và người duyệt không phải người đề nghị; đề bài không cho hạn mức ủy quyền hoàn cụ thể để tự suy cấp duyệt.

## 7. Ngoại lệ phải tách khỏi luồng đạt

### 7.1. CRM báo đã hoàn, cổng còn chờ

Trình tự xử lý nghiệp vụ cần được nghiệm thu:

1. Người hỗ trợ dùng HT42 và liên kết GD42/TR42 để tra trạng thái nguồn tại cổng.
2. Kế toán giữ dòng chờ đối soát; không chỉnh giao dịch nguồn để khớp báo cáo.
3. Nếu chưa có kết quả cuối, ghi “đang xác minh/đang chờ”, không hứa tiền đã hoàn.
4. Khi có kết quả cuối, cập nhật trạng thái theo bằng chứng và đối chiếu lại ERP.
5. Chỉ đóng ngoại lệ khi các tác động tiền, nghĩa vụ và công nợ đã khớp hoặc có quyết định xử lý được phê duyệt.

Nếu chỉ xem CRM, BA có thể cho đạt sai; nếu tự gửi thêm lệnh hoàn, quy trình có thể làm mất tiền. Nghiệm thu phải kiểm cả việc hệ thống từ chối hành động nguy hiểm, không chỉ đường đi thuận lợi.

### 7.2. Nhánh độc lập: thu được xác nhận sau khi hết giữ

**Khởi động lại từ 09:01**, không nối tiếp nhánh trả hàng ở trên:

- Kho đang giữ 2 bộ cho DH42, hạn 09:15.
- Không có E7 trước hạn. Lúc 09:15 kho giải phóng quyền giữ; 09:16 bán hết hàng cho người khác.
- Đến 09:18 mới nhận kết quả thu 900.000 đồng.
- Chính sách không cho bán âm và không chờ bổ sung hàng.

Trong nhánh này không dùng PX42, NK42, DC42 hoặc HT42 của nhánh chính làm bằng chứng đã xảy ra. Cần một yêu cầu hoàn toàn bộ có mã riêng, gắn khoản thu thực tế của nhánh thử.

| Nội dung nghiệm thu | Kết quả cần chứng minh |
|---|---|
| Quyền giữ | GH42 hết hiệu lực lúc 09:15; thông báo thu đến muộn không tự khôi phục giữ cũ. |
| Hàng | Không xuất cho DH42, không tạo tồn âm, không lấy tồn của nhánh chính để bù. |
| Xác minh thu | Kế toán hoặc vai trò thanh toán được phân quyền kiểm GD42 tại cổng, đối chiếu số tiền, trạng thái và tham chiếu; không suy chỉ từ thông báo ở CRM. |
| Nghĩa vụ | Bán hàng ghi nhận không thể thực hiện đơn theo chính sách và điều chỉnh/hủy nghĩa vụ giao, có dấu vết quyết định. |
| Hoàn | Đề nghị hoàn đủ 900.000 đồng, người khác duyệt đúng quyền, dùng mã yêu cầu riêng ổn định và theo dõi đến kết quả cuối. |
| Thông báo | Người hỗ trợ/bán hàng phụ trách đơn thông báo cho khách sau khi xác minh: không thể giao do giữ hết hạn và hàng không còn; nêu tình trạng khoản thu, khoản hoàn theo bằng chứng thực tế. |
| Đóng ca | Chỉ xác nhận thu ròng 0 sau khi cổng xác nhận hoàn thành đủ 900.000 đồng và ERP phản ánh đầy đủ, không còn khoản phải hoàn. |

Giờ 09:18 là giờ nhận kết quả, không tự động là giờ khách bị trừ tiền. Bằng chứng cổng quyết định phần này. Khi hoàn còn chờ, tiền đã xác nhận thu vẫn là 900.000 đồng, tiền hoàn thành công chưa được tính; không ghi thu ròng bằng 0 chỉ vì đã gửi yêu cầu.

Nội dung thông báo khách trong bài là một tiêu chí kiểm thử. Người học chỉ lập bằng chứng mô phỏng, không gửi thông báo cho người thật.

### 7.3. Ca độc lập kiểm tra hoàn từng phần và yêu cầu trùng

Để kiểm tra việc khử trùng không vô tình chặn các lần hoàn hợp lệ, dùng một ca riêng: đơn 900.000 đồng có lần hoàn thứ nhất 300.000 đồng và lần thứ hai 200.000 đồng; yêu cầu thứ hai được gửi trùng. Ca này không phải TR42 và không cộng vào số dư của nhánh chính.

Kết quả mong đợi khi hai yêu cầu hợp lệ đã hoàn thành:

~~~text
Số yêu cầu hoàn nghiệp vụ duy nhất = 2
Tổng hoàn thành công              = 300.000 + 200.000 = 500.000 đồng
Tiền thu ròng                     = 900.000 − 500.000 = 400.000 đồng
~~~

Gửi trùng yêu cầu thứ hai không làm tổng hoàn thành 700.000 đồng. Đồng thời, khử trùng theo mã đơn đơn thuần không được làm mất lần hoàn hợp lệ 200.000 đồng.

Ở ca riêng này, dữ kiện chưa nêu cơ sở điều chỉnh nghĩa vụ hay chứng từ ERP. Chỉ kết luận được số thu ròng 400.000 đồng theo dữ kiện tiền; không suy công nợ bằng 0 nếu chưa có bằng chứng tương ứng về nghĩa vụ và phân bổ.

## 8. Hồ sơ bằng chứng, số đo và kết luận

### 8.1. Hồ sơ tối thiểu

Một bộ hồ sơ nghiệm thu cần có:

- Phạm vi: nhánh thử, mã đơn/dòng, ngày, mốc chốt, múi giờ và phiên bản môi trường.
- Ma trận truy vết: tiêu chí → ca kiểm thử → dữ liệu nguồn → kết quả → người xác nhận.
- Bảng nối mã có cả thu, trả và hoàn; không chỉ nối đơn với hóa đơn.
- Các ảnh chụp hoặc trích xuất được phân quyền: hàng, giao dịch cổng, chứng từ và phân bổ ERP.
- Nhật ký E7 gửi lại, yêu cầu hoàn thử lại và các lần từ chối quyền.
- Người tạo, người duyệt, phạm vi và hiệu lực ủy quyền tại thời điểm duyệt.
- Bảng sai lệch có người xử lý, thời hạn đã thống nhất và bằng chứng kiểm lại.

Chỉ lấy thông tin cần cho kiểm chứng; che dữ liệu cá nhân và thông tin thanh toán không cần thiết trước khi chia sẻ hồ sơ.

Mẫu một dòng truy vết:

| Tiêu chí | Ca | Kết quả mong đợi | Thực tế | Bằng chứng | Người xác nhận | Kết luận |
|---|---|---|---|---|---|---|
| Một GD42 chỉ tạo một khoản thu | AT-01 | Thu 900.000 đồng; không sinh phiếu thu trùng khi nhận lại E7 | Điền sau khi chạy | Nhật ký E7, GD42 và chứng từ ERP liên quan | Kế toán đối soát độc lập | Chưa chạy |

Không điền “Đạt” vào cột thực tế chỉ vì bảng mong đợi đã tính đúng.

### 8.2. Số đo không được suy quá dữ kiện

- **Thời gian chờ duyệt:** từ lúc hồ sơ hợp lệ, đủ chứng từ được đưa vào hàng chờ đến lúc được quyết định duyệt. Cần có hai dấu thời gian này.
- **Thời gian chờ kết quả hoàn:** từ lúc cổng chấp nhận yêu cầu đến xác nhận cuối; không lấy giờ CRM cập nhật thay cho giờ nguồn.
- **Tỷ lệ sai cấp duyệt:** số quyết định duyệt sai cấp so với quy tắc/ủy quyền có hiệu lực chia cho tổng quyết định thuộc phạm vi đo. Hồ sơ bị trả vì thiếu chứng từ cần theo dõi riêng, không tự coi là đã chọn cấp duyệt đúng.
- **Số tác động trùng:** số giao dịch tiền hoặc chứng từ nghiệp vụ dư do xử lý lặp, không phải số lượt thông báo được gửi lại.

Nhánh chính có khoảng cách 30 phút từ mốc trả hàng 15:00 đến mốc hoàn 15:30. Không gọi toàn bộ 30 phút là thời gian chờ duyệt: nó có thể bao gồm kiểm hàng, lập hồ sơ, duyệt và xử lý cổng. Đề bài chưa cho thời gian vào/ra hàng chờ hoặc chi tiết ủy quyền nên chưa tính được thời gian chờ duyệt và tỷ lệ sai cấp thực đo.

### 8.3. Cách ra kết luận

| Kết luận | Khi sử dụng |
|---|---|
| Đạt | Chạy thực tế đúng kết quả mong đợi, đủ bằng chứng, đúng quyền và không còn sai lệch cản trở đóng kỳ. |
| Không đạt | Có tác động sai như thu/hoàn trùng, trừ tồn hai lần, xuất âm, sai người duyệt hoặc số dư không khớp. |
| Chưa đủ bằng chứng / chờ xử lý | Chưa có xác nhận cuối, thiếu liên kết hoặc thiếu hồ sơ để chứng minh. Không chuyển thành “đạt” bằng suy đoán. |

Chỉ độ trễ tích hợp trong giới hạn đã được thống nhất mới có thể là trạng thái chờ bình thường; bài không cung cấp giới hạn thời gian đồng bộ để tự gán một ngưỡng. Ghi ngoại lệ cùng người chịu trách nhiệm thay vì tự cho phép bỏ qua.

**Mẫu kết luận mong đợi của nhánh chính, sau khi đã kiểm đủ bằng chứng:**

> Tại mốc 15:30, DH42/L1 bán ròng 1 bộ; tồn đạt và khả dụng là 2 bộ. Một GD42 thu 900.000 đồng, một HT42 hoàn 450.000 đồng, thu ròng 450.000 đồng. Nghĩa vụ còn lại 450.000 đồng đã khớp tiền thu ròng; ERP không còn công nợ hoặc khoản phải hoàn treo. E7 gửi lại không sinh thêm tác động. Hồ sơ trả và hoàn truy về TR42/NK42, đúng người duyệt và được kế toán đối soát độc lập.

Đây là mẫu kết luận theo kết quả kỳ vọng, không phải xác nhận một hệ thống thật đã vượt qua nghiệm thu. Nếu thiếu bất kỳ chứng cứ cốt lõi nào, thay kết luận bằng điều còn thiếu và điều kiện cần để đóng ca.

## 9. Checklist trước khi ký

- [ ] Chốt đúng một nhánh, cùng đơn/dòng, cùng mốc và múi giờ.
- [ ] Truy được từ KH8/CH42 đến DH42/L1 và từng tác động kho, tiền, ERP.
- [ ] Tách giữ hàng, xuất hàng, thực nhận trả và tăng tồn khả dụng.
- [ ] Đếm giao dịch tài chính duy nhất, không đếm số bản tin.
- [ ] Kiểm cả tiền thu ròng, nghĩa vụ và khoản còn phải hoàn, không chỉ phải thu.
- [ ] Kiểm số tiền hợp lệ, chứng từ và phân tách người đề nghị/người duyệt.
- [ ] Thử quyền bị cấm và xác nhận không phát sinh tác động.
- [ ] Có cách xử lý chờ, trùng và đến muộn mà không sửa nguồn để che lệch.
- [ ] Tách ca trả 450.000 đồng, ca thu muộn hoàn toàn bộ và ca hoàn từng phần.
- [ ] Kết luận dựa trên kết quả chạy và bằng chứng, không dựa trên bảng đáp án.

Nghiệm thu liên hệ thống kết thúc khi có thể giải thích từng số dư bằng chuỗi giao dịch gốc, đúng quyền và đúng thời điểm. Đó là giá trị của bản đồ hệ thống đối với BA: biến một mạng lưới ứng dụng thành trách nhiệm và kết quả có thể kiểm chứng.
