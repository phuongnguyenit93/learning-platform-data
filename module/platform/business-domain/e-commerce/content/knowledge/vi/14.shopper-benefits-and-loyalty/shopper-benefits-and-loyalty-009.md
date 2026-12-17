# Xác định quyền lợi phải điều chỉnh khi hủy hoặc trả một phần đơn

> **Trọng tâm bài học:** Xác định quyền nào cần bảo lưu, thu hồi hoặc hoàn lại khi khách bỏ một phần đơn, rồi đối chiếu riêng tiền, điểm, lượt, quà và tồn theo từng đơn vị. **Nguyên tắc cốt lõi:** Dùng cam kết lịch sử cùng phần đã và đang thực hiện để cấp đúng chênh lệch còn lại; không lấy một khoản giảm làm tiền đã thu hay thực hiện lại quyền đã giải quyết.

## Mục tiêu học tập

- Phân loại tác động của hủy/trả lên giảm hạng, mã, điểm đổi, điểm tích, nguồn trả, quà và hỗ trợ giao.
- Tính nghĩa vụ mới và phần hoàn tăng thêm theo đúng đơn vị, nguyên nhân, chính sách và từng nguồn thực thu.
- Thiết kế bản quyết định ghi rõ căn cứ bảo lưu/xét lại, phiên bản chấp thuận và trạng thái thực hiện riêng của mỗi sổ.
- Kiểm chứng hồ sơ nối tiếp, yêu cầu lặp và hoàn đang chờ để không thu hồi hoặc hoàn quyền hai lần.
- Xử lý các nhánh thiếu điểm, quà đã giao, COD chưa thu và tiền đến muộn mà không tự phát sinh khoản thu trái cam kết.

## 1. Hủy một dòng không có nghĩa là đảo tất cả quyền lợi theo cùng một tỷ lệ

Khách mua nhiều món trong một đơn có thể đồng thời được giảm theo hạng, dùng mã theo ngưỡng, đổi điểm, dùng số dư mua hàng, nhận quà và được hỗ trợ phí giao. Khi khách hủy hoặc trả một món, các quyền này không có cùng bản chất và cũng không cùng thời điểm phát sinh. Có quyền được gắn riêng với món đã bỏ, có quyền phụ thuộc cả giỏ, có quyền đã được dùng xong và có quyền vẫn đang giữ chỗ.

Nếu hệ thống chỉ lấy giá niêm yết của dòng rồi hoàn, khách có thể nhận lại tiền của khoản giảm chưa từng trả. Nếu hệ thống luôn tính lại theo chương trình đang chạy hôm nay, khách có thể bị mất quyền đã được cam kết ở lúc đặt. Nếu hệ thống hoàn lại cả tiền và điểm đã đổi cho cùng một giá trị, cửa hàng trả hai lần. Ngược lại, chỉ xử lý tiền mà bỏ điểm tích sẽ làm khách giữ cả quyền lợi sinh ra từ phần mua đã được hoàn.

Bài toán cần giải là: **sau một thay đổi đã được chấp nhận, khách giữ lại hàng gì, còn được hưởng quyền gì, phải thanh toán bao nhiêu và mỗi sổ cần tăng hoặc giảm đúng bao nhiêu?** Đây là một quyết định nghiệp vụ theo từng dòng và từng quyền; không phải một thao tác “undo” toàn đơn.

Trong bài này, các mức giảm, mốc chốt, điều kiện hoàn và cách xử lý quà đều là chính sách giả định để thực hành phân tích. Không suy ra quyền khấu trừ hợp pháp chỉ từ ví dụ số học. Với quyền lợi ảnh hưởng quyền trả hàng bắt buộc hoặc khoản thu thêm chưa được chấp thuận, phải xác minh chính sách áp dụng và chuyển xử lý phù hợp trước khi thực hiện.

### 1.1. Phân biệt ba loại thay đổi

| Loại thay đổi | Hàng đang ở đâu? | Kết quả cần xác định trước | Không được suy ra ngay |
|---|---|---|---|
| Hủy trước khi cam kết đơn | Có thể chưa giữ | Giỏ mới có đủ điều kiện nhận ưu đãi không | Đã có khoản tiền để hoàn |
| Hủy phần chưa thực hiện của đơn | Có thể đang giữ, đã lấy hoặc đang giao | Phần nào thực sự hủy được; nghĩa vụ mới của phần còn lại | Kho đã có lại toàn bộ hàng |
| Trả một phần sau giao | Khách đang giữ hoặc đã gửi trả | Hàng nào được chấp nhận trả; quyền nào mất, được bảo lưu hoặc điều chỉnh | Đã nhận lại hàng là đã hoàn thành hoàn tiền |

Tại cùng một thời điểm, đơn có thể vừa có dòng được hủy, vừa có dòng cần nhận trả, vừa có dòng giữ nguyên. Phải xử lý theo lượng và trạng thái của từng dòng, sau đó tổng hợp nghĩa vụ; nhãn tổng của đơn không đủ làm đầu vào.

## 2. Lập bản đồ quyền lợi trước khi tính tiền

Một dòng “ưu đãi 100.000đ” trên giao diện thường che nhiều quyết định khác nhau. Cần nhận diện nguồn, phạm vi và vòng đời của từng loại quyền để không hoàn nhầm đối tượng.

| Quyền hoặc nguồn giá trị | Tác động khi mua | Khi hủy hoặc trả cần hỏi | Đầu ra điều chỉnh |
|---|---|---|---|
| Giảm giá theo hạng | Giảm giá hàng hoặc phí theo chính sách | Dùng hạng và phiên bản nào; có bảo lưu giá dòng còn giữ không? | Giá dòng, phần giảm còn hiệu lực |
| Mã giảm giá | Giảm trên tập hàng, theo ngưỡng và hạn mức | Còn điều kiện không; đã tiêu lượt chưa; có được khôi phục lượt không? | Tiền giảm và trạng thái lượt là hai đầu ra riêng |
| Điểm đã đổi | Tiêu một lượng điểm để tạo khoản giảm hoặc quyền khác | Lượng điểm nào gắn với phần bỏ; trả về lô nào, hạn nào? | Hoàn điểm đổi, không tự biến thành tiền mặt |
| Điểm tích từ lần mua | Sinh thêm điểm theo cơ sở và thời điểm xác định | Chưa cộng hay đã khả dụng; phần hàng còn giữ còn sinh bao nhiêu điểm? | Hủy điểm chờ, thu hồi điểm đã cộng hoặc ghi nghĩa vụ điểm |
| Số dư mua hàng | Một nguồn thanh toán cho nghĩa vụ | Đã giữ hay đã trừ; nguồn đã dùng ở dòng nào; hoàn về đâu? | Giải phóng giữ hoặc ghi hoàn vào đúng nguồn |
| Hỗ trợ phí giao | Giảm phần phí khách chịu | Xét theo đơn, kiện hay chuyến; hàng đã giao chưa; nguyên nhân thay đổi là gì? | Phí khách còn phải chịu; không phải số kho lấy lại |
| Quà tặng | Tạo quyền nhận một hiện vật hoặc dịch vụ | Quà chưa giữ, đã giữ, đã giao hay đã xử lý ở hồ sơ trước? | Hủy quyền, giải phóng, thu hồi, bảo lưu hoặc phương án được duyệt |
| Quyền theo nhóm khách | Giới hạn ai được hưởng và bao nhiêu lần | Việc trả hàng có khôi phục tư cách “khách mới” hoặc hạn mức không? | Trạng thái đủ điều kiện độc lập với tiền hoàn |

### 2.1. Bốn sổ tối thiểu không nên trộn

1. **Sổ hàng:** lượng đặt, hủy được, giữ, xuất, đã giao, chấp nhận trả và nhập lại có thể bán.
2. **Sổ quyền:** phiên bản chính sách, tập nhận, lượng điểm, lượt mã, suất quà và các quyết định ngoại lệ.
3. **Sổ nghĩa vụ:** phần hàng, phí và khoản điều chỉnh mà khách còn phải chịu sau thay đổi.
4. **Sổ thanh toán:** đã giữ tiền, thực thu, đang hoàn, đã hoàn, nguồn tiền và kết quả xử lý.

Một quyết định trả hàng có thể thay đổi cả bốn sổ nhưng không làm chúng trở thành một. Kho nhận hàng lỗi vào khu kiểm tra không có nghĩa hàng tăng khả dụng; quyền hoàn được duyệt không có nghĩa ngân hàng đã ghi tiền cho khách.

### 2.2. Dùng định danh của quyền, không chỉ dùng tên chương trình

Một chương trình có thể cấp hai suất quà, hai lô điểm hoặc nhiều lượt mã. Mỗi phần cần có liên kết tới dòng/đơn vị tạo ra quyền. Khi quà đã được giải quyết ở lần trả trước, lần trả sau phải tham chiếu cùng suất và quyết định đó, không ghi thêm một khoản “giữ quà” nữa chỉ vì điều kiện vẫn không đạt.

## 3. Chốt căn cứ chính sách và phạm vi thay đổi

Trước khi lập phép tính, cần xác định một bộ căn cứ đủ để hai người xử lý cho cùng kết quả.

### 3.1. Những câu hỏi quyết định

- Khách muốn bỏ chính xác đơn vị nào? Dòng A có hai đơn vị nhưng chỉ một đơn vị được nhận trả thì phần phân bổ phải xuống được mức đơn vị.
- Đây là hủy chưa giao hay trả đã giao? Số lượng còn hủy được và số lượng đã trả là hai giới hạn khác nhau.
- Nguyên nhân là khách đổi ý, bên bán thiếu hàng, sản phẩm có lỗi hay sai giao? Không mặc định các nguyên nhân có cùng chính sách thu hồi ưu đãi.
- Phiên bản điều kiện đã được chấp thuận lúc nào? Giá hiện tại và hạng hiện tại có được phép thay đổi cam kết cũ không?
- Giảm giá trên phần còn giữ được bảo lưu hay xét lại? Nếu xét lại, ngưỡng và nền tiền nào được dùng?
- Quà, phí giao và quyền dùng một lần đã được thực hiện đến đâu? Điều chỉnh hiện vật, tiền và lượt có thể khác nhau.
- Có hồ sơ hủy/trả/hoàn khác đang chờ cho cùng đơn vị không? Khoản đang xử lý có chiếm hạn mức không?
- Có khoản thu nào mới chỉ được ủy quyền, còn chờ xác nhận hoặc chưa thu do COD không?

### 3.2. Bản chốt lịch sử và trạng thái hiện tại có vai trò khác nhau

**Bản chốt lịch sử** cho biết điều kiện khách đã đồng ý, giá và giảm từng đơn vị, lô điểm đã tiêu, nguồn tiền đã trả, quà đã cam kết. **Trạng thái hiện tại** cho biết khách còn giữ gì, quyền nào đã được xử lý, tiền nào đã hoàn và hồ sơ nào đang mở.

Phép điều chỉnh dùng cả hai. Không chỉ nhìn lịch sử rồi bỏ qua lần trả trước; cũng không chỉ dùng trạng thái hiện tại rồi mất căn cứ giải thích giá gốc. Hạng khách xuống từ Vàng sang Bạc sau khi mua không tự làm giá mọi dòng còn giữ tăng lên.

