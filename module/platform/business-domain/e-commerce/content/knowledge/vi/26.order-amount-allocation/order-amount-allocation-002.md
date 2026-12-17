# Xác định phần tiền khách thực trả cho từng đơn vị hàng

> **Trọng tâm bài học:** Xác định giá trị thực trả của từng phần đơn vị từ giá, ưu đãi và quy tắc làm tròn đã chốt, rồi nối đúng giá trị ấy với nguồn thu và quyền hoàn. **Nguyên tắc cốt lõi:** Giá được phân bổ không phải bằng chứng đã thu; mỗi phần lượng chỉ được giải quyết đúng quyền một lần, còn phí và nguồn tiền phải đối chiếu riêng.

## Mục tiêu học tập

- Phân biệt giá sau giảm của một đơn vị, tiền đã thu, nguồn đáp ứng và tiền đã hoàn bằng chứng cứ riêng.
- Tính phân bổ giảm từ dòng xuống đơn vị, xử lý phần dư để tổng các lần hủy/trả không vượt giá trị đã chốt.
- Lập bảng nguồn cho từng phần lượng, giữ đúng hạn mức và trạng thái khi hoàn nhiều nguồn.
- Kiểm chứng gửi lại yêu cầu, trả một phần và tiền đến muộn không tạo thêm nghĩa vụ, lượng hoặc quyền hàng.
- Viết tiêu chí nghiệm thu đối chiếu đồng thời giá món, phí, tiền thật và kết quả giải quyết quyền khách.

## 1. Vì sao giá trên một dòng đơn chưa đủ để quyết định tiền của một món?

Khách mua ba chiếc khăn và hai chiếc bình trong một đơn. Dòng khăn có giảm riêng, cả đơn còn dùng mã giảm, phí giao được tính một lần, khách trả bằng số dư quà tặng kết hợp thẻ. Sau khi nhận hàng, khách trả lại một chiếc khăn. Nhân viên không thể lấy giá niêm yết của khăn để hoàn, cũng không thể chia tổng tiền đơn cho năm sản phẩm. Hai cách đó đều có thể trả sai quyền lợi đã chốt khi mua.

Câu hỏi của bài là: **mỗi đơn vị hàng trong đơn đã được gán bao nhiêu giá trị thực trả, và con số ấy được dùng thế nào khi chỉ một phần đơn thay đổi?** Đây là bài phân tích nghiệp vụ thương mại điện tử. Không đi vào cách lưu bảng, viết API hay chọn kiểu số trong chương trình. Sản phẩm cần bàn giao là quy tắc có thể kiểm chứng bằng tiền, số lượng và quyết định của khách.

Cụm “tiền khách thực trả” dễ gây nhầm vì được dùng cho ít nhất ba câu hỏi:

- Mỗi món có giá trị sau giảm bao nhiêu trong thỏa thuận mua?
- Đến hiện tại khách đã trả được bao nhiêu tiền thật cho đơn?
- Nếu món được hủy hoặc trả hợp lệ thì khách có quyền nhận lại bao nhiêu, từ nguồn nào và đã nhận được bao nhiêu?

Ba câu hỏi liên quan nhưng không có cùng đáp án ở mọi thời điểm. Một chiếc khăn có giá trị sau giảm 162.000 đồng không có nghĩa cửa hàng đã thu đủ 162.000 cho chính khăn đó. Đơn có thể đang chờ thanh toán, trả một phần hoặc là đơn thu hộ. Tương tự, quyền hoàn 162.000 chưa có nghĩa khoản hoàn đã thành công.

Bài dùng cách gọi **giá trị thực trả được phân bổ cho đơn vị** để chỉ phần nghĩa vụ của món sau các ưu đãi được áp dụng theo chính sách. Khi nói **tiền đã thu**, **tiền đã hoàn** hoặc **tiền thu ròng**, bài sẽ ghi rõ. Không dùng một nhãn “đã trả” chung cho tất cả.

## 2. Chốt phạm vi của đơn vị và ảnh chụp giá

### 2.1. Đơn vị hàng khác dòng hàng và khác kiện giao

Một dòng có thể chứa nhiều đơn vị giống nhau. Ví dụ dòng L1 có số lượng 3 khăn thì giá trị dòng phải giải thích được đến ba phần đơn vị. Một kiện có thể chứa hai khăn của L1 cùng một bình của L2; kiện không làm hai sản phẩm tự có chung một đơn giá.

| Đối tượng | Câu hỏi nghiệp vụ | Không được suy thay |
|---|---|---|
| Dòng hàng | Tổng tiền của một nhóm hàng và số lượng đã chấp nhận là bao nhiêu? | Tổng dòng không tự là tiền của một đơn vị |
| Phần đơn vị | Một phần số lượng đủ điều kiện hủy/trả mang bao nhiêu giá trị? | Không luôn bằng giá niêm yết hoặc trung bình của cả đơn |
| Kiện giao | Những đơn vị nào được giao cùng một lần? | Tách kiện không tự nhân phí hoặc chia lại giảm giá |
| Khoản thu | Tiền nào đã được xác minh từ nguồn nào? | Có thu không đồng nghĩa món còn quyền giao |
| Quyền hoàn | Giá trị nào được công nhận phải trả lại? | Quyền hoàn không đồng nghĩa lần hoàn đã xong |

Phần đơn vị trong bài là một vị trí phân bổ nghiệp vụ ổn định, không bắt buộc mọi khăn đều có số sê-ri vật lý. Với hàng không định danh riêng, phải có quy tắc chọn phần số lượng nào được tiêu thụ khi giao, hủy hoặc trả. Quy tắc này đặc biệt quan trọng nếu chia tiền có dư một đồng.

### 2.2. Khóa căn cứ tại lúc chấp nhận mua

Bản phân bổ phải dựa trên đúng giá, lượng, ưu đãi và chính sách khách đã chấp nhận. Giá trên trang sản phẩm ngày trả hàng không sửa lại tiền của đơn cũ. Giỏ hàng khách đang chỉnh sửa cũng không phải căn cứ để giải thích một đơn đã được nhận.

Một ảnh chụp giá đủ dùng cho bài gồm:

1. Dòng hàng, biến thể, số lượng và đơn vị tính đã được chấp nhận.
2. Giá trước giảm; các giảm riêng và giảm chung được chấp thuận.
3. Phạm vi hàng đủ điều kiện cho từng ưu đãi, căn cứ phân bổ và thứ tự áp dụng.
4. Chính sách làm tròn đến đơn vị tiền có thể thanh toán và cách xử lý phần dư.
5. Phí được giữ riêng, cùng điều kiện hoàn phí.
6. Tổng nghĩa vụ mua sau ưu đãi; các nguồn tiền dự kiến hoặc đã thu được theo dõi riêng.
7. Quy tắc xử lý khi hủy/trả một phần: giữ phân bổ gốc hay tính lại theo điều khoản đã chốt.

Nếu mua theo khối lượng, theo chiều dài hoặc theo gói nhiều món, cần chốt phần lượng nhỏ nhất được trả và cách quy đổi. Không tự áp quy tắc “một chiếc” cho nửa kilôgam hàng cân. Với bộ sản phẩm chỉ được trả nguyên bộ, bài toán tiền của cấu phần vẫn có thể cần cho báo cáo, nhưng không tự tạo quyền trả lẻ cấu phần.

## 3. Phân biệt giảm giá, nguồn thanh toán và quyền lợi đến sau

### 3.1. Giảm nghĩa vụ không phải khách đã chuyển tiền

Giảm giá làm giảm số tiền khách phải đáp ứng theo thỏa thuận. Nguồn thanh toán đáp ứng nghĩa vụ ấy. Nếu dùng phiếu quà tặng như một phương tiện trả tiền theo chính sách cửa hàng, không được tự coi đó là giảm giá chỉ vì khách không rút thêm từ tài khoản ngân hàng hôm nay.

