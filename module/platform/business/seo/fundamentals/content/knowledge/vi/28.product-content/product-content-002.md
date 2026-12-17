# Chuẩn hóa thông số, định danh, ảnh và video sản phẩm từ dữ liệu có thể kiểm chứng

Trang sản phẩm thường tổng hợp dữ liệu từ nhiều nguồn: nhà sản xuất, nhà phân phối, hệ thống quản lý sản phẩm (PIM), ERP, kho hàng, đội merchandising, studio ảnh và nền tảng video. Nếu mỗi nơi dùng tên gọi, mã hàng, đơn vị đo hoặc phiên bản khác nhau, website có thể hiển thị thông tin mâu thuẫn. Một sản phẩm có nhiều biến thể màu sắc hoặc dung lượng còn dễ bị gộp nhầm ảnh, mã định danh và thông số.

Trong SEO, nội dung sản phẩm cần giúp người mua hiểu chính xác sản phẩm nào đang được giới thiệu và có thể đối chiếu thông tin đó với dữ liệu ở các hệ thống khác. Chuẩn hóa không có nghĩa là làm mọi mô tả giống nhau hoặc tự điền dữ liệu còn thiếu. Đó là quá trình xác định nguồn có thẩm quyền, thống nhất cách biểu diễn, giữ lại giá trị gốc để truy xuất và chỉ công bố thuộc tính đã được kiểm chứng.

Bài học này hướng dẫn xây dựng một bộ dữ liệu sản phẩm đáng tin cậy từ thông số kỹ thuật, SKU, MPN, GTIN, thương hiệu, biến thể, hình ảnh và video. Nội dung đi từ nguồn dữ liệu, quy tắc chuẩn hóa và xử lý xung đột đến mô hình PIM, kiểm tra chất lượng, Product structured data, Merchant Center và quy trình xuất bản. Mục tiêu là để người dùng, công cụ tìm kiếm và các kênh bán hàng nhận được thông tin nhất quán về đúng sản phẩm.

## 1. Vì sao phải chuẩn hóa dữ liệu sản phẩm?

Dữ liệu sản phẩm không chỉ là phần mô tả trên trang. Nó là tập thuộc tính dùng chung cho tìm kiếm nội bộ, bộ lọc, trang danh mục, trang chi tiết, structured data, feed quảng cáo, kho hàng và dịch vụ hậu mãi.

Khi dữ liệu không nhất quán, có thể xảy ra:
- Người mua chọn nhầm biến thể vì ảnh không khớp màu hoặc dung lượng.
- Bộ lọc hiển thị sai vì đơn vị hoặc giá trị thuộc tính khác nhau.
- Google nhận được GTIN hoặc MPN của sản phẩm khác.
- Trang sản phẩm trùng lặp do mỗi hệ thống tạo một tên hoặc URL khác nhau.
- Feed Merchant Center bị từ chối do thiếu hoặc sai thuộc tính.
- Nhân viên hỗ trợ không xác định được phiên bản sản phẩm.
- Nội dung cũ tiếp tục hiển thị sau khi nhà sản xuất thay đổi thông số.

### 1.1. Bốn nguyên tắc cốt lõi

1. **Có nguồn:** mỗi giá trị quan trọng cần có nguồn xác định được.
2. **Có định nghĩa:** mỗi trường có kiểu dữ liệu, đơn vị, quy tắc và phạm vi rõ.
3. **Có truy xuất:** biết ai hoặc hệ thống nào cập nhật, vào lúc nào và dựa trên tài liệu nào.
4. **Có kiểm chứng:** dữ liệu được đối chiếu trước khi xuất bản và được kiểm tra lại khi sản phẩm thay đổi.

Không nên điền giá trị ước lượng vào GTIN, công suất, kích thước, chất liệu hoặc tính năng kỹ thuật chỉ để làm hồ sơ sản phẩm trông đầy đủ.

### 1.2. Chuẩn hóa không đồng nghĩa với đồng nhất hóa

Có thể chuẩn hóa cách viết và đơn vị trong khi vẫn giữ khác biệt thực tế giữa các biến thể.

Ví dụ:
- Màu nhà sản xuất gọi là Graphite có thể hiển thị là Xám than nếu có quy tắc ánh xạ được duyệt.
- Dung lượng 1 TB có thể chuẩn hóa khoảng trắng và cách viết, nhưng không được đổi thành 1000 GB nếu làm người mua hiểu sai dung lượng công bố.
- Kích thước 15,6 inch phải giữ đúng quy ước đo đường chéo màn hình.
- Mã model có dấu gạch nối cần giữ nguyên nếu dấu gạch là một phần của định danh.

## 2. Xác định nguồn dữ liệu có thẩm quyền

Trước khi làm sạch dữ liệu, cần biết giá trị đúng đến từ đâu. Không phải nguồn nào cũng có quyền quyết định mọi thuộc tính.

### 2.1. Các nguồn thường gặp

| Nguồn | Thông tin thường có thẩm quyền | Giới hạn cần lưu ý |
|---|---|---|
| Tài liệu kỹ thuật nhà sản xuất | Model, thông số, vật liệu, tương thích | Có thể khác theo thị trường hoặc revision |
| Website chính thức của hãng | Tên thương mại, mô tả, ảnh chính thức | Có thể chỉ hiển thị cấu hình mới nhất |
| Bao bì/nhãn sản phẩm | GTIN, model, biến thể, xuất xứ ghi nhãn | Cần kiểm tra đúng lô và đúng thị trường |
| GS1 hoặc tổ chức cấp mã | Thông tin định danh GTIN và chủ thể cấp | Không thay thế kiểm tra cấu hình thực tế |
| Nhà phân phối được ủy quyền | Mã hàng, cấu hình phân phối, bảo hành | Có thể dùng mã nội bộ riêng |
| PIM/ERP nội bộ | ID, SKU, trạng thái bán, phân loại | Phụ thuộc quy trình nhập liệu |
| Kho hàng | Tồn kho, lô, serial theo quyền truy cập | Không phải nguồn mô tả kỹ thuật đầy đủ |
| Studio ảnh | Asset, góc chụp, phiên bản hình | Cần liên kết đúng SKU/variant |
| Đội sản phẩm | Tính năng, định vị, thông tin sử dụng | Cần tài liệu xác minh cho tuyên bố kỹ thuật |

Một nguồn có thể đáng tin với trường này nhưng không có thẩm quyền với trường khác. Ví dụ, ERP là nguồn chuẩn cho SKU nội bộ và trạng thái tồn kho, nhưng datasheet của hãng mới là nguồn thích hợp để xác nhận công suất tối đa.

### 2.2. Lập bảng source of truth theo thuộc tính

Không nên chỉ ghi một nguồn chuẩn chung cho toàn bộ sản phẩm. Hãy lập ma trận theo từng trường.

| Thuộc tính | Nguồn ưu tiên | Nguồn đối chiếu | Người/phòng ban duyệt |
|---|---|---|---|
| Brand | Hãng hoặc chủ sở hữu thương hiệu | Bao bì, hợp đồng phân phối | Product data |
| MPN/model | Hãng | Nhãn sản phẩm, datasheet | Product data |
| GTIN | GS1/chủ sở hữu thương hiệu | Bao bì, dữ liệu hãng | Catalog operations |
| SKU | ERP/PIM của nhà bán | WMS | Catalog operations |
| Kích thước | Datasheet/revision kỹ thuật | Kiểm tra mẫu | Product specialist |
| Màu | Tên variant chính thức | Mẫu thật, ảnh hãng | Merchandising |
| Giá | Pricing system | Trang checkout | Commerce |
| Tồn kho | Inventory system | WMS | Operations |
| Ảnh/video | Asset library được duyệt | Hãng hoặc studio | Content/brand |
| Bảo hành | Chính sách hãng/nhà bán | Hợp đồng phân phối | Legal/operations |