### 3.3. Hai kiểu chính sách phải tách rõ

| Kiểu xử lý | Bản chất | Cách mô tả có thể kiểm chứng |
|---|---|---|
| Bảo lưu phần đã chốt | Xóa nghĩa vụ của lượng bỏ, giữ phân bổ của lượng còn lại theo ngoại lệ hoặc cam kết | “Dòng giữ còn nguyên tiền ròng và phí hỗ trợ gốc; không thu hồi phần giảm của dòng khác” |
| Xét lại quyền theo phần còn giữ | Tính điều kiện mới theo chính sách cũ được áp dụng cho thay đổi này | “Bỏ B làm nền xét mã thấp hơn ngưỡng, nên phần giảm mã trên A và C không còn; chỉ thực hiện sau báo giá được chấp nhận” |

Không trộn hai kiểu trong cùng một kết quả. Ví dụ bảo lưu tiền ròng của A nhưng đồng thời thu lại toàn bộ giảm của A dưới tên “phí hủy” sẽ làm phép tính có vẻ khớp nhưng trái ý nghĩa chính sách.

Nếu không xác định được kiểu nào được phép áp dụng, đầu ra đúng là báo giá chờ xác minh, không phải tự chọn phương án có lợi cho cửa hàng hay khách.

## 4. Quy trình xác định quyền lợi phải điều chỉnh

### 4.1. Đi từ phần hàng đến nghĩa vụ, rồi mới đi đến thao tác hoàn

```mermaid
flowchart TD
    A["Nhận yêu cầu với đơn vị hàng và nguyên nhân"] --> B["Đọc bản chốt cùng các hồ sơ đã và đang xử lý"]
    B --> C{"Lượng và trạng thái đủ điều kiện thay đổi?"}
    C -->|"Không"| D["Từ chối hoặc chuyển xử lý, không đổi quyền"]
    C -->|"Có"| E["Xác định phần khách giữ sau thay đổi"]
    E --> F["Áp chính sách từng quyền trên đúng nền xét"]
    F --> G["Lập nghĩa vụ mới và các điều chỉnh điểm, lượt, quà"]
    G --> H{"Cần khách hoặc người có thẩm quyền chấp thuận?"}
    H -->|"Có"| I["Gửi báo giá có phiên bản và chờ quyết định"]
    H -->|"Không"| J["Kiểm tra lại phiên bản trước chấp nhận"]
    I --> J
    J --> K{"Đầu vào còn đúng và hạn mức còn đủ?"}
    K -->|"Không"| E
    K -->|"Có"| L["Ghi quyết định duy nhất, giữ hạn mức đang xử lý"]
    L --> M["Thực hiện hàng, quyền và tiền bằng các trạng thái riêng"]
    M --> N["Đối chiếu kết quả, tiếp tục phần chưa hoàn tất"]
```

Báo giá không phải quyết định cuối nếu một hồ sơ khác vừa được chấp nhận. Cần kiểm tra lại phiên bản đơn, lượng còn xử lý được và nghĩa vụ đã mở tại điểm chấp nhận. Nếu thay đổi, trả bản báo giá mới để người có quyền quyết định, không âm thầm đổi số tiền sau khi khách đã đồng ý.

### 4.2. Các bước tính ở mức nghiệp vụ

1. Xác nhận lượng bỏ và tập đơn vị khách giữ, trừ cả phần đã chấp nhận xử lý ở hồ sơ đang mở để tránh tranh chấp quyền.
2. Lấy phân bổ lịch sử của từng đơn vị cho giá, từng lớp giảm và điểm đổi.
3. Xét lại điều kiện từng quyền theo chính sách của nguyên nhân này; không để mã và quà tự dùng một nền ngưỡng nếu chúng được quy định khác.
4. Xác định nghĩa vụ mới: hàng còn giữ, phí khách phải chịu và khoản điều chỉnh khác có căn cứ.
5. Tách quyền phi tiền: điểm hoàn, điểm thu hồi, lượt mã, suất quà, hạn dùng và số lượng phải giải phóng.
6. Đối chiếu tiền thực thu, đã hoàn và đang hoàn để xác định phần còn có thể thực hiện, theo đúng nguồn.
7. Lưu quyết định và căn cứ; thực hiện rồi theo dõi phần chưa hoàn thành. Không thay quyết định nghiệp vụ chỉ vì kênh hoàn tiền trả lời chậm.

### 4.3. Khi nghĩa vụ mới tăng

Có trường hợp bỏ một món làm mất ngưỡng giảm lớn, nên nghĩa vụ của phần còn giữ cao hơn số tiền ròng đang giữ. Kết quả không phải “hoàn âm đã thành công”. Cần báo rõ khoản còn phải thu, căn cứ điều chỉnh và lựa chọn của khách. Chỉ tạo giao dịch thu bổ sung khi được phép và đã có chấp thuận phù hợp; không tự trích thêm số dư hay thẻ.

Nếu không được phép thu lại ưu đãi trong trường hợp đó, phải dùng chính sách bảo lưu hoặc luồng ngoại lệ đã được duyệt. Một công thức đúng không thay thế quyền thực hiện hành động.

## 5. Dựng sổ gốc: một đơn có hạng, mã, điểm, số dư, quà và hỗ trợ phí giao

### 5.1. Dữ kiện giả định của đơn O-91

Đơn đã giao đủ. Mọi số tiền dưới đây là đồng, không xét thuế phát sinh hoặc biến động tỷ giá. Mỗi đơn vị có định danh ổn định A-1, A-2, B-1, C-1. Giỏ ban đầu gồm:

| Dòng | Số lượng | Giá mỗi đơn vị | Thành tiền trước giảm |
|---|---:|---:|---:|
| A | 2 | 300.000 | 600.000 |
| B | 1 | 400.000 | 400.000 |
| C | 1 | 200.000 | 200.000 |
| Tổng | 4 |  | 1.200.000 |

Các điều kiện đã chốt của ví dụ:

- Hạng Vàng giảm 10% cho A và B, không giảm C. Khi có trả hàng, hạng lịch sử được giữ; không lấy hạng hiện tại thay thế.
- Mã M110 giảm 110.000đ, xét ngưỡng từ 1.000.000đ trên tiền hàng sau giảm hạng, trước giảm mã. Mã giảm trên tất cả hàng của đơn, phân bổ theo tiền sau giảm hạng.
- Khách đổi 9.900 điểm, mỗi điểm tạo 10đ giảm giá. Phần giảm do điểm được phân bổ 10% trên tiền hàng sau mã. Trong chính sách này điểm đổi là một quyền giảm, không phải tiền ngân hàng.
- Phí giao gốc 40.000đ. Quyền hỗ trợ 30.000đ xét ngưỡng 800.000đ trên tiền hàng sau mã, trước điểm đổi. Khách trả 10.000đ phí.
- Một suất quà G giá bán trên dòng là 0đ, xét ngưỡng 900.000đ trên cùng nền sau mã, trước điểm. G đã giao. Trường hợp khách đổi ý làm mất quyền và muốn giữ G có phương án xử lý riêng 40.000đ được thông báo và chấp thuận; đây không phải giá tham khảo tự động bị khấu trừ.
- Nguồn trả là số dư mua hàng 40% và ngân hàng 60% của từng nghĩa vụ đã chốt, kể cả phí khách trả. Khi hoàn, chính sách ví dụ hoàn theo cùng phần nguồn và không vượt số nguồn đã thu ròng.
- Điểm tích tính riêng cho từng đơn vị: lấy phần tiền hàng sau mã và điểm đổi, chia 1.000 rồi bỏ phần lẻ. Không tích trên phí giao hoặc khoản xử lý giữ quà. Điểm chỉ khả dụng sau mốc hoàn tất điều kiện của chương trình.
- Trả do lỗi bên bán được duyệt bảo lưu ưu đãi của hàng còn giữ, phí hỗ trợ và quà, không thu thêm. Trả do khách đổi ý áp dụng phương án xét lại mã, phí và quà nếu chính sách cho phép và khách chấp thuận.

### 5.2. Giá và giảm phải xuống được từng đơn vị

Sau giảm hạng: A còn 540.000đ, B còn 360.000đ, C vẫn 200.000đ; tổng 1.100.000đ nên đạt ngưỡng M110. Tỷ lệ giảm mã là 10% của nền này. Sau mã còn 990.000đ, đủ điều kiện phí hỗ trợ và quà. Điểm đổi giảm thêm 99.000đ, tiền hàng còn 891.000đ.

| Đơn vị | Sau giảm hạng | Giảm mã | Sau mã | Điểm đã đổi | Giá trị giảm do điểm | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|---:|
| A-1 | 270.000 | 27.000 | 243.000 | 2.430 | 24.300 | 218.700 |
| A-2 | 270.000 | 27.000 | 243.000 | 2.430 | 24.300 | 218.700 |
| B-1 | 360.000 | 36.000 | 324.000 | 3.240 | 32.400 | 291.600 |
| C-1 | 200.000 | 20.000 | 180.000 | 1.800 | 18.000 | 162.000 |
| Tổng | 1.100.000 | 110.000 | 990.000 | 9.900 | 99.000 | 891.000 |

Tổng nghĩa vụ tiền là 891.000 + 10.000 = **901.000đ**. Khoản giảm hạng 100.000đ, mã 110.000đ và điểm đổi 99.000đ không phải số tiền khách đã trả qua hai nguồn.

### 5.3. Nguồn thanh toán và điểm tích là hai bảng khác

| Nghĩa vụ | Tổng đã thu | Số dư 40% | Ngân hàng 60% | Điểm tích theo đơn vị |
|---|---:|---:|---:|---:|
| A-1 | 218.700 | 87.480 | 131.220 | 218 |
| A-2 | 218.700 | 87.480 | 131.220 | 218 |
| B-1 | 291.600 | 116.640 | 174.960 | 291 |
| C-1 | 162.000 | 64.800 | 97.200 | 162 |
| Phí khách trả | 10.000 | 4.000 | 6.000 | 0 |
| Tổng | 901.000 | 360.400 | 540.600 | 889 |

Không tính điểm tích bằng cách lấy tổng 891.000 chia 1.000 rồi kết luận 891 điểm: chính sách đã quy định bỏ lẻ từng đơn vị nên tổng đúng là 218 + 218 + 291 + 162 = **889 điểm**.

Trước O-91, khách có 15.000 điểm khả dụng. O-91 dùng 9.900, sau đó đủ điều kiện được cộng 889: số dư là 5.989. Khách dùng tiếp 5.800 điểm trong một giao dịch độc lập, còn **189 điểm** trước lúc yêu cầu trả B. Giao dịch độc lập này không bị đảo khi xử lý O-91.

## 6. Ví dụ hoàn chỉnh: điều chỉnh quyền lợi O-91 qua ba nhánh trả B-1

Ba nhánh dưới đây cùng bắt đầu từ sổ gốc O-91, không cộng dồn với nhau. Mỗi nhánh phải có nguyên nhân, chính sách và trạng thái chấp thuận riêng.

### 6.1. Nhánh A — B lỗi do bên bán, bảo lưu ưu đãi phần còn giữ

