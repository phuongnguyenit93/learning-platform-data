# Phân bổ tiền thu hộ cho phần được chấp nhận

> **Trọng tâm bài học:** Tính COD theo đúng dòng hàng và số lượng người nhận chấp nhận, với giảm giá, trả trước và phí đã được phân bổ theo chính sách có phiên bản. **Nguyên tắc cốt lõi:** Tách số phải thu, tiền thực thu và tiền đã nộp; quét trùng, gửi lại dữ liệu hoặc giao tiếp phần còn lại không được tạo thêm nghĩa vụ thu cho cùng một phần hàng hay thu lại phí một lần.

## Mục tiêu học tập

- Phân biệt vai trò của đơn hàng, kiện hàng, vận đơn và lần giao khi xác định phần hàng làm phát sinh COD.
- Tính COD cho phần được chấp nhận sau khi phân bổ giảm giá, trả trước và phí, đồng thời kiểm chứng bảo toàn tổng khi làm tròn.
- Đặc tả mối liên kết giữa quyết định nhận hàng, nghĩa vụ thu, giao dịch thu và bảng kê nộp tiền để truy trách nhiệm.
- Thiết kế quy tắc chống thu trùng khi quét lặp, gửi lại quyết định hoặc nhận dữ liệu không đúng thứ tự.
- Xây dựng tiêu chí nghiệm thu cho giao tiếp, hoàn phần chưa nhận, thu lệch và đồng bộ sau mất kết nối.

Trong giao một phần, người nhận có thể đồng ý nhận một số hàng và từ chối phần còn lại. Vì vậy, số tiền ghi trên vận đơn lúc xuất kho không nhất thiết là số phải thu tại cửa. Muốn thu đúng, hệ thống phải nối được **hàng nào đã được chấp nhận**, **giá trị nào thuộc phần hàng đó** và **ai đang giữ số tiền đã thu**.

Phân bổ COD không chỉ là lấy tổng tiền nhân với tỷ lệ số lượng giao được. Giá bán giữa các mặt hàng khác nhau, khuyến mại có thể áp dụng ở cấp đơn, khách có thể đã trả trước, còn phí giao hàng có thể chỉ được thu một lần. Nếu các quy tắc này không rõ, một lần giao một phần dễ tạo ra thu thừa, thu thiếu hoặc đòi tiền lại ở lần giao sau.

Bài học này xem xét hàng hóa thông thường trong quy trình giao nhận hợp lệ. Các chính sách giá, giảm giá, trả trước và phí trong ví dụ là giả định nghiệp vụ để phân tích, không phải chính sách mặc định của mọi đơn vị vận chuyển.

## 1. Xác định đúng đối tượng trước khi chia tiền

| Đối tượng | Vai trò trong bài toán COD | Không nên suy diễn |
|---|---|---|
| Đơn hàng | Chứa thỏa thuận thương mại, dòng hàng, giá, giảm giá, khoản trả trước | Một đơn chỉ có một kiện hoặc chỉ giao một lần |
| Kiện hàng | Đơn vị vật lý được đóng gói, quét mã và bàn giao | Nhận một kiện đồng nghĩa nhận toàn bộ giá trị đơn |
| Vận đơn | Hồ sơ vận chuyển theo phạm vi đã xác định | Tổng COD ban đầu luôn là số phải thu ở mọi lần giao |
| Lần giao | Một lần thực hiện giao nhận cụ thể | Lần giao thất bại làm phát sinh lại toàn bộ nghĩa vụ thu |
| Phần được chấp nhận | Các dòng hàng và số lượng người nhận xác nhận giữ lại trong lần giao | Một trạng thái “giao một phần” đủ để biết giá trị phải thu |
| Nghĩa vụ thu COD | Khoản phải thu gắn với phần hàng và khoản phí hợp lệ | Có nghĩa vụ thu nghĩa là tài xế đã nhận tiền |
| Giao dịch thu tiền | Sự kiện thực tế nhận tiền, có số tiền và người chịu trách nhiệm | Thu được tiền nghĩa là tiền đã nộp về hoặc đã trả người bán |

Một dòng hàng có thể nằm trong nhiều kiện; một kiện có thể chứa nhiều dòng hàng. Bởi vậy, chỉ có mã kiện và tổng COD là chưa đủ khi cho phép mở kiện và nhận một phần bên trong. Cần có ánh xạ từ kiện đến dòng hàng, số lượng và giá trị phân bổ. Nếu chính sách chỉ cho nhận hoặc từ chối nguyên kiện, hệ thống vẫn cần biết chính xác các dòng hàng thuộc từng kiện.

**Câu hỏi mở đầu cho BA:** người nhận được chấp nhận một phần theo đơn, theo kiện hay đến từng đơn vị hàng? Mức chi tiết của dữ liệu xác nhận giao phải đáp ứng được mức quyền chọn này.

## 2. Chốt chính sách phân bổ trước khi vận hành

Trước khi mô tả màn hình thu tiền, cần chốt với chủ hàng, bộ phận giao nhận và đối soát các quyết định sau:

| Quyết định | Những nội dung phải làm rõ |
|---|---|
| Phạm vi được giao một phần | Dòng hàng nào được tách số lượng; có nhóm hàng bắt buộc đi cùng nhau hay không |
| Giá áp dụng | Dùng giá đã xác nhận khi tạo đơn hay có cơ chế duyệt thay đổi trước giao |
| Giảm giá | Theo từng dòng hay toàn đơn; cách chia xuống đơn vị hàng; điều kiện khi nhận một phần |
| Trả trước | Khoản nào dành cho hàng, khoản nào dành cho phí; cách gắn với các đơn vị được nhận |
| Phí giao hàng thu ở người nhận | Thu một lần, chia theo phần giao hay theo từng lần giao; thời điểm phát sinh; mức tối đa |
| Hàng bị từ chối | Giao lại, chờ chỉ dẫn hay hoàn; không tự coi là khoản nợ đã đến hạn của người nhận |
| Đổi quyết định nhận hàng | Ai được điều chỉnh, trước hay sau khi thu; bằng chứng và phiên bản thay thế |
| Tiền thiếu hoặc thừa | Có được hoàn tất giao hay không, ai duyệt ngoại lệ, ai xử lý tiền chênh |
| Mất kết nối | Có được xác nhận giao và thu COD ngoại tuyến; giới hạn và cách xử lý xung đột |

Không có một công thức phân bổ phù hợp mọi hợp đồng. Điều quan trọng là quy tắc được xác nhận, tái hiện được và dùng nhất quán từ kho, giao nhận đến đối soát.

### 2.1. Hai chính sách không thể trộn lẫn

**Giữ phân bổ đã chốt:** giá, giảm giá và trả trước được chia xuống từng đơn vị hàng trước giao. Nhận đơn vị nào thì thu phần COD của đơn vị đó. Đây là chính sách dùng trong ví dụ chính của bài.

**Tính lại theo điều kiện thương mại:** chẳng hạn giảm giá chỉ còn hiệu lực nếu nhận đủ một bộ hàng. Khi nhận thiếu, hệ thống phải tính lại theo một quy tắc được thỏa thuận và thông báo số mới để người nhận xác nhận. Tài xế không tự hủy giảm giá tại cửa.

Nếu chọn cách thứ hai, phải lưu cả phiên bản ban đầu, lý do tính lại, phê duyệt nếu cần và phiên bản người nhận đã chấp nhận. Không âm thầm cập nhật giá rồi đối soát bằng phiên bản khác với lúc thu.

## 3. Biến tổng tiền thành những phần có thể truy vết

### 3.1. Thứ tự phân bổ đề xuất

Với chính sách giữ phân bổ đã chốt, có thể đặc tả theo thứ tự:

1. Xác định giá trị hàng của từng dòng sau các giảm giá riêng của dòng.
2. Chia giảm giá cấp đơn xuống các dòng đủ điều kiện, theo cơ sở đã chọn.
3. Chia tiếp giá trị dòng xuống đơn vị hàng hoặc nhóm số lượng có cùng giá trị.
4. Phân bổ khoản trả trước cho hàng vào các đơn vị đó.
5. Xác định phần COD hàng của mỗi đơn vị.
6. Quản lý riêng phí giao hàng và khoản trả trước dành cho phí, nếu có.
7. Chốt một phiên bản phân bổ để dùng khi xác nhận phần nhận và đối soát.