### 2.3. Lưu bằng chứng nguồn

Với thuộc tính quan trọng, lưu:
- URL hoặc mã tài liệu nguồn.
- Tên tài liệu và phiên bản.
- Ngày hiệu lực.
- Thời điểm kiểm tra.
- Người hoặc hệ thống xác nhận.
- Phạm vi thị trường.
- SKU/model/variant được áp dụng.

Không cần hiển thị toàn bộ bằng chứng cho người mua, nhưng đội quản trị dữ liệu phải truy xuất được khi có tranh chấp hoặc thay đổi.

### 2.4. Xử lý nguồn mâu thuẫn

Khi datasheet và trang hãng khác nhau:
1. Xác minh hai tài liệu có cùng model và revision không.
2. Kiểm tra thị trường hoặc khu vực phân phối.
3. Kiểm tra ngày phát hành và ngày hiệu lực.
4. Xem một tài liệu có mô tả cấu hình tùy chọn hay không.
5. Yêu cầu product owner hoặc hãng xác nhận nếu chưa giải quyết được.
6. Đánh dấu trường đang chờ xác minh và tạm ẩn claim có rủi ro.

Không tự chọn giá trị lớn hơn, mới hơn hoặc hấp dẫn hơn mà không có căn cứ.

## 3. Xây dựng mô hình dữ liệu sản phẩm

Một mô hình tốt phân biệt thực thể sản phẩm, biến thể, mã định danh, thuộc tính kỹ thuật và tài nguyên media.

### 3.1. Các lớp dữ liệu

Có thể tổ chức thành:

- **Product family:** nhóm sản phẩm có quan hệ cùng dòng hoặc cùng model family.
- **Product model:** model do nhà sản xuất xác định.
- **Product variant:** cấu hình cụ thể như màu, dung lượng, kích thước hoặc phiên bản.
- **Offer:** điều kiện bán của một nhà bán tại một thị trường.
- **Inventory item:** đơn vị tồn kho và quản lý vận hành.
- **Media asset:** ảnh, video, sơ đồ hoặc tài liệu gắn với sản phẩm/variant.
- **Technical specification:** bộ thông số có đơn vị và phạm vi áp dụng.

Không gộp Product với Offer. Một sản phẩm có thể được nhiều nhà bán cung cấp với giá, tình trạng và điều kiện giao hàng khác nhau.

### 3.2. Phân biệt model và variant

Ví dụ một máy tính bảng có:
- Model family: Tab Nova.
- Model: TN-11.
- Variant A: màu bạc, 128 GB, Wi-Fi.
- Variant B: màu đen, 256 GB, Wi-Fi.
- Variant C: màu đen, 256 GB, Wi-Fi + Cellular.

Mỗi variant có thể có SKU, GTIN, giá, tồn kho và ảnh riêng. Thông số chung như kích thước màn hình có thể được kế thừa từ model nếu nhà sản xuất xác nhận giống nhau.

### 3.3. Trường kế thừa và trường riêng

Phân loại thuộc tính thành:
- **Family-level:** mô tả dòng sản phẩm, ví dụ nhóm thiết bị.
- **Model-level:** thông số chung cho model.
- **Variant-level:** màu, dung lượng, kích thước hoặc cấu hình riêng.
- **Offer-level:** giá, tình trạng hàng, điều kiện giao.
- **Asset-level:** ảnh/video, ngôn ngữ, góc chụp, phiên bản file.

Khi render trang variant, chỉ kế thừa trường đã được xác nhận là giống nhau. Không tự kế thừa giá, GTIN, màu hoặc dung lượng từ model cha.

### 3.4. Mỗi thực thể cần ID nội bộ ổn định

ID nội bộ giúp liên kết hệ thống, nhưng không thay thế định danh bên ngoài như GTIN hoặc MPN.

Một sản phẩm có thể có:
- Internal product ID.
- Model ID.
- Variant ID.
- SKU.
- MPN.
- GTIN.
- Asset ID.

Mỗi ID có mục đích và phạm vi riêng. Đặt tên trường rõ ràng để tránh nhầm SKU nội bộ với mã do nhà sản xuất cấp.

## 4. Phân biệt SKU, MPN, GTIN và model

Đây là nhóm trường dễ bị trộn lẫn nhất trong catalog và structured data.

### 4.1. SKU

SKU (Stock Keeping Unit) là mã đơn vị lưu kho do nhà bán hoặc tổ chức quản lý catalog quy định. SKU thường:
- Duy nhất trong phạm vi hệ thống của nhà bán.
- Dùng cho kho, đơn hàng, tồn kho và catalog.
- Có thể mã hóa màu, kích thước hoặc cấu hình.
- Không nhất thiết giống giữa hai nhà bán.

SKU không phải mã định danh toàn cầu. Không dùng SKU của cửa hàng làm GTIN.

### 4.2. MPN

MPN (Manufacturer Part Number) là mã linh kiện/sản phẩm do nhà sản xuất cấp. MPN có thể xác định model hoặc cấu hình cụ thể tùy ngành và hãng.

Cần lưu:
- MPN chính xác.
- Nhà sản xuất.
- Model hoặc variant mà MPN đại diện.
- Thị trường áp dụng nếu mã khác nhau theo vùng.

Không tự tạo MPN từ tên sản phẩm hoặc SKU nội bộ.

### 4.3. GTIN

GTIN (Global Trade Item Number) là mã định danh thương phẩm trong hệ thống GS1. Các dạng thường gặp gồm GTIN-8, GTIN-12, GTIN-13 và GTIN-14.

GTIN có thể xuất hiện dưới dạng:
- EAN-13 thường dùng tại nhiều thị trường.
- UPC-A tương ứng GTIN-12.
- GTIN-8 cho một số đơn vị bán nhỏ.
- GTIN-14 trong các trường hợp đóng gói hoặc đơn vị thương phẩm phù hợp.

GTIN là định danh, không phải SKU. Mã phải được cấp hợp lệ cho đúng sản phẩm hoặc cấp đóng gói.

### 4.4. Brand và manufacturer

Brand là thương hiệu sản phẩm được nhận diện với người mua. Manufacturer là nhà sản xuất thực tế. Hai trường có thể khác nhau trong mô hình OEM, private label hoặc phân phối.

Không tự điền nhà bán thành manufacturer. Không lấy tên tập đoàn mẹ thay cho brand trên sản phẩm nếu cách công bố không phù hợp.

### 4.5. Model name và product name

Tên thương mại có thể chứa brand, dòng, model và cấu hình. Hãy tách các thành phần thành trường riêng để:
- Tạo tiêu đề nhất quán.
- Xây bộ lọc.
- Liên kết biến thể.
- Tạo schema.
- So khớp feed.
- Tránh tên trùng.

Ví dụ tên hiển thị có thể là “Nova Tab TN-11 256 GB Wi-Fi màu đen”, trong khi model là TN-11 và variant chứa màu, dung lượng, kết nối.

## 5. Kiểm tra tính hợp lệ của GTIN

GTIN cần được xác minh trước khi đưa vào schema hoặc feed. Một chuỗi có đủ số ký tự chưa chắc là GTIN hợp lệ.