| Thành phần giả định | Ảnh hưởng trong mô hình của bài | Điều phải hỏi trước khi áp dụng |
|---|---|---|
| Giảm riêng cho sản phẩm | Giảm giá trị của dòng/đơn vị thuộc phạm vi | Áp trước hay sau mã toàn đơn? Có mức trần không? |
| Mã giảm toàn đơn | Được phân bổ xuống các phần đủ điều kiện | Căn cứ là giá nào, có món bị loại trừ không? |
| Phiếu quà tặng dùng để trả | Một nguồn đáp ứng nghĩa vụ sau giảm | Hoàn về phiếu hay theo phương án được phép nào? |
| Điểm được đổi để giảm giá | Giảm nghĩa vụ nếu chính sách định nghĩa như vậy | Có phân bổ giảm và hoàn điểm theo quyền riêng không? |
| Điểm dùng như nguồn trả | Một nguồn tiền/quyền thanh toán theo chính sách | Số đã dùng, số phục hồi và hạn mức được giải thích thế nào? |
| Hoàn thưởng nhận sau mua | Quyền lợi có vòng đời riêng | Đã thực nhận hay mới dự kiến? Có thay đổi quyền hoàn món không? |
| Phí bên thu tiền trừ vào tiền chuyển cho cửa hàng | Chi phí/đối soát của người bán trong ví dụ | Không tự trừ khỏi khoản khách đã trả nếu giá chấp nhận không quy định |

Không có một ánh xạ đúng cho mọi chương trình điểm hoặc ví. BA phải đọc đúng hợp đồng của chương trình đang phân tích. Bài dùng giả định rõ ràng để tính, không lấy tên “voucher”, “ví” hoặc “điểm” làm bằng chứng đủ.

### 3.2. Không trừ một quyền lợi hai lần

Nếu mã 114.000 đã được trừ trong giá từng đơn vị, không tiếp tục trừ 114.000 khỏi tổng khách trả lần nữa. Nếu phiếu quà tặng 264.000 là nguồn trả, việc khách trả thêm 792.000 bằng thẻ không làm tổng giá hàng chỉ còn 792.000.

Một lỗi khác là trừ khoản hoàn thưởng dự kiến ngay khi tính tiền món rồi đến lúc chương trình cấp thưởng lại ghi thêm một lợi ích nữa. Cần tách **giá trị đã dùng để chốt đơn** với **quyền lợi có thể phát sinh sau đó**. Chỉ thay đổi căn cứ hoàn khi chính sách được chấp nhận nói rõ tác động, không tự tạo khấu trừ tại lúc trả hàng.

### 3.3. Phí không biến thành giá món chỉ để dễ chia

Phí giao, phí dịch vụ hoặc phần chênh do phương thức cần có ý nghĩa riêng. Có thể phân bổ cho báo cáo hoặc chia nhóm giao theo chính sách, nhưng phải giữ khả năng giải thích khoản nào là hàng, khoản nào là phí. Việc chia 30.000 phí giao vào năm món để tính một “giá bình quân” không tự cho phép hoàn 6.000 phí khi khách trả một khăn.

Trong toàn bộ ca chính của bài, giá hàng đã bao gồm những thành phần phải tính theo giả định; không cộng thêm thuế ngoài bảng. Phí giao 30.000 được giữ riêng và không hoàn khi chỉ trả một phần. Bài không suy quy tắc thuế hoặc hóa đơn chung từ giả định này.

## 4. Mô hình tính từ dòng xuống đơn vị

### 4.1. Chuỗi tính cần giữ được dấu vết

Với dòng i, số lượng q và giá trước giảm p, có thể diễn đạt mô hình của một chính sách như sau:

```text
Giá trị dòng trước giảm = q × p
Căn cứ sau giảm riêng = Giá trị trước giảm − Giảm riêng được áp dụng
Giá trị hàng sau mọi giảm = Căn cứ sau giảm riêng − Phần giảm chung phân bổ
Tổng giá trị các phần đơn vị của dòng = Giá trị hàng sau mọi giảm của dòng
Tổng nghĩa vụ đơn = Tổng giá trị hàng sau giảm + Các phí phải trả riêng
```

Đây là mô hình cho chính sách ví dụ, không bắt buộc mọi khuyến mãi có cùng thứ tự. Nếu mã chỉ áp trên tiền trước giảm riêng hoặc không được cộng dồn, phải đổi chuỗi tính theo chính sách và lưu lý do. Không dùng công thức đẹp nhưng khác điều khách được hứa.

Cần đặc biệt phân biệt:

- **Số được giảm:** giá trị ưu đãi được chấp nhận.
- **Giá trị còn phải đáp ứng:** phần sau giảm của hàng/phí.
- **Số đã thu:** các khoản tiền thật đã được xác minh.
- **Số được gán từ nguồn:** phần một khoản thu đang đáp ứng nghĩa vụ cụ thể.
- **Số phải trả lại:** quyền hoàn đã có căn cứ, chưa chắc đã thực hiện xong.

### 4.2. Khi nào chia đều là đúng?

Chia đều giá trị dòng cho q là đúng khi các phần đơn vị có cùng quyền giá theo chính sách và không có ngoại lệ. Một dòng ba món giống nhau có thể được chia gần đều đến đồng, nhưng dòng “mua hai tặng một” có thể cần quy tắc khác. Hai cách đều có thể được doanh nghiệp chọn; không được đổi cách giữa lúc bán và lúc hoàn để có lợi cho người bán.

Ví dụ nếu doanh nghiệp chốt phân bổ giảm đều trên ba đơn vị, món được gọi là “tặng” trong lời quảng bá vẫn có thể mang một phần giá trị thực trả. Ngược lại, nếu hợp đồng xác định đơn vị tặng có giá trị bằng 0 và chỉ cho trả theo điều kiện đi kèm, cần thể hiện đúng điều đó. **Phân bổ tiền không thay thế quy định đủ điều kiện trả.**

Nếu hai đơn vị cùng SKU nhưng khác giá đã cam kết, khác lô ưu đãi hoặc khác lựa chọn cá nhân hóa, không gộp rồi lấy trung bình một cách máy móc. Phải còn phân biệt được phạm vi giá để biết khách đang trả phần nào.

### 4.3. Căn cứ và thứ tự của từng lần phân bổ

Một bản đặc tả nên nói đủ:

| Quyết định | Ví dụ mô tả đủ rõ | Mô tả không đủ |
|---|---|---|
| Phạm vi đủ điều kiện | Chỉ L1 và L2; không gồm phí giao | Chia cho toàn đơn |
| Căn cứ tỷ trọng | Tiền hàng còn lại sau giảm riêng | Theo giá trị hàng |
| Cấp phân bổ giảm | Phân xuống dòng trước, rồi xuống đơn vị | Phân bổ tự động |
| Thứ tự nhiều mã | Mã sản phẩm trước, mã toàn đơn sau | Áp các mã hiện có |
| Làm tròn | Đến 1 đồng, phần dư gán theo thứ tự ổn định đã chốt | Làm tròn thông thường |
| Giới hạn | Phần giảm của một đơn vị không vượt căn cứ còn lại | Không để số âm |
| Sau hủy/trả | Giữ nguyên phân bổ gốc trong ca này | Hệ thống tự tính lại |

Trường hợp căn cứ đủ điều kiện bằng 0, giảm vượt căn cứ hoặc dữ kiện làm tổng tiền âm phải có nhánh từ chối/đối chiếu, không tự chia cho 0 hoặc dồn hết chênh vào món cuối. Nếu giảm bị giới hạn ở một phần, cần chốt cách phân lại phần chưa dùng giữa các món còn đủ điều kiện.

Luồng kiểm tra dưới đây tách riêng cửa xác định giá, cửa xác minh khoản thu và cửa giải quyết hoàn tiền. Nếu bản gửi lại đã có kết quả chấp nhận, đọc lại đúng các phần đơn vị đã gắn với hồ sơ, không chọn phần lượng mới ở H.

```mermaid
flowchart TD
    A["Đọc phiên đơn và chính sách đã chấp nhận"] --> B["Tính giảm riêng rồi giảm chung theo đúng cơ sở"]
    B --> C["Chia giá trị dòng xuống phần đơn vị; gán phần dư ổn định"]
    C --> D{"Tổng đơn vị khớp dòng và tổng nguồn khớp phần đã đáp ứng?"}
    D -->|Không| E["Dừng chốt; đối chiếu phạm vi và chênh lệch"]
    D -->|Có| F["Lưu giá và quan hệ đơn vị với nguồn; giữ phí riêng"]
    F --> G{"Có quyết định hủy hoặc trả hợp lệ?"}
    G -->|Chưa| J["Giữ giá để tra cứu; quyền giao kiểm riêng"]
    G -->|Có| H["Chọn đúng phần lượng chưa được giải quyết theo hồ sơ"]
    H --> I["Đối chiếu thực thu, nguồn gán và nghĩa vụ hiện hành"]
    I --> K{"Có tiền phải trả lại đã đủ căn cứ?"}
    K -->|Chưa| L["Điều chỉnh nghĩa vụ; theo dõi tiền chưa rõ, không hoàn từ giả định"]
    K -->|Có| M["Lập hồ sơ cho cùng quyền hoàn theo từng nguồn và hạn mức"]
    M --> N{"Lần hoàn trước còn xử lý hoặc chưa rõ?"}
    N -->|Có| O["Tra cùng hồ sơ; không mở chồng phần tiền đã dành"]
    N -->|Không| P["Thực hiện phần quyền còn thiếu qua nguồn được phép"]
    O --> Q["Cập nhật theo bằng chứng; nhận trả và chất lượng theo dõi riêng"]
    P --> Q
```