Không chia giảm giá cho dòng không đủ điều kiện chỉ vì dòng đó cùng nằm trong một kiện. Không dùng giá niêm yết thay cho cơ sở đã được chọn trong chính sách khuyến mại.

### 3.2. Công thức ở cấp đơn vị hàng

Ký hiệu với đơn vị hàng `i`:

- `N_i`: giá trị hàng ròng sau giảm giá được phân bổ.
- `B_i`: khoản trả trước dành cho đơn vị hàng đó.
- `P_i = N_i - B_i`: COD hàng dự kiến của đơn vị đó.

Trong phạm vi mô hình này cần có `0 ≤ B_i ≤ N_i`. Nếu khoản trả trước vượt phần có thể áp dụng, số dư phải được ghi nhận và xử lý theo quy trình riêng, không tạo COD âm để tài xế tự bù trừ.

Với tập đơn vị hàng `A` được chấp nhận ở một quyết định giao:

```text
COD_hàng(A) = tổng P_i của các đơn vị i thuộc A
COD_phải_thu_mới = COD_hàng(A) + phí_chưa_thu_được_phép_phát_sinh
```

Công thức trên chỉ áp dụng cho phần **mới được chấp nhận**, chưa phát sinh nghĩa vụ thu trước đó. Nếu người nhận đã trả một phần cho chính nghĩa vụ này, số còn phải thu là số phải thu hợp lệ trừ các khoản thanh toán đã xác nhận, không tạo lại một khoản phải thu mới.

Giảm giá bổ sung, thay đổi phí hoặc điều chỉnh sau xác nhận phải có bản ghi điều chỉnh và căn cứ riêng. Không sửa lùi giá trị gốc để làm cho tiền thực thu “khớp”.

### 3.3. Ba cách phân bổ thường gặp

| Khoản tiền | Một phương án có thể chọn | Điều kiện cần kiểm soát |
|---|---|---|
| Giảm giá toàn đơn | Theo tỷ trọng giá trị hàng đủ điều kiện trước giảm giá toàn đơn | Xác định rõ cơ sở và dòng bị loại trừ |
| Trả trước cho hàng | Theo tỷ trọng giá trị ròng của từng đơn vị | Tổng phân bổ đúng số trả trước dành cho hàng |
| Phí giao hàng | Thu toàn bộ một lần ở lần đầu có hàng được chấp nhận | Phí chỉ được ghi nhận một lần, kể cả giao lại hoặc đổi tài xế |

Có thể chọn cách khác, chẳng hạn áp dụng trả trước vào phần nhận đầu tiên. Khi đó phải quản lý số dư trả trước xuyên các lần giao và khóa việc sử dụng đồng thời. Không lấy ví dụ trả trước theo tỷ trọng rồi triển khai theo kiểu dùng hết vào lần đầu, vì hai cách cho ra số thu khác nhau.

### 3.4. Làm tròn phải bảo toàn tổng

Giá trị được lưu theo đơn vị tiền nhỏ nhất mà nghiệp vụ cho phép, không dùng số dấu phẩy động để cộng tiền. Với ví dụ dùng đồng Việt Nam, quy tắc có thể yêu cầu các khoản đều là số nguyên đồng.

Ví dụ minh họa riêng: chia giảm giá **10.000 đồng** cho ba đơn vị có cùng trọng số. Nếu mỗi đơn vị được làm tròn thành 3.333 đồng, tổng chỉ còn 9.999 đồng. Một quy tắc xác định có thể là:

- Chia phần nguyên: mỗi đơn vị 3.333 đồng.
- Phân bổ 1 đồng còn lại theo thứ tự phần lẻ lớn nhất.
- Nếu bằng phần lẻ, ưu tiên mã dòng và thứ tự đơn vị cố định.

Kết quả là 3.334, 3.333 và 3.333 đồng. Cần lưu hoặc tái hiện được đơn vị nào nhận đồng dư. Nếu hàng cùng SKU được phép nhận từng đơn vị, không được chỉ lưu giá trị bình quân gây sai khi khách nhận một trong ba đơn vị. Có thể dùng nhóm phân bổ như “1 đơn vị mức X, 2 đơn vị mức Y” thay vì tạo một dòng dữ liệu cho mọi sản phẩm vật lý.

## 4. Sản phẩm mẫu: nhận một phần của hai dòng hàng

### 4.1. Dữ kiện và chính sách

Đây là tình huống giả định độc lập để học cách phân bổ:

- Đơn `DH-205`, vận đơn `VD-205`, có các kiện được lập bảng kê chi tiết dòng hàng.
- Giá hàng đã được xác nhận; không có giảm giá riêng từng dòng.
- Giảm giá toàn đơn 80.000 đồng, chia theo tỷ trọng giá trị hàng.
- Người nhận đã trả trước 200.000 đồng **cho hàng**, chia theo tỷ trọng giá trị hàng ròng.
- Phí giao hàng 20.000 đồng do người nhận trả, thu đúng một lần khi lần đầu có hàng được chấp nhận. Chưa có khoản trả trước cho phí.
- Cho phép nhận từng đơn vị. Giảm giá và trả trước đã phân bổ được giữ nguyên khi nhận một phần.
- Không có khoản điều chỉnh hay tiền thu từ lần giao trước.

| Dòng hàng | Số lượng | Đơn giá (đồng) | Giá trị gốc (đồng) |
|---|---:|---:|---:|
| A | 2 | 180.000 | 360.000 |
| B | 3 | 120.000 | 360.000 |
| C | 1 | 80.000 | 80.000 |
| **Tổng** | **6** | | **800.000** |

### 4.2. Chốt bảng phân bổ trước giao

Tỷ trọng giá trị gốc lần lượt là 45%, 45% và 10%.

| Dòng | Giảm giá phân bổ | Giá trị hàng ròng | Trả trước phân bổ | COD hàng dự kiến |
|---|---:|---:|---:|---:|
| A | 36.000 | 324.000 | 90.000 | 234.000 |
| B | 36.000 | 324.000 | 90.000 | 234.000 |
| C | 8.000 | 72.000 | 20.000 | 52.000 |
| **Tổng (đồng)** | **80.000** | **720.000** | **200.000** | **520.000** |

Chia tiếp xuống đơn vị:

| Một đơn vị của dòng | Giá trị ròng | Trả trước | COD hàng |
|---|---:|---:|---:|
| A | 162.000 | 45.000 | 117.000 |
| B | 108.000 | 30.000 | 78.000 |
| C | 72.000 | 20.000 | 52.000 |

Tổng COD dự kiến nếu nhận đủ hàng và phát sinh phí là **540.000 đồng**, gồm 520.000 đồng COD hàng và 20.000 đồng phí giao hàng. Đây chưa phải số phải thu của mọi lần giao.

### 4.3. Lần giao thứ nhất

Người nhận xác nhận nhận **1 A và 2 B**, chưa nhận **1 A, 1 B và 1 C**. Bằng chứng giao ghi rõ số lượng từng dòng, lý do phần chưa nhận và quyết định xử lý tiếp, thay vì chỉ lưu “giao một phần”.

```text
Giá trị hàng ròng được nhận = 162.000 + 2 × 108.000 = 378.000 đồng
Trả trước gắn với phần nhận = 45.000 + 2 × 30.000 = 105.000 đồng
COD hàng lần này           = 378.000 - 105.000    = 273.000 đồng
Phí lần đầu               =                         20.000 đồng
COD phải thu lần này       =                        293.000 đồng
```

Nếu thu đủ 293.000 đồng, tài xế hoặc đơn vị nhận tiền có trách nhiệm bàn giao, nộp và đối soát đúng khoản đã thu này. Trong bảng phân bổ còn 247.000 đồng COD hàng thuộc phần chưa nhận; số này **không phải khoản thiếu thu của lần giao thứ nhất**.