### 5.1. Kiểm tra độ dài

Các dạng GTIN phổ biến có độ dài 8, 12, 13 hoặc 14 chữ số. Cần lưu dạng chuỗi để không làm mất số 0 ở đầu.

Không ép GTIN thành kiểu số nguyên trong spreadsheet hoặc database. Nếu chuyển sang số, các số 0 đầu có thể bị loại bỏ.

### 5.2. Kiểm tra check digit

GTIN sử dụng chữ số kiểm tra ở cuối để phát hiện một số lỗi nhập liệu. Việc kiểm tra checksum chỉ cho biết chuỗi có cấu trúc số học phù hợp; nó không chứng minh mã đã được cấp cho sản phẩm đó.

Cần kiểm tra cả:
- Độ dài.
- Check digit.
- Chủ thể cấp mã.
- Quan hệ với brand/model/variant.
- Mã có đang được dùng cho sản phẩm khác không.

### 5.3. Tra cứu nguồn cấp mã

Có thể đối chiếu thông tin với dịch vụ tra cứu GS1 hoặc dữ liệu chính thức từ chủ sở hữu thương hiệu. Không suy luận brand chỉ từ prefix của GTIN nếu không có nguồn xác nhận phù hợp.

### 5.4. Không tự tạo GTIN

Nếu nhà cung cấp không cung cấp GTIN:
- Hỏi lại nhà sản xuất hoặc đơn vị phân phối.
- Kiểm tra bao bì và tài liệu chính thức.
- Xác minh sản phẩm có thuộc nhóm cần GTIN không.
- Để trống khi không có dữ liệu hợp lệ.

Không dùng dãy số ngẫu nhiên, số điện thoại, SKU hoặc MPN làm GTIN.

### 5.5. Bộ đóng gói và đơn vị bán

Một sản phẩm đơn lẻ, multipack và thùng hàng có thể có GTIN khác nhau. Hãy xác định chính xác trang đang bán đơn vị nào.

Ví dụ:
- Một chai.
- Hộp 6 chai.
- Thùng 24 chai.

Không gắn GTIN của thùng cho trang bán một chai.

## 6. Chuẩn hóa tên và thuộc tính sản phẩm

Tên sản phẩm cần dễ hiểu, nhận diện đúng model và biến thể, đồng thời tránh nhồi từ khóa.

### 6.1. Cấu trúc tên gợi ý

Một cấu trúc có thể là:

**Brand + Product type + Model + Key variant attributes**

Ví dụ:
- Orion Tai nghe không dây OX-5 màu đen.
- Luma Màn hình 27 inch LM27-QHD.
- Terra Bình giữ nhiệt 750 ml màu xanh.

Thứ tự có thể thay đổi theo ngành hàng và cách người dùng tìm kiếm. Quy tắc quan trọng là tên phải phân biệt đúng sản phẩm và không thêm claim không có căn cứ.

### 6.2. Chuẩn hóa viết hoa và ký tự

Quy định:
- Cách viết brand.
- Dấu cách và dấu gạch nối trong model.
- Viết hoa ký hiệu kỹ thuật.
- Cách thể hiện số lượng và đơn vị.
- Cách viết tên màu.
- Ngôn ngữ theo locale.

Không xóa dấu gạch hoặc ký tự trong MPN nếu chúng là một phần của mã.

### 6.3. Tách thuộc tính khỏi tên

Tên không nên chứa toàn bộ bảng thông số. Hãy tách:
- Brand.
- Product type.
- Model.
- Color.
- Capacity.
- Size.
- Connectivity.
- Pack quantity.

Các trường này hỗ trợ filter, variant selector, structured data và feed.

### 6.4. Tên thương mại và tên chuẩn hóa

Có thể giữ:
- Official product name: tên hãng công bố.
- Display name: tên chuẩn hóa cho website.
- Search aliases: tên gọi khác hoặc cách viết thường gặp.

Không ghi đè tên chính thức khi cần giữ khả năng đối chiếu. Search aliases không nên được nhồi vào title hoặc schema name.

## 7. Chuẩn hóa thông số kỹ thuật và đơn vị

Thông số kỹ thuật phải được chuẩn hóa theo định nghĩa, đơn vị và phạm vi đo. Chỉ chuyển đổi khi phép chuyển đổi có ý nghĩa và không làm mất độ chính xác.

### 7.1. Mỗi thông số cần có metadata

Một thuộc tính nên có:
- Attribute ID.
- Tên hiển thị.
- Giá trị gốc.
- Giá trị chuẩn hóa.
- Đơn vị.
- Kiểu dữ liệu.
- Phạm vi áp dụng.
- Nguồn.
- Trạng thái xác minh.

Ví dụ:

| Trường | Giá trị gốc | Giá trị chuẩn hóa | Ghi chú |
|---|---|---|---|
| Screen size | 15.6 inch | 15,6 inch | Giữ quy ước đo đường chéo |
| Weight | 1.42 kg | 1,42 kg | Không tự làm tròn quá mức |
| Storage | 1 TB SSD | 1 TB SSD | Phân biệt dung lượng và loại ổ |
| Battery capacity | 5000 mAh | 5.000 mAh | Cần đúng đơn vị |
| Resolution | 2560 x 1440 | 2560 × 1440 | Không đổi thành một đơn vị khác |

### 7.2. Giữ giá trị gốc và giá trị hiển thị

Lưu cả:
- Raw value: nội dung nhận từ nguồn.
- Normalized value: giá trị đã chuẩn hóa.
- Display value: chuỗi hiển thị cho người dùng.

Ví dụ dữ liệu nguồn là 1.42 kg; normalized value có thể là 1.42 với unitCode KGM; display value trên trang tiếng Việt là 1,42 kg.

Giữ giá trị gốc giúp audit khi quy tắc chuẩn hóa thay đổi.

### 7.3. Chuyển đổi đơn vị có kiểm soát

Ví dụ:
- 100 cm = 1 m.
- 1000 g = 1 kg.
- 1 inch = 2,54 cm.
- 1 L = 1000 mL.

Cần xác định:
- Đơn vị nguồn.
- Đơn vị đích.
- Độ chính xác.
- Quy tắc làm tròn.
- Ngữ cảnh đo.
- Người duyệt nếu thông số có ý nghĩa pháp lý hoặc an toàn.

Không chuyển đổi các đại lượng có định nghĩa khác nhau chỉ vì tên đơn vị tương tự.

### 7.4. Phân biệt giá trị danh nghĩa và giá trị đo

Một datasheet có thể công bố:
- Typical.
- Minimum.
- Maximum.
- Up to.
- Approximate.
- Rated.
- Peak.

Không bỏ các qualifier này. Ví dụ “tối đa 120 W” không tương đương “120 W liên tục trong mọi điều kiện”.

### 7.5. Đơn vị và locale

Dữ liệu lưu trữ nên dùng quy ước máy có thể xử lý ổn định; nội dung hiển thị theo locale. Ví dụ:
- 1,234.56 ở locale dùng dấu phẩy ngăn nghìn và dấu chấm thập phân.
- 1.234,56 ở locale dùng dấu chấm ngăn nghìn và dấu phẩy thập phân.

Không dùng chuỗi đã định dạng cho phép tính hoặc so sánh số học.

### 7.6. Không suy ra thông số còn thiếu

Không suy ra:
- Trọng lượng từ kích thước.
- Công suất từ điện áp nếu thiếu dòng điện và điều kiện.
- Dung lượng thực từ tên model.
- Chống nước từ ảnh sản phẩm.
- Tương thích từ một phiên bản gần giống.