D không xác nhận mọi nguồn dự kiến đều đã thu; chỉ kiểm phần tiền có căn cứ đã được gán. Với một đơn chưa thu đủ, vẫn lưu được giá đơn vị nhưng không được gán cho mọi món như thể cả đơn đã được đáp ứng. Ở Q, chỉ kết quả hoàn thành công mới tăng số đã giải quyết; một lệnh vừa gửi không làm khách được coi đã nhận đủ tiền.

## 5. Bộ dữ kiện xuyên suốt: từ 1.200.000 tiền hàng đến 1.056.000 phải trả

Cửa hàng Nắng có đơn `NANG-2602`, đồng Việt Nam. Mỗi khăn và bình là một đơn vị bán; được trả một phần theo điều kiện sau giao. Các con số dưới đây đều là dữ kiện giả định của bài, không phải giá bán thực tế.

### 5.1. Chính sách đã được khách chấp nhận

- L1 gồm 3 khăn, giá 200.000/khăn. Giảm riêng dòng L1 là 60.000, chia đều ba khăn.
- L2 gồm 2 bình, giá 300.000/bình; không có giảm riêng.
- Mã toàn đơn giảm cố định 114.000, chỉ áp cho L1 và L2. Căn cứ phân bổ là tiền hàng sau giảm riêng.
- Phí giao 30.000 giữ riêng, không được hưởng mã và không hoàn khi trả một phần.
- Khi trả một phần hợp lệ, giữ nguyên giá trị đơn vị và phân bổ ưu đãi gốc; không xét lại ngưỡng dùng mã, không thu thêm vì phần giữ giảm xuống dưới ngưỡng.
- Nguồn trả gồm phiếu quà tặng 264.000 và thẻ 792.000. Phiếu trong ca là nguồn thanh toán, không phải giảm giá.
- Chính sách phân bổ nguồn: mỗi thành phần hàng/phí được đáp ứng 25% từ phiếu và 75% từ thẻ. Khi hoàn một thành phần, hoàn đúng tỷ lệ nguồn đã gán cho thành phần đó.
- Một đơn vị chỉ được chấp nhận trả và giải quyết giá trị tương ứng một lần. Thông báo gửi lại không nhân số lượng hoặc số tiền.

### 5.2. Bảng từ dòng đến đơn vị

| Thành phần | Trước giảm riêng | Giảm riêng | Căn cứ chia mã | Mã toàn đơn phân bổ | Giá trị sau giảm |
|---|---:|---:|---:|---:|---:|
| L1: 3 khăn | 600.000 | 60.000 | 540.000 | 54.000 | 486.000 |
| L2: 2 bình | 600.000 | 0 | 600.000 | 60.000 | 540.000 |
| Tổng hàng | 1.200.000 | 60.000 | 1.140.000 | 114.000 | 1.026.000 |
| Phí giao | 30.000 | 0 | Không thuộc mã | 0 | 30.000 |
| Tổng nghĩa vụ | 1.230.000 | 60.000 | Không áp dụng | 114.000 | **1.056.000** |

Phân bổ mã của L1: `114.000 × 540.000 / 1.140.000 = 54.000`. L2 nhận 60.000. Giảm chung cộng lại đúng 114.000, không trừ thêm vào phí giao.

| Phần đơn vị | Giá ban đầu | Giảm riêng | Mã phân bổ | Giá trị thực trả |
|---|---:|---:|---:|---:|
| Mỗi khăn, 3 đơn vị | 200.000 | 20.000 | 18.000 | **162.000** |
| Mỗi bình, 2 đơn vị | 300.000 | 0 | 30.000 | **270.000** |

Kiểm tra: `3 × 162.000 + 2 × 270.000 = 1.026.000`; cộng phí 30.000 thành 1.056.000. Không lấy `1.056.000 / 5 = 211.200` làm tiền của từng món: số bình quân ấy vừa trộn hai loại hàng, vừa đưa phí giao vào mỗi món.

### 5.3. Bảng nguồn đã gán sau khi thu đủ

| Thành phần | Giá trị | Phiếu 25% | Thẻ 75% |
|---|---:|---:|---:|
| Một khăn | 162.000 | 40.500 | 121.500 |
| Ba khăn | 486.000 | 121.500 | 364.500 |
| Một bình | 270.000 | 67.500 | 202.500 |
| Hai bình | 540.000 | 135.000 | 405.000 |
| Phí giao | 30.000 | 7.500 | 22.500 |
| Tổng đơn, không cộng lại các dòng một món | **1.056.000** | **264.000** | **792.000** |

Các dòng “một khăn” và “ba khăn” là hai cách trình bày cùng phạm vi, không phải hai khoản cộng dồn. Bảng giúp phân biệt **giá trị của món** với **nguồn đã đáp ứng món**. Tổng khách bỏ thêm qua thẻ là 792.000, nhưng tổng nghĩa vụ được đáp ứng là 1.056.000.

## 6. Làm tròn xuống đơn vị mà không sinh hoặc mất tiền

### 6.1. Không nhân số đã làm tròn rồi bỏ chênh

Một dòng ba món có giá trị sau giảm đúng 100.000 đồng. Chia toán học ra 33.333,333… cho mỗi món. Nếu làm tròn mỗi món thành 33.333 rồi dùng cho mọi nghiệp vụ, tổng mới là 99.999. Nếu làm tròn cả ba lên 33.334 thì thành 100.002. Không thể vừa nói tổng dòng 100.000 vừa bỏ mặc các phần không cộng khớp.

Một chính sách mẫu có thể chọn:

```text
Phần U01: 33.334
Phần U02: 33.333
Phần U03: 33.333
Tổng:    100.000
```

Ca này dùng thứ tự ổn định U01, U02, U03 để gán phần dư. Đây là quy tắc giả định, không phải quy tắc bắt buộc duy nhất. Quan trọng là tổng khớp, cách chọn minh bạch và kết quả không đổi khi tải lại hoặc gửi lại.

### 6.2. Phải chốt quy tắc chọn phần lượng khi không có sê-ri

Với ba món đồng nhất, không thể yêu cầu nhân viên nhìn món vật lý để biết món nào “chứa một đồng dư”. Chính sách ca quy định: khi chấp nhận trả theo số lượng, lần đầu lấy các phần chưa được dùng cho trả/hủy theo thứ tự U01 rồi U02 rồi U03; liên kết lựa chọn ấy với hồ sơ đã chấp nhận.

- Trả 1 món lần đầu: quyền tiền 33.334.
- Trả thêm 1 món lần sau: quyền tiền 33.333.
- Trả 2 món ngay lần đầu: lấy U01 và U02, quyền tiền 66.667.
- Gửi lại cùng hồ sơ trả 2 món: vẫn U01 và U02, vẫn 66.667; không lấy tiếp U03.
- Trả nốt món cuối sau hồ sơ đầu: 33.333; tổng ba món 100.000.

Quy tắc phải xét cả phần đã giao, đã hủy và đã được chấp nhận trả. Với hai yêu cầu đồng thời, phần đã dành cho một hồ sơ còn có khả năng được chấp nhận phải được xét tại điểm chốt chung; không để cả hai cùng chiếm U01 rồi sinh hai quyền tiền. Bản gửi lại của cùng hồ sơ không được tính như một yêu cầu mới. Không được lấy một phần đã hủy trước giao để giải quyết trả hàng sau giao. Nếu doanh nghiệp dùng quy tắc khác để xử lý chênh một đồng, phải chỉ rõ quy tắc đó và kiểm chứng tổng qua mọi lần giải quyết.

### 6.3. Làm tròn nguồn tiền cũng phải cộng khớp

Nếu một đơn vị được chia cho hai nguồn mà không ra số đồng nguyên, cần phân bổ phần dư ở cấp nguồn. Không được làm tròn độc lập hai tỷ lệ rồi để tổng nguồn khác giá trị món. Các giới hạn phải đúng đồng thời:

- Tổng giá trị đơn vị bằng tổng dòng đã chốt.
- Tổng các nguồn gán cho đơn vị bằng giá trị được đáp ứng của đơn vị.
- Tổng gán cho từng nguồn không vượt tiền thật hoặc quyền nguồn hợp lệ.
- Tổng đã hoàn và phần còn bị giữ cho hoàn của nguồn không vượt hạn mức tương ứng.

Việc bù chênh bằng cách sửa món cuối đã giao hoặc đã hoàn sẽ viết lại quyền cũ. Nếu cần điều chỉnh do phát hiện sai, phải có quyết định đính chính, phạm vi và hồ sơ riêng; không âm thầm thay số đã cam kết chỉ để báo cáo cuối khớp.

## 7. Từ giá trị đơn vị đến tiền đã thu và quyền hoàn

### 7.1. Đơn chưa trả đủ không biến phân bổ giá thành bằng chứng thu

Giữ bộ NANG-2602 nhưng xét một nhánh độc lập: nguồn thẻ mới chỉ xác minh thu 500.000; phiếu chưa được dùng, không có khoản thu khác. Giá trị sau giảm của mỗi khăn vẫn là 162.000 theo ảnh chụp mua. Tuy nhiên không thể viết “đã thu 162.000 cho cả ba khăn và 270.000 cho cả hai bình” vì tổng đó vượt 500.000.

Cần hỏi chính sách phân bổ tiền đã thu:

- Có cho đáp ứng từng phần hàng hay chỉ cho đủ toàn đơn rồi mới giao?
- 500.000 được gán cho phần nào, có phần chưa gán không?
- Có đang tồn tại lần thử khác chưa rõ kết quả, không được coi như chưa thu để mở lần mới tùy tiện không?
- Khi hủy một món trước thu đủ, thay đổi nghĩa vụ và khoản cần trả lại được quyết định thế nào?

Không được tự lấy “đã thu / tổng đơn” làm tỷ lệ hoàn của mọi món nếu doanh nghiệp không có chính sách đó. Với mô hình chỉ giao khi trả đủ, tiền phân bổ cho món phục vụ đối chiếu không tự mở quyền giao lẻ.

### 7.2. Giảm nghĩa vụ không phải lúc nào cũng chuyển tiền về khách ngay

Nếu trước khi thu đủ khách được chấp nhận hủy một khăn, nghĩa vụ giảm 162.000 theo chính sách giữ phân bổ gốc của ca. Nhưng tiền thực phải hoàn cần tính trên tiền đã thu và cách phân bổ hiện hành. Không phải cứ giảm 162.000 là gửi ngay một khoản hoàn 162.000 bất kể đã thu bao nhiêu.

Ví dụ nhánh này chưa thu đồng nào: hủy một khăn làm nghĩa vụ từ 1.056.000 xuống 894.000; chưa có tiền phải hoàn từ nguồn thu. Nếu đã thu đủ toàn đơn và không có điều chỉnh khác: cùng hủy đó tạo quyền hoàn 162.000. Nếu tiền đến muộn theo tổng cũ sau khi giảm nghĩa vụ, phải ghi đủ tiền thật rồi xử lý phần thừa, không sửa khoản thu để giả như chỉ thu 894.000.

### 7.3. Thu hộ và phí đối tác không đổi giá thực trả của món

Với đơn thu hộ, trước giao khách chưa chuyển tiền có thể là trạng thái đúng. Giá trị đơn vị vẫn là căn cứ cho số phải thu theo phần giao được phép. Sau khi đối tác thu đủ từ khách, khoản đối tác chưa chuyển về cửa hàng là câu hỏi đối soát khác, không có nghĩa khách chưa trả tiền món ấy.

Trong bài này, phí đối tác hoặc phí bên thu tiền do cửa hàng chịu không được trừ khỏi quyền hoàn đã chấp nhận của khách. Nếu một hợp đồng thực có phí khách chịu riêng, phải thể hiện chính sách, sự chấp nhận và điều kiện hoàn riêng ngay từ đầu; không lấy số tiền cửa hàng nhận ròng làm giá trị món một cách mặc định.

## 8. Ví dụ hoàn chỉnh: trả hai khăn nhưng không làm đơn còn lại thiếu tiền

### 8.1. Đầu vào và kết quả mong đợi

Dùng đúng NANG-2602 đã thu đủ phiếu 264.000 và thẻ 792.000, đã giao 3 khăn và 2 bình. Khách đủ điều kiện trả 2 khăn. Phí giao không hoàn, ưu đãi không bị tính lại; một khăn có quyền tiền 162.000. Chưa có trả, hoàn hoặc tranh chấp nào khác.

Hồ sơ trả `RET-2602-A` được chấp nhận cho đúng 2 khăn. Tổng quyền hoàn là `2 × 162.000 = 324.000`, gồm phiếu 81.000 và thẻ 243.000. Việc cửa hàng nhận lại hai khăn và xác định chất lượng bán lại được theo dõi riêng, không suy rằng hoàn xong thì tồn có thể bán tự tăng hai.

| Mốc | Sự kiện có bằng chứng | Tiền và quyền phải quan sát |
|---|---|---|
| R0 | Chốt ảnh giá và thu đủ hai nguồn | Tổng nghĩa vụ gốc 1.056.000; mỗi khăn 162.000; nguồn gán theo bảng |
| R1 | Giao đúng 3 khăn, 2 bình | Có bằng chứng lượng đã giao; không đổi giá đơn vị vì tách kiện |
| R2 | Chấp nhận RET-2602-A cho 2 khăn | Một quyền trả 2 khăn; một tổng quyền hoàn 324.000 theo hai nguồn |
| R3 | Phục hồi phiếu 81.000 thành công; hoàn thẻ 243.000 còn xử lý | Đã giải quyết 81.000, còn 243.000; chưa báo khách đã nhận đủ 324.000 |
| R4 | Khách gửi lại cùng yêu cầu, tin thu thẻ cũ đến lại | Không thêm khăn trả, không tăng thu, không sinh khoản hoàn độc lập |
| R5 | Nguồn thẻ xác nhận hoàn 243.000 thành công | Tổng hoàn 324.000; thu ròng 732.000; quyền tiền của hai khăn đã giải quyết đủ |
| R6 | Cùng tin hoàn thẻ được gửi lại | Tổng hoàn vẫn 324.000; không phục hồi phiếu hoặc hoàn thẻ lần hai |

Đối chiếu phần giữ lại:

```text
Một khăn giữ lại:           162.000
Hai bình giữ lại:           540.000
Phí giao không hoàn:         30.000
Giá trị giữ lại hợp lệ:     732.000

Thu gốc:                 1.056.000
Hoàn phiếu:                 81.000
Hoàn thẻ:                  243.000
Thu ròng:                  732.000
```

Theo nguồn, phiếu còn phục vụ phần giữ `264.000 − 81.000 = 183.000`; thẻ còn `792.000 − 243.000 = 549.000`; tổng 732.000. Không đòi khách trả thêm 324.000 chỉ vì thu ròng thấp hơn tổng gốc: quyền trả hàng đã làm thay đổi giá trị được giữ lại.

Bộ tiêu chí bàn giao ngắn sau dùng chính chuỗi R0–R6, không nối thêm khoản CARD-EX của nhánh khác:

| Mã | Cho trước – Khi | Kết quả cần quan sát và lý do |
|---|---|---|
| VM1 | Hai nguồn đã thu đủ, RET-2602-A được chấp nhận cho 2 khăn | Quyền 324.000 gắn đúng hai phần lượng; phiếu 81.000, thẻ 243.000, vì mỗi khăn 162.000 và nguồn đã gán 25%/75% |
| VM2 | Phiếu đã phục hồi 81.000, hoàn thẻ 243.000 chưa rõ; khách hỏi lại | Giữ phần thẻ đang xử lý, đã giải quyết chỉ 81.000; tra cùng hồ sơ, không thêm lần hoàn độc lập vì chưa chứng minh lần cũ không thể tiếp tục |
| VM3 | Nguồn thẻ xác nhận hoàn xong rồi gửi lại cùng kết quả | Tổng hoàn 324.000, giá trị giữ 732.000; không phục hồi phiếu lần hai, vì bản tin không tạo quyền mới |
| VM4 | Sau trả hai khăn, nhân viên dùng tổng gốc để nhắc khách bù 324.000 | Chặn nhắc sai; đối chiếu 183.000 từ phiếu và 549.000 từ thẻ đang phục vụ phần giữ, vì nghĩa vụ đã điều chỉnh chứ không phát sinh thiếu tiền |