### 4.4. Hai hướng xử lý tiếp, không cộng dồn với nhau

**Hướng 1: giao tiếp toàn bộ phần còn lại.** Phần còn lại có giá trị ròng 342.000 đồng, trả trước 95.000 đồng và COD hàng 247.000 đồng. Lần giao tiếp theo thu 247.000 đồng, không thu lại phí. Tổng hai lần là `293.000 + 247.000 = 540.000 đồng`.

**Hướng 2: hoàn toàn bộ phần còn lại.** Không tạo nghĩa vụ thu 247.000 đồng cho hàng không được nhận. Khoản trả trước 95.000 đồng gắn với phần hoàn được đưa sang quy trình xác định hoàn tiền hoặc xử lý số dư theo chính sách. Nó không tự động biến thành tiền mặt tài xế phải trả tại cửa. Với dữ kiện không có phí hay điều chỉnh bổ sung, tiền thu COD vẫn là 293.000 đồng.

Không vừa đưa 247.000 đồng vào công nợ người nhận vừa ghi hàng đã hoàn, cũng không tự trừ 95.000 đồng khỏi tiền tài xế phải nộp nếu chưa có giao dịch hoàn tiền được phép.

### 4.5. Hồ sơ đầu ra từ giao nhận đến chốt bảng kê

Để cụ thể hóa quan hệ chứng từ, bổ sung mã nghiệp vụ giả định cho chính tình huống trên: phiên bản phân bổ `PB-205-v1`; kiện `K-205-1` chứa 2 A, kiện `K-205-2` chứa 3 B và 1 C. Mỗi đơn vị trong ví dụ có cùng giá trị với các đơn vị cùng dòng. Cho phép mở kiện nhận lẻ và phải cập nhật bảng kê hàng còn lại sau giao. Lần giao đầu là `LG-205-1`, người giữ tiền là tài xế `TX-205`; các mã dưới đây không thuộc tình huống khác.

| Hồ sơ đầu ra | Nội dung hoàn chỉnh cần ghi nhận cho lần đầu |
|---|---|
| Bàn giao xuất giao | Quét nhận `K-205-1`, `K-205-2` cho `TX-205`, thuộc `VD-205` và `LG-205-1`; bảng kê kèm 2 A, 3 B, 1 C và phiên bản `PB-205-v1` |
| Quyết định nhận `QD-205-1` | Nhận 1 A từ `K-205-1`, 2 B từ `K-205-2`; chưa nhận 1 A, 1 B, 1 C; dẫn chiếu bằng chứng `POD-205-1` chứa xác nhận phần nhận, phần chưa nhận, lý do và hướng xử lý |
| Nghĩa vụ `NV-205-1` | Gắn duy nhất với `QD-205-1`; hàng ròng 378.000, trả trước 105.000, COD hàng 273.000, phí 20.000, tổng phải thu 293.000 đồng; phí có khóa phạm vi `DH-205/phí-giao-một-lần` theo giả định hợp đồng của ca này |
| Giao dịch `THU-205-1` | Tiền mặt 293.000 đồng, thanh toán cho `NV-205-1`, người nhận tiền `TX-205`, bằng chứng thu và thời điểm phát sinh/tiếp nhận; trạng thái đã xác minh sau khi đủ căn cứ |
| Bảng kê `BK-205-1` | Tham chiếu `THU-205-1`, tiền đến hạn nộp 293.000 đồng; khi bên nhận xác nhận đã nhận đủ 293.000 đồng thì chênh nộp bằng 0, không ghi nhận nộp chỉ từ lời khai của bên giao |
| Phần hàng còn lại | 1 A trong `K-205-1`, 1 B và 1 C trong `K-205-2`; hàng ròng 342.000, trả trước gắn phần này 95.000, COD hàng dự kiến 247.000 đồng; có biên bản kiểm đếm và người nhận bàn giao phần còn lại |

Khi theo **hướng 1**, `LG-205-2` nhận phần hàng còn lại và tạo quyết định mới `QD-205-2`, nghĩa vụ mới 247.000 đồng và giao dịch thu riêng. Bảng kê lần hai xác nhận nộp đủ 247.000 đồng; tổng thu và tổng nộp đã xác nhận của hai lần đều là 540.000 đồng. Chỉ sau đối soát mới đánh dấu các khoản đủ điều kiện chuyển bước thanh toán chủ hàng theo hợp đồng; không đồng nhất nộp tiền với đã trả tiền chủ hàng. Khi theo **hướng 2**, thay chuỗi giao tiếp bằng bàn giao hoàn và hồ sơ xử lý 95.000 đồng trả trước; không đồng thời tạo nghĩa vụ giao tiếp 247.000 đồng.

**Ba điểm phân tích thiết kế:**

1. **Gắn quyết định với dòng/số lượng và thành phần kiện:** Hai kiện đều có thể còn hàng sau lần giao đầu. Chỉ lưu “đã giao kiện” sẽ làm mất dấu phần chưa nhận và tính sai COD lần sau.
2. **Khóa khoản phí ở đúng phạm vi, không khóa theo lần giao:** Phí ca này thuộc đơn `DH-205`; lần giao thứ hai hoặc việc đổi người giao không mở lại quyền thu 20.000 đồng. Nếu hợp đồng khác dùng phạm vi vận đơn thì phải thay khóa nghiệp vụ tương ứng, không suy từ ví dụ.
3. **Giữ các chứng từ hàng và tiền độc lập nhưng liên kết:** `POD-205-1` chứng minh phần hàng, `THU-205-1` chứng minh thu, `BK-205-1` chứng minh bàn giao/nộp. Thiết kế này cho phép tìm đúng khâu lệch thay vì dồn mọi sai lệch vào công nợ người nhận.

**Nhánh ngoại lệ để nghiệm thu:** Given `NV-205-1` phải thu 293.000 đồng, when giao dịch được xác minh chỉ thu 290.000 đồng và tài xế đã nộp đủ 290.000 đồng, then giữ số phải thu 293.000 đồng, ghi chênh thu -3.000 đồng và chênh nộp bằng 0 trong phạm vi khoản tiền đến hạn đó. Không cho nhãn “đã thanh toán đủ” nếu chưa có điều chỉnh/phê duyệt hợp lệ. Nếu chính sách cho phép bàn giao với thiếu tiền, phải liên kết phê duyệt và người theo dõi khoản thiếu. Sự kiện quét lặp hai kiện không sửa các số trên và không sinh `NV-205-1` lần nữa.

## 5. Quy trình từ xác nhận hàng đến đối soát tiền

```mermaid
flowchart TD
    A[Đối chiếu kiện và dòng hàng] --> B[Nhập phần người nhận chấp nhận]
    B --> C[Kiểm tra quyền nhận một phần và số lượng còn lại]
    C --> D[Tính tiền theo phiên bản phân bổ hợp lệ]
    D --> E[Người nhận xác nhận phần hàng và số tiền]
    E --> F[Ghi nghĩa vụ thu duy nhất cho phần được chấp nhận]
    F --> G[Ghi giao dịch thực thu và bằng chứng]
    G --> H[Bàn giao hàng chưa nhận và tiền đã thu]
    H --> I[Đối soát COD và xử lý chênh lệch]
```

### 5.1. Trước khi giao

Kho ghi đúng thành phần từng kiện và các thay đổi đóng lại, tách kiện hoặc gom kiện. Bàn giao cho tài xế phải chỉ ra phạm vi hàng và khoản COD dự kiến, nhưng không làm phát sinh xác nhận rằng người nhận đã chấp nhận hàng.

Nếu một kiện bị thiếu dòng hàng so với bảng kê, phải xử lý sai lệch hàng trước khi sử dụng bảng phân bổ. Không tăng COD của hàng còn lại để bù giá trị hàng thiếu.

### 5.2. Tại điểm giao

Nhân viên giao hàng chọn đúng phần nhận, hệ thống hiển thị số phải thu và cách hình thành số tiền. Người nhận cần thấy ít nhất hàng nhận, số lượng, khoản giảm giá/trả trước áp dụng, phí và tổng tiền cần thanh toán.