B-1 được chấp nhận trả theo chính sách lỗi bên bán. A-1, A-2 và C-1 giữ nguyên phân bổ gốc; hỗ trợ phí giao và quà được bảo lưu. Không thu hồi giảm mã trên hàng khách còn giữ, không thu 40.000đ giữ G.

- Tiền hàng được hoàn: 291.600đ của B-1, không phải giá niêm yết 400.000đ.
- Hoàn số dư: 116.640đ; hoàn ngân hàng: 174.960đ.
- Hoàn điểm đã đổi cho B-1: 3.240 điểm, vào lô hoàn theo quy tắc hạn dùng của ví dụ.
- Thu hồi điểm tích của B-1: 291 điểm. Nếu điểm còn chờ thì chỉ hủy 291 điểm chờ, không trừ thêm số dư khả dụng.
- Lượt M110 vẫn đã dùng vì đơn còn hàng đã thực hiện và chính sách không khôi phục lượt sau trả một phần.
- G được khách giữ theo ngoại lệ bảo lưu có căn cứ; suất G ghi “đã giải quyết — bảo lưu”, không còn nghĩa vụ thu hồi mở.

Đối chiếu tiền:

```text
Nghĩa vụ còn lại = 218.700 + 218.700 + 162.000 + 10.000
                 = 609.400
Thực thu gốc      = 901.000
Hoàn được duyệt   = 901.000 − 609.400 = 291.600
```

Đối chiếu điểm trong trường hợp điểm tích đã khả dụng:

```text
Điểm trước trả                       189
Hoàn lại điểm đã đổi của B-1       +3.240
Thu hồi điểm tích của B-1            −291
Điểm sau hai điều chỉnh            3.138
```

Hai bút toán +3.240 và −291 phải được giữ riêng với nguồn gốc riêng, dù giao diện có thể hiển thị thay đổi ròng +2.949. Không gộp thành một dòng không biết hạn dùng hoặc lý do.

### 6.2. Nhánh B — Khách đổi ý, mất mã và hỗ trợ phí, trả lại G

Giả định chính sách cho phép xét lại và khách đã đồng ý báo giá. Sau bỏ B, tiền hàng sau giảm hạng còn 540.000 + 200.000 = 740.000đ, thấp hơn ngưỡng M110. Phần giảm mã trên hàng giữ là 54.000 + 20.000 = **74.000đ** không còn được hưởng. Phần 36.000đ giảm mã của B bị bỏ cùng B, không phải khoản thu thêm độc lập.

Điểm đổi trên hàng còn giữ được giữ nguyên lượng đã gắn: A-1 2.430, A-2 2.430, C-1 1.800; tổng 6.660 điểm tương ứng giảm 66.600đ. Không tự tăng số điểm tiêu của khách để bù phần mã vừa mất.

| Phần còn giữ | Giá sau giảm hạng, không còn mã | Giảm do điểm gốc giữ lại | Tiền hàng mới |
|---|---:|---:|---:|
| A-1 | 270.000 | 24.300 | 245.700 |
| A-2 | 270.000 | 24.300 | 245.700 |
| C-1 | 200.000 | 18.000 | 182.000 |
| Tổng | 740.000 | 66.600 | 673.400 |

Nền sau mã mới là 740.000đ, không đạt ngưỡng hỗ trợ giao 800.000đ và quà 900.000đ. Trong nhánh này G được trả và chấp nhận nhận lại; phí khách chịu theo phương án đã đồng ý là 40.000đ, không còn hỗ trợ 30.000đ.

```text
Nghĩa vụ mới = 673.400 + 40.000 = 713.400
Hoàn tiền    = 901.000 − 713.400 = 187.600
             = 291.600 − 74.000 − 30.000
```

Nguồn hoàn là số dư 75.040đ và ngân hàng 112.560đ. Tổng 187.600đ, không thêm khoản hoàn cho G vì G không từng thu tiền ở đơn gốc.

Điểm tích mục tiêu của hàng giữ phải tính lại trên cơ sở mới: A-1 245, A-2 245, C-1 182, tổng **672 điểm**. So với 889 đã cộng, điều chỉnh ròng là thu hồi 217 điểm, không phải thu hồi B 291 điểm rồi bỏ qua 74 điểm tăng trên hàng giữ. Có thể trình bày thành hai điều chỉnh −291 và +74, nhưng phải truy vết và chỉ thực hiện một lần.

Điểm khả dụng sau nhánh: 189 + 3.240 − 217 = **3.212 điểm**, theo giả định các lô điểm đủ hiệu lực và không có giao dịch độc lập phát sinh thêm.

### 6.3. Nhánh C — Như nhánh B nhưng khách giữ G theo phương án đã chấp thuận

Nhánh này độc lập với nhánh B. Nghĩa vụ hàng 673.400đ và phí 40.000đ như trên; bổ sung khoản xử lý giữ G 40.000đ có căn cứ chấp thuận. Khoản này không làm phát sinh lại quyền nhận G và không được tính vào ngưỡng quà hay điểm tích của ví dụ.

```text
Nghĩa vụ mới = 673.400 + 40.000 + 40.000 = 753.400
Hoàn tiền    = 901.000 − 753.400 = 147.600
Nguồn hoàn   = 59.040 số dư + 88.560 ngân hàng
```

Điểm hoàn/thu hồi giống nhánh B; khoản xử lý giữ G không thuộc nền điểm tích. Suất G được ghi đã giải quyết theo quyết định giữ quà; lần trả tiếp theo không được thu lại 40.000đ cho cùng suất.

Nếu khách không đồng ý hoặc không có căn cứ áp dụng khoản này, không tự giảm tiền hoàn xuống 147.600đ. Hồ sơ phải chờ phương án phù hợp như nhận lại G, bảo lưu quyền hoặc xử lý ngoại lệ được duyệt.

### 6.4. Ma trận đối chiếu ba nhánh

| Đầu ra | A: lỗi bên bán, bảo lưu | B: đổi ý, trả G | C: đổi ý, giữ G có thỏa thuận |
|---|---:|---:|---:|
| Hàng còn giữ phải trả | 599.400 | 673.400 | 673.400 |
| Phí khách chịu | 10.000 | 40.000 | 40.000 |
| Khoản giữ G | 0 | 0 | 40.000 |
| Tổng nghĩa vụ mới | 609.400 | 713.400 | 753.400 |
| Hoàn tiền | 291.600 | 187.600 | 147.600 |
| Hoàn điểm đổi | 3.240 | 3.240 | 3.240 |
| Điểm tích mục tiêu | 598 | 672 | 672 |
| Thu hồi điểm tích ròng | 291 | 217 | 217 |
| Trạng thái G | Bảo lưu đã duyệt | Đã nhận trả, chờ kiểm tra tồn | Giữ theo quyết định đã chấp thuận |

Không chọn cột dựa trên thao tác dễ thực hiện nhất. Phải chọn theo nguyên nhân, phạm vi chính sách và quyết định có thẩm quyền của chính hồ sơ.

### 6.5. Sản phẩm đầu ra: sổ quyết định O-91 từ đặt mua đến hai lần trả

Để đặc tả đầu-cuối thay vì chỉ trình bày phép tính, bổ sung các mốc thực hiện sau cho **cùng O-91**. Trước chấp nhận, kho phục vụ có thể giữ đủ A:2, B:1, C:1 và G:1. Khách còn 15.000 điểm; đủ số dư và điều kiện trả phần ngân hàng. Các quyền theo hạng, M110, phí và quà dùng đúng bộ điều kiện mục 5. Mốc tiêu 9.900 điểm là khi ghi nhận thanh toán thành công; trước đó chỉ giữ. Điểm tích 889 chỉ khả dụng khi đủ điều kiện của chương trình. Giữ tồn chuyển thành xuất khi thực sự bàn giao hàng, không phải ngay lúc thu tiền.

Mã hồ sơ mẫu: ý định đặt `I-91`, quyết định đơn `D-91`, suất quà `QG-91`, hồ sơ trả B `R-B`, hồ sơ trả A-1 `R-A`. Mỗi hồ sơ có một phiên bản được chấp nhận; hai nghĩa vụ nguồn tiền có định danh riêng. Giả định toàn bộ lô điểm hoàn của ca chính còn hiệu lực. Đây là dữ kiện bổ sung để kiểm chứng ví dụ, không phải quy định bắt buộc cho mọi cửa hàng.

| Mốc | Hàng và quyền được chấp nhận | Nghĩa vụ và tiền | Điểm / kết quả đối chiếu |
|---|---|---|---|
| CS00 — giỏ dự kiến | Ghi rõ 4 đơn vị hàng mua và 1 G; chưa có cam kết giữ | Dự kiến 901.000đ, chưa thu | 15.000 điểm khả dụng; chưa tiêu hoặc tích |
| CS01 — chấp nhận I-91 | D-91 chốt phân bổ mục 5; giữ đủ A:2, B:1, C:1, G:1; giữ 1 lượt M110 và QG-91 | Chốt nghĩa vụ 901.000đ; giữ nguồn số dư 360.400đ theo phương án, ngân hàng chưa được coi là thực thu | Giữ 9.900 điểm, còn 5.100 khả dụng; chưa hoàn hay tích |
| CS02 — xác nhận thanh toán đủ | Chuyển lượt M110 sang đã dùng; G vẫn là 1 suất cam kết; không thêm giữ hàng | Thực thu số dư 360.400đ và ngân hàng 540.600đ, C = 901.000đ | Chuyển đúng lượng giữ sang đã tiêu 9.900 điểm; không trừ thêm lần hai |
| CS03 — giao và đủ điều kiện tích | Xuất/giao A:2, B:1, C:1, G:1; lượng giữ tương ứng hết; QG-91 đã giao | Không thu thêm vì giao đủ | Cộng đúng 889; khách có 5.989 điểm, rồi giao dịch độc lập dùng 5.800, còn 189 như mục 5 |
| CS04 — chấp nhận R-B theo nhánh A | Nhận B-1 về khu kiểm tra; D-RB bảo lưu giá A/C, phí hỗ trợ và G; QG-91 đóng theo ngoại lệ bảo lưu | T = 609.400đ; tạo quyền hoàn tăng thêm 291.600đ, tách 116.640 số dư và 174.960 ngân hàng | Ghi riêng +3.240 hoàn điểm đổi và −291 đảo tích; khả dụng 3.138 |
| CS05 — số dư xong, ngân hàng còn chờ | Không thêm lượng trả hay thay phương án G khi bấm lại R-B | S = 116.640đ, P = 174.960đ; C − S − P = T = 609.400đ | Hai bút toán điểm của R-B đã ghi thì không làm lại |
| CS06 — ngân hàng R-B xác nhận | B vẫn chờ kiểm tra nếu chưa có sự kiện cho bán lại | Chuyển 174.960đ của cùng lệnh từ P sang S một lần; S = 291.600đ, P = 0 | Điểm vẫn 3.138; không cộng điểm vì ngân hàng vừa trả lời |
| CS07 — tiếp nhận R-A sau CS06 | Trả thêm A-1, cũng theo bảo lưu; A-2/C còn giữ; G không được xử lý thu lần nữa | T = 390.700đ; cấp mới 218.700đ = 87.480 số dư + 131.220 ngân hàng | +2.430 điểm đổi, −218 điểm tích; khả dụng 5.350 |
| CS08 — hoàn R-A xong | Hàng trả và quà được đối soát bằng trạng thái riêng | S lũy kế 510.300đ = 204.120 số dư + 306.180 ngân hàng; 901.000 − 510.300 = 390.700đ | 5.670 điểm đã hoàn + 4.230 còn dùng = 9.900; 509 tích đã đảo + 380 còn lại = 889 |