### 8.2. Những lựa chọn thiết kế cần giải thích được

1. **Neo giá vào đơn vị gốc:** hai khăn được hoàn 324.000, không phải 400.000 theo niêm yết và không phải 422.400 theo bình quân tổng đơn.
2. **Giữ phí tách khỏi hàng:** 30.000 không tự chia thành 6.000 mỗi món để hoàn theo số lượng; quyết định không hoàn phí của ca được áp riêng.
3. **Giữ nguồn đã gán:** 81.000 và 243.000 không bị đổi tùy tiện thành toàn bộ tiền mặt hoặc toàn bộ thẻ; mỗi nguồn có trạng thái giải quyết riêng.
4. **Nhận diện cùng quyền trả:** R4 và R6 không tiêu thụ thêm phần số lượng hoặc mở hai quyền hoàn mới.
5. **Tách tiền khỏi chất lượng hàng trả:** sổ tiền khép được ở R5, nhưng quyền bán lại hai khăn còn phụ thuộc luồng nhận trả và kiểm tra thực tế.

### 8.3. Nhánh ngoại lệ độc lập: thêm một khoản thu thẻ thật

Không cộng nhánh này vào bảng R0–R6. Giả sử trước khi trả hàng, ngoài hai nguồn đã nêu, khách còn bị thu thêm một khoản thẻ `CARD-EX` 1.056.000 do một lần thanh toán khác thật sự thành công. Đây không phải tin lặp của khoản thẻ 792.000.

Giá trị đơn vị vẫn như cũ; không nhân đôi lượng khăn hoặc bình. Tổng thu thật thành 2.112.000. Theo chính sách ca, CARD-EX không được gán cho hàng mà phải hoàn toàn bộ vì thu thừa. Nếu sau đó trả 2 khăn hợp lệ, có hai nhóm nghĩa vụ khác nguyên nhân:

- Thu thừa: 1.056.000 từ CARD-EX.
- Trả 2 khăn: 324.000 từ phiếu/thẻ đã gán ban đầu.

Khi cả hai được giải quyết hết, tổng hoàn là 1.380.000, thu ròng vẫn 732.000. Không lấy việc đã hoàn khoản thu thừa để phủ nhận quyền hoàn hai khăn; cũng không hoàn 1.380.000 vào riêng khoản thẻ ban đầu chỉ 792.000. Mỗi quyền phải bám nguồn, phạm vi và hạn mức của nó.

## 9. Hủy một phần, thay đổi chính sách và giới hạn của phân bổ

### 9.1. Giữ phân bổ gốc và tính lại là hai mô hình khác nhau

Ca chính chọn giữ nguyên giá trị đơn vị khi trả một phần. Một chương trình khác có thể quy định thu hồi ưu đãi khi phần giữ không còn đủ điều kiện. Khi đó phải chốt rõ điều chỉnh được áp cho phần nào, mức nào, có giới hạn gì và khách đã đồng ý ra sao. Không được vừa dùng ví dụ giữ nguyên để hứa hoàn, vừa âm thầm dùng mô hình tính lại để giảm số hoàn.

Nếu mô hình có tính lại, phải giữ cả căn cứ gốc và quyết định điều chỉnh để giải thích được chênh lệch. Tổng tiền hoàn không thể được suy chỉ từ số lượng món trả khi các điều khoản làm thay đổi phần giữ. Bài không khuyến nghị lựa chọn một chính sách ưu đãi cụ thể; bài yêu cầu chính sách nào được chọn phải nhất quán và có thể nghiệm thu.

### 9.2. Đổi hàng không tự làm giá món cũ biến mất

Khách có thể đổi một bình sang biến thể khác. Cần tách quyền trả/giá trị món cũ, giá trị món mới, chênh lệch phải đáp ứng và các khoản tiền thật. Không sửa đơn giá bình cũ theo giá biến thể mới rồi mất dấu số khách từng trả.

Nếu món mới chưa có nguồn hoặc khách chưa chấp nhận chênh lệch, việc món cũ mang giá trị 270.000 không tự cho phép giao một món thay thế giá bất kỳ. Giá trị tiền là một điều kiện, còn ý định mua và quyền hàng phải được xét riêng.

### 9.3. Sản phẩm cuối và giao cạnh tranh với hủy

Hai khách cùng nhìn thấy bình cuối. Một phân bổ 270.000 hợp lệ cho bình không phải bằng chứng đã giữ được bình. Khi giữ chỗ, hủy hoặc giao đồng thời, cần một kết luận quyền hàng nhất quán cho từng phần số lượng. Không được vừa hoàn giá trị một bình đã hủy vừa cho kho giao lại bình ấy theo lệnh cũ.

Gửi lại yêu cầu đặt NANG-2602 không tạo thêm đơn, không thêm một bộ phân bổ có hiệu lực và không tiêu thụ thêm mã. Nếu lần mua mới thực sự được khách xác nhận, đó là hồ sơ mới có giá và nguồn riêng; không coi một mã yêu cầu mới bất kỳ là bằng chứng khách muốn mua gấp đôi.

## 10. Hồ sơ bàn giao để nhiều bộ phận dùng cùng một con số

### 10.1. Một bảng giá không đủ nếu thiếu phạm vi

BA nên bàn giao một bộ kết quả có thể nối từ món đến dòng, đơn và nguồn tiền. Không cần áp đặt tên bảng hoặc cấu trúc hệ thống, nhưng phải chỉ ra bằng chứng nào cho phép đối chiếu.

| Nhóm thông tin | Nội dung cần nhìn thấy | Câu hỏi kiểm tra |
|---|---|---|
| Phiên mua đã chấp nhận | Giá, lượng, ưu đãi, phí, điều khoản | Có dùng nhầm giỏ mới hoặc giá hiện tại không? |
| Phân bổ dòng | Căn cứ, phần giảm, giá trị sau giảm | Cộng về tổng ưu đãi và tổng đơn được không? |
| Phân bổ đơn vị | Phần giá, chênh làm tròn, thứ tự ổn định | Trả lẻ nhiều lần có khớp toàn dòng không? |
| Nguồn đáp ứng | Khoản thu, phần gán, phần chưa gán/thừa | Có lấy một đồng phục vụ hai phạm vi không? |
| Quyết định số lượng | Đã giao, đã hủy, được trả và còn quyền | Cùng đơn vị đã bị dùng cho hai yêu cầu không? |
| Nghĩa vụ hoàn | Lý do, nguồn, phần đã xong và còn xử lý | Có hoàn hai lần hoặc vượt nguồn không? |
| Ngoại lệ/đính chính | Dữ kiện sai, quyết định có thẩm quyền, phiên mới | Có sửa lịch sử âm thầm để khớp báo cáo không? |

### 10.2. Màn hình cho khách và màn hình vận hành

Khách cần hiểu giá thực trả và tiền được hoàn, nhưng không nhất thiết phải thấy mọi mã nội bộ. Thông tin nên đủ giải thích ví dụ “2 khăn × 162.000 = 324.000; trong đó 81.000 về phiếu, 243.000 về thẻ”. Khi mới hoàn phiếu, không báo “đã hoàn đủ” nếu thẻ còn xử lý.

Nhân viên hỗ trợ cần thấy căn cứ và phạm vi để không suy từ một con số tổng. Ví dụ “đã hoàn 1.056.000” trong nhánh thu thừa không giải thích quyền trả hai khăn; phải nhìn được lý do từng khoản. Tương tự, tài chính nhận ròng ít hơn do phí không phải lý do tự đổi giá trị khăn xuống thấp hơn 162.000.

Chỉ hiển thị dữ liệu thanh toán cần thiết và được phép. Bản phân bổ cần tham chiếu khoản thu, không cần sao chép thông tin thẻ nhạy cảm hoặc thông tin đăng nhập vào hồ sơ học tập hay phiếu hỗ trợ.

## 11. Bộ tiêu chí nghiệm thu theo tiền, số lượng và quyền

Các tiêu chí dưới đây dùng chính sách NANG-2602; khi áp cho một chương trình khác cần thay dữ kiện và điều khoản tương ứng, không chỉ thay tên mã.