Việc xác nhận phần hàng và ghi nhận tiền có thể là các bước khác nhau. Trạng thái trung gian phải rõ, ví dụ “đã xác nhận phần nhận, chờ thanh toán”. Có cho phép bàn giao hàng trước khi thu đủ hay không là một chính sách phải chốt, không phải quyền tự quyết ngầm của ứng dụng.

Nếu không thu đủ trong quy trình thông thường, không nên cho phép hoàn tất giao như đã thanh toán đủ. Trường hợp được phép giao với thiếu tiền cần có phê duyệt, số thiếu, lý do và người chịu trách nhiệm theo dõi.

### 5.3. Sau khi giao

Phần chưa nhận được kiểm đếm, đóng gói lại nếu cần và bàn giao theo đúng hướng xử lý. Nhật ký quét mã cho biết hàng đang ở đâu và ai giữ hàng; bằng chứng giao cho biết phần nào người nhận đã nhận; bảng kê COD cho biết tiền nào đã được thu và ai cần nộp.

Ba nguồn này bổ sung cho nhau, không thay thế nhau. Một ảnh giao hàng không tự chứng minh tiền đã nộp. Một dòng nộp tiền không tự chứng minh số lượng hàng được người nhận chấp nhận.

## 6. Tách trạng thái hàng, nghĩa vụ thu và tiền thực tế

Không dùng một cột “thành công/thất bại” để biểu diễn tất cả trạng thái.

| Lớp theo dõi | Ví dụ trạng thái | Ý nghĩa |
|---|---|---|
| Hàng được giao | Đang giao, chấp nhận một phần, chờ giao lại, đang hoàn, đã hoàn | Số lượng và hướng đi của từng phần hàng |
| Nghĩa vụ thu | Chờ xác nhận, đã xác nhận, thanh toán một phần, đã thanh toán, được điều chỉnh | Khoản phải thu có căn cứ cho phần hàng/phí hợp lệ |
| Tiền COD | Đã thu, đang giữ, đã bàn giao, đã nộp, đã đối soát | Trách nhiệm đối với tiền thực tế |
| Thanh toán cho chủ hàng | Chờ chốt, đủ điều kiện thanh toán, đã thanh toán | Bước tiếp theo theo thỏa thuận đối soát |

### 6.1. Các phép đối chiếu khác nhau

```text
Chênh thu tại điểm giao = tiền thực thu hợp lệ - số phải thu đã xác nhận
Chênh bàn giao tiền    = tiền bên nhận xác nhận nhận - tiền bên giao khai bàn giao
Chênh nộp tiền         = tiền đã nộp được xác nhận - tiền đến hạn phải nộp
```

Mỗi chênh lệch phải được xét cùng phạm vi, kỳ đối soát và quy tắc thời hạn tương ứng. Không gọi chung cả ba là “lệch COD”.

Trong ví dụ chính, nếu số phải thu là 293.000 đồng nhưng tài xế ghi thu 290.000 đồng, chênh thu là **-3.000 đồng**. Nếu sau đó tài xế nộp đủ 290.000 đồng đã thu, chênh nộp của khoản đó bằng 0, nhưng chênh thu 3.000 đồng vẫn chưa được giải quyết. Không sửa phần nhận thành giá trị thấp hơn để xóa chênh lệch.

Nếu ứng dụng ghi thu 293.000 đồng mà tài xế mới nộp 290.000 đồng, đây là một vấn đề khác: người nhận không tự nhiên phát sinh nợ 3.000 đồng. Cần xác minh tiền đang giữ, thời hạn nộp và bằng chứng nhận/nộp tiền.

### 6.2. Thu thừa không phải khoản bù tự do

Tiền thu thừa phải được xác minh và xử lý theo quy trình hoàn hoặc điều chỉnh được phép. Không chuyển tiền thừa của đơn này sang tiền thiếu của đơn khác bằng ghi chú tự do. Nếu có cơ chế bù trừ được duyệt, phải liên kết rõ các khoản và giữ được dấu vết từng giao dịch.

Khi điều chỉnh sau khi đã thu, không xóa giao dịch cũ. Ghi bút toán nghiệp vụ đảo/điều chỉnh và giao dịch thay thế hoặc hoàn tiền tương ứng để vẫn giải thích được ai đã nhận bao nhiêu tiền tại mỗi thời điểm.

## 7. Dữ liệu tối thiểu để giải thích lại một khoản thu

Không nhất thiết triển khai đúng tên bảng dưới đây, nhưng cần giữ được các quan hệ nghiệp vụ này:

| Nhóm dữ liệu | Nội dung tối thiểu |
|---|---|
| Phân bổ thương mại | Mã đơn, dòng hàng, số lượng hoặc nhóm đơn vị, giá trị ròng, trả trước, COD, phiên bản quy tắc, phần làm tròn |
| Thành phần kiện | Mã kiện, dòng hàng, số lượng, lịch sử tách/gom/đóng lại có liên quan |
| Quyết định phần nhận | Mã quyết định, vận đơn, lần giao, phần nhận/phần chưa nhận, lý do, người xác nhận, thời điểm, bằng chứng, phiên bản phân bổ |
| Nghĩa vụ thu | Mã nghĩa vụ, quyết định phần nhận, các phân bổ hàng/phí, tổng phải thu, trạng thái, liên kết điều chỉnh |
| Giao dịch thu | Mã giao dịch, nghĩa vụ được thanh toán, số tiền, phương thức, người nhận tiền, bằng chứng, thời điểm, trạng thái xác minh |
| Bàn giao/nộp tiền | Hai bên bàn giao, số tiền, thời điểm, bảng kê, kết quả xác nhận và chênh lệch |
| Nhật ký xử lý | Mã sự kiện, khóa chống xử lý trùng, thời điểm phát sinh và tiếp nhận, phiên bản đối tượng, kết quả xử lý |

Cần truy được chuỗi:

```text
Giao dịch thu
  → nghĩa vụ thu
  → quyết định phần nhận
  → dòng hàng/số lượng và phiên bản phân bổ
  → kiện, vận đơn và lần giao liên quan
```

Nếu một giao dịch thanh toán cho nhiều nghĩa vụ, cần bảng phân bổ thanh toán, không chỉ một tổng tiền ở cấp vận đơn. Phải kiểm soát một khoản tiền không được dùng để thanh toán hai lần.

Đối với phí thu một lần, khóa nghiệp vụ phải thể hiện đúng phạm vi chính sách, chẳng hạn theo đơn hoặc theo vận đơn. Tách một đơn thành hai vận đơn không được vô tình nhân đôi phí nếu thỏa thuận chỉ cho thu một lần theo đơn.

## 8. Kiểm soát quét trùng, cập nhật sai thứ tự và mất kết nối

### 8.1. Quét mã không đồng nghĩa phát sinh tiền

Quét kiện khi đến điểm giao chỉ xác nhận một sự kiện vận hành. Hệ thống chỉ phát sinh nghĩa vụ thu sau khi có quyết định phần nhận hợp lệ theo quy trình. Quét lặp một mã kiện không được tạo thêm một khoản thu.

Cần phân biệt:

- **Trùng kỹ thuật:** cùng mã sự kiện gửi lại do ứng dụng chưa nhận phản hồi.
- **Trùng nghiệp vụ:** hai sự kiện có mã khác nhau nhưng cùng yêu cầu ghi nhận một quyết định nhận hoặc cùng một khoản phí.
- **Giao dịch có chủ đích:** thanh toán bổ sung cho số còn thiếu hoặc quyết định phần nhận mới cho hàng còn lại.

Chỉ loại trùng theo mã sự kiện là chưa đủ. Một thiết bị có thể sinh mã sự kiện mới sau khi người dùng bấm lại. Hệ thống cần ràng buộc nghĩa vụ thu với quyết định phần nhận và kiểm tra số lượng hàng đã được chấp nhận, khoản phí đã phát sinh cùng số dư nghĩa vụ.

### 8.2. Sự kiện đến sai thứ tự