Bảng trên là lịch sử **nhánh A nối tiếp**, không cộng kết quả B/C vào CS04–CS08. Nhánh B hay C phải tạo bản quyết định dựa trên báo giá và sự chấp thuận tương ứng, rồi dùng T = 713.400đ hoặc 753.400đ. Không vừa hoàn 291.600đ của A rồi tiếp tục hoàn 187.600đ hoặc 147.600đ như thể đó là các món trả khác nhau.

**Bản quyết định tối thiểu có thể bàn giao để nghiệm thu:**

| Trường | Giá trị của D-RB tại CS04 | Điều kiện phải kiểm chứng |
|---|---|---|
| Phạm vi và phiên bản | O-91, B-1, nguyên nhân lỗi bên bán, R-B phiên bản 1 | B-1 chưa thuộc hồ sơ khác được chấp nhận; bản đơn chưa đổi |
| Căn cứ quyền | Phiên bản gốc của hạng/mã/điểm/phí/quà; bảo lưu nhánh A | Có căn cứ bảo lưu; không dùng hạng hiện tại viết lại tiền |
| Tập giữ và nghĩa vụ | A-1/A-2/C-1/G; T 609.400đ | Tổng hàng 599.400đ + phí 10.000đ khớp T |
| Lệnh quyền | Hoàn 3.240 điểm đổi; đảo 291 điểm tích; lượt mã giữ trạng thái đã dùng; QG-91 bảo lưu | Mỗi điều chỉnh gắn R-B và đối tượng quyền cụ thể |
| Lệnh tiền | Tổng 291.600đ; nguồn 116.640/174.960; trạng thái từng nguồn | Không vượt phần nguồn thực thu ròng; có P trước khi thực hiện |
| Hàng nhận lại | B-1 vào khu kiểm tra, chưa bán được | Không tăng khả dụng chỉ từ kết quả hoàn |
| Truy vết kết quả | Cùng ý định/nội dung trả về cùng R-B; kết quả nguồn gắn lệnh gốc | Gửi lặp không tạo hồ sơ, điểm, quà hay tiền mới |

### 6.6. Vì sao chọn thiết kế này và xử lý nhánh biên thế nào?

1. **Tách quyết định khỏi thực hiện:** T và quyền hoàn được chấp nhận một lần, còn từng nguồn có thể xong khác lúc. Vì vậy CS05 không bị hiểu là hồ sơ đã hoàn đủ, cũng không mất dấu 174.960đ còn chờ.
2. **Giữ phân bổ từng đơn vị và từng lớp:** B-1 có 291.600đ tiền đã trả cùng 3.240 điểm đã đổi, không phải 400.000đ tiền mặt. Cấu trúc đó giải thích được cả hoàn theo nguồn và hai bút toán điểm khác bản chất.
3. **Lưu mục tiêu lũy kế và phần tăng riêng:** Sau R-A, mục tiêu hoàn là 510.300đ nhưng phần cấp mới chỉ 218.700đ. Việc ghi rõ S/P trước quyết định tránh cộng toàn bộ mục tiêu thêm một lần.
4. **Dùng định danh suất và căn cứ nguyên nhân:** QG-91 đã bảo lưu ở R-B nên không còn nghĩa vụ thu hồi mở ở R-A. Quyết định khác nguyên nhân phải theo nhánh khác, không dựa vào lựa chọn tiện nhất của nhân viên.

**Nhánh ngoại lệ 1 — R-A đến trước kết quả ngân hàng R-B:** thay CS06–CS07 bằng việc nhận R-A khi S = 116.640đ, P = 174.960đ. Sau duyệt R-A, T = 390.700đ nên hạn mức cấp mới bằng 901.000 − 116.640 − 174.960 − 390.700 = **218.700đ**. Sau tạo nghĩa vụ R-A, P tổng = 393.660đ; S + P = 510.300đ. Ngân hàng R-B trả lời sau vẫn cập nhật đúng lệnh 174.960đ, không cấp lại toàn bộ 510.300đ. Hai bản sao yêu cầu trả cùng A-1 chỉ được chấp nhận một lần.

**Nhánh ngoại lệ 2 — thiếu quyền trước chấp nhận:** là ca độc lập thay CS01 trở đi, không nối vào đơn đã giao. Nếu giỏ khác đã chiếm G cuối hoặc một lượng điểm không còn khả dụng, không cam kết O-91 với đủ quà/giảm như cũ. Giải phóng phần giữ tạm thuộc ý định thất bại, không lấy tài nguyên của giao dịch thắng; tính phương án mới và lấy chấp thuận phù hợp trước tạo cam kết. Nếu hết hạn giữ rồi tiền thực nhận muộn và không thể thực hiện đơn, ghi đúng khoản thực thu cùng nghĩa vụ xử lý hoàn riêng; không phục hồi tồn/quyền bằng cách giành lại phần đã cấp đơn khác.

### 6.7. Bộ Given–When–Then cho sản phẩm mẫu

| Mã | Given — đầu vào đã biết | When — sự kiện | Then — kết quả phải quan sát |
|---|---|---|---|
| GWT01 | Giỏ O-91 đủ điều kiện, tài nguyên còn đủ; I-91 chưa có quyết định | Chấp nhận I-91 rồi gửi lại cùng nội dung | Chỉ một D-91; giữ đúng A:2/B:1/C:1/G:1, 9.900 điểm và 1 lượt; không nhân đôi giữ |
| GWT02 | CS01 đã giữ, ngân hàng chưa được xác nhận thực thu | Người dùng chỉ xem màn hình “đang thanh toán” | Không ghi C đủ 901.000đ hoặc cộng điểm tích; giữ và thực thu là hai trạng thái |
| GWT03 | Đủ dữ kiện CS03, B-1 chưa bị trả; nguyên nhân lỗi bên bán | Chấp nhận R-B phiên bản hợp lệ | T 609.400đ, tiền hoàn 291.600đ tách nguồn; +3.240/−291 điểm; QG-91 bảo lưu một lần |
| GWT04 | CS05 có S 116.640đ và P 174.960đ | Gửi lại R-B, hoặc nhân viên khác nhận bản sao B-1 | Không thêm lượng trả, bút toán điểm hoặc khoản hoàn; hiển thị hồ sơ hiện có/xung đột |
| GWT05 | CS05, R-A nhận trả A-1 hợp lệ và độc lập với B-1 | Chấp nhận R-A | Cấp mới 218.700đ; P tổng 393.660đ nếu chưa thực hiện R-A; không cấp thêm 510.300đ |
| GWT06 | Lệnh ngân hàng R-B 174.960đ đang chờ | Thành công của cùng lệnh đến hai lần | P giảm và S tăng 174.960đ đúng một lần; T, điểm và quyền quà không đổi |
| GWT07 | Báo giá nhánh C chưa có chấp thuận giữ G, hoặc phiên bản đã lỗi thời | Người xử lý định thực hiện tiền theo báo giá đó | Không tự khấu trừ 40.000đ; lấy quyết định phù hợp/báo giá mới trước chấp nhận |
| GWT08 | B-1 đã nhận về khu kiểm tra, tiền hoàn đã xong | Kho chưa có kết luận cho bán lại | B-1 chưa tăng khả dụng; trạng thái hoàn tiền không được thay thế kết quả kiểm tra hàng |

## 7. Xử lý từng quyền theo đúng vòng đời

### 7.1. Mã giảm: tiền giảm, lượt dùng và tư cách hưởng là ba việc

Mã mất điều kiện trên phần giữ không có nghĩa tự khôi phục lượt để dùng lại. Ngược lại, một lượt giữ được giải phóng ở đơn chưa thực hiện không bảo đảm giỏ hiện tại còn đủ điều kiện áp mã. Cần ghi riêng:

- Phần tiền giảm hiện còn được hưởng trên hàng giữ.
- Lượt mã đang giữ, đã tiêu hoặc được khôi phục theo chính sách.
- Chủ thể còn tư cách nhận quyền như khách mới hay không.

Trong O-91, trả một phần không khôi phục lượt. Dù nhánh B không còn tiền giảm M110 trên hàng giữ, lịch sử một lần mua đã thực hiện vẫn tồn tại. Không đặt lại tư cách khách mới chỉ vì số tiền giảm hiện bằng 0.

### 7.2. Điểm đổi: hoàn đúng lượng, đúng nguồn gốc, đúng hạn

Điểm đã đổi phải có phân bổ theo đơn vị; số lượng hoàn không được tính lại bằng tỷ giá đổi điểm hiện tại. B-1 đã dùng 3.240 điểm thì hoàn quyền 3.240 điểm theo chính sách gốc, không lấy 291.600đ chia tỷ giá điểm rồi sinh 29.160 điểm.

Nếu điểm xuất phát từ nhiều lô có hạn khác nhau, hồ sơ cần xác định lượng hoàn theo từng lô. Chính sách ví dụ có thể cấp lô hoàn với thời gian bảo vệ riêng; đó là điều kiện cần mô tả, không mặc định mọi hệ thống đều gia hạn. Nếu lô hết hạn và không được gia hạn, báo rõ phần không trở lại khả dụng, tách khỏi số lượng đã được xử lý về mặt sổ.

Điểm đang giữ nhưng chưa trừ dùng thao tác giải phóng, không ghi thêm điểm hoàn. Giải phóng 3.240 rồi cộng hoàn tiếp 3.240 cho cùng lượng sẽ làm điểm tăng sai 3.240.

### 7.3. Điểm tích: chưa khả dụng khác với đã được tiêu

| Trạng thái điểm tích | Cách điều chỉnh cần đặc tả | Lỗi phải tránh |
|---|---|---|
| Chưa tạo | Giảm hoặc loại nghĩa vụ sẽ cộng trong tương lai | Tạo bút toán trừ vào ví dù chưa cộng |
| Đang chờ | Hủy/giảm phần chờ và lưu nguyên nhân | Vừa hủy chờ vừa trừ điểm khả dụng |
| Đã khả dụng | Ghi đảo điểm theo cơ sở mục tiêu của giao dịch | Chỉ hoàn tiền và để nguyên toàn bộ điểm tích |
| Đã dùng ở giao dịch khác | Áp chính sách số dư âm, nghĩa vụ điểm hoặc ngoại lệ được duyệt | Tự hủy đơn khác hoặc giảm tiền hoàn bắt buộc |

Thiếu điểm khả dụng không tự cho phép quy đổi thiếu điểm thành tiền trừ khỏi khoản hoàn. Cần chính sách xử lý thiếu điểm riêng. Ví dụ nếu chỉ còn 189 điểm và phải thu hồi 291 mà không có điểm đổi được hoàn khả dụng, có thể có nghĩa vụ 102 điểm theo chính sách đã chốt; không tự thu 1.020đ chỉ vì từng có tỷ giá đổi 10đ/điểm.