Nếu thiếu, ghi “Chưa có thông tin được xác minh” hoặc không hiển thị trường đó theo quy tắc sản phẩm.

## 8. Chuẩn hóa danh mục thuộc tính theo ngành hàng

Mỗi ngành hàng cần một schema thuộc tính riêng. Một chiếc laptop và một chiếc ghế không thể dùng cùng một bộ thông số.

### 8.1. Điện tử tiêu dùng

Có thể gồm:
- Kích thước màn hình.
- Độ phân giải.
- CPU/GPU.
- RAM.
- Dung lượng lưu trữ.
- Kết nối.
- Cổng.
- Pin.
- Trọng lượng.
- Hệ điều hành.
- Bảo hành.

Phân biệt cấu hình theo SKU. Không dùng thông số của bản cao cấp cho toàn bộ model family.

### 8.2. Thời trang

Có thể gồm:
- Size.
- Màu.
- Chất liệu.
- Kiểu dáng.
- Dáng fit.
- Hướng dẫn chọn size.
- Xuất xứ.
- Hướng dẫn bảo quản.

Size cần có bảng quy đổi theo thị trường và hệ đo. Không tự coi size M của hai thương hiệu là giống nhau.

### 8.3. Nội thất

Có thể gồm:
- Chiều rộng.
- Chiều sâu.
- Chiều cao.
- Vật liệu.
- Màu hoàn thiện.
- Tải trọng.
- Khả năng lắp ráp.
- Kích thước đóng gói.

Phải phân biệt kích thước sản phẩm đã lắp với kích thước kiện hàng.

### 8.4. Mỹ phẩm và thực phẩm

Có thể gồm:
- Thành phần.
- Khối lượng/thể tích tịnh.
- Hạn sử dụng.
- Lô sản xuất.
- Hướng dẫn bảo quản.
- Cảnh báo.
- Thông tin dị ứng.
- Nguồn gốc và chứng nhận khi có căn cứ.

Không biến claim marketing như “an toàn tuyệt đối” hoặc “điều trị” thành thuộc tính kỹ thuật nếu không có cơ sở pháp lý và bằng chứng.

### 8.5. Phụ tùng và linh kiện

Có thể gồm:
- MPN.
- OEM reference.
- Model tương thích.
- Kích thước.
- Vật liệu.
- Thông số điện/cơ.
- Revision.
- Điều kiện lắp đặt.

Compatibility cần dựa trên tài liệu hãng hoặc kiểm thử. Không suy ra chỉ từ tên dòng xe hoặc model gần giống.

## 9. Quản lý biến thể và quan hệ giữa sản phẩm

Biến thể là nguyên nhân phổ biến gây trùng hoặc sai nội dung. Mỗi variant cần có định danh và thuộc tính riêng, nhưng vẫn phải liên kết về nhóm sản phẩm phù hợp.

### 9.1. Khi nào là variant?

Một biến thể thường vẫn là cùng một sản phẩm cơ bản nhưng khác lựa chọn như:
- Màu.
- Dung lượng.
- Kích thước.
- Chất liệu.
- Số lượng trong gói.
- Cấu hình kết nối.

Nếu thay đổi làm sản phẩm có mục đích, thiết kế hoặc model khác biệt đáng kể, có thể cần một product entity riêng thay vì variant.

### 9.2. Mỗi variant có dữ liệu gì?

Tùy ngành hàng, variant có thể có:
- Variant ID.
- SKU.
- GTIN riêng.
- MPN riêng.
- Color/size/capacity.
- Giá và tồn kho.
- Ảnh đại diện.
- URL hoặc lựa chọn trên trang.
- Trạng thái bán.

Không phải mọi biến thể đều phải có GTIN riêng nếu nhà sản xuất không cấp hoặc quy tắc ngành hàng không áp dụng. Không tự tạo mã.

### 9.3. URL variant

Có thể dùng:
- URL riêng cho mỗi variant.
- Query parameter chọn variant.
- URL chính với trạng thái lựa chọn qua client-side.

Dù chọn cách nào, phải kiểm tra:
- URL có thể chia sẻ và mở lại đúng variant không?
- Canonical có trỏ đúng thực thể?
- Google có thể khám phá variant quan trọng?
- Title, ảnh, giá và schema có cập nhật theo variant không?
- Không tạo vô số URL rác từ bộ lọc hoặc tổ hợp không hợp lệ.

### 9.4. Canonical và trang biến thể

Nếu mỗi variant có trang riêng và nội dung khác biệt hữu ích, có thể cân nhắc canonical self-referencing theo chiến lược indexability. Nếu các URL chỉ khác tham số nhưng đại diện cùng nội dung, cần quy tắc canonical rõ.

Không dùng canonical để gộp các variant có mã định danh, giá trị hoặc nhu cầu tìm kiếm khác nhau mà không đánh giá hệ quả.

### 9.5. ProductGroup

Schema.org và Google có hỗ trợ mô tả quan hệ sản phẩm biến thể bằng ProductGroup trong các trường hợp phù hợp. Cần khai báo thuộc tính chung ở nhóm và thuộc tính khác biệt ở variant theo tài liệu hiện hành.

Không đánh dấu một ProductGroup nếu các trang thực tế không thể hiện lựa chọn biến thể hoặc các sản phẩm không cùng nhóm.

## 10. Chuẩn hóa ảnh sản phẩm

Ảnh là một phần của dữ liệu sản phẩm. Ảnh sai variant hoặc sai góc nhìn có thể khiến người mua hiểu nhầm dù thông số chữ chính xác.

### 10.1. Bộ ảnh nên có

Tùy loại sản phẩm:
- Ảnh chính nhìn rõ sản phẩm.
- Ảnh góc trước/sau/bên.
- Ảnh chi tiết cổng, chất liệu hoặc bề mặt.
- Ảnh sản phẩm trong bối cảnh sử dụng.
- Ảnh kích thước hoặc sơ đồ.
- Ảnh bao bì nếu cần phân biệt.
- Ảnh từng biến thể.

Không dùng ảnh lifestyle thay ảnh chính nếu người mua không thể nhận diện chính xác sản phẩm.

### 10.2. Liên kết ảnh với đúng variant

Mỗi asset cần có:
- Asset ID.
- Product ID hoặc Variant ID.
- Góc chụp.
- Ngôn ngữ nếu có chữ trong ảnh.
- Thị trường.
- Phiên bản.
- Quyền sử dụng.
- Trạng thái duyệt.
- Ngày cập nhật.

Ảnh màu đen không được gắn cho variant màu bạc chỉ vì cùng model. Nếu ảnh đại diện là ảnh chung, cần nói rõ hoặc dùng ảnh đúng variant làm ảnh chính.

### 10.3. Chất lượng và tính trung thực

Kiểm tra:
- Sản phẩm không bị cắt mất phần quan trọng.
- Tỷ lệ và màu không bị chỉnh sai.
- Logo và phụ kiện đúng cấu hình.
- Ảnh không chứa thông tin lỗi thời.
- Không dùng watermark che sản phẩm.
- Không dùng hình minh họa thay cho sản phẩm thật nếu không ghi rõ.

### 10.4. Kích thước và định dạng

Nên có nhiều kích thước phục vụ thumbnail, gallery và zoom. Dùng định dạng phù hợp như JPEG, PNG, WebP hoặc AVIF tùy yêu cầu hiển thị và tương thích.