Ứng dụng có thể gửi bản ghi thu tiền trước khi máy chủ nhận được quyết định phần nhận. Không được vì thế coi tiền là COD của toàn đơn hoặc bỏ bản ghi thu tiền.

Một cách xử lý nghiệp vụ:

1. Lưu sự kiện vào trạng thái chờ đối chiếu với đối tượng tham chiếu.
2. Không đưa khoản chưa xác minh vào trạng thái “đã đối soát”.
3. Khi nhận đủ quyết định phần nhận, kiểm tra phiên bản và số tiền rồi liên kết.
4. Nếu hết ngưỡng chờ hoặc có mâu thuẫn, chuyển người có trách nhiệm xử lý; không tự suy đoán phần hàng.

Thứ tự đến máy chủ không phải thứ tự thực tế. Cần lưu cả thời điểm phát sinh và tiếp nhận, nhưng không chỉ dùng đồng hồ trên thiết bị để quyết định bản nào thắng.

### 8.3. Mất kết nối khi thu tiền

Nếu không cho phép thu ngoại tuyến, phải thể hiện rõ chặn thao tác hoàn tất và hướng xử lý, thay vì để tài xế tự ước lượng.

Nếu cho phép, cần có bản phân bổ hợp lệ đã tải trước, phạm vi hàng được phép xử lý, cơ chế ngăn hai thiết bị cùng dùng một phần hàng hoặc phí và cách đồng bộ lại. Ví dụ, chỉ thiết bị đang nhận bàn giao lần giao đó được ghi nhận quyết định trong thời gian ngoại tuyến theo chính sách đã chốt.

Sau khi kết nối lại:

- Gửi lại cùng khóa nghiệp vụ và mã giao dịch đã lưu, không tạo nghĩa vụ mới chỉ vì gửi lại.
- Đối chiếu phiên bản giá, số lượng còn lại và trạng thái phí.
- Nếu máy chủ phát hiện một quyết định khác đã dùng cùng phần hàng, giữ nguyên bằng chứng và giao dịch tiền, mở xung đột để xử lý. Không âm thầm gán tiền đã thu sang phần hàng khác.
- Nếu tài xế đã thu theo bản cũ, không tự yêu cầu người nhận trả thêm bằng việc đổi tổng phải thu trong lịch sử. Cần điều chỉnh có căn cứ và quy trình liên hệ/xử lý phù hợp.

### 8.4. Chỉnh sửa sau xác nhận

Trước khi thu, thay đổi phần nhận phải tạo hoặc xác nhận lại phiên bản tính tiền; không được thu theo màn hình cũ. Sau khi thu, thay đổi phần nhận là một điều chỉnh có ảnh hưởng tiền và hàng, không phải sửa một ô số lượng thông thường.

Nếu mới xác nhận mà chưa thu, có thể cho phép hủy/thay thế quyết định với điều kiện chưa bàn giao hàng hoặc đã có xác nhận thu hồi thích hợp. Nếu đã giao hàng và thu tiền, phải theo dõi việc trả lại hàng và hoàn/điều chỉnh tiền bằng các giao dịch liên kết, có quyền phê duyệt phù hợp.

## 9. Ràng buộc nghiệp vụ và tiêu chí nghiệm thu

### 9.1. Những điều luôn phải giữ đúng

1. Tổng giảm giá phân bổ bằng tổng giảm giá cần chia, trong cùng phiên bản.
2. Tổng trả trước phân bổ bằng khoản trả trước được đưa vào phạm vi phân bổ; số dư ngoài phạm vi được ghi riêng.
3. Tổng COD hàng của các đơn vị bằng tổng giá trị hàng ròng trừ trả trước cho hàng.
4. Phần hàng được chấp nhận ở các quyết định còn hiệu lực không vượt số lượng được phép giao; hàng nhận rồi trả lại phải có nghiệp vụ hoàn riêng.
5. Cùng phần được chấp nhận không phát sinh hai nghĩa vụ thu còn hiệu lực cho cùng một khoản.
6. Phí thu một lần chỉ phát sinh một lần trong đúng phạm vi chính sách. Điều chỉnh hoặc đảo phí có dấu vết, không làm mất lịch sử.
7. Tiền thực thu, tiền phải thu và tiền đã nộp là các số liệu độc lập, chỉ bằng nhau sau khi được đối chiếu đầy đủ.
8. Một thay đổi chỉ được coi là hoàn tất khi các bản ghi hàng, nghĩa vụ thu và kết quả xử lý có quan hệ nhất quán; lỗi giữa chừng không để lại trạng thái giao thành công nhưng mất khoản phải thu.

### 9.2. Các ca nghiệm thu trọng tâm

| Bối cảnh và thao tác | Kết quả cần quan sát |
|---|---|
| Theo ví dụ, xác nhận nhận 1 A và 2 B | Hiện đúng 293.000 đồng; lưu đúng 273.000 đồng COD hàng, 20.000 đồng phí và 105.000 đồng trả trước đã phân bổ cho phần nhận |
| Sau lần đầu, nhận nốt toàn bộ phần còn lại | Thu thêm 247.000 đồng; không tạo phí lần hai; tổng hai lần 540.000 đồng |
| Không nhận bất kỳ hàng nào, chưa có lần nhận trước đó | Không tạo nghĩa vụ COD hàng; phí bằng 0 theo chính sách ví dụ; ghi đúng lý do không nhận và hướng xử lý hàng |
| Gửi lại cùng quyết định nhận do mất phản hồi | Trả về cùng kết quả hoặc chỉ rõ đã xử lý; không cộng lại số lượng, nghĩa vụ thu hay phí |
| Hai yêu cầu khác mã cùng cố nhận đơn vị A còn lại | Chỉ một quyết định hợp lệ được dùng đơn vị đó; yêu cầu còn lại bị chặn hoặc chuyển xử lý xung đột |
| Thu tiền đến trước quyết định phần nhận | Giữ bản ghi chờ liên kết/xác minh; không tự coi là thanh toán đủ toàn đơn |
| Nhận đúng phần hàng trong ví dụ nhưng ghi thu 290.000 đồng | Hiện thiếu 3.000 đồng; không tự sửa số phải thu; xử lý việc hoàn tất giao theo quyền và chính sách ngoại lệ |
| Ghi thu 293.000 đồng, mới nộp được 290.000 đồng | Phân biệt thiếu nộp 3.000 đồng với thiếu thu tại cửa; vẫn giữ bằng chứng người nhận đã thanh toán đủ nếu đã xác minh |
| Đồng bộ bản ngoại tuyến có phiên bản phân bổ cũ | Không tự ghi đè bản mới hoặc xóa tiền đã thu; có kết quả xử lý xung đột và người chịu trách nhiệm |
| Hoàn phần còn lại sau lần đầu | Không ghi 247.000 đồng thành nợ đã đến hạn; 95.000 đồng trả trước chuyển sang xử lý số dư/hoàn tiền theo chính sách |
| Chia khoản giảm giá 10.000 đồng cho ba đơn vị cùng trọng số | Tổng đúng 10.000 đồng; thứ tự nhận phần lẻ xác định được và không đổi khi tính lại cùng đầu vào |