### 7.4. Số dư và ngân hàng: hoàn nguồn đã trả, không hoàn khoản giảm

Số dư mua hàng là nguồn đã thanh toán trong ví dụ, nên phần đã dùng có thể cần hoàn lại. Mã và điểm đổi là khoản giảm, nên không cùng được cộng vào tiền hoàn qua số dư/ngân hàng. Cần xác định cho từng nguồn: đã giữ, thực thu, đã hoàn, đang hoàn và hạn mức còn lại.

Nếu kênh ngân hàng chưa xác nhận, không đánh dấu toàn bộ hồ sơ “đã hoàn” chỉ vì số dư đã ghi có thành công. Khách cần thấy đúng phần đã nhận và phần còn chờ, còn đối soát cần có định danh của từng nghĩa vụ nguồn.

### 7.5. Phí và quà: xét kết quả thực hiện, không chỉ xét ngưỡng mới

Phí giao có thể đã phát sinh trên chuyến đã giao; hủy phần chưa giao không tự hoàn toàn bộ phí cũ. Cũng không lấy giá vận chuyển hiện tại để viết lại phí gốc nếu chính sách không cho phép. Khi tách kiện do bên bán, quyền hỗ trợ một đơn không được tự biến thành nhiều lượt hoặc mất quyền chỉ vì cách chia kiện nội bộ.

Quà đã giao không thể được “xóa tồn” như quà mới giữ. Nếu nhận lại, vào trạng thái nhận trả/kiểm tra; nếu bảo lưu, giải quyết quyền theo ngoại lệ; nếu có khoản giữ quà, phải lưu căn cứ, người đồng ý và suất đã được giải quyết. Quà 0đ không sinh thêm tiền hoàn chỉ vì đã thu hồi hiện vật.

## 8. Hủy trước thu tiền, COD và các khoản hoàn đang chờ

### 8.1. Hủy một phần đơn COD chưa thu: thay số cần thu, không tạo hoàn giả

Ví dụ độc lập O-COD có D 600.000đ và E 400.000đ. Giảm hạng 10% cho cả hai, còn 900.000đ. Mã giảm 90.000đ với ngưỡng 900.000đ trên tiền sau hạng; sau mã D 486.000đ, E 324.000đ. Khách đổi 8.100 điểm thành 81.000đ giảm: D dùng 4.860 điểm, E dùng 3.240 điểm. Tiền hàng còn D 437.400đ, E 291.600đ, tổng 729.000đ. Phí gốc 30.000đ được hỗ trợ toàn bộ khi nền sau mã đạt 800.000đ. COD cần thu 729.000đ, chưa thu khoản nào.

Khách yêu cầu hủy E trước lấy hàng, chấp thuận xét lại quyền. D sau hạng còn 540.000đ nên mã mất ngưỡng; giữ nguyên 4.860 điểm gắn với D, giảm 48.600đ; tiền D mới 491.400đ. Nền 540.000đ không đủ hỗ trợ giao, phí khách chịu 30.000đ. COD mới **521.400đ**.

| Đối tượng | Điều chỉnh đúng |
|---|---|
| Tiền cần thu | Từ 729.000 xuống 521.400; giảm 207.600 |
| Tiền hoàn | 0 vì chưa thực thu |
| Điểm đổi | Giải phóng 3.240 điểm còn giữ của E, không cộng hoàn thêm |
| Điểm tích | Chưa cộng; tính nghĩa vụ tương lai theo D và chính sách mới |
| Tồn E | Giải phóng đúng một đơn vị chưa lấy đang giữ cho đơn |
| Lượt mã | Chính sách riêng ví dụ giữ lượt đến thu COD; nay mã không còn áp, giải phóng giữ lượt, không khẳng định giỏ mới đủ điều kiện dùng lại |

Mốc lượt mã của ví dụ COD này được khai báo riêng, không lấy thay mốc đã tiêu lượt ở O-91 đã giao và thu đủ. Nếu E đã được chuyển cho đơn vị giao, không ghi tăng tồn khả dụng ngay; cần luồng dừng giao hoặc nhận hàng về phù hợp.

### 8.2. Đã thu một phần thì hoàn theo tiền đang thực giữ

Giả sử một giao dịch độc lập có nghĩa vụ mới 600.000đ. Nếu mới thực thu 400.000đ, kết quả là còn cần thu 200.000đ, không phải hoàn theo chênh tổng đơn cũ. Nếu đã thực thu 700.000đ và chưa hoàn, có thể có quyền hoàn 100.000đ. Nếu 100.000đ đó đã có lệnh đang xử lý, lần bấm lại không tạo thêm lệnh 100.000đ thứ hai.

Với các giả định không có khoản tranh chấp khác, có thể dùng sổ đối chiếu:

```text
C = tiền thực thu đã xác nhận, kể cả khoản thu bổ sung hợp lệ
S = tiền hoàn thành công đã xác nhận
P = tiền đang có nghĩa vụ hoàn chưa có kết quả cuối
T = nghĩa vụ tiền mới đã được chấp nhận

Phần còn có thể cấp cho nghĩa vụ hoàn mới = max(0, C − S − P − T)
Khoản còn cần xử lý thu                  = max(0, T − (C − S))
```

Không dùng công thức thứ hai để tự tạo khoản thu khi P vẫn đang chờ hoặc có quyết định trước cần sửa. Nếu T thay đổi trong lúc hoàn chưa rõ kết quả, phải xử lý xung đột quyết định và khả năng điều chỉnh lệnh cũ, không tạo vòng vừa hoàn vừa thu không giải thích được.

### 8.3. Một nguồn đã hoàn, nguồn khác còn chờ

Trong nhánh A của O-91, số dư hoàn thành 116.640đ, ngân hàng 174.960đ đang xử lý. Hồ sơ có S = 116.640, P = 174.960, T = 609.400; C − S − P − T = 0. Không còn hạn mức để tạo thêm khoản hoàn B-1. Khi ngân hàng xác nhận thành công, chuyển cùng 174.960đ từ P sang S một lần, không ghi thêm quyền hoàn.

Thông báo “thất bại” có tính chất tạm thời hoặc chưa rõ trạng thái không đủ để giải phóng P. Phải xác định kết quả cuối của đúng giao dịch trước khi chọn lệnh thực hiện lại. Kết quả đến muộn phải gắn vào lệnh gốc, không xử lý như khách vừa yêu cầu trả thêm một món.

## 9. Nhiều lần trả, yêu cầu lặp và cạnh tranh quyền

### 9.1. Trả nối tiếp trên nhánh bảo lưu: tính chênh, không làm lại từ đầu

Tiếp nối riêng **nhánh A** của O-91, sau khi B-1 đã được hoàn đủ, khách trả thêm A-1 do lỗi bên bán, cũng được bảo lưu quyền còn lại. A-1 được hoàn 218.700đ, trong đó số dư 87.480đ và ngân hàng 131.220đ. Hoàn 2.430 điểm đổi và thu hồi 218 điểm tích. Không thu lại tiền giữ G, không trả lại lượt M110.

| Chỉ tiêu | Sau trả B-1 | Tăng/giảm do trả A-1 | Sau cả hai lần |
|---|---:|---:|---:|
| Hoàn tiền lũy kế | 291.600 | +218.700 | 510.300 |
| Hoàn số dư lũy kế | 116.640 | +87.480 | 204.120 |
| Hoàn ngân hàng lũy kế | 174.960 | +131.220 | 306.180 |
| Điểm đổi đã hoàn | 3.240 | +2.430 | 5.670 |
| Điểm tích bị thu hồi | 291 | +218 | 509 |
| Nghĩa vụ tiền còn lại | 609.400 | −218.700 | 390.700 |
| Điểm khả dụng theo sổ ví dụ | 3.138 | +2.430 −218 | 5.350 |

Khách còn A-2 và C-1: 218.700 + 162.000 + 10.000 phí = 390.700đ. Điểm đổi còn gắn với hàng giữ là 2.430 + 1.800 = 4.230; 5.670 đã hoàn + 4.230 còn dùng = 9.900. Điểm tích mục tiêu còn 218 + 162 = 380; 509 thu hồi + 380 giữ = 889. Các phương trình này kiểm tra độc lập với tình trạng hàng trả có bán lại được hay không.

Nếu A-1 được chấp nhận trong khi hoàn B còn chờ, T có thể giảm tiếp nhưng P của B vẫn chiếm hạn mức. Quyền hoàn tăng thêm đúng 218.700đ, không phải 510.300đ mới cộng ngoài P cũ. Phải giữ rõ số lũy kế mục tiêu và phần tăng của từng quyết định.

### 9.2. Cùng yêu cầu gửi lại và yêu cầu mới không phải một

Một hồ sơ R-B nhận cùng mã thao tác phải trả kết quả hoặc trạng thái hiện tại của chính hồ sơ đó. Không thêm số lượng trả, suất quà, bút toán điểm hoặc nghĩa vụ tiền. Nếu khách sửa số lượng hoặc đổi cách giữ quà, đó là thay đổi nội dung cần phiên bản mới hoặc yêu cầu mới theo quy ước, không được lặng lẽ ghi vào kết quả cũ.

Hai nhân viên đồng thời nhận trả B-1 cùng một lần không được tạo hai hồ sơ đều chiếm một B-1. Tại điểm chấp nhận cần kiểm tra lượng đã chấp nhận và lượng đang mở; một quyết định thắng, quyết định còn lại phải nhận trạng thái xung đột hoặc liên kết vào hồ sơ hiện có.

### 9.3. Lượt cuối và món cuối cũng phải được xét trước khi khôi phục quyền

Sau khi hủy, một lượt ưu đãi hoặc đơn vị tồn được giải phóng có thể được giao dịch khác cam kết ngay. Nếu đơn cũ nhận tiền muộn, không tự phục hồi quyền cũ bằng cách lấy lại lượt hoặc hàng của đơn mới. Cần đánh giá có thể thực hiện theo cam kết nào, và có quyết định xử lý tiền đến muộn riêng nếu không còn hàng/quyền.

Một khoản tiền đến muộn không phải lý do đảo lại việc giải phóng đã hoàn tất. Nếu chỉ nhận lại thông báo thu gốc đã biết thì không tạo khoản thu thứ hai. Nếu thật sự phát sinh một giao dịch thu bổ sung khác, phải ghi nhận khoản thực thu đó đúng nguồn trước khi xác định nghĩa vụ hoàn thêm.

### 9.4. Không hoàn lại tồn trước khi có sự kiện phù hợp

- Hủy hàng đang giữ, chưa lấy: giảm lượng giữ đúng số lượng được chấp nhận.
- Hàng đã lấy hoặc đang giao: ghi nghĩa vụ xử lý logistics; không tăng ngay khả dụng.
- Hàng đã nhận trả nhưng chờ kiểm tra: vào khu kiểm tra hoặc trạng thái chưa bán được.
- Quà được bảo lưu ở khách: không có một quà nhập kho; chỉ đóng quyền thu hồi.

Thực hiện lại cùng sự kiện trả kho phải không làm tăng tồn lần hai. Một đơn vị B-1 không thể vừa đang kiểm tra vừa tăng tồn bán được ở hai kho khác nhau.