Cần:
- Đặt width/height hoặc aspect ratio.
- Tạo srcset/sizes khi phù hợp.
- Nén ảnh mà không làm mất chi tiết quan trọng.
- Dùng URL ổn định.
- Tránh ảnh quá nhỏ bị phóng lớn.
- Tránh file quá nặng làm chậm trang.

### 10.5. Tên file và alt text

Tên file nên mô tả sản phẩm và góc ảnh một cách tự nhiên, ví dụ:
- nova-tab-tn11-black-front.webp
- nova-tab-tn11-black-back.webp

Alt text mô tả nội dung ảnh cho người dùng sử dụng công nghệ hỗ trợ. Ví dụ: “Máy tính bảng Nova Tab TN-11 màu đen, góc nhìn mặt trước”. Không nhồi toàn bộ keyword hoặc lặp tên sản phẩm ở mọi ảnh nếu không cần.

### 10.6. Ảnh trùng và ảnh lỗi thời

Dùng checksum hoặc perceptual hash để phát hiện file trùng, nhưng vẫn cần kiểm tra vì hai ảnh gần giống có thể khác góc hoặc khác variant.

Khi thay ảnh:
- Cập nhật asset mapping.
- Kiểm tra CDN cache.
- Kiểm tra structured data image.
- Kiểm tra feed.
- Gỡ ảnh cũ nếu không còn đại diện.
- Giữ redirect hoặc URL ổn định khi cần.

## 11. Chuẩn hóa video sản phẩm

Video giúp người mua xem cách dùng, kích thước, chuyển động, lắp ráp và chi tiết không thể hiện rõ qua ảnh tĩnh.

### 11.1. Các loại video thường dùng

- Product overview.
- Demo tính năng.
- Hướng dẫn sử dụng.
- Lắp ráp hoặc cài đặt.
- So sánh phiên bản.
- Bảo dưỡng và vệ sinh.
- Unboxing.
- Video theo từng biến thể.

Mỗi video cần xác định sản phẩm và variant áp dụng. Video của bản có phụ kiện đi kèm không nên gắn với bản tiêu chuẩn nếu nội dung khiến người mua hiểu nhầm.

### 11.2. Metadata video

Lưu:
- Video ID.
- Product/Variant ID.
- Tiêu đề.
- Mô tả.
- Thumbnail.
- Thời lượng.
- Ngôn ngữ.
- Ngày phát hành.
- Provider.
- URL xem hoặc embed.
- Phụ đề/transcript.
- Trạng thái bản quyền.
- Trạng thái duyệt.

### 11.3. Video phải thể hiện đúng cấu hình

Kiểm tra:
- Màu và model trong video.
- Phụ kiện có trong hộp.
- Tính năng được trình diễn.
- Giao diện phần mềm theo phiên bản.
- Điều kiện thử nghiệm.
- Tuyên bố hiệu năng.
- Thị trường và ngôn ngữ.

Không dùng video của thế hệ cũ nếu cổng kết nối, kích thước hoặc tính năng đã thay đổi.

### 11.4. Thumbnail và phụ đề

Thumbnail cần nhận diện đúng sản phẩm, có chất lượng đủ rõ và truy cập được. Phụ đề cần khớp lời thoại và ngôn ngữ. Nếu video có thông tin kỹ thuật, transcript giúp người dùng tìm lại thông số nhưng không thay thế việc xác minh claim.

### 11.5. Liên kết video với Product và VideoObject

Trang sản phẩm có thể mô tả sản phẩm bằng Product structured data và video bằng VideoObject khi nội dung đáp ứng điều kiện. Cần bảo đảm:
- Video thực sự xuất hiện trên trang.
- Thumbnail đúng.
- Video metadata không mâu thuẫn.
- Video có thể truy cập.
- VideoObject không bị gắn nhầm sang sản phẩm khác.

Không coi VideoObject là thuộc tính thay thế cho Product. Hai thực thể mô tả hai đối tượng liên quan.

## 12. Lưu trữ và quản trị media asset

Khi catalog lớn, lưu file trong thư mục không đủ để quản lý quan hệ giữa sản phẩm, variant và media.

### 12.1. Asset registry

Một asset registry có thể lưu:
- Asset ID.
- File URL.
- File checksum.
- MIME type.
- Kích thước pixel hoặc duration.
- Product/Variant ID.
- Media role.
- Locale.
- Source.
- Rights/licensing.
- Approval status.
- Created/updated date.

### 12.2. Quy tắc đặt tên

Có thể dùng cấu trúc:

~~~text
{brand}-{model}-{variant}-{asset-role}-{sequence}.{ext}
~~~

Ví dụ:
- nova-tn11-black-front-01.webp
- nova-tn11-black-detail-port-02.webp
- nova-tn11-black-demo-vi.mp4

Tên file giúp người vận hành nhận diện nhưng không thay thế asset ID. Không đổi tên file thành định danh sản phẩm nếu điều đó làm URL không ổn định.

### 12.3. Rights và license

Lưu bằng chứng quyền sử dụng:
- Chủ sở hữu.
- Hợp đồng hoặc nguồn cấp.
- Phạm vi kênh.
- Thị trường.
- Thời hạn.
- Quyền chỉnh sửa.
- Quyền phân phối lại.

Không sử dụng ảnh hoặc video của nhà phân phối khác nếu không có quyền. Nội dung công khai trên website hãng không mặc nhiên có giấy phép tái sử dụng không giới hạn.

### 12.4. Quy trình duyệt asset

Trạng thái có thể gồm:
- Draft.
- Awaiting verification.
- Approved.
- Published.
- Expired.
- Rejected.

Chỉ asset đã được duyệt và gắn đúng thực thể mới được đưa vào trang sản phẩm và feed.

## 13. Product structured data và nguồn dữ liệu chuẩn

Product structured data giúp mô tả sản phẩm và offer cho công cụ tìm kiếm. Dữ liệu phải khớp với trang và catalog thực tế.

### 13.1. Các trường quan trọng

| Thuộc tính | Mục đích |
|---|---|
| name | Tên sản phẩm |
| description | Mô tả |
| image | Ảnh sản phẩm |
| brand | Thương hiệu |
| sku | SKU của nhà bán |
| mpn | Mã nhà sản xuất |
| gtin8/gtin12/gtin13/gtin14 | Mã GTIN theo độ dài |
| offers | Giá và điều kiện cung cấp |
| color | Màu |
| size | Kích thước |
| material | Chất liệu |
| model | Model |
| isVariantOf | Quan hệ với nhóm/biến thể |
| hasVariant | Các biến thể liên quan |

Chỉ khai báo trường có dữ liệu đúng. Không dùng SKU thay cho GTIN hoặc MPN.

### 13.2. Ví dụ Product JSON-LD

Ví dụ dưới đây dùng dữ liệu giả định. Mã định danh chỉ là placeholder để minh họa cấu trúc, không được sao chép vào sản phẩm thật.

~~~json
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Nova Tab TN-11 256 GB Wi-Fi màu đen",
  "description": "Máy tính bảng Nova Tab TN-11 cấu hình 256 GB, Wi-Fi, màu đen.",
  "image": [
    "https://www.example.com/images/nova-tn11-black-front.webp",
    "https://www.example.com/images/nova-tn11-black-back.webp"
  ],
  "brand": {
    "@type": "Brand",
    "name": "Nova"
  },
  "sku": "SHOP-TN11-BLK-256-WIFI",
  "mpn": "TN11-BLK-256-WIFI",
  "model": "TN-11",
  "color": "Đen",
  "additionalProperty": {
    "@type": "PropertyValue",
    "name": "Dung lượng lưu trữ",
    "value": "256 GB"
  },
  "offers": {
    "@type": "Offer",
    "url": "https://www.example.com/nova-tab-tn11-black-256/",
    "priceCurrency": "VND",
    "price": "12990000",
    "availability": "https://schema.org/InStock"
  }
}
~~~