Khi kiểm thử, không chỉ nhìn màn hình tổng tiền. Cần kiểm tra nhật ký quét mã, chi tiết quyết định nhận, chứng từ thu, bảng kê COD và trạng thái tiền để xác định cả **số tiền đúng** lẫn **trách nhiệm đúng**.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Lấy 3/6 đơn vị nhận nhân tổng COD | Giá trị mỗi đơn vị khác nhau; kết quả thu không phản ánh hàng nhận | Cộng COD đã phân bổ của từng đơn vị nhận. Sai: lấy một nửa 540.000; đúng trong `DH-205`: 117.000 + 2 × 78.000 + 20.000 = 293.000 đồng |
| Ghi 247.000 đồng phần chưa nhận thành thiếu thu lần đầu | Nhầm tiềm năng thu khi giao tiếp với nghĩa vụ đã phát sinh; người nhận bị đòi tiền hàng chưa nhận | Chỉ sinh nghĩa vụ cho quyết định nhận có hiệu lực; giữ 247.000 ở bảng phân bổ phần còn lại và xử lý 95.000 trả trước riêng nếu hoàn |
| Thu phí một lần cho mỗi lần giao hoặc mỗi thiết bị | Khóa phí theo thao tác thay vì phạm vi hợp đồng; giao tiếp bị thu phí lặp | Dùng khóa khoản phí theo đơn/vận đơn đã thỏa thuận; lần hai của `DH-205` có phí mới bằng 0 |
| Sửa số phải thu 293.000 thành 290.000 cho khớp tiền tài xế báo | Mất chuẩn đối chiếu và che thiếu thu | Giữ nghĩa vụ 293.000, giao dịch thực thu 290.000 và chênh -3.000; chỉ điều chỉnh nghĩa vụ bằng hồ sơ có căn cứ, không sửa lịch sử |
| Bỏ trùng chỉ bằng mã sự kiện | Hai lần bấm có thể tạo hai mã khác nhau cho cùng quyết định nhận, làm tăng hàng nhận hoặc tiền phải thu | Ràng buộc thêm mã quyết định, số lượng còn lại và khóa phí; gửi lại trả cùng kết quả, thanh toán bổ sung phải có mã giao dịch mới và số dư hợp lệ |
| Đánh dấu đã thanh toán từ một lần quét, hoặc đã nộp từ ảnh giao hàng | Dùng bằng chứng hàng thay bằng chứng tiền; không biết ai còn giữ tiền | Dùng quét cho bàn giao hàng, POD cho phần nhận, chứng từ thu cho thanh toán và xác nhận hai bên/bảng kê cho bàn giao tiền; đối chiếu từng lớp |
| Chia 10.000 đồng thành 3 × 3.333 rồi bỏ đồng dư | Làm tròn riêng lẻ phá bảo toàn tổng; sai lệch tích lũy qua nhiều lần giao | Phân bổ 3.334, 3.333, 3.333 theo quy tắc phần lẻ và thứ tự cố định; thử nhận riêng từng đơn vị để kiểm chứng tổng |
| Đồng bộ ngoại tuyến bằng cách lấy bản đến sau ghi đè bản trước | Nhầm thứ tự tiếp nhận với quyết định hợp lệ; xóa dấu vết hàng hoặc tiền đã giao | Lưu cả hai bằng chứng, kiểm tra quyền xử lý phần hàng và phiên bản; đưa xung đột vào hàng chờ có người phụ trách, dùng điều chỉnh liên kết thay vì xóa bản cũ |

## Bài thực hành

Các bài độc lập với nhau. Mọi số tiền dùng đồng Việt Nam, không có khoản phí hoặc điều chỉnh khác ngoài dữ kiện của từng bài.

### Bài 1. Phân bổ và đối chiếu tiền thu tại cửa

Tình huống dưới đây độc lập với ví dụ `DH-205`:

- Đơn có 2 sản phẩm X, mỗi sản phẩm giá 150.000 đồng, và 1 sản phẩm Y giá 200.000 đồng.
- Giảm giá toàn đơn 50.000 đồng, phân bổ theo giá trị gốc.
- Trả trước cho hàng 90.000 đồng, phân bổ theo giá trị hàng ròng.
- Phí giao hàng 15.000 đồng chỉ thu một lần ở lần đầu có hàng được chấp nhận.
- Cho phép nhận theo đơn vị; giữ nguyên phân bổ đã chốt; không có khoản thu hay điều chỉnh trước đó.
- Lần đầu người nhận chỉ nhận 1 X và 1 Y. Nhân viên ghi thực thu 313.000 đồng.

Hãy xác định:

1. COD phải thu của lần đầu và chênh thu so với số thực thu.
2. COD hàng gắn với phần chưa nhận; đây có phải thiếu thu của lần đầu không?
3. Nếu phần còn lại được giao tiếp, số phải thu lần sau là bao nhiêu?
4. Nếu bản ghi xác nhận giao đầu tiên được gửi lại ba lần, các tổng tiền và số lượng cần thay đổi ra sao?
5. Nếu tài xế nộp đúng 313.000 đồng đã thu, vấn đề nào còn chưa giải quyết?

### Bài 2. Làm tròn và lần giao không nhận hàng

Đơn `BT-02` có ba đơn vị `U1`, `U2`, `U3`, giá 100.000 đồng mỗi đơn vị, không trả trước. Giảm giá toàn đơn 10.000 đồng chia đều; chia phần nguyên trước rồi cấp đồng dư theo thứ tự mã đơn vị tăng dần khi các phần lẻ bằng nhau. Giữ phân bổ đã chốt. Phí 10.000 đồng thu một lần khi lần đầu có hàng được chấp nhận, phạm vi toàn đơn. Lần giao đầu khách chưa nhận đơn vị nào; lần hai nhận và trả đủ cho `U2`; sau đó hai đơn vị còn lại được hoàn, không có phí hoàn do người nhận trả.

Yêu cầu đầu ra:

1. Lập bảng giảm giá, giá trị ròng và COD hàng cho từng đơn vị; chứng minh các tổng bảo toàn.
2. Ghi số phải thu phát sinh ở hai lần giao và tình trạng khoản phí sau mỗi lần.
3. Xác định COD hàng của phần hoàn và giải thích có được ghi thành thiếu thu hay không.

### Bài 3. Tiền đến trước quyết định và bản ghi gửi lại

Đơn `BT-03` có hai đơn vị `D1`, `D2`, COD hàng đã chốt 70.000 đồng mỗi đơn vị; không còn khoản giảm giá hoặc trả trước cần phân bổ. Phí 10.000 đồng thu một lần theo đơn. Ở lần đầu, khách chỉ nhận `D1`; thiết bị tạo quyết định `QD-03-1` và giao dịch tiền mặt `THU-03-1` 80.000 đồng với bằng chứng hợp lệ. Máy chủ nhận theo thứ tự: giao dịch thu, quyết định nhận, cùng quyết định đó gửi lại với mã sự kiện khác, rồi cùng giao dịch thu gửi lại. Chưa có tiền nộp. Sau khi xác minh lần đầu, khách xác nhận nhận nốt `D2` ở lần hai nhưng chưa thanh toán lần hai.

Yêu cầu đầu ra:

1. Lập bảng cách xử lý bốn thông điệp đầu: trạng thái chờ/liên kết, số quyết định, nghĩa vụ và giao dịch thu hiệu lực; giải thích vì sao không mất hoặc nhân đôi tiền.
2. Tính khoản phải thu lần hai, tổng nghĩa vụ và tổng thực thu sau xác nhận lần hai; nêu số còn phải thu và trạng thái phí.
3. Nêu các tham chiếu phải có trong POD và bảng kê COD để phân biệt người giữ hàng, tiền đã thu và tiền chưa nộp.

### Bài 4. Thiết kế xử lý xung đột phí sau mất kết nối

Đơn `BT-04` có `F1`, `F2`; mỗi đơn vị có giá trị ròng 100.000 đồng, trả trước đã phân bổ 20.000 đồng, nên COD hàng mỗi đơn vị là 80.000 đồng. Phí 15.000 đồng thu một lần theo đơn. `TX-A` được phân công riêng `F1`, `TX-B` riêng `F2`, không trùng hàng. Chính sách cho phép nhận hàng và thu ngoại tuyến trên phần hàng được phân công, nhưng bản thiết kế hiện tại chưa bảo lưu quyền phát sinh phí cho một thiết bị cụ thể.

`TX-A` giao `F1`, thu và nộp được xác nhận 95.000 đồng. `TX-B` đang ngoại tuyến với bản phân bổ hàng đúng nhưng ảnh chụp trạng thái phí cũ là “chưa thu”; khách nhận `F2`, màn hình báo phải thu 95.000 đồng và tài xế đã thu đủ 95.000 đồng theo màn hình. Sau đồng bộ, phát hiện phí đã được thu ở `F1`. Đến hạn nộp, bên nhận tiền mới xác nhận nhận từ `TX-B` 90.000 đồng. Chưa có hoàn tiền hay bù trừ được phép.