## 10. Dữ liệu và đầu ra cần giữ để giải thích được quyết định

Không cần yêu cầu lưu mọi dữ liệu khách hàng. Chỉ giữ căn cứ đủ xác định quyền và đối chiếu giao dịch, với mức truy cập phù hợp cho người xử lý.

| Nhóm dữ liệu | Nội dung cần giữ | Câu hỏi mà dữ liệu phải trả lời |
|---|---|---|
| Yêu cầu | Mã hồ sơ, ý định, phiên bản, đơn vị hàng, nguyên nhân, thời điểm nhận | Đây là yêu cầu mới hay lần gửi lại? |
| Bản gốc | Phiên bản giá/chương trình/hạng, nền ngưỡng, từng lớp giảm | Khách từng được cam kết gì? |
| Phân bổ | Giá trị trên từng đơn vị, điểm đổi theo lô, phần dư làm tròn | Hoàn đúng một trong hai A thì lấy số nào? |
| Quyết định | Tập giữ, quyền bảo lưu/mất/đổi, căn cứ ngoại lệ, chấp thuận | Vì sao cùng B nhưng hai hồ sơ có tiền hoàn khác? |
| Điểm | Điểm chờ/khả dụng/đã tiêu, bút toán hoàn đổi và đảo tích | Điểm tăng do trả quyền hay do tích mới? |
| Lượt/quà | Mã lượt, suất, phần đã thực hiện, quyết định đã giải quyết | Có phục hồi hoặc thu hồi hai lần không? |
| Tiền | Nghĩa vụ mới, từng nguồn thực thu, đã hoàn, đang xử lý | Khách đã nhận phần nào, còn chờ phần nào? |
| Hàng | Lượng hủy được, đang giữ, giao, nhận trả, kiểm tra | Có thể bán lại lượng nào ở đâu? |
| Kết quả muộn | Định danh giao dịch và quan hệ với quyết định gốc | Đây là kết quả cũ hay phát sinh mới? |

### 10.1. Báo giá trước chấp thuận cần cho thấy điều gì?

Một báo giá ngắn vẫn phải giải thích được: hàng giữ và bỏ; tiền gốc của lượng bỏ; phần ưu đãi trên hàng giữ bị thay đổi; phí/quà nếu có; tiền hoàn hoặc còn cần thu; điểm và nguồn tiền sẽ điều chỉnh. Không gộp tất cả thành “phí xử lý 144.000đ” nếu thực chất là mất mã 74.000đ, mất hỗ trợ giao 30.000đ và giữ quà 40.000đ.

Báo giá cần phiên bản và điều kiện hết hiệu lực. “Dự kiến hoàn 147.600đ nếu giữ G” không được hiển thị như “đã hoàn 147.600đ” khi khách chưa chọn phương án và ngân hàng chưa có kết quả.

### 10.2. Đối soát cần kiểm cả giá trị và quyền

Một hồ sơ có tiền hoàn khớp tổng vẫn có thể sai vì hoàn thừa điểm, khôi phục lượt khách mới hoặc tăng tồn quà hai lần. Kiểm tra tối thiểu theo các đẳng thức nghiệp vụ của trường hợp:

- Giá trị giảm gốc được phân bổ hết trên đúng tập, không âm và không vượt nền.
- Điểm đổi đã hoàn + còn dùng + phần được xử lý theo chính sách hết hạn khớp lượng đã tiêu, không ghi hai lần.
- Điểm tích mục tiêu + phần đã đảo khớp nghĩa vụ tích đã ghi theo chính sách, có ngoại lệ được giải thích.
- Thực thu − đã hoàn − đang hoàn khớp phần nghĩa vụ và quyền hoàn còn mở; mỗi nguồn có hạn mức riêng.
- Một suất quà có một kết quả xử lý có hiệu lực; vật lý và tiền không thay nhau làm bằng chứng.
- Lượng hàng đã chấp nhận hủy/trả không vượt lượng đủ điều kiện của từng đơn vị và trạng thái.

## 11. Ma trận tình huống nghiệm thu trọng tâm

Dữ kiện O-91 được dùng khi có nêu rõ; các nhánh A/B/C là độc lập, trừ trường hợp ghi tiếp nối.

| Mã | Tình huống | Kết quả cần quan sát |
|---|---|---|
| AC01 | Trả B-1 theo nhánh A | Hoàn 291.600đ; giữ nguyên phân bổ A/C; không thu phí/quà thêm |
| AC02 | Dùng giá niêm yết B thay giá phân bổ | Không chấp nhận đề xuất hoàn 400.000đ; chỉ ra 291.600đ tiền thực trả |
| AC03 | Nhánh A, điểm tích B còn chờ | Hủy 291 điểm chờ; hoàn 3.240 điểm đổi; không trừ 291 ở khả dụng |
| AC04 | Nhánh A, điểm tích đã khả dụng, ví còn 189 điểm | Ghi riêng +3.240 và −291; số dư theo giả định 3.138 |
| AC05 | Nhánh B, khách trả G đã được nhận chấp nhận | Nghĩa vụ 713.400đ; hoàn 187.600đ; G không có tiền hoàn riêng |
| AC06 | Nhánh C, khoản giữ G được chấp thuận hợp lệ | Nghĩa vụ 753.400đ; hoàn 147.600đ; suất G đóng đúng một lần |
| AC07 | Nhánh C nhưng chưa có chấp thuận | Chưa thực hiện khoản giữ G; trạng thái chờ phương án, không tự khấu trừ |
| AC08 | Nhánh B xét lại điểm tích của hàng giữ | Mục tiêu 672; điều chỉnh ròng −217, không chỉ trừ −291 |
| AC09 | Hạng hiện tại đã xuống Bạc sau giao O-91 | Dùng căn cứ Vàng của đơn; không tự đổi giá lịch sử |
| AC10 | M110 mất tiền giảm trên hàng giữ sau trả một phần | Tiền giảm và lượt mã được xử lý riêng; lượt không tự được khôi phục |
| AC11 | Trả một phần đơn của khách mới | Không xóa lịch sử mua hoặc cấp lại tư cách mới chỉ vì đã hoàn tiền |
| AC12 | Cùng R-B gửi lại sau chấp nhận | Cùng hồ sơ/kết quả; không thêm lượng trả, điểm hay tiền hoàn |
| AC13 | Hai nhân viên cùng nhận trả B-1 | Chỉ một quyền xử lý được chấp nhận; không hai hồ sơ cùng chiếm B-1 |
| AC14 | Số dư đã hoàn, ngân hàng đang chờ ở nhánh A | S 116.640 và P 174.960 được thấy riêng; không tạo hoàn B lần hai |
| AC15 | Kết quả ngân hàng thành công đến hai lần | Chỉ chuyển cùng 174.960 từ chờ sang thành công một lần |
| AC16 | Tiếp nhánh A: trả thêm A-1 | Tăng hoàn 218.700; tổng 510.300; không thu lại quà/mất lại ưu đãi cũ |
| AC17 | A-1 được chấp nhận khi khoản hoàn B còn chờ | Quyền hoàn tăng thêm đúng 218.700, không thêm toàn bộ 510.300 ngoài P |
| AC18 | B nhận về kho nhưng chưa kiểm tra | Ghi nhận trả/kiểm tra; không tăng tồn bán được tự động |
| AC19 | O-COD hủy E trước thu tiền | COD thành 521.400; hoàn tiền 0; giải phóng 3.240 điểm đang giữ đúng một lần |
| AC20 | Hủy xong, lượt và hàng cuối đã cấp đơn khác, tiền cũ đến muộn | Không lấy lại hàng/quyền; ghi tiền thực thu và xử lý nhánh tiền muộn có căn cứ |
| AC21 | Lô điểm hoàn đã hết hạn theo chính sách không gia hạn | Tách lượng xử lý khỏi lượng khả dụng; không tự gia hạn hoặc đổi thành tiền |
| AC22 | Điểm tích đã tiêu, thiếu số dư để thu hồi | Theo chính sách nghĩa vụ điểm/ngoại lệ; không tự hủy đơn khác hoặc trừ tiền hoàn |
| AC23 | Báo giá cũ gặp hồ sơ trả khác vừa được chấp nhận | Phát hiện phiên bản thay đổi, tính lại và yêu cầu chấp thuận nếu cần |
| AC24 | Nghĩa vụ mới cao hơn tiền thực giữ | Thể hiện khoản còn cần thu, chờ quyền thực hiện; không ghi “hoàn âm thành công” hoặc tự thu thêm |

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả nghiệp vụ | Cách mô tả đúng hơn |
|---|---|---|
| Hoàn theo giá niêm yết | Trả cả khoản khách chưa từng trả | Dùng phân bổ tiền và nguồn gốc từng lớp trên đúng đơn vị |
| Mọi nguyên nhân đều mất ưu đãi như nhau | Lỗi bên bán làm khách chịu khoản không được thỏa thuận | Phân nhánh nguyên nhân và chính sách bảo lưu/xét lại có căn cứ |
| Tính lại theo chương trình hôm nay | Viết lại cam kết cũ, không đối chiếu được | Dùng phiên bản gốc và quy tắc thay đổi đã chấp thuận |
| Mã, điểm và số dư đều là “tiền giảm” | Hoàn tiền mặt thay điểm hoặc bỏ hoàn nguồn số dư | Tách khoản giảm, quyền điểm và nguồn trả |
| Hoàn điểm đổi nhưng quên thu hồi điểm tích | Khách giữ điểm phát sinh từ phần đã hoàn | Tính nghĩa vụ điểm tích mục tiêu riêng, xét trạng thái chờ/khả dụng |
| Trừ điểm tích trên dòng bỏ mà không xét lại hàng giữ | Sai khi mất mã làm nền tích của hàng giữ tăng | So sánh mục tiêu mới toàn phần với các bút toán đã ghi |
| Điểm thiếu thì tự trừ tiền hoàn | Thu giá trị không có căn cứ từ một nghĩa vụ khác | Dùng chính sách nợ điểm hoặc ngoại lệ, không tự đổi sang tiền |
| Giải phóng giữ rồi cộng hoàn cùng điểm | Tăng quyền gấp đôi | Chọn theo trạng thái: giải phóng nếu chưa tiêu, hoàn nếu đã tiêu |
| Mất mã đồng nghĩa trả lại lượt | Tái dùng quyền một lần hoặc khôi phục khách mới sai | Tách tiền giảm, lượt và tư cách chủ thể |
| Xóa quà đã giao như xóa dòng giỏ | Tồn ảo hoặc thiếu nghĩa vụ hiện vật | Theo dõi suất và hiện vật qua bảo lưu/nhận trả/giữ có quyết định |
| Lấy giá tham khảo quà làm khấu trừ mặc định | Thu khoản khách chưa chấp thuận | Chỉ dùng phương án có căn cứ, giá trị và sự chấp thuận phù hợp |
| Tiền hoàn chờ không chiếm hạn mức | Bấm lại gây hoàn vượt thực thu | Giữ P đến khi xác định kết quả cuối của lệnh gốc |
| Trả nối tiếp đều tính từ toàn bộ đơn rồi cộng kết quả | Cộng trùng quyền hoàn và thu hồi quà nhiều lần | Tính mục tiêu lũy kế và cấp phần tăng của từng quyết định |
| Nhận hàng trả là xong cả tiền/quyền/tồn | Tồn bán được sai, tiền báo thành công sớm | Lưu trạng thái thực hiện từng sổ và đối soát phần còn mở |