| Mã | Cho trước – Khi | Kết quả bắt buộc |
|---|---|---|
| AC01 | L1 có 600.000 trước giảm và giảm riêng 60.000; áp mã 114.000 theo căn cứ sau giảm riêng | L1 nhận 54.000, L2 nhận 60.000; phí không nhận phần mã |
| AC02 | Phân bổ L1 486.000 cho 3 khăn cùng quyền giá | Mỗi khăn 162.000; tổng ba phần đúng 486.000 |
| AC03 | L2 có 2 bình, giá trị sau giảm 540.000 | Mỗi bình 270.000, không lấy giá bình quân của cả đơn |
| AC04 | Phiếu 264.000 là nguồn trả, thẻ 792.000 đã thu đủ | Nghĩa vụ được đáp ứng 1.056.000, không giảm giá hàng thêm 264.000 |
| AC05 | Chính sách nguồn 25%/75%; chấp nhận trả 2 khăn | Quyền hoàn 324.000 gồm phiếu 81.000, thẻ 243.000 |
| AC06 | Phiếu đã phục hồi 81.000, hoàn thẻ còn xử lý | Đã giải quyết 81.000; còn 243.000; chưa thông báo hoàn đủ |
| AC07 | Cùng yêu cầu RET-2602-A được gửi lại | Cùng hai phần đơn vị, cùng quyền 324.000; không thêm lượng trả hoặc lần hoàn độc lập |
| AC08 | Cùng kết quả hoàn thẻ được gửi lại sau khi xong | Tổng hoàn vẫn 324.000, thu ròng 732.000 |
| AC09 | Sau trả hai khăn, giá niêm yết hoặc mã hiện tại thay đổi | Vẫn dùng phân bổ gốc theo chính sách; không đòi thêm cho phần giữ |
| AC10 | Chỉ có trả một phần, phí giao không hoàn theo ca | Không tự thêm 12.000 phí vào hoàn do hai trong năm món được trả |
| AC11 | Dòng ba phần có tổng 100.000 và chính sách dư ổn định | Các phần 33.334, 33.333, 33.333; trả hết qua nhiều hồ sơ đúng 100.000 |
| AC12 | Gửi lại cùng hồ sơ trả U01/U02 | Không chuyển sang lấy U03 và không tăng tổng hoàn |
| AC13 | Đơn chưa thu đồng nào; hủy một khăn hợp lệ | Nghĩa vụ giảm 162.000; chưa tạo hoàn từ khoản thu không tồn tại |
| AC14 | Có khoản thu thật bổ sung CARD-EX 1.056.000 | Ghi đủ thu thật và nghĩa vụ thừa; không nhân lượng hàng hoặc phân bổ giá món |
| AC15 | Bình cuối đã bị hủy hợp lệ và cấp quyền cho khách khác; tin tiền cũ tới | Không khôi phục quyền giao từ riêng phân bổ 270.000 hoặc nhãn đã thu |
| AC16 | Tách đơn thành nhiều kiện | Tổng phí vẫn theo thỏa thuận; giá đơn vị không bị chia lại chỉ vì cách đóng kiện |
| AC17 | Một phần đơn vị đã được chấp nhận hủy hoặc trả | Yêu cầu tiếp theo không được dùng lại phần ấy để phát sinh quyền tiền thứ hai |
| AC18 | Phí bên thu tiền làm tiền về cửa hàng thấp hơn tiền khách trả | Không tự khấu trừ khỏi giá thực trả hoặc quyền hoàn của món trong chính sách ca |

Nghiệm thu không dừng ở việc nhãn cuối đúng. Cần nhìn cả tổng tiền, nguồn, số lượng và các tác động lặp. Nếu báo đã hoàn 324.000 nhưng thực tế vừa phục hồi phiếu 324.000 vừa hoàn thẻ 324.000, màn hình đúng không cứu được kết quả sai.

## 12. Lỗi thường gặp và cách sửa

| Lỗi phân tích hoặc hành vi | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lấy giá niêm yết làm tiền hoàn | Khách được hoàn cả phần chưa trả hoặc bị điều chỉnh sai ưu đãi | Neo vào phiên giá và phần giảm đã gán cho đơn vị |
| Chia tổng tiền đơn đều mọi món | Món rẻ/món đắt bị đồng giá, phí bị hòa vào hàng | Phân bổ theo đúng căn cứ từng ưu đãi, giữ phí có ý nghĩa riêng |
| Xem phiếu quà tặng là mã giảm | Giá hàng bị giảm hai lần và mất nguồn hoàn | Phân loại theo hợp đồng chương trình trước khi tính |
| Trừ hoàn thưởng dự kiến vào giá ngay | Quyền sau mua bị dùng làm căn cứ giảm quyền hiện tại | Theo dõi thưởng riêng, chỉ áp tác động được chốt |
| Dùng tiền về ròng sau phí làm tiền khách trả | Đòi khách bù phí hoặc hoàn thiếu | Tách thu gốc, phí người bán và tiền quyết toán |
| Làm tròn từng đơn vị mà không kiểm tổng | Sinh hoặc mất một vài đồng qua nhiều lần trả | Giữ chính sách phần dư và kiểm tổng dòng/đơn |
| Lần nào cũng làm tròn món trả lên | Tổng hoàn có thể vượt dòng đã trả | Gắn tiền với phần đơn vị ổn định và lượng đã được dùng |
| Dồn chênh vào món cuối đã hoàn | Viết lại quyền khách và làm báo cáo lịch sử thay đổi | Chốt phân bổ trước; đính chính cần quyết định riêng |
| Một dòng nhiều giá nhưng chỉ giữ đơn giá trung bình | Không biết phần khách trả thuộc quyền giá nào | Tách phạm vi giá hoặc giữ dấu vết đủ để nhận diện |
| Giá trị sau giảm được coi là tiền đã thu | Giao khi chưa trả đủ hoặc hoàn khi chưa có tiền | Tách nghĩa vụ, thu thật và phân bổ nguồn |
| Giảm nghĩa vụ là lập hoàn ngay toàn bộ phần giảm | Hoàn vượt tiền thật hoặc chồng nghĩa vụ | Đối chiếu các khoản thu, hoàn và phần còn hiệu lực |
| Gửi lại yêu cầu trả lại chọn phần đơn vị mới | Một món/nhóm món được giải quyết nhiều lần | Trả cùng kết quả của hồ sơ đã nhận, không tiêu thụ lượng mới |
| Cùng tổng hoàn là coi cùng một quyền | Hoàn thừa bị dùng để từ chối hoàn trả hàng | Giữ nguyên nhân, nguồn và phạm vi từng nghĩa vụ |
| Tách kiện làm chia lại mọi ưu đãi | Giá trị món thay đổi dù thỏa thuận mua không đổi | Giữ ảnh chụp giá, chỉ phân phí theo chính sách đã chốt |
| Có tiền món là cho giao sản phẩm cuối | Giao hàng đã hủy hoặc đã thuộc khách khác | Kiểm quyền hàng và điểm quyết định hiện hành riêng |
| Hoàn xong là đưa hàng trả vào khả dụng | Bán lại hàng chưa nhận hoặc chưa kiểm chất lượng | Tách luồng tiền và luồng nhận trả/đánh giá hàng |

## 13. Bài thực hành

Các bài độc lập, không cộng thu/hoàn hoặc số lượng từ bài này sang bài khác. Giải bằng chính sách đã nêu trong từng đề, không tự thêm phí hoặc thuế.

### Bài 1. Hai loại hàng và hai lớp giảm

Đơn `UNIT-B1` có L1: 2 áo giá 250.000/áo, giảm riêng dòng 50.000; L2: 1 túi giá 300.000, không giảm riêng. Mã toàn đơn giảm 75.000, phân theo tỷ trọng tiền hàng sau giảm riêng, không gồm phí giao 25.000. Đã thu đủ một nguồn, không hoàn phí khi trả một phần, giữ phân bổ gốc.

Yêu cầu: tính giảm chung của từng dòng, tiền từng đơn vị, tổng phải trả. Khách được chấp nhận trả 1 áo: tính quyền hoàn và giá trị giữ lại. Nêu vì sao không dùng 250.000 hoặc tổng đơn chia 3 để hoàn.

### Bài 2. Một đồng dư qua nhiều lần trả

Dòng `UNIT-B2` có 3 món đồng nhất, sau mọi giảm còn đúng 100.000. Không có phí. Chính sách gán 33.334 cho U01, 33.333 cho U02 và U03. Đã thu đủ; khi trả theo lượng, lấy phần chưa được sử dụng theo thứ tự U01 rồi U02 rồi U03. Gửi lại cùng hồ sơ phải trả cùng kết quả.

Khách được chấp nhận trả 2 món bằng hồ sơ A, sau đó gửi lại A. Một tuần sau khách trả nốt món còn lại bằng hồ sơ B hợp lệ. Tính tiền của A, bản gửi lại và B; tổng giá trị được chấp nhận trả sau từng bước. Viết ba tiêu chí để phát hiện dùng lại phần đơn vị hoặc làm tròn lại không ổn định.