Yêu cầu đầu ra:

1. Tính tổng nghĩa vụ hợp lệ theo chính sách một lần phí, tổng thực thu, phần thu thừa và chênh nộp riêng của `TX-B`.
2. Liệt kê hồ sơ phải giữ, điều chỉnh cần thực hiện và trách nhiệm xử lý; không sửa lùi số đã hiển thị hoặc xóa giao dịch tiền.
3. Viết bốn tiêu chí Given–When–Then: bảo lưu quyền thu phí trước ngoại tuyến; đồng bộ gặp phí đã thu; gửi lại cùng giao dịch; nộp thiếu so với tiền đã thu.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

### Đáp án Bài 1

Giá trị gốc là 500.000 đồng. Giảm giá phân bổ cho dòng X là 30.000 đồng, cho Y là 20.000 đồng. Giá trị ròng của một X là 135.000 đồng, của Y là 180.000 đồng.

Trả trước phân bổ cho hai X là 54.000 đồng, tức 27.000 đồng mỗi X; cho Y là 36.000 đồng. COD hàng của một X là 108.000 đồng và của Y là 144.000 đồng.

1. Lần đầu phải thu `108.000 + 144.000 + 15.000 = 267.000 đồng`. Thực thu 313.000 đồng tạo **chênh thu thừa 46.000 đồng**, cần xác minh và xử lý. Không đổi giá trị phần nhận cho khớp số tiền thực thu vì sẽ mất căn cứ xác định thu thừa.
2. Phần chưa nhận là 1 X, có COD hàng 108.000 đồng. Đây chưa phải thiếu thu của lần đầu vì khách chưa chấp nhận đơn vị hàng đó.
3. Nếu nhận tiếp 1 X, lần sau phải thu 108.000 đồng và không thu lại phí. Không tự dùng 46.000 đồng thu thừa để giảm khoản lần sau khi chưa có điều chỉnh được phép, vì thu thừa phải được xử lý đúng chủ thể và có dấu vết.
4. Gửi lại cùng bản ghi không làm thay đổi số lượng nhận, số nghĩa vụ thu, phí hay tổng tiền đã ghi nhận. Việc gửi lại không phải ba lần giao mới nên không có căn cứ sinh thêm nghĩa vụ.
5. Nộp đủ 313.000 đồng đã thu có thể làm hết chênh nộp cho khoản đó, nhưng **khoản thu thừa 46.000 đồng vẫn cần giải quyết** với đúng người được hưởng quyền hoàn/điều chỉnh; khớp nộp không đồng nghĩa thu đúng.

### Đáp án Bài 2

1. Bảng phân bổ đúng như sau; `U1` nhận thêm 1 đồng giảm giá vì quy tắc hòa phần lẻ đã chốt.

   | Đơn vị | Giảm giá | Giá trị ròng | COD hàng |
   |---|---:|---:|---:|
   | U1 | 3.334 | 96.666 | 96.666 |
   | U2 | 3.333 | 96.667 | 96.667 |
   | U3 | 3.333 | 96.667 | 96.667 |
   | Tổng (đồng) | 10.000 | 290.000 | 290.000 |

2. Lần đầu phát sinh 0 đồng vì không có phần hàng được chấp nhận; phí vẫn chưa phát sinh. Lần hai thu `96.667 + 10.000 = 106.667 đồng`; đánh dấu khoản phí đã phát sinh/đã thanh toán theo chứng từ, không mở lại quyền thu phí chỉ vì còn hàng.
3. `U1 + U3` có COD hàng dự kiến `96.666 + 96.667 = 193.333 đồng`. Đây không phải thiếu thu vì hàng hoàn chưa được khách chấp nhận; chỉ có 106.667 đồng đã phát sinh nghĩa vụ và được thu trong ca này.

### Đáp án Bài 3

1. Xử lý không dựa riêng vào thứ tự nhận thông điệp:

   | Thông điệp đến máy chủ | Kết quả và số bản ghi hiệu lực sau xử lý |
   |---|---|
   | `THU-03-1` đến trước | Lưu một bản ghi chờ đối chiếu 80.000 đồng, chưa có quyết định/nghĩa vụ được xác minh; không đánh dấu cả đơn đã thanh toán |
   | `QD-03-1` đến | Kiểm chứng phần nhận và phí, lập một nghĩa vụ 80.000 đồng; liên kết và xác minh bản thu đang chờ. Có 1 quyết định, 1 nghĩa vụ, 1 giao dịch thu đã xác minh |
   | `QD-03-1` gửi với mã sự kiện khác | Trả kết quả đã xử lý theo khóa quyết định, không tạo nghĩa vụ thứ hai. Số lượng và ba số đếm trên giữ nguyên |
   | `THU-03-1` gửi lại | Nhận diện cùng giao dịch, giữ tổng thực thu 80.000 đồng. Nhật ký tiếp nhận có thể có nhiều dòng nhưng tiền không được cộng lại |

2. Lần hai chỉ thu COD hàng `D2` 70.000 đồng, phí mới bằng 0. Sau khi xác nhận lần hai, tổng nghĩa vụ là 150.000 đồng, tổng thực thu vẫn 80.000 đồng và còn phải thu 70.000 đồng. Không suy rằng hai lần nhận hai món phải thu hai lần phí.
3. POD phải dẫn đến đơn/vận đơn, lần giao, quyết định, phần nhận và kiện liên quan; bảng kê phải dẫn đến giao dịch thu, nghĩa vụ được thanh toán, người giữ tiền và xác nhận nhận/nộp. Do chưa nộp, không có căn cứ đánh dấu đã nộp 80.000 đồng; thời hạn nộp quyết định khoản này đã quá hạn hay chưa, không tự gọi là thiếu nộp ngay lúc thu.

### Đáp án Bài 4

1. Tổng nghĩa vụ hợp lệ là `80.000 × 2 + 15.000 = 175.000 đồng`; tổng thực thu 190.000 đồng nên thu thừa 15.000 đồng do phí lặp. Với `TX-B`, chênh nộp tại hạn là `90.000 - 95.000 = -5.000 đồng`. Không lấy 15.000 đồng cần hoàn làm lý do giảm tiền phải nộp khi chưa có giao dịch hoàn/bù trừ được phép.
2. Giữ POD riêng của `F1`, `F2`, phiên bản phân bổ, bản phí đã tải, số báo thu ngoại tuyến 95.000 đồng, giao dịch thực thu và xác nhận nộp 90.000 đồng của `TX-B`. Người phụ trách đối soát xử lý trùng phí; nếu nghĩa vụ ngoại tuyến đã ghi 95.000 thì ghi điều chỉnh giảm phí 15.000 có căn cứ và liên kết, không xóa con số lịch sử. Nếu mới ở trạng thái tạm chờ xác minh thì lưu kết quả chỉ công nhận nghĩa vụ 80.000 cùng lý do chênh với báo thu, vẫn giữ bản gốc. Bộ phận được ủy quyền xác minh và xử lý hoàn 15.000 cho đúng người; người đang giữ tiền/đầu mối thu nộp giải trình 5.000 chưa nộp. Hai việc độc lập, không tự quy thiếu nộp thành nợ người nhận.
3. Bốn tiêu chí nghiệm thu có thể viết:
   - **Given** hai thiết bị được phân công hai phần hàng riêng, **when** tải quyền xử lý ngoại tuyến, **then** chỉ một thiết bị có quyền phát sinh khoản phí một lần trong phạm vi đơn; thiết bị khác không được dựa vào cờ “chưa thu” cũ để thu phí. Nếu chưa bảo lưu được quyền, chặn thu phí ngoại tuyến và dẫn sang hướng xử lý đã được duyệt.
   - **Given** đồng bộ khoản báo thu 95.000 của `TX-B` nhưng phí đã thuộc `F1`, **when** xác minh, **then** không công nhận khoản phí thứ hai, giữ số thực thu 95.000 và mở hồ sơ xử lý thừa 15.000; không tự hoàn bằng một dòng sửa tổng tiền.
   - **Given** giao dịch thu ngoại tuyến đã được liên kết, **when** gửi lại cùng giao dịch, **then** trả cùng kết quả và tổng thực thu của đơn vẫn 190.000, vì gửi lại không phải nhận thêm tiền.
   - **Given** `TX-B` đã thu 95.000 và chưa có hoàn/bù trừ được phép, **when** đến hạn chỉ xác nhận nộp 90.000, **then** mở chênh nộp 5.000 gắn với `TX-B` và chứng từ liên quan, tách khỏi hồ sơ thu thừa 15.000.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã nhận một trong ba kiện của vận đơn” chưa đủ để tính COD theo tỷ lệ một phần ba?