Trong production:
- SKU phải là SKU thực của nhà bán.
- MPN phải đúng mã hãng.
- GTIN chỉ thêm khi đã xác minh.
- Giá và availability phải khớp trang.
- URL và ảnh phải truy cập được.
- Variant phải đúng màu và dung lượng.

### 13.3. ProductGroup và biến thể

Ví dụ khái quát về nhóm sản phẩm:

~~~json
{
  "@context": "https://schema.org",
  "@type": "ProductGroup",
  "name": "Nova Tab TN-11",
  "productGroupID": "TN-11",
  "additionalProperty": {
    "@type": "PropertyValue",
    "name": "Dung lượng lưu trữ",
    "value": "256 GB"
  },
  "variesBy": [
    "https://schema.org/color"
  ],
  "hasVariant": [
    {
      "@type": "Product",
      "name": "Nova Tab TN-11 256 GB màu bạc",
      "sku": "SHOP-TN11-SLV-256",
      "color": "Bạc"
    },
    {
      "@type": "Product",
      "name": "Nova Tab TN-11 256 GB màu đen",
      "sku": "SHOP-TN11-BLK-256",
      "color": "Đen"
    }
  ]
}
~~~

Ví dụ minh họa cách liên kết biến thể. Cấu trúc cuối cùng cần tuân thủ tài liệu Schema.org và hướng dẫn Google hiện hành về product variants. Mỗi variant cần dữ liệu riêng và trang phải cho phép người dùng chọn hoặc xem đúng biến thể đó.

### 13.4. Image và VideoObject

Product.image nên trỏ đến ảnh đại diện đúng sản phẩm. Nếu trang có video, VideoObject có thể mô tả video riêng và liên kết về trang hoặc sản phẩm theo cấu trúc phù hợp.

Không đưa URL video vào trường image. Không dùng ảnh thumbnail video làm ảnh sản phẩm chính nếu ảnh đó không đại diện rõ cho sản phẩm.

### 13.5. Structured data không thay thế nội dung

Không chỉ đưa thông số vào JSON-LD rồi bỏ khỏi trang. Người dùng cần nhìn thấy thông tin quan trọng; markup phải phản ánh nội dung hiển thị và tuân thủ chính sách của Google.

## 14. Đồng bộ catalog, trang sản phẩm và feed thương mại

Website, PIM, ERP và Merchant Center có thể có cấu trúc dữ liệu khác nhau. Cần xây mapping có kiểm soát.

### 14.1. Mapping field

Ví dụ:

| Canonical field | Website | Structured data | Merchant feed |
|---|---|---|---|
| product_name | H1/title | Product.name | title |
| brand | Brand label | Product.brand | brand |
| sku | Mã nội bộ hiển thị nếu phù hợp | Product.sku | id hoặc mã nội bộ theo feed |
| gtin | Mã vạch khi cần hiển thị | Product.gtin | gtin |
| mpn | Mã model/part | Product.mpn | mpn |
| color | Bộ chọn màu | Product.color | color |
| size | Bộ chọn kích thước | Product.size | size |
| main_image | Ảnh chính | Product.image | image_link |
| additional_images | Gallery | image array | additional_image_link |
| price | Giá hiển thị | Offer.price | price |
| availability | Tình trạng hàng | Offer.availability | availability |

Mapping cần theo tài liệu từng nền tảng. Không giả định tên trường hoặc quy tắc giống nhau hoàn toàn.

### 14.2. Giá và tồn kho phải đồng bộ

Giá có thể thay đổi nhanh hơn nội dung kỹ thuật. Cần có:
- Nguồn giá chuẩn.
- Thời điểm cập nhật.
- Cache policy.
- Kiểm tra trước checkout.
- Đồng bộ feed và schema.
- Cơ chế xử lý hết hàng.

Không để structured data khai báo InStock trong khi trang báo hết hàng.

### 14.3. Feed diagnostics

Theo dõi:
- Missing GTIN.
- Invalid GTIN.
- Brand/MPN mismatch.
- Price mismatch.
- Availability mismatch.
- Image crawl error.
- Landing page mismatch.
- Variant mismatch.
- Policy issue.

Sửa tại nguồn dữ liệu chuẩn rồi tái tạo feed, thay vì sửa thủ công từng file xuất nếu lỗi có tính hệ thống.

### 14.4. Merchant Center không phải nguồn duy nhất

Merchant Center diagnostics phản ánh yêu cầu của feed và chính sách mua sắm. Nó không thay thế audit nội dung trang, dữ liệu PIM hoặc khả năng crawl/index của website.

## 15. Quản lý dữ liệu thiếu, không áp dụng và chưa xác minh

Không phải mọi sản phẩm đều có mọi thuộc tính. Một trường trống có thể mang ba ý nghĩa khác nhau.

### 15.1. Phân biệt trạng thái dữ liệu

- **Known:** đã xác minh có giá trị.
- **Unknown:** chưa có dữ liệu.
- **Not applicable:** thuộc tính không áp dụng.
- **Pending verification:** có dữ liệu nhưng chưa xác minh.
- **Conflicting:** các nguồn mâu thuẫn.
- **Expired:** dữ liệu từng đúng nhưng đã hết hiệu lực.

Không dùng một chuỗi “N/A” cho mọi trạng thái vì hệ thống không thể phân biệt thiếu dữ liệu với không áp dụng.

### 15.2. Khi nào được bỏ trống?

Bỏ trống khi:
- Nhà sản xuất không công bố.
- Không có nguồn xác minh.
- Thuộc tính không áp dụng.
- Dữ liệu đang chờ xử lý.
- Có xung đột chưa giải quyết.

Không thay bằng số 0 nếu 0 có nghĩa là giá trị thực. Không tự điền GTIN, trọng lượng hoặc công suất bằng giá trị ước lượng.

### 15.3. Hiển thị trạng thái cho người dùng

Với thuộc tính quan trọng, có thể:
- Hiển thị giá trị đã xác minh.
- Ghi rõ “Nhà sản xuất chưa công bố”.
- Ẩn trường nếu không cần thiết.
- Ghi chú khác biệt theo phiên bản.
- Yêu cầu tư vấn nếu thông tin phụ thuộc cấu hình.

Không hiển thị dữ liệu nội bộ hoặc ghi chú chưa được duyệt.

## 16. Quy trình kiểm soát chất lượng dữ liệu

Một catalog cần các kiểm tra tự động và kiểm tra chuyên môn.

### 16.1. Kiểm tra cấu trúc

- Trường bắt buộc có mặt.
- Kiểu dữ liệu đúng.
- Độ dài và format hợp lệ.
- GTIN có độ dài và check digit phù hợp.
- Currency là mã hợp lệ.
- URL có scheme và host.
- Ảnh có MIME type phù hợp.
- Duration và dimensions không âm.

### 16.2. Kiểm tra quan hệ

- SKU không bị trùng trong phạm vi cần duy nhất.
- GTIN không gắn cho nhiều sản phẩm không liên quan.
- Variant thuộc đúng ProductGroup.
- Ảnh/video gắn đúng Product/Variant.
- MPN khớp manufacturer.
- Offer thuộc đúng sản phẩm và thị trường.
- URL canonical khớp thực thể.