### Bài 3. Hoàn hàng khác với hoàn thu thừa

Dùng một đơn độc lập có giá trị từng món như NANG-2602: 3 khăn × 162.000, 2 bình × 270.000, phí 30.000; tổng 1.056.000. Đơn đã thu một khoản thẻ A đủ tổng, sau đó thu thêm khoản thẻ B thật sự 1.056.000. Chính sách dùng A đáp ứng đơn, hoàn toàn bộ B. Khoản B đang được hoàn nhưng chưa rõ kết quả. Khách sau đó trả hợp lệ 1 bình, giá trị 270.000; khoản hoàn món này từ A được xác nhận thành công. Không hoàn phí, không thu hồi ưu đãi.

Yêu cầu: lập bảng thu thật, hoàn thành công, nghĩa vụ còn xử lý và giá trị hàng/phí giữ lại. Giải thích vì sao không thể báo đã hoàn đủ mọi khoản, cũng không được từ chối hoàn bình vì B đang xử lý. Nêu kết quả khi tin thu A/B và tin hoàn bình được gửi lại.

### Bài 4. Giá đơn vị không chứng minh tiền đã thu hoặc quyền hàng

Đơn độc lập `UNIT-B4` có 2 cốc thực trả 180.000/cốc, 1 hộp trà thực trả 240.000 và phí giao 30.000, tổng 630.000. Chính sách chỉ giao khi đã thu đủ và giữ hàng còn hiệu lực. Một lần trả tiền đã được gửi nhưng chưa rõ kết quả. Khách được chấp nhận hủy 1 cốc trước giao, giá và ưu đãi phần giữ không đổi; phí vẫn 30.000. Cốc bị hủy được nhả một lần và khách khác giữ hợp lệ nó.

Xét hai nhánh thay thế: (a) sau hủy vẫn chưa có căn cứ thu nào; (b) nguồn xác nhận khoản cũ đã thu đủ 630.000. Chưa hoàn gì, không có nguồn khác. Tính nghĩa vụ còn lại, khoản hoàn có căn cứ của từng nhánh và lượng được xét giao theo cửa tiền. Viết bốn tiêu chí nghiệm thu về thu chưa rõ, thu muộn, gửi lại hủy và quyền sản phẩm đã nhả.

## 14. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Tự đối chiếu Bài 1 — Giá từng đơn vị sau hai lớp giảm</summary>

Căn cứ L1 sau giảm riêng là 450.000; L2 là 300.000, tổng 750.000. Mã 75.000 phân L1 45.000, L2 30.000. L1 còn 405.000 cho hai áo nên mỗi áo 202.500; túi còn 270.000. Tổng phải trả `405.000 + 270.000 + 25.000 = 700.000`.

Trả 1 áo được hoàn 202.500. Phần giữ lại gồm áo 202.500 + túi 270.000 + phí 25.000 = 497.500, khớp 700.000 − 202.500. Giá niêm yết 250.000 chưa trừ các phần giảm mà khách không phải trả. Tổng đơn chia ba còn trộn túi khác giá và phí giao, không có căn cứ cho quyền tiền áo.

Hai kiểm tra bổ sung: tổng phần giảm L1 95.000 gồm 50.000 riêng và 45.000 chung, không chỉ 45.000; tổng giảm toàn đơn là 125.000, không trừ lại 75.000 sau khi đã có giá đơn vị. Bản gửi lại cùng yêu cầu trả áo không lấy tiếp áo thứ hai.

</details>

<details>
<summary>Tự đối chiếu Bài 2 — Không làm tròn lại khi khách gửi lại</summary>

A chọn U01 và U02, tiền 66.667. Sau A tổng giá trị được chấp nhận trả cho hai món là 66.667, còn U03 mang 33.333. Bản gửi lại A vẫn là cùng U01/U02 và cùng 66.667; tổng không tăng. B chọn U03, thêm 33.333; khi chấp nhận đủ ba phần tổng quyền hoàn đúng 100.000.

Không lấy 100.000/3 rồi làm tròn 33.334 cho mọi lần trả. Cũng không trả A 66.666 vì lấy hai lần 33.333 rồi bỏ một đồng không có nơi về. Cách chia và thứ tự của đề đã là căn cứ; phải dùng đúng khi một hồ sơ được chấp nhận. Các con số trên là quyền hoàn được công nhận, chưa chứng minh tiền đã hoàn thành công vì đề chưa cho bằng chứng thực hiện hoàn.

Ba tiêu chí mẫu: (1) khi A chấp nhận hai món, nó liên kết U01/U02 và giữ 66.667; (2) cùng A gửi lại không tiêu thụ U03 hoặc tăng tổng; (3) B hợp lệ lấy đúng U03, tổng A+B bằng 100.000, không còn giá trị treo và không vượt tiền dòng. Nếu một hồ sơ chỉ mới yêu cầu chứ chưa được chấp nhận, không tự coi phần ấy đã được trả thành công; cần trạng thái và phạm vi dành rõ ràng.

</details>

<details>
<summary>Tự đối chiếu Bài 3 — Hai nguyên nhân hoàn và hai nguồn</summary>

Tổng thu thật A+B là 2.112.000. B có nghĩa vụ hoàn thừa 1.056.000 còn xử lý; chưa được tính là hoàn thành công. A có quyền hoàn bình 270.000 đã thành công. Giá trị phần giữ lại là 3 khăn 486.000 + 1 bình 270.000 + phí 30.000 = 786.000.

| Đại lượng tại thời điểm đề bài | Giá trị |
|---|---:|
| Tổng thu thật | 2.112.000 |
| Hoàn thành công từ A | 270.000 |
| Nghĩa vụ thừa từ B còn xử lý | 1.056.000 |
| Tiền ròng chưa trừ phần phải trả đang xử lý | 1.842.000 |
| Phần phải giữ riêng để trả B | 1.056.000 |
| Giá trị hàng/phí giữ hợp lệ | 786.000 |

Khi B hoàn xong, tổng hoàn thành công thành 1.326.000; thu ròng 786.000. Trước đó không báo đã hoàn đủ, vì khách còn chờ 1.056.000. Tuy nhiên nghĩa vụ của B không thay thế quyền 270.000 do trả bình; mỗi quyền khác nguyên nhân và nguồn. Không hoàn 1.326.000 vào riêng một khoản A hoặc B chỉ có 1.056.000.

Tin thu A/B lặp không tăng tổng thu; tin hoàn bình lặp không tăng hoàn A quá 270.000. Theo dõi cùng hồ sơ B đang chưa rõ, không mở một khoản hoàn B độc lập mới. Không tạo thêm bình hoặc khăn vì có hai khoản thu.

</details>

<details>
<summary>Tự đối chiếu Bài 4 — Ba cửa giá, tiền và hàng</summary>

Sau hủy, nghĩa vụ phần còn lại là 1 cốc 180.000 + trà 240.000 + phí 30.000 = 450.000. Cốc hủy vẫn có giá trị điều chỉnh 180.000 theo ảnh chụp gốc, nhưng không đồng nghĩa cả hai nhánh đều được chuyển hoàn ngay 180.000.

| Nhánh thay thế | Tiền đã thu được chứng minh | Nghĩa vụ hiện hành | Quyền hoàn có căn cứ từ tiền đã thu | Cửa giao |
|---|---:|---:|---:|---|
| (a) Chưa có căn cứ thu | Chưa được ghi là đã thu | 450.000 | Chưa lập hoàn từ khoản chưa chứng minh; vẫn tra kết quả cũ | Chưa giao theo chính sách trả đủ |
| (b) Xác nhận khoản cũ thu 630.000 | 630.000 | 450.000 | 180.000, giữ nguồn và tiến độ riêng | Chỉ xét 1 cốc + 1 trà nếu quyền hàng vẫn hợp lệ |

Nhánh (a) không khẳng định đã thu 0 như một kết luận cuối từ sự im lặng; đề chỉ cho biết chưa có bằng chứng, nên cần giữ trạng thái chưa rõ và không thu lại tùy tiện. Nhánh (b) ghi đúng 630.000, không sửa thành 450.000 để che phần phải trả. Hoàn mới mở chưa là hoàn thành công.