2. Khác biệt quan trọng giữa giữ phân bổ đã chốt và tính lại điều kiện giảm giá khi nhận một phần là gì?
3. Nếu phí chỉ thu một lần theo đơn, việc tách đơn thành hai vận đơn có tạo quyền thu thêm phí không? Vì sao?
4. Tại sao khoản trả trước dành cho phần hàng hoàn không tự trở thành tiền mặt tài xế phải trả tại cửa?
5. “Đã thu”, “đã nộp” và “đã thanh toán cho chủ hàng” cần căn cứ khác nhau như thế nào?
6. Vì sao không thể dùng riêng thời điểm trên thiết bị hoặc thứ tự đến máy chủ để chọn quyết định nhận hàng hợp lệ?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Các kiện có thể chứa dòng hàng và số lượng có giá trị khác nhau; kiện còn có thể được mở nhận lẻ. Phải ánh xạ phần nhận đến COD đã phân bổ của dòng/đơn vị, không dùng số kiện thay cho giá trị hàng.
2. Giữ phân bổ dùng nguyên giá trị và trả trước của đơn vị đã chốt; tính lại có thể làm đổi số phải thu do điều kiện thương mại. Cách thứ hai cần quy tắc, phiên bản và xác nhận số tiền mới trước thu, vì tài xế không được tự sửa điều kiện giảm giá tại cửa.
3. Không. Phạm vi quyền thu là đơn, không phải số hồ sơ vận chuyển; tách vận đơn chỉ thay cách tổ chức giao nhận. Muốn có khoản phí mới phải có căn cứ chính sách/điều chỉnh được phép, không suy từ việc tách mã.
4. Khoản trả trước nằm trong quan hệ thanh toán với bên đã nhận tiền ban đầu, chưa chắc là tiền tài xế đang giữ. Hàng hoàn mở quy trình xác định số dư và quyền hoàn; chi tiền tại cửa chỉ được ghi khi có giao dịch hoàn được phép và xác định người chi.
5. Đã thu cần giao dịch nhận tiền được xác minh gắn với nghĩa vụ; đã nộp cần xác nhận nhận tiền/bảng kê của khâu thu nộp; đã thanh toán cho chủ hàng cần chứng từ thanh toán chủ hàng theo kỳ và hợp đồng. Chứng từ ở bước trước không tự chứng minh bước sau đã xảy ra.
6. Thiết bị có thể lệch đồng hồ và mất mạng làm thông điệp đến muộn; cả hai mốc đều không tự chứng minh quyền dùng số lượng hoặc phí. Cần khóa nghiệp vụ, tham chiếu quyết định, phiên bản và phạm vi phân công; xung đột phải được xử lý có dấu vết.

</details>

## Checklist nghiệm thu

- [ ] Đã chốt nhận một phần đến cấp kiện hay đơn vị; bảng kê kiện ánh xạ đủ dòng và số lượng được phép nhận.
- [ ] Tổng giảm giá, trả trước và COD hàng của bảng phân bổ khớp các khoản nguồn trong cùng phiên bản; số dư trả trước ngoài phạm vi được ghi riêng.
- [ ] Quy tắc làm tròn bảo toàn tổng và cho cùng kết quả khi chạy lại cùng đầu vào, kể cả chọn nhận riêng đơn vị mang đồng dư.
- [ ] POD chỉ rõ phần nhận, phần chưa nhận, lý do, lần giao và phiên bản tính tiền người nhận đã xác nhận; không chỉ có cờ “giao một phần”.
- [ ] Có kiểm thử không nhận hàng, nhận lần đầu và nhận tiếp; phí chỉ phát sinh theo đúng điều kiện và phạm vi đã thỏa thuận.
- [ ] Gửi lại cùng quyết định/giao dịch và gửi khác mã sự kiện cho cùng nghiệp vụ không tăng số lượng nhận, nghĩa vụ, phí hoặc tiền thực thu.
- [ ] Có ca thu tiền đến trước quyết định nhận; bản ghi được giữ chờ, được liên kết hoặc chuyển xử lý xung đột, không bị bỏ hoặc tự đánh dấu đã đối soát.
- [ ] Có giới hạn xử lý ngoại tuyến, quyền theo phần hàng/khoản phí và kết quả giải quyết khi phiên bản hoặc trạng thái phí đã thay đổi; bằng chứng tiền không bị ghi đè.
- [ ] Báo cáo tách được chênh thu, chênh bàn giao và chênh nộp với phạm vi/thời hạn tương ứng; truy được người đang giữ hàng và người đang giữ tiền.
- [ ] Thiếu hoặc thừa tiền không được che bằng sửa giá/phần nhận; phê duyệt ngoại lệ, điều chỉnh và hoàn tiền có tham chiếu đến bản gốc.
- [ ] Phần chưa nhận chuyển giao lại/hoàn có biên bản và không tự trở thành công nợ đến hạn; trả trước gắn phần hoàn có hồ sơ xử lý riêng.
- [ ] Ca đầu-cuối tái hiện được từ nhật ký quét qua POD, nghĩa vụ, chứng từ thu, bảng kê nộp và bước đối soát; trạng thái nộp tiền không đồng nhất với trả tiền chủ hàng.

## Kết luận

Phân bổ COD cho phần được chấp nhận cần một chuỗi căn cứ: **phần hàng được xác nhận → phân bổ thương mại có phiên bản → nghĩa vụ thu → tiền thực thu → bàn giao và đối soát**. Cần bảo toàn tổng khi chia tiền, không thu lại phí đã phát sinh, không dùng hàng chưa nhận để giải thích thiếu thu và không dùng số tiền thực tế để sửa ngược giá trị phải thu. Khi chuỗi này rõ ràng, giao một phần mới có thể xử lý nhất quán qua nhiều kiện, nhiều lần giao và cả các tình huống dữ liệu đến trùng hoặc sai thứ tự.

## Tài liệu tham khảo

Các nguồn sau hỗ trợ mô hình hóa dữ liệu/chứng từ và truy vết; chúng không tự ấn định cách chia giảm giá, trả trước hoặc thời điểm thu phí cho mọi hợp đồng COD. Khi áp dụng phải chọn phiên bản đặc tả và chính sách thương mại phù hợp.

1. [OASIS — Universal Business Language (UBL), thư mục đặc tả chính thức](https://docs.oasis-open.org/ubl/). Tra các thành phần Invoice/CreditNote, InvoiceLine, AllowanceCharge, PrepaidPayment và LegalMonetaryTotal để phân biệt dòng hàng, giảm giá/phí, trả trước và tổng phải thanh toán; dùng làm khung đối chiếu dữ liệu, không coi là thuật toán phân bổ bắt buộc.
2. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis). Tra cấu trúc sự kiện truy vết, mã định danh, thời điểm sự kiện và thông tin nghiệp vụ khi nối nhật ký quét với bàn giao/giao nhận; đây là căn cứ hàng hóa, không thay thế chứng từ thu/nộp COD.
3. [UNECE / UN/CEFACT — các đặc tả Cross Industry Invoice và Cross Industry Remittance Advice](https://unece.org/trade/uncefact). Tra các bộ đặc tả dữ liệu hóa đơn và thông báo thanh toán để thiết kế tham chiếu giữa số phải thu, khoản thanh toán và chứng từ được thanh toán khi đối soát nhiều nghĩa vụ; không dùng một tổng vận đơn để thay mọi liên kết chi tiết.