## Bài thực hành

Các bài sau độc lập với nhau. Đọc đủ chính sách giả định của từng bài; không lấy số điểm, ngưỡng hoặc trạng thái ở O-91 thay cho dữ kiện bài tập.

### Bài 1. Lập bản đồ quyền cho một lần hủy chưa thu tiền

Một đơn chưa giao có X giá 400.000đ và Y giá 200.000đ. Không có giảm hạng. Mã M60 giảm 60.000đ nếu tiền hàng trước mã đạt 600.000đ, phân bổ X 40.000đ và Y 20.000đ. Sau mã, khách đổi 5.400 điểm, mỗi điểm tạo 10đ giảm; phân bổ X 3.600 điểm và Y 1.800 điểm. Phí gốc 30.000đ, được hỗ trợ toàn bộ nếu tiền hàng sau mã đạt 500.000đ. Chưa thu tiền; COD ban đầu là 486.000đ. Điểm và lượt mã đang giữ, chưa tiêu; chưa tích điểm. Tồn X, Y đã giữ nhưng chưa lấy.

Khách hủy Y, chấp nhận xét lại mã và phí. Điểm của X giữ nguyên lượng 3.600. Chính sách giải phóng giữ lượt nếu không còn áp mã trước thu COD. Không có quà.

Yêu cầu:

1. Xác định nghĩa vụ hàng và phí mới, COD cần thu, số tiền hoàn.
2. Nêu lượng điểm cần giải phóng, lượng còn giữ và việc cần làm với lượt mã.
3. Nêu tác động tồn và trạng thái điểm tích.
4. Giải thích vì sao không lấy tiền thực trả của Y ở đơn gốc làm một lệnh hoàn.

<details>
<summary>Đáp án đối chiếu Bài 1</summary>

1. X còn 400.000đ trước mã, không đạt ngưỡng 600.000đ, nên không còn giảm M60. Điểm X giảm 36.000đ, hàng mới 364.000đ. Nền sau mã 400.000đ thấp hơn 500.000đ, khách chịu phí 30.000đ. COD mới 394.000đ. Chưa thực thu nên tiền hoàn bằng 0; số cần thu giảm từ 486.000 xuống 394.000, tức giảm 92.000đ.
2. Giải phóng 1.800 điểm đang giữ của Y một lần; còn giữ 3.600 điểm của X. Không ghi thêm một bút toán hoàn 1.800. Giải phóng giữ lượt M60 theo chính sách đề; việc mã còn hạn hoặc giỏ khác đủ điều kiện dùng lại phải kiểm tra ở giao dịch sau.
3. Giải phóng một Y đang giữ, X vẫn giữ. Vì chưa có điểm tích, không trừ điểm khả dụng; chỉ cập nhật cơ sở dự kiến tích trong tương lai nếu chương trình có quy định.
4. Tiền Y sau mã và điểm ở sổ gốc là 162.000đ, nhưng chưa từng thu. Hủy Y còn làm mất 40.000đ mã trên X và 30.000đ hỗ trợ phí; chênh nghĩa vụ là 162.000 − 40.000 − 30.000 = 92.000đ. Đây là giảm COD, không phải trả lại tiền đã thu.

</details>

### Bài 2. Trả một đơn vị, hoàn điểm và đảo điểm tích

Một đơn đã giao và thu đủ có P-1 và P-2, mỗi đơn vị sau giảm hạng là 300.000đ; Q-1 sau giảm hạng là 400.000đ. Mã giảm 100.000đ được phân bổ P-1 30.000đ, P-2 30.000đ, Q-1 40.000đ. Khách đổi 9.000 điểm, mỗi điểm tạo 10đ giảm, phân bổ P-1 2.700, P-2 2.700, Q-1 3.600 điểm. Khách trả phí giao 20.000đ. Tiền sau tất cả giảm được trả bằng số dư 25% và ngân hàng 75% trên từng nghĩa vụ.

Điểm tích là phần nguyên tiền hàng thực trả từng đơn vị chia 1.000, không tính phí. Toàn bộ điểm tích đã khả dụng. Trước đơn có 12.000 điểm; sau dùng và tích điểm của đơn, khách dùng tiếp 3.500 điểm trong một giao dịch độc lập. Q-1 bị lỗi, chính sách bảo lưu mọi ưu đãi của P và phí, hoàn điểm đổi theo đúng phân bổ; lô hoàn còn hiệu lực. Không có quà. Chưa có hồ sơ trả nào khác.

Yêu cầu:

1. Tính tiền hàng từng đơn vị, thực thu cả đơn và điểm tích đã cộng.
2. Tính tiền hoàn Q-1 theo nguồn, điểm đổi hoàn và điểm tích thu hồi.
3. Tính điểm khả dụng trước và sau trả, tách hai bút toán của lần trả.
4. Đối chiếu nghĩa vụ còn lại và chỉ ra lỗi của đề xuất “hoàn Q 400.000đ rồi hoàn thêm 3.600 điểm”.

<details>
<summary>Đáp án đối chiếu Bài 2</summary>

1. Sau mã: P-1 270.000đ, P-2 270.000đ, Q-1 360.000đ. Sau điểm: P-1 243.000đ, P-2 243.000đ, Q-1 324.000đ. Tiền hàng 810.000đ, cộng phí 20.000đ thành thực thu 830.000đ. Điểm tích là 243 + 243 + 324 = 810.
2. Hoàn Q-1 324.000đ: số dư 81.000đ và ngân hàng 243.000đ. Hoàn 3.600 điểm đổi; thu hồi 324 điểm tích. Không hoàn phí vì đề bảo lưu và không có căn cứ hoàn phí của chuyến đã thực hiện.
3. Trước trả: 12.000 − 9.000 + 810 − 3.500 = 310 điểm. Bút toán hoàn điểm đổi +3.600, bút toán đảo điểm tích −324. Sau trả 310 + 3.600 − 324 = 3.586 điểm. Không đảo giao dịch 3.500 độc lập.
4. Nghĩa vụ còn lại 243.000 + 243.000 + 20.000 = 506.000đ; 830.000 − 324.000 = 506.000. Giá 400.000đ là giá sau hạng trước mã và điểm, không phải số khách trả cho Q. Hoàn 400.000đ qua nguồn tiền sẽ trả thừa 76.000đ; hoàn điểm đổi vẫn là quyền riêng phải xử lý đúng, không làm khoản hoàn tiền sai trở thành đúng.

</details>

### Bài 3. Hai nhân viên, một suất quà và khoản hoàn ngân hàng chưa có kết quả

Đơn độc lập O-R có tổng thực thu 1.000.000đ: số dư 400.000đ, ngân hàng 600.000đ. Quà G giá 0đ đã giao. Không có điểm và không có mã. Một hồ sơ R1 nhận trả phần hàng có tiền gốc thực trả 300.000đ. Theo phương án được chấp thuận, khách giữ G với khoản xử lý 50.000đ; không xét thay đổi khác. Tổng nghĩa vụ sau R1 là 750.000đ, quyền hoàn R1 là 250.000đ; suất G đã được ghi giải quyết một lần. Phần nguồn hoàn luôn 40% số dư và 60% ngân hàng. Số dư đã hoàn 100.000đ, ngân hàng 150.000đ đang chờ.

Sau đó có một phần hàng khác, không trùng phần của R1, được duyệt trả với giá trị 200.000đ và không làm thay đổi quyền lợi nào nữa. Hai nhân viên đồng thời gửi chấp nhận R2 và R2-bản-sao cho chính phần hàng này. Một người đề xuất tạo hoàn mới 450.000đ và thu giữ G thêm 50.000đ.

Yêu cầu:

1. Xác định nghĩa vụ mục tiêu sau lần trả thứ hai, quyền hoàn lũy kế và phần quyền hoàn mới cần cấp.
2. Nêu số hoàn mới theo nguồn và tổng S/P trước khi ngân hàng xác nhận.
3. Xử lý R2-bản-sao, khoản giữ G và hai thông báo thành công lặp của ngân hàng.
4. Nêu thông tin cần hiển thị cho khách để không báo “đã hoàn đủ” sớm.

<details>
<summary>Đáp án đối chiếu Bài 3</summary>

1. Nghĩa vụ mới 750.000 − 200.000 = 550.000đ. Quyền hoàn lũy kế 1.000.000 − 550.000 = 450.000đ. R1 đã có 250.000đ nghĩa vụ hoàn gồm 100.000đ xong và 150.000đ chờ, nên phần cấp mới là 200.000đ, không phải 450.000đ ngoài R1.
2. Hoàn mới 80.000đ số dư và 120.000đ ngân hàng. Ngay sau khi chấp nhận nhưng chưa thực hiện R2, S vẫn 100.000đ và tổng nghĩa vụ P gồm 150.000 + 200.000 = 350.000đ. Nếu số dư R2 đã hoàn xong còn ngân hàng R2 chờ, S = 180.000đ, P = 150.000 + 120.000 = 270.000đ. Ở cả hai mốc C − S − P = 550.000đ, khớp nghĩa vụ mới.
3. Chỉ chấp nhận quyền trả phần hàng một lần; R2-bản-sao liên kết vào R2 hoặc bị báo xung đột theo quy ước. Suất G đã giải quyết, khoản 50.000đ nằm trong nghĩa vụ đang giữ nên không thu lại. Ngân hàng thành công cho R1 hoặc R2 đều cập nhật đúng lệnh nguồn, một lần cho mỗi định danh; hai thông báo trùng không tăng tổng hoàn. Sau tất cả thành công, hoàn số dư lũy kế 180.000đ, ngân hàng 270.000đ, tổng 450.000đ.
4. Hiển thị quyền hoàn được duyệt lũy kế, phần mới của R2, số dư đã nhận và từng khoản ngân hàng còn chờ. Nêu G đã giải quyết theo R1. Không dùng một nhãn “hoàn thành” cho cả hồ sơ khi còn khoản chưa có kết quả cuối, và không mô tả 450.000đ là khoản mới sắp trả thêm.

</details>

### Bài 4. Thiết kế hai hồ sơ khác nhau khi hoàn nhiều nguồn đang chờ

Đơn độc lập O-S có U-1/U-2 mỗi đơn vị giá 250.000đ và V-1 giá 500.000đ, không giảm hạng. Mã M100 giảm 100.000đ theo nền trước mã 1.000.000đ; phân bổ U-1/U-2 mỗi đơn vị 25.000đ, V-1 50.000đ. Khách đổi 9.000 điểm tạo 90.000đ giảm, phân bổ U-1/U-2 mỗi đơn vị 2.250 điểm, V-1 4.500 điểm. Phí giao gốc 30.000đ được hỗ trợ 20.000đ; khách trả 10.000đ. Một G giá 0đ đã giao.