### 16.3. Kiểm tra nghiệp vụ

Ví dụ:
- Laptop không có dung lượng RAM âm.
- Màn hình không có độ phân giải bằng 0.
- Màu variant phải nằm trong danh mục màu được duyệt.
- Ảnh chính phải tồn tại.
- Video phải ở trạng thái approved.
- Sản phẩm discontinued không được xuất hiện như hàng mới có sẵn.
- Giá bán không âm trừ trường hợp quy tắc đặc biệt được xác nhận.

Các quy tắc cần tùy ngành hàng và mô hình bán.

### 16.4. Kiểm tra chéo nội dung

So sánh:
- PIM với trang HTML.
- Trang HTML với JSON-LD.
- JSON-LD với feed.
- Ảnh gallery với variant.
- Video với model.
- Giá hiển thị với checkout.
- Mô tả với tài liệu nguồn.

Không chỉ kiểm tra file JSON có parse được. Cần xác minh ý nghĩa của dữ liệu.

### 16.5. Chấm điểm chất lượng dữ liệu

Có thể dùng các chiều:
- Completeness: mức độ đầy đủ.
- Accuracy: độ chính xác.
- Consistency: tính nhất quán.
- Validity: hợp lệ về format/quy tắc.
- Timeliness: độ mới.
- Uniqueness: không trùng lặp sai.
- Traceability: truy xuất nguồn.

Không dùng một điểm tổng duy nhất để che giấu lỗi nghiêm trọng. GTIN sai hoặc ảnh sai variant có thể là blocker dù phần lớn trường khác đầy đủ.

## 17. Quản lý vòng đời và thay đổi sản phẩm

Thông số và media có thể thay đổi khi hãng cập nhật model, firmware, bao bì hoặc thị trường.

### 17.1. Versioning

Lưu:
- Product data version.
- Datasheet revision.
- Effective date.
- Asset version.
- Change reason.
- Approver.
- Previous value.

### 17.2. Thay đổi nhỏ và thay đổi lớn

Thay đổi cách viết mô tả có thể không cần tạo variant mới. Nhưng thay đổi cấu hình, GTIN, MPN hoặc thông số quan trọng có thể cần thực thể hoặc phiên bản khác.

Cần có quy tắc xác định:
- Giữ cùng product ID.
- Tạo variant mới.
- Tạo model mới.
- Ngừng sản phẩm cũ.
- Redirect hoặc lưu trang lịch sử.

### 17.3. Ngừng bán

Khi sản phẩm discontinued:
- Cập nhật availability.
- Cập nhật nội dung tình trạng sản phẩm.
- Xử lý feed.
- Giữ trang nếu còn giá trị hỗ trợ hoặc tìm kiếm.
- Xem xét sản phẩm thay thế.
- Không hiển thị giá và tồn kho cũ như hiện tại.

### 17.4. Sản phẩm thay thế

Nếu có model kế nhiệm:
- Liên kết rõ model cũ và mới.
- So sánh khác biệt.
- Không đổi GTIN cũ thành GTIN mới.
- Không ghi thông số model mới vào trang model cũ.
- Cập nhật internal links và canonical theo chiến lược.

## 18. Tổ chức PIM và workflow quản trị

PIM (Product Information Management) giúp tập trung dữ liệu mô tả sản phẩm và phân phối ra nhiều kênh. PIM không tự bảo đảm dữ liệu đúng; quy trình và nguồn dữ liệu vẫn quyết định chất lượng.

### 18.1. Workflow tham khảo

1. Ingest dữ liệu từ hãng/nhà cung cấp.
2. Gắn nguồn và phạm vi áp dụng.
3. Map vào canonical schema.
4. Chuẩn hóa tên, đơn vị và taxonomy.
5. Kiểm tra định danh.
6. Liên kết ảnh/video.
7. Xử lý dữ liệu thiếu và xung đột.
8. Product owner duyệt.
9. Publish sang website/feed.
10. Monitor và cập nhật khi nguồn thay đổi.

### 18.2. Phân quyền

Có thể phân vai:
- Supplier: cung cấp dữ liệu.
- Data steward: chuẩn hóa và kiểm tra.
- Product specialist: xác minh kỹ thuật.
- Merchandiser: nội dung thương mại.
- Media manager: ảnh/video và bản quyền.
- SEO: cấu trúc trang, metadata và crawlability.
- Legal/compliance: claim và quy định.
- Publisher: phát hành.

Một người không nên tự xác nhận các claim kỹ thuật hoặc pháp lý nếu không có thẩm quyền.

### 18.3. Audit trail

Mỗi thay đổi quan trọng nên ghi:
- Field changed.
- Old value.
- New value.
- Source.
- Actor/system.
- Timestamp.
- Approval.
- Reason.

Audit trail giúp truy nguyên lỗi và khôi phục giá trị trước đó khi cần.

## 19. Đo lường hiệu quả chuẩn hóa dữ liệu sản phẩm

Mục tiêu không chỉ là tăng số trường đã điền. Cần theo dõi dữ liệu có giúp người dùng chọn đúng sản phẩm và giúp kênh phân phối hoạt động ổn định hay không.

### 19.1. Data quality metrics

- Tỷ lệ sản phẩm có brand đã xác minh.
- Tỷ lệ variant có SKU hợp lệ.
- Tỷ lệ sản phẩm có GTIN xác minh được khi áp dụng.
- Tỷ lệ trường kỹ thuật có nguồn.
- Tỷ lệ ảnh đúng variant.
- Tỷ lệ video đúng model.
- Tỷ lệ structured data khớp trang.
- Tỷ lệ feed item bị từ chối.
- Số lỗi dữ liệu theo supplier/category.

### 19.2. SEO và UX metrics

Theo dõi riêng:
- Product rich result eligibility/errors.
- Organic impressions/clicks.
- Landing page performance.
- Internal search refinement.
- Filter usage.
- Variant selection.
- Product return hoặc complaint liên quan sai mô tả nếu có.
- Conversion và add-to-cart.

Không kết luận structured data hoặc completeness trực tiếp làm ranking tăng chỉ vì hai chỉ số cùng cải thiện.

### 19.3. Ưu tiên theo rủi ro

Có thể ưu tiên:
1. Sai định danh GTIN/MPN.
2. Sai variant hoặc ảnh.
3. Sai thông số ảnh hưởng an toàn/tương thích.
4. Sai giá và availability.
5. Thiếu thuộc tính quan trọng để chọn hàng.
6. Lỗi structured data/feed.
7. Cải thiện cách viết và trình bày.

Lỗi có nguy cơ khiến khách mua nhầm cần xử lý trước lỗi trình bày nhỏ.

## 20. Ví dụ thực hành: chuẩn hóa laptop nhiều cấu hình

Một nhà bán có ba SKU của cùng dòng laptop:
- Bản A: 16 GB RAM, 512 GB SSD, màu bạc.
- Bản B: 32 GB RAM, 1 TB SSD, màu bạc.
- Bản C: 32 GB RAM, 1 TB SSD, màu xám đậm.

Nhà cung cấp gửi một datasheet chung, một bảng SKU và một thư mục ảnh có tên file khó hiểu.

### 20.1. Xác định nguồn

- Model và thông số CPU/màn hình: datasheet đúng revision.
- RAM và SSD: bảng cấu hình được hãng xác nhận.
- SKU: ERP của nhà bán.
- GTIN: nhãn/nguồn cấp mã chính thức.
- Màu: bảng variant và ảnh mẫu được duyệt.
- Ảnh: asset library sau khi mapping.