Bốn tiêu chí mẫu: (1) chưa rõ không tự tăng thu, mở giao hoặc tạo lần trả mới; (2) căn cứ thu 630.000 đến sau hủy tạo quyền hoàn 180.000, không phục hồi lượng cốc đã hủy; (3) cùng yêu cầu hủy gửi lại không giảm thêm 180.000 hoặc nhả thêm cốc; (4) cốc đã cấp khách khác không bị lấy lại, dù tổng tiền nguồn còn ở cửa hàng trước khi hoàn. Lượng tối đa của đơn cũ chỉ là 1 cốc và 1 trà, không phải hai cốc ban đầu.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao một đơn giá sau giảm hiển thị gần đúng chưa đủ làm căn cứ cho mọi lần hoàn lẻ, dù nhân với số lượng chỉ lệch một đồng?
2. Một phiếu quà tặng và một mã giảm cùng trị giá 100.000 khác nhau thế nào khi đối chiếu giá món và nguồn hoàn?
3. Khi chỉ thu được một phần tổng đơn, điều gì cho phép nói một đơn vị đã được đáp ứng thay vì chỉ biết giá của nó?
4. Tại sao tách kiện hoặc đổi thứ tự dòng trên màn hình không được tự chuyển một đồng phần dư sang món khác?
5. Hoàn thừa và hoàn do trả một đơn vị có thể cùng số tiền; cần bằng chứng nào để không coi chúng là cùng một quyền?
6. Vì sao trạng thái hoàn thành công không tự chứng minh được quyền bán lại hàng trả hoặc quyền giao món chưa giao?

<details>
<summary>Đáp án gợi ý 6 câu hỏi tự kiểm tra</summary>

1. Giá gần đúng có thể mất thông tin phần dư; dùng lại cho từng lần hoàn khiến tổng trả hết khác tổng dòng. Cần phần đơn vị hoặc quy tắc lũy kế ổn định, quan hệ phần lượng đã xử lý và kiểm tổng, không chỉ một đơn giá bình quân đã làm tròn.
2. Mã giảm làm giảm nghĩa vụ hàng theo phạm vi chương trình. Phiếu trong ca là nguồn đáp ứng nghĩa vụ sau giảm, nên phải giữ nguồn và quyền phục hồi riêng. Trừ phiếu như giảm rồi còn ghi nó là tiền trả sẽ tính lợi ích hai lần và làm sai nguồn hoàn.
3. Cần khoản thu đã xác minh và chính sách gán phần thu ấy cho đúng phạm vi, không vượt tổng thu hoặc dùng một đồng cho hai món. Việc món có giá 162.000 chỉ chứng minh nghĩa vụ giá; cửa giao còn tùy chính sách trả đủ/theo phần và quyền hàng hiện hành.
4. Đóng gói và cách hiển thị không thay thỏa thuận giá đã nhận. Phần dư gắn danh tính phần lượng ổn định và hồ sơ quyết định; chuyển nó có thể sửa quyền của món đã trả hoặc làm cùng yêu cầu gửi lại nhận kết quả khác. Thay đổi thật cần căn cứ điều chỉnh riêng.
5. Cần nguyên nhân, quyết định chấp nhận, khoản thu nguồn và phần hàng/phạm vi nghĩa vụ mà mỗi khoản giải quyết. Hoàn thừa trả tiền không dùng cho đơn; hoàn trả hàng điều chỉnh phần đã mua. Bằng số tiền không cho phép dùng kết quả của quyền này để đóng quyền kia.
6. Hoàn thành công là bằng chứng tiền đã được giải quyết theo nguồn. Bán lại cần nhận hàng và kết luận chất lượng; giao cần lượng còn hợp lệ cùng điều kiện tiền của phạm vi đó. Nếu lấy kết quả tiền thay cả hai cửa, có thể bán hàng chưa nhận hoặc giao lại món đã hủy.

</details>

## 16. Checklist nghiệm thu

- [ ] Tái lập được giá từng đơn vị từ phiên giá, số lượng, giảm riêng và giảm chung đã chấp nhận, không dùng giá danh mục hiện tại.
- [ ] Chốt phạm vi/cơ sở/thứ tự từng ưu đãi; tổng giảm dòng đúng tổng đã áp, không phân nhầm sang phí ngoài phạm vi.
- [ ] Tổng phần đơn vị khớp giá trị dòng; thử chênh một đồng và trả hết qua nhiều hồ sơ không thừa hoặc thiếu.
- [ ] Danh tính và thứ tự chọn phần lượng ổn định khi sắp xếp, tách kiện hoặc gửi lại; không dùng lại phần đã hủy/trả.
- [ ] Tách nghĩa vụ giá khỏi thực thu; nguồn dự kiến hoặc lần trả chưa rõ không được ghi như khoản đã đáp ứng mọi món.
- [ ] Phân loại mã giảm, phiếu và điểm theo chính sách; một giá trị không vừa giảm nghĩa vụ vừa được cộng là nguồn trả.
- [ ] Tổng nguồn gán cho mỗi phần khớp giá trị đã được đáp ứng; tổng gán từng nguồn không vượt khoản thu hoặc quyền nguồn hợp lệ.
- [ ] Hủy/trả một phần dùng đúng chính sách giữ giá hoặc tính lại đã công bố; phí có điều kiện hoàn riêng, không chia ngầm theo số món.
- [ ] Mỗi quyền hoàn gắn lý do, phần lượng và nguồn; cùng số tiền không gộp quyền hoàn thừa với quyền trả hàng.
- [ ] Tra lần hoàn còn xử lý/chưa rõ trước thử lại; số đã hoàn cộng phần đang dành không vượt quyền và hạn mức từng nguồn.
- [ ] Thử tiền đến muộn, hai khoản thu thật và sản phẩm cuối; ghi đủ tiền nhưng không nhân giá, ưu đãi, lượng hoặc phục hồi hàng đã thuộc khách khác.
- [ ] Thông tin khách tách đã công nhận, đang xử lý và đã hoàn; nhận trả/chất lượng cùng quyền giao có bằng chứng riêng, không lộ dữ liệu thanh toán nhạy cảm.

## 17. Kết luận và yêu cầu đối với bản phân tích

Giá trị thực trả của từng đơn vị phải giải thích được từ thỏa thuận mua: giá, lượng, phần giảm riêng, phần giảm chung và quy tắc làm tròn. Con số đó cần cộng khớp dòng và đơn, nhưng không được hòa lẫn phí, nguồn trả hoặc tiền thưởng chỉ để tạo một “đơn giá ròng” dễ nhìn.

Để bàn giao được, hãy yêu cầu một người khác dùng dữ kiện đã chốt mà tái lập được ít nhất: bảng giá từng đơn vị; bảng nguồn đáp ứng khi có nhiều nguồn; một ca trả lẻ; một ca có chênh làm tròn; và một ca tiền chưa rõ hoặc thu thừa. Họ phải chỉ ra được giá trị nào là nghĩa vụ, giá trị nào đã thu, giá trị nào phải hoàn và giá trị nào đã hoàn xong.

Sau cùng, **tiền gắn với món không phải quyền làm mọi việc với món**. Một phần giá 162.000 không chứng minh đã thu đủ, chưa chứng minh được phép giao, và cũng không tự đưa hàng trả về trạng thái bán được. Giữ riêng các bằng chứng ấy là cách để khách không bị thu thêm, mất quyền hoàn hoặc bị xử lý hai lần chỉ vì một yêu cầu được gửi lại.

## 18. Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm và ý nghĩa dữ liệu thực tế, không biến chính sách phân bổ 25%/75% hoặc xử lý phần dư của bài thành quy tắc chung cho mọi nền tảng. Khi phân tích một tích hợp cụ thể cần kiểm đúng phiên bản và chính sách áp dụng.

1. [Shopify GraphQL Admin — LineItem](https://shopify.dev/docs/api/admin-graphql/latest/objects/LineItem): Tra giá gốc, giá sau giảm, số lượng và giới hạn của đơn giá gần đúng; kiểm phạm vi ưu đãi trước khi dùng một số hiển thị làm căn cứ hoàn lẻ.
2. [Shopify GraphQL Admin — DiscountAllocation](https://shopify.dev/docs/api/admin-graphql/latest/objects/DiscountAllocation): Tra số giảm thực tế phân bổ cho dòng cùng chương trình nguồn, tách kết quả phân bổ khỏi ý định hoặc điều kiện chương trình.
3. [Shopify GraphQL Admin — RefundLineItem](https://shopify.dev/docs/api/admin-graphql/latest/objects/RefundLineItem): Tra quan hệ khoản hoàn hàng với dòng gốc, số lượng và giá trị hoàn, đồng thời phân biệt thông tin nhập lại hàng với các con số tiền.