Tiền hàng sau mã và điểm cùng phí được thu đủ theo từng nghĩa vụ: số dư 30%, ngân hàng 70%. Điểm tích là phần nguyên tiền hàng sau mọi giảm của từng đơn vị chia 1.000, không tính phí. Trước đơn có 11.000 điểm; sau dùng và tích điểm đơn, khách dùng 2.500 điểm ở giao dịch độc lập. Mọi lô điểm hoàn của bài còn hiệu lực.

V-1 lỗi bên bán, R-V được duyệt bảo lưu ưu đãi U/phí/quà, hoàn điểm đúng phân bổ; điểm tích đã khả dụng. Số dư hoàn R-V đã thành công, ngân hàng đang chờ. Khi ấy khách trả tiếp U-1 vì cùng nguyên nhân, cũng được bảo lưu. Hai nhân viên đồng thời gửi R-U và bản sao cho U-1. Một báo giá khác lại dùng nhánh “khách đổi ý mất mã và giữ G” dù không đúng nguyên nhân.

Yêu cầu:

1. Lập sổ giá từng đơn vị, tổng thực thu và điểm tích; tính số điểm trước lần trả đầu.
2. Tính R-V: T, tiền theo nguồn, hoàn điểm đổi, đảo điểm tích, điểm sau điều chỉnh và S/P tại mốc đã cho.
3. Tính phần hoàn mới của R-U, T mới, S/P sau cấp nghĩa vụ nhưng trước thực hiện R-U; đối chiếu theo từng nguồn và tổng.
4. Viết tối thiểu bốn tiêu chí Given–When–Then cho bản sao R-U, kết quả ngân hàng lặp, suất G, báo giá sai nguyên nhân; nêu trạng thái hàng trả.
5. Tính kết quả cuối sau hoàn đủ hai hồ sơ; chứng minh không hoàn nhầm tiền mã/điểm qua nguồn ngân hàng.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

1. Sau mã U-1/U-2 mỗi đơn vị 225.000đ, V-1 450.000đ. Sau điểm còn U-1/U-2 mỗi đơn vị 202.500đ, V-1 405.000đ. Tổng hàng 810.000đ, phí 10.000đ, thực thu C = 820.000đ: số dư 246.000đ và ngân hàng 574.000đ. Điểm tích bỏ lẻ từng đơn vị: 202 + 202 + 405 = 809 điểm, không phải 810. Trước trả là 11.000 − 9.000 + 809 − 2.500 = 309 điểm.
2. R-V hoàn 405.000đ = 121.500 số dư + 283.500 ngân hàng; T = 415.000đ. Hoàn 4.500 điểm đổi và đảo 405 tích, số điểm thành 309 + 4.500 − 405 = 4.404. Tại mốc đề: S = 121.500đ, P = 283.500đ; 820.000 − 121.500 − 283.500 = 415.000. G được bảo lưu có căn cứ, không sinh khoản giữ quà.
3. U-1 có tiền gốc 202.500đ; đó là phần mới được cấp, chia 60.750 số dư và 141.750 ngân hàng. T giảm còn 212.500đ. Trước thực hiện R-U, S vẫn 121.500đ; P = 283.500 + 202.500 = 486.000đ; C − S − P = 212.500đ. Riêng số dư: C 246.000 − S 121.500 − P 60.750 = 63.750đ; ngân hàng: 574.000 − S 0 − P 425.250 = 148.750đ. Hai phần còn giữ khớp 30%/70% của T.
4. Given U-1 đã được R-U chấp nhận, When bản sao đến, Then chỉ một quyền trả/hoàn và hai bút toán điểm của U-1. Given lệnh ngân hàng R-V còn chờ, When cùng kết quả thành công đến hai lần, Then chỉ chuyển 283.500đ từ P sang S một lần. Given G đã bảo lưu ở R-V, When duyệt R-U, Then không thu giữ G hoặc đòi hiện vật lần nữa. Given nguyên nhân lỗi bên bán và chính sách bảo lưu, When báo giá mất mã/giữ G được đề nghị, Then từ chối áp sai nhánh, giữ đúng căn cứ chứ không chọn phương án có tiền hoàn thấp hơn. V-1/U-1 nhận về khu kiểm tra; chỉ có thể bán lại sau sự kiện kiểm tra phù hợp.
5. Hoàn lũy kế 607.500đ = 182.250 số dư + 425.250 ngân hàng; P = 0 sau tất cả kết quả cuối. 820.000 − 607.500 = 212.500đ = U-2 202.500 + phí 10.000. Hoàn điểm đổi 4.500 + 2.250 = 6.750; còn dùng 2.250, khớp 9.000. Điểm tích đảo 405 + 202 = 607; giữ 202, khớp 809. Điểm khả dụng cuối 309 + 6.750 − 607 = 6.452. Khoản mã 75.000đ và giá trị giảm điểm 67.500đ của hai đơn vị trả không được cộng thêm vào 607.500đ tiền hoàn; quyền hoàn 6.750 điểm được xử lý riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng B-1 nhưng nguyên nhân trả khác có thể dẫn đến tiền hoàn và điểm tích mục tiêu khác?
2. Điểm đổi được hoàn và điểm tích bị thu hồi khác nhau ở căn cứ nào, kể cả khi ví chỉ hiện một thay đổi ròng?
3. Mã không còn tiền giảm trên hàng giữ có đồng nghĩa khách được một lượt mã hoặc tư cách khách mới mới không?
4. Tại sao khoản hoàn ngân hàng chưa có kết quả cuối phải còn nằm trong P khi duyệt lần trả tiếp?
5. Nếu bản báo giá được khách đồng ý nhưng một hồ sơ khác vừa thay đổi lượng còn trả được, có thể thực hiện theo số cũ không?
6. Nhận lại quà 0đ, bảo lưu quà và giữ quà có khoản điều chỉnh khác nhau ra sao về tiền và tồn?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Nguyên nhân chọn bộ chính sách bảo lưu hay xét lại có căn cứ. Trong O-91, lỗi bên bán giữ phân bổ phần còn lại, còn đổi ý theo thỏa thuận có thể mất mã/phí hỗ trợ. Nền tiền hàng giữ thay đổi nên điểm tích mục tiêu cũng có thể đổi; không chọn nhánh chỉ theo lợi ích tiền.
2. Điểm đổi hoàn quyền đã tiêu gắn với đơn vị và lô; đảo tích thu hồi quyền sinh từ phần mua không còn đủ điều kiện. Hai bút toán có nguồn, hạn dùng và giới hạn riêng, nên ròng đúng vẫn chưa đủ nếu mất dấu từng loại.
3. Không. Tiền giảm, vòng đời lượt và lịch sử của chủ thể là ba đối tượng khác nhau. Trả một phần O-91 không xóa lần mua đã thực hiện; chỉ khôi phục lượt khi chính sách quy định rõ và điều kiện thực hiện được thỏa mãn.
4. P đã chiếm một phần quyền hoàn và thực thu ròng. Bỏ P sẽ làm lần trả sau xin lại phần tiền đã gửi thực hiện; kết quả muộn có thể khiến khách được hoàn vượt mục tiêu. Kết quả cuối cập nhật cùng lệnh, không tạo quyền hoàn mới.
5. Không. Chấp thuận gắn với một phiên bản và phạm vi. Phải phát hiện xung đột, xác định lại lượng/quyền/tiền và lấy chấp thuận mới nếu thay đổi cần thiết; không vừa thực hiện số cũ vừa âm thầm trừ khác.
6. Nhận quà về tạo sự kiện nhận/kiểm tra hiện vật, không tự sinh tiền hoàn vì quà chưa thu tiền. Bảo lưu đóng nghĩa vụ thu hồi nhưng không có hàng nhập kho. Giữ quà có khoản điều chỉnh chỉ khi đủ căn cứ và chấp thuận, gắn đúng suất để không thu lại ở lần trả tiếp.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ đơn vị hủy/trả, nguyên nhân, lượng đủ điều kiện và hồ sơ đang mở trước khi cấp quyền xử lý.
- [ ] Dùng phiên bản lịch sử của hạng/mã/điểm/phí/quà; ghi rõ quyền bảo lưu hay xét lại, không áp chương trình hôm nay.
- [ ] Đối chiếu từng lớp giảm và tiền thực trả xuống từng đơn vị, kể cả phần dư làm tròn.
- [ ] Tính đúng T và phần hoàn tăng thêm sau khi trừ cả S lẫn P; không cộng lại mục tiêu lũy kế.
- [ ] Tách nguồn số dư/ngân hàng, hạn mức thực thu ròng và trạng thái thực hiện của từng lệnh.
- [ ] Tách hoàn điểm đổi khỏi đảo điểm tích; kiểm tra đúng lượng, lô, hạn và trạng thái chờ/khả dụng/đã tiêu.
- [ ] Mã mất điều kiện không tự khôi phục lượt hoặc tư cách khách mới; mọi khôi phục có căn cứ riêng.
- [ ] Mỗi suất quà có một kết quả xử lý hiệu lực; khoản giữ quà có chấp thuận, không dựa mặc định vào giá tham khảo.
- [ ] COD chưa thu chỉ thay số cần thu và giải phóng quyền phù hợp; không ghi một khoản hoàn giả.
- [ ] Yêu cầu lặp, hai người cùng xử lý và báo giá lỗi thời không nhân lượng trả, bút toán quyền hoặc lệnh tiền.
- [ ] Tiền/kết quả đến muộn cập nhật đúng giao dịch; không giành lại tồn hoặc quyền đã cấp giao dịch khác.
- [ ] Hàng trả và quà nhận lại có trạng thái kiểm tra riêng; thông báo cho khách phân biệt quyền duyệt, phần đã nhận và phần còn chờ.

## Kết luận

Điều chỉnh quyền lợi khi hủy hoặc trả một phần là lập một trạng thái cam kết mới có thể giải thích, không chỉ trừ tiền của dòng bỏ. Bắt đầu từ đúng lượng hàng và bản chốt, xác định quyền nào được bảo lưu hoặc xét lại, rồi tách nghĩa vụ tiền khỏi điểm, lượt, quà và tồn. Mỗi lần xử lý phải cấp đúng phần thay đổi chưa được thực hiện; các khoản đang chờ và các quyết định đã giải quyết vẫn là dữ kiện bắt buộc của lần tiếp theo.

## Tài liệu tham khảo

Các tài liệu sau giúp đối chiếu khái niệm và vòng đời của nền tảng cụ thể, không thay thế chính sách giả định hay căn cứ pháp lý áp dụng cho O-91.

1. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn một phần, phân chia giữa nguồn thanh toán, xử lý phí giao và lựa chọn nhập lại hàng; không suy ra chính sách chia nguồn 40%/60% của ví dụ là mặc định Shopify.
2. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds). Đối chiếu tiền chưa hoàn tất với khoản đã thực thu, hoàn từng phần, giới hạn tiền gốc và các kết quả hoàn còn chờ/thất bại; không lấy một yêu cầu gửi đi làm bằng chứng khách đã nhận tiền.
3. [Square Developer — Adjust loyalty points](https://developer.squareup.com/reference/square/loyalty-api/adjust-loyalty-points). Tra cứu điều chỉnh tăng/giảm điểm có lý do, định danh yêu cầu và tùy chọn xử lý số dư âm; dùng để đặt câu hỏi đặc tả, không áp mặc định cách thu hồi điểm của nền tảng này cho mọi chương trình.