### 20.2. Chuẩn hóa trường

Tạo bản ghi riêng cho từng variant:
- Product family.
- Model.
- Variant ID.
- SKU.
- GTIN nếu xác minh được.
- MPN nếu có.
- RAM.
- Storage.
- Color.
- Main image.
- Gallery assets.

Thông số chung chỉ kế thừa nếu tài liệu xác nhận giống nhau.

### 20.3. Kiểm tra lỗi có thể gặp

- Ảnh màu xám đậm bị gắn cho bản bạc.
- GTIN của bản 16 GB được gắn cho bản 32 GB.
- Tên sản phẩm có 1 TB nhưng thuộc tính size vẫn là 512 GB.
- Schema Product dùng SKU nội bộ làm gtin.
- Feed dùng giá bản A cho bản B.

### 20.4. Hành động

- Chặn publish các variant có xung đột.
- Xác minh mã và ảnh với nguồn.
- Tạo lại mapping.
- Kiểm tra trang, schema và feed.
- Kiểm tra URL mở đúng variant.
- Lưu audit trail.

## 21. Ví dụ thực hành: chuẩn hóa ảnh và video của một sản phẩm gia dụng

Một máy lọc không khí có hai phiên bản:
- Model tiêu chuẩn không có cảm biến bụi mịn.
- Model Plus có cảm biến và màn hình hiển thị.

Thư mục media có ảnh chung của dòng, ảnh riêng của bản Plus và một video demo quay model cũ.

### 21.1. Phân loại asset

Mỗi ảnh/video cần gắn:
- Model/variant.
- Vai trò.
- Phiên bản.
- Ngày phát hành.
- Thị trường.
- Quyền sử dụng.
- Trạng thái duyệt.

### 21.2. Kiểm tra tính đúng

- Không dùng ảnh màn hình cảm biến cho bản tiêu chuẩn.
- Không dùng video model cũ nếu thiết kế hoặc chức năng đã đổi.
- Không đưa phụ kiện không đi kèm vào ảnh chính.
- Ghi rõ video là bản demo nếu sản phẩm chưa phát hành.
- Kiểm tra thumbnail và transcript.

### 21.3. Cập nhật trang và schema

- Product.image trỏ đến ảnh đúng variant.
- VideoObject mô tả video đang hiển thị.
- Description không tuyên bố model tiêu chuẩn có cảm biến.
- Feed dùng đúng ảnh chính.
- Gallery selector đổi ảnh theo variant.

### 21.4. Kiểm tra sau publish

Mở từng URL variant, chọn lại màu/cấu hình, kiểm tra ảnh, video, thông số, giá và schema. Đối chiếu với catalog để bảo đảm không có dữ liệu kế thừa sai.

## 22. Checklist chuẩn hóa dữ liệu sản phẩm

### Nguồn và quản trị
- [ ] Có source of truth cho từng nhóm thuộc tính.
- [ ] Có tài liệu hoặc URL bằng chứng.
- [ ] Có revision và ngày hiệu lực.
- [ ] Có người/hệ thống chịu trách nhiệm.
- [ ] Xung đột dữ liệu được xử lý trước publish.
- [ ] Có audit trail.

### Định danh
- [ ] SKU đúng phạm vi nhà bán.
- [ ] MPN đúng nhà sản xuất.
- [ ] GTIN có độ dài và check digit hợp lệ.
- [ ] GTIN được xác minh thuộc đúng sản phẩm.
- [ ] Brand và manufacturer không bị nhầm.
- [ ] Model và variant được tách rõ.
- [ ] Không dùng mã nội bộ làm GTIN.

### Thông số
- [ ] Thuộc tính phù hợp ngành hàng.
- [ ] Có đơn vị và định nghĩa.
- [ ] Giữ raw value và normalized value.
- [ ] Quy tắc làm tròn rõ.
- [ ] Qualifier như maximum/typical được giữ lại.
- [ ] Không suy đoán trường còn thiếu.
- [ ] Giá trị kế thừa được xác nhận.

### Biến thể
- [ ] Mỗi variant có ID ổn định.
- [ ] SKU/GTIN/MPN đúng variant khi áp dụng.
- [ ] Màu, size, dung lượng và cấu hình chính xác.
- [ ] URL mở lại đúng lựa chọn.
- [ ] Canonical và indexability được kiểm tra.
- [ ] Không gộp các model khác nhau thành variant tùy tiện.

### Ảnh và video
- [ ] Ảnh chính đúng sản phẩm/variant.
- [ ] Gallery có góc chụp hữu ích.
- [ ] Ảnh đủ rõ, không gây hiểu lầm.
- [ ] Alt text mô tả ảnh.
- [ ] Asset có ID, nguồn và quyền sử dụng.
- [ ] Video đúng model, cấu hình và phiên bản.
- [ ] Thumbnail, phụ đề và transcript phù hợp.
- [ ] URL media ổn định và crawl được.

### SEO và phân phối
- [ ] Product structured data khớp trang.
- [ ] ProductGroup/variant mapping đúng nếu sử dụng.
- [ ] Giá và availability đồng bộ.
- [ ] Feed mapping theo tài liệu nền tảng.
- [ ] Không có GTIN/MPN sai.
- [ ] Ảnh và video được truy cập công khai khi nội dung được công khai.
- [ ] Theo dõi lỗi Search Console và Merchant Center.

## 23. Tài liệu tham khảo chính thức

- [GS1 – GTIN standards](https://www.gs1.org/standards/id-keys/gtin): định danh thương phẩm và các dạng GTIN.
- [GS1 – Check digit calculator](https://www.gs1.org/services/check-digit-calculator): kiểm tra chữ số kiểm tra của mã GS1.
- [Google Search Central – Product structured data](https://developers.google.com/search/docs/appearance/structured-data/product): dữ liệu có cấu trúc cho trang sản phẩm.
- [Google Search Central – Product variants](https://developers.google.com/search/docs/appearance/structured-data/product-variants): mô tả quan hệ giữa các biến thể sản phẩm.
- [Google Merchant Center – Product data specification](https://support.google.com/merchants/answer/7052112): thuộc tính và quy tắc dữ liệu sản phẩm trong feed.
- [Schema.org – Product](https://schema.org/Product): vocabulary Product.
- [Schema.org – ProductGroup](https://schema.org/ProductGroup): mô tả nhóm sản phẩm và biến thể.
- [Schema.org – VideoObject](https://schema.org/VideoObject): mô tả video.
- [Google Search Central – Image SEO best practices](https://developers.google.com/search/docs/appearance/google-images): khả năng khám phá và tối ưu ảnh.
- [Google Search Central – Video SEO best practices](https://developers.google.com/search/docs/appearance/video): khả năng khám phá video.

Chuẩn hóa dữ liệu sản phẩm bắt đầu từ nguồn có thẩm quyền và kết thúc bằng việc kiểm chứng thông tin trên từng trang, biến thể và kênh phân phối. SKU, MPN và GTIN có vai trò khác nhau; thông số cần có đơn vị và phạm vi; ảnh/video phải gắn đúng model và phiên bản. Khi lưu được nguồn, giá trị gốc, quy tắc chuẩn hóa và lịch sử thay đổi, đội ngũ có thể sửa lỗi tại nguồn, giảm sai lệch giữa PIM, website, structured data và feed, đồng thời giúp người mua nhận diện đúng sản phẩm trước khi quyết định.
