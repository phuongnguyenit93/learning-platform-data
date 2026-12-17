# Thực hành lập bảng giá cho khách lẻ, khách sỉ và đợt bán giới hạn

> **Trọng tâm:** Lập bảng giá có điều kiện cho khách lẻ, khách sỉ và đợt giới hạn, rồi chứng minh tiền và quyền của từng dòng từ giỏ tới hoàn một phần. **Nguyên tắc cốt lõi:** Chỉ dùng mức giá khách được quyền nhận tại điểm cam kết; giá đã nhận, suất đang giữ và thực trả lịch sử không được tính lại như một giỏ mới khi yêu cầu bị gửi lại hoặc khách trả hàng.

## Mục tiêu học tập

- Thiết kế ba bảng giá với nhóm khách, lượng gộp, kênh, phiên bản và khoảng hiệu lực kiểm chứng được.
- Phân xử đường giá và bậc toàn lượng mà không trộn quyền sỉ, quyền lẻ và suất đợt bán.
- Tính tổng giỏ, tập dòng đủ ưu đãi, phân bổ tiền và khoản hoàn của một phần số lượng.
- Viết kết quả nghiệm thu cho biên lượng, biên giờ, tranh tồn, tranh suất và gửi lại yêu cầu.
- Đối chiếu hồ sơ đơn với giữ quyền, tiền thực thu và kết quả hoàn để phát hiện giao dịch trùng hoặc sai tiền.

## 1. Đầu ra của buổi thực hành

Một bảng gồm ba cột “giá lẻ”, “giá sỉ”, “giá đợt bán” chưa đủ để cửa hàng tính tiền đúng. Cùng một khách có thể thay số lượng qua ngưỡng giá, một đợt bán có thể kết thúc khi khách đang thanh toán, còn hai người có thể cùng nhìn thấy hai suất giá tốt cuối cùng. Người phân tích phải biến các mức giá thành **quyền áp dụng có điều kiện**, rồi chứng minh số tiền của từng dòng giỏ và từng phần hoàn.

Bài thực hành dùng một cửa hàng giả định để tạo gói bàn giao có thể được nhóm phát triển, kiểm thử và vận hành cùng sử dụng. Đây là thiết kế chính sách cho tình huống học tập, không phải bảng giá thị trường, mặc định của nền tảng hay kết luận pháp lý.

Sau buổi thực hành, bộ đầu ra gồm:

1. Từ điển đầu vào quyết định giá: khách nào, kênh nào, biến thể nào, bao nhiêu đơn vị và vào lúc nào.
2. Bảng giá lẻ, giá sỉ và giá đợt bán giới hạn, có phiên bản và khoảng hiệu lực rõ.
3. Bảng quyết định cho phép chọn đúng một giá nền cho một dòng mua.
4. Bảng tính giỏ nhiều dòng, phân bổ ưu đãi, phí giao và tổng cần thanh toán.
5. Bộ ca nghiệm thu cho biên số lượng, biên thời gian, tranh tồn, tranh suất và gửi lại yêu cầu.
6. Hồ sơ một đơn đã chấp nhận để tái hiện giá và tính hoàn một phần khi bảng giá hiện tại đã thay đổi.

Không cần thiết kế cơ sở dữ liệu hay chọn công nghệ tính giá trong bài này. Sản phẩm cần bàn giao là các quy tắc nghiệp vụ và bằng chứng đầu ra có thể kiểm chứng, không chỉ một màn hình quản trị có thể nhập số.

## 2. Tình huống cửa hàng và dữ kiện cố định

### 2.1. Đối tượng bán và đơn vị tính

Cửa hàng Mộc bán trực tiếp từ một nhà bán S1 trên website WEB. Mỗi mã dưới đây là một biến thể xác định, không phải sản phẩm cha đại diện cho nhiều màu hoặc dung tích.

| Mã biến thể | Mặt hàng | Đơn vị bán chuẩn | Tồn khả dụng đầu ca thông thường |
|---|---|---|---:|
| B500-D | Bình giữ nhiệt 500 ml, màu đen | Chiếc | 100 |
| C350-T | Cốc 350 ml, màu trắng | Chiếc | 200 |

Tồn khả dụng là lượng còn được phép cấp cho yêu cầu mới sau các cam kết hiện hữu. Không trừ lại một lượng giữ đã được phản ánh trong số này. Các ca tranh chiếc cuối sẽ cung cấp tồn đầu ca riêng, thay thế số trong bảng và không cộng dồn với ca khác.

Toàn bộ mức giá của tình huống dùng VND và được hiểu là giá tiền hàng đã bao gồm phần thuế theo chính sách giả định. Không cộng thêm thuế lần hai. Phí giao cho các đơn trong bài là **30.000đ/đơn**, được trình bày riêng; không có ưu đãi phí giao hoặc phụ phí thanh toán. Tất cả phép tính dùng đơn vị đồng nguyên.

### 2.2. Ba loại quyền mua không đồng nghĩa ba nhãn giao diện

| Nhóm/ngữ cảnh | Dữ kiện có thẩm quyền | Đường giá được phép |
|---|---|---|
| RETAIL, khách lẻ | Kết quả xác định nhóm khách tại điểm chấp nhận | Giá lẻ thông thường; có thể chọn đợt giới hạn khi đủ điều kiện riêng |
| WHOLESALE, khách sỉ đã được duyệt | Hồ sơ tài khoản đang còn quyền sỉ và phiên bản xác nhận quyền | Giá sỉ, với số lượng tối thiểu theo từng mã |
| Chưa đăng nhập | Chưa có định danh người mua đã xác thực | Giá lẻ thông thường; không được nhận suất đợt giới hạn |

Trong bộ đề này, RETAIL và WHOLESALE là hai nhóm loại trừ nhau tại một lần quyết định. Tài khoản sỉ không tự chọn RETAIL để nhận thêm suất đợt bán. Nếu sau này cửa hàng muốn cho tài khoản sỉ chuyển sang mua lẻ, đó là một chính sách khác, phải có thao tác chọn ngữ cảnh và tính lại minh bạch, không được âm thầm thêm vào đáp án.

Giá lẻ có thể được xem khi chưa đăng nhập. Giá sỉ chỉ được xác nhận cho người mua có quyền sỉ; một tham số do trình duyệt gửi lên không chứng minh quyền đó. Đợt giới hạn cần định danh vì hạn mức được áp dụng cho từng người mua, không phải từng giỏ hoặc từng tab.

### 2.3. Lịch giá và quy tắc quyết định chung

Các bảng giá thông thường mang phiên bản R1 và W1, có hiệu lực trong toàn bộ khoảng thời gian của các ca thực hành. Đợt giới hạn mang mã L1, chỉ áp dụng ngày **20/12/2026**, từ **10:00:00 đến trước 10:30:00**, múi giờ **Asia/Ho_Chi_Minh**.

Mọi khoảng thời gian trong bài đều theo dạng **[bắt đầu, kết thúc)**: bằng mốc đầu là trong đợt; bằng mốc cuối là ngoài đợt. Thời điểm xét là thời điểm hệ thống có thẩm quyền ra quyết định chấp nhận, không phải lúc khách nhấn nút hoặc thời gian trên máy khách.

Các ca trong bài độc lập, trừ khi được mô tả rõ là chuỗi sự kiện của cùng một đơn. Không lấy suất, tồn, tiền thu hoặc tiền hoàn của ca trước mang sang ca sau.

## 3. Lập ba bảng giá có thể thi hành

### 3.1. Bảng giá lẻ R1

Bậc giá lẻ dùng cách **áp một đơn giá cho toàn bộ số lượng của mã trong lần mua**. Không phải tính lũy tiến từng phần.

| Mã quy tắc | Nhóm | Kênh | Biến thể | Lượng gộp tối thiểu | Lượng gộp tối đa | Đơn giá/chiếc |
|---|---|---|---|---:|---:|---:|
| R-B1 | RETAIL hoặc chưa đăng nhập | WEB | B500-D | 1 | 5 | 300.000đ |
| R-B2 | RETAIL hoặc chưa đăng nhập | WEB | B500-D | 6 | 11 | 285.000đ |
| R-B3 | RETAIL hoặc chưa đăng nhập | WEB | B500-D | 12 | Không giới hạn bởi giá | 270.000đ |
| R-C1 | RETAIL hoặc chưa đăng nhập | WEB | C350-T | 1 | Không giới hạn bởi giá | 200.000đ |

“Không giới hạn bởi giá” không bỏ kiểm tra tồn, kiểu số lượng và các chặn bán hiện hành. Ví dụ, bậc 12 trở lên không cho phép mua 150 chiếc khi chỉ còn 100 chiếc khả dụng.

Quy tắc gộp lượng là cùng người mua, cùng lần xác nhận, cùng biến thể, cùng nhà bán và cùng kênh. Hai dòng B500-D số lượng 3 và 3 trong cùng giỏ được xét như 6 chiếc để chọn R-B2. B500-D số lượng 5 cộng C350-T số lượng 1 không thành 6 chiếc của B500-D. Hai đơn đã đặt riêng không được cộng hồi tố để đổi giá của đơn trước.

### 3.2. Bảng giá sỉ W1

Giá sỉ cũng dùng bậc toàn lượng. Mỗi mã phải đạt lượng tối thiểu của chính mã đó; tổng tiền đơn lớn không bù cho một mã mua thiếu lượng.

| Mã quy tắc | Nhóm bắt buộc | Biến thể | Lượng gộp | Đơn giá/chiếc |
|---|---|---|---|---:|
| W-B1 | WHOLESALE còn quyền | B500-D | 12–23 | 240.000đ |
| W-B2 | WHOLESALE còn quyền | B500-D | Từ 24 | 225.000đ |
| W-C1 | WHOLESALE còn quyền | C350-T | 24–47 | 160.000đ |
| W-C2 | WHOLESALE còn quyền | C350-T | Từ 48 | 150.000đ |

Với tài khoản sỉ mua 11 B500-D, kết quả là **chưa có lượng hợp lệ theo đường giá sỉ**, kèm hành động tăng lên 12 hoặc sửa giỏ. Hệ thống không âm thầm thu theo giá lẻ. Nếu cửa hàng quyết định cho mua lẻ thì phải bổ sung một luồng khác có xác nhận; trong bài hiện tại không có luồng đó.

Với giỏ sỉ có 12 B500-D và 10 C350-T, chỉ dòng B500-D đạt lượng tối thiểu. Chính sách nhận đơn là nguyên giỏ: không tự loại C350-T rồi tạo đơn B500-D. Cần báo dòng chưa đạt, giữ giỏ để khách sửa và chỉ chấp nhận lại khi toàn bộ đề xuất hợp lệ.

### 3.3. Bảng giá đợt giới hạn L1

L1 là một **đường giá được khách chọn cho từng biến thể**, không phải khoản giảm tiếp sau giá lẻ. Đơn giá L1 thay thế đơn giá R1 của dòng đã chọn, không được trừ cả hai mức giảm.

| Mã quy tắc | Biến thể | Đơn giá L1 | Hạn mức/người mua/đợt | Tổng suất toàn đợt |
|---|---|---:|---:|---:|
| L-B1 | B500-D | 250.000đ | 2 chiếc | 10 chiếc |
| L-C1 | C350-T | 170.000đ | 3 chiếc | 20 chiếc |

Điều kiện chung của L1:

- Người mua đã đăng nhập, thuộc RETAIL và đang mua trên WEB.
- Thời điểm chấp nhận nằm trong khoảng hiệu lực L1.
- Lượng yêu cầu là số nguyên dương; tổng quyền đã dùng và đang giữ còn hiệu lực không vượt hạn mức của chính biến thể đó.
- Còn đủ suất L1 và còn đủ tồn bán thực tế cho lượng yêu cầu.
- Không kết hợp mã R100 hay một ưu đãi tiền hàng khác trên các dòng L1.
- Không tự chia cùng một biến thể trong một lần xác nhận thành phần giá L1 và phần giá lẻ. Nếu khách chọn L1 cho 3 B500-D trong khi chỉ được 2, đề xuất đó bị từ chối; khách có thể sửa lượng hoặc chủ động chọn toàn bộ 3 chiếc theo R1.

Suất toàn đợt và tồn là hai giới hạn độc lập. Còn 5 suất L1 nhưng chỉ 1 chiếc thật không cho phép nhận 5. Còn 20 chiếc thật nhưng hết 10 suất L1 không có nghĩa sản phẩm hết hàng; cửa hàng có thể tiếp tục đề xuất R1, với thông báo và xác nhận tổng mới.

### 3.4. Khuyến mãi giỏ R100 tách khỏi bảng giá

Mã R100 giảm **100.000đ** khi tổng tiền hàng của các dòng **giá lẻ thông thường R1** trong giỏ từ **1.000.000đ** trở lên. Không áp cho dòng W1 hoặc L1. Ngưỡng xét trước khoản giảm R100 và không gồm phí giao. Một giỏ chỉ có tối đa một lần áp R100.

Được phép có một biến thể dùng L1 và một biến thể khác dùng R1 trong giỏ. Khi đó, dòng L1 không đóng góp vào ngưỡng R100, không nhận phân bổ R100; chỉ phần R1 đủ điều kiện được xét. Không chuyển khoản giảm không áp dụng được sang dòng khác nếu phần R1 không đạt ngưỡng.

Ví dụ, L1 cho 2 B500-D trị giá 500.000đ và R1 cho 3 C350-T trị giá 600.000đ tạo tiền hàng 1.100.000đ, nhưng phần đủ điều kiện R100 chỉ 600.000đ. Kết quả không được giảm 100.000đ. Cần chỉ rõ “Chưa đạt ngưỡng cho các mặt hàng áp dụng”, không coi mã nhập được là mã đã hưởng.

## 4. Thiết kế bảng quyết định chọn giá

### 4.1. Đầu vào cần đủ trước khi đưa ra một giá chốt

Mỗi dòng đề xuất cần có: mã biến thể, nhà bán, kênh, lượng chuẩn đã gộp, nhóm khách đã xác định, đường giá khách chọn và thời điểm xét. Với L1, thêm định danh người mua, lượng quyền L1 đang giữ, lượng đã dùng và suất còn cấp được.

Phải phân biệt ba loại kết quả:

| Kết quả | Ý nghĩa | Hành động tiền/tồn |
|---|---|---|
| Có giá hợp lệ | Chọn được một quy tắc đúng phạm vi cho đề xuất hiện tại | Chưa tự thu tiền; còn phải kiểm tra đủ điều kiện và chấp nhận |
| Không đủ điều kiện | Có đủ dữ kiện và một điều kiện bắt buộc bị vi phạm | Nêu lý do, không tạo cam kết cho đề xuất bị từ chối |
| Chưa xác định được | Thiếu hoặc mâu thuẫn dữ kiện cần thiết | Không giả định mức giá thấp nhất; yêu cầu hoàn thiện hoặc xử lý dữ liệu |

Ví dụ, không đọc được quyền sỉ không đồng nghĩa tài khoản mất quyền sỉ. Cũng không được tự coi đó là RETAIL rồi thu theo giá cao hơn. Một màn hình xem có thể hiện giá tham khảo có nhãn, nhưng điểm chấp nhận phải giải quyết được dữ kiện trước khi chốt tiền.

### 4.2. Bảng phân xử chuẩn

| Ca | Điều kiện hiện tại | Kết quả giá | Việc không được làm |
|---|---|---|---|
| D01 | RETAIL, B500-D lượng 5, chọn R1 | R-B1, 300.000đ/chiếc | Dùng bậc 6 chỉ vì giỏ có thêm mã khác |
| D02 | RETAIL, B500-D hai dòng 3 và 3, cùng phạm vi | R-B2, 285.000đ/chiếc cho 6 chiếc | Tính mỗi dòng theo bậc 3 |
| D03 | WHOLESALE hợp lệ, B500-D lượng 12 | W-B1, 240.000đ/chiếc | Lấy R-B3 chỉ vì cũng có bậc 12 |
| D04 | WHOLESALE, C350-T lượng 23 | Không đạt lượng sỉ tối thiểu | Dùng giá 160.000đ cho 23 hoặc tự chọn R1 |
| D05 | RETAIL đăng nhập, chọn L1, đúng giờ, đủ quyền/suất/tồn | L1 theo đúng biến thể | Giảm L1 thêm một lần từ giá R1 |
| D06 | Chưa đăng nhập, chọn L1 | Cần đăng nhập và xét lại, chưa chấp nhận L1 | Dùng cookie giỏ làm định danh hạn mức |
| D07 | WHOLESALE, chọn L1 | Không thuộc nhóm áp dụng L1 | Trộn quyền sỉ với quyền đợt lẻ |
| D08 | L1 hết suất nhưng còn hàng | Từ chối đề xuất L1; có thể đưa lựa chọn R1 | Âm thầm thu theo R1 hoặc báo hết tồn |
| D09 | L1 còn suất nhưng thiếu tồn | Không chấp nhận lượng yêu cầu | Dùng suất khuyến mại thay bằng chứng có hàng |
| D10 | Bằng 10:30:00, yêu cầu mới chọn L1 | Ngoài khoảng hiệu lực | Dùng giờ bắt đầu tải trang để giữ giá |
| D11 | Cùng khóa đặt đã thành công, nội dung không đổi | Trả kết quả giao dịch cũ và trạng thái hiện tại | Chọn lại giá, gia hạn giữ hoặc tạo đơn thứ hai |
| D12 | Cùng khóa cũ nhưng đổi lượng hoặc đường giá | Xung đột nội dung; không thực thi như yêu cầu cũ | Gộp phần mới vào kết quả đã nhận |

Trong bộ đề này không dùng “luôn lấy giá nhỏ nhất”. Việc chọn R1 hay L1 gắn với lựa chọn và quyền áp dụng. Việc chọn W1 gắn với quyền sỉ. Giá rẻ hơn nhưng sai nhóm, hết giờ hoặc vượt hạn mức không trở thành một ứng viên hợp lệ.

Nếu cùng một bảng có hai quy tắc trùng phạm vi và cùng bậc nhưng khác tiền, đó là lỗi xung đột cần chặn công bố hoặc chặn chốt dòng bị ảnh hưởng. Không chọn quy tắc xuất hiện trước một cách ngẫu nhiên. Phiên bản bảng quyết định phải đi cùng phiên bản bảng giá để tái hiện cách phân xử.

## 5. Gắn giá với điểm chấp nhận và vòng đời quyền giữ

### 5.1. Xem giá, báo giá và giá đã nhận

Xem trang hoặc thêm giỏ trong bài này chưa giữ giá, chưa giữ tồn và chưa giữ suất L1. Tổng xem trước có phiên bản ngữ cảnh để phát hiện thay đổi. Khi khách xác nhận, hệ thống xét lại đề xuất bằng dữ kiện có thẩm quyền và đối chiếu với tổng khách đã xác nhận.

Nếu tổng hoặc quyền lợi đổi trước điểm chấp nhận, trả một đề xuất mới để khách xác nhận lại. Không dùng một phản hồi “đặt thành công” để vừa đổi giá vừa thu mức mới mà khách chưa đồng ý.

**Điểm chấp nhận đơn** là quyết định nghiệp vụ đồng thời xác nhận được giá, tồn và quyền L1 cần thiết cho toàn bộ giỏ. Các thao tác nội bộ có thể có nhiều bước, nhưng kết quả quan sát phải bảo đảm: hoặc toàn bộ đề xuất được nhận đúng điều kiện, hoặc không để lại các cam kết lẻ treo do lần thử thất bại.

### 5.2. Chính sách giữ trong bài

Đơn được chấp nhận lúc T giữ tồn trong **10 phút**, với hạn cuối không bao gồm T + 10 phút. Giá của đơn đã nhận được bảo lưu trong thời gian chờ thanh toán đó. Đơn L1 đã nhận hợp lệ trước 10:30 được phép thanh toán sau 10:30 nếu vẫn trong quyền giữ hợp lệ; cửa sổ nhận đơn L1 không phải hạn thanh toán của mọi đơn L1.

Ví dụ, đơn L1 được nhận lúc 10:29:50 có hạn 10:39:50. Thanh toán được xác nhận hợp lệ lúc 10:31:00 tiếp tục dùng giá L1 đã nhận. Một yêu cầu đặt mới lúc 10:31:00 không được dùng L1.

Hết hạn mà thanh toán được xác định chưa thành công thì kết thúc quyền chờ, giải phóng giữ đúng một lần và phục hồi phần suất L1 chưa tiêu dùng theo chính sách này. Nếu L1 đã đóng giờ, suất được phục hồi không tạo thêm thời gian bán mới.

Khi kết quả thanh toán chưa rõ, cần trạng thái chờ đối soát và giữ chặn phù hợp để không đồng thời cấp hàng cho người mới. Không coi lỗi mạng là bằng chứng chưa thu tiền. Nếu quyền đã được kết thúc hợp lệ rồi mới phát hiện tiền đến muộn, ghi đúng khoản tiền thực đến, không tự phục hồi đơn và theo dõi hoàn khoản đó; không nhận thêm cam kết tồn bằng dữ kiện cũ.

### 5.3. Hạn mức và suất đi qua trạng thái nào?

Để kiểm tra hạn mức theo người mua, dùng:

```text
Lượng quyền L1 đang giữ còn hiệu lực
+ Lượng L1 đã tiêu dùng theo chính sách đợt
+ Lượng xin nhận mới
<= Hạn mức của người mua cho biến thể đó
```

Suất toàn đợt cũng tính cả lượng đang giữ và lượng đã tiêu dùng, không chỉ đếm đơn đã trả tiền. Khi đơn chuyển từ giữ sang trả tiền, lượng được chuyển loại chứ không cộng hai lần.

Trong bài, đơn chờ bị kết thúc trước khi trả tiền khôi phục suất; giao dịch đã trả tiền rồi hủy hoặc trả hàng **không tự khôi phục quyền mua L1 và suất L1**. Hàng trả về cũng chưa tự thành hàng có thể bán; cần kết quả xử lý hàng riêng. Đây là lựa chọn chính sách của đề bài để tránh vòng mua–trả–mua nhằm dùng lại hạn mức, không phải quy tắc mặc định cho mọi cửa hàng.

## 6. Sản phẩm mẫu: ba bảng giá, bốn giỏ và hồ sơ sau mua

### 6.1. Ca R: khách lẻ, ưu đãi giỏ và hoàn một phần

Khách R thuộc RETAIL, chọn R1 cho 2 B500-D và 2 C350-T. Cả hai dòng còn đủ hàng. Mã R100 được nhập và các điều kiện khác của mã trong bộ đề đều hợp lệ.

| Dòng | Lượng | Đơn giá nền | Thành tiền trước R100 | Tỷ trọng phân bổ | R100 phân bổ | Thực trả tiền hàng |
|---|---:|---:|---:|---:|---:|---:|
| B500-D | 2 | 300.000đ | 600.000đ | 60% | 60.000đ | 540.000đ |
| C350-T | 2 | 200.000đ | 400.000đ | 40% | 40.000đ | 360.000đ |
| Tổng | 4 | — | 1.000.000đ | 100% | 100.000đ | 900.000đ |

Tổng cần thanh toán là **930.000đ**, gồm 900.000đ tiền hàng sau ưu đãi và 30.000đ phí giao. Khoản giảm R100 được phân bổ một lần, không giảm 100.000đ ở từng dòng.

Giả định đơn đã trả đủ, giao đủ, sau đó một B500-D được chấp thuận trả theo chính sách bảo lưu ưu đãi cho phần giữ lại; phí giao không hoàn vì dịch vụ đã thực hiện. Dòng B500-D đã trả 540.000đ cho 2 chiếc đồng nhất, nên nghĩa vụ hoàn tiền hàng cho một chiếc là **270.000đ**.

Sau khi bên thanh toán xác nhận khoản hoàn thành công:

- Tiền hàng của một B500-D giữ lại: 270.000đ.
- Tiền hàng của 2 C350-T giữ lại: 360.000đ.
- Phí giao giữ nguyên: 30.000đ.
- Hoàn thành công: 270.000đ.
- Đối chiếu: 270.000 + 360.000 + 30.000 + 270.000 = **930.000đ** đã thu.

Không xét lại ngưỡng R100 bằng phần hàng giữ lại và thu hồi toàn bộ 100.000đ. Nếu cửa hàng muốn điều chỉnh ưu đãi khi khách tự trả hàng, phải nêu một chính sách khác ngay từ đầu; không tự đổi giữa ca.

Nếu khách bỏ một B500-D **trước khi đơn được nhận**, giỏ mới chỉ còn 300.000 + 400.000 = 700.000đ tiền hàng, không còn đạt R100; tổng mới là **730.000đ** gồm phí giao. Đây là một lần tính giỏ chưa cam kết, khác với hoàn 270.000đ của giao dịch đã mua.

### 6.2. Ca W: khách sỉ và bậc toàn lượng

Khách W có quyền WHOLESALE còn hiệu lực. Giỏ gồm 12 B500-D và 24 C350-T, không có mã ưu đãi.

| Dòng | Lượng | Quy tắc thắng | Đơn giá | Tiền hàng |
|---|---:|---|---:|---:|
| B500-D | 12 | W-B1 | 240.000đ | 2.880.000đ |
| C350-T | 24 | W-C1 | 160.000đ | 3.840.000đ |
| Tổng | 36 | — | — | 6.720.000đ |

Tổng thanh toán là **6.750.000đ**. R100 và L1 không áp cho ca này. Nếu W tăng B500-D lên 24, toàn bộ 24 chiếc dùng W-B2, thành tiền 5.400.000đ; không tính 23 chiếc đầu 240.000đ rồi một chiếc 225.000đ.

Nếu đơn gốc đã trả 6.750.000đ và sau giao khách được chấp thuận trả 1 B500-D, với giả định bảo lưu giá của hàng giữ lại và chưa có hoàn trước đó, nghĩa vụ hoàn tiền hàng là **240.000đ**. Không chạy lại lượng còn 11 để đổi sang giá lẻ hoặc từ chối hoàn chỉ vì dưới lượng tối thiểu sỉ của một đơn mới.

### 6.3. Ca L: mua đợt giới hạn

Khách L thuộc RETAIL, đã đăng nhập, chưa dùng quyền L1, đặt lúc 10:05:00. Giỏ chọn L1 cho 2 B500-D và 1 C350-T. Tồn và suất đều đủ.

| Dòng | Lượng | Đơn giá L1 | Tiền hàng | Quyền L1 cần giữ |
|---|---:|---:|---:|---:|
| B500-D | 2 | 250.000đ | 500.000đ | 2 suất B500-D |
| C350-T | 1 | 170.000đ | 170.000đ | 1 suất C350-T |
| Tổng | 3 | — | 670.000đ | Theo từng biến thể |

Tổng thanh toán là **700.000đ**. Nhập R100 không làm tổng giảm thêm; các dòng L1 không thuộc phạm vi R100. Giao diện phải giữ trạng thái mã không áp dụng và nêu nguyên nhân, không chỉ hiển thị con số tổng mà bỏ mất lý do.

Sau khi nhận đơn, khách L không còn quyền giữ thêm B500-D theo L1 vì 2/2 quyền đang bị chiếm. Mở giỏ thứ hai hay gửi yêu cầu từ điện thoại khác không làm hạn mức trở lại bằng không.

### 6.4. Ca M: giỏ có dòng L1 và dòng R1

Khách M thuộc RETAIL, chưa dùng L1, mua lúc 10:10:00. Giỏ chọn 1 B500-D theo L1 và 5 C350-T theo R1. Tất cả điều kiện nhận đều đủ.

- B500-D theo L1: 250.000đ, không nhận R100.
- C350-T theo R1: 5 × 200.000 = 1.000.000đ, đạt ngưỡng riêng R100.
- Toàn bộ R100 100.000đ được phân bổ cho dòng C350-T, còn thực trả 900.000đ.
- Tổng tiền hàng là 1.150.000đ; thêm phí giao 30.000đ, tổng cần trả **1.180.000đ**.

Không phân bổ một phần R100 sang B500-D. Nếu sau giao được chấp thuận trả một C350-T theo chính sách bảo lưu ưu đãi, tiền hàng hoàn là 900.000/5 = **180.000đ**. Trả B500-D trong cùng đơn là một nghĩa vụ khác, căn cứ thực trả 250.000đ của chính dòng L1; không kéo khoản giảm đã phân cho C350-T sang dòng đó.

### 6.5. Sản phẩm bàn giao đầu-cuối cho ca R

Bảng R1/W1/L1 ở mục 3, bảng phân xử D01–D12 và bốn bảng tính ở mục 6 là bộ đầu ra mẫu. Để nhóm khác thực hiện trọn một giao dịch, bổ sung hồ sơ chuyển tiếp dưới đây. Chỉ bảng này nối các sự kiện của ca R; không lấy quyền hoặc tiền của W, L, M cộng vào R. Giả định R đặt với mã REQ-R, được nhận thành đơn O-R lúc 10:10:00 ngày của đề; hạn chờ thanh toán là 10:20:00. Thanh toán xác nhận hợp lệ lúc 10:12:00, đơn được giao đủ trước khi có yêu cầu trả một B500-D.

| Quy tắc nghiệm thu | Given — dữ kiện | When — sự kiện | Then — đầu ra và bằng chứng |
|---|---|---|---|
| R-01 — Chọn giá | RETAIL trên WEB, 2 B500-D R1 và 2 C350-T R1, đủ tồn, yêu cầu R100 | Tính đề xuất cho REQ-R | Hai dòng lần lượt 600.000đ và 400.000đ trước mã; giảm 60.000đ/40.000đ; tổng có phí 930.000đ. Lưu phiên bản ngữ cảnh và mã quy tắc R-B1/R-C1 |
| R-02 — Cam kết | Khách đã xác nhận đúng đề xuất R-01; điều kiện chưa đổi tại điểm nhận | Chấp nhận REQ-R lúc 10:10:00 | Một O-R, giữ đúng 2 B500-D và 2 C350-T; không giữ suất L1 vì đây là R1. Lưu giá, phân bổ và hạn 10:20:00 |
| R-03 — Tiền và hạn | O-R còn hiệu lực; có xác nhận thu thành công 930.000đ lúc 10:12:00 | Ghi kết quả thanh toán | Một khoản thu 930.000đ; quyền giữ chờ được chuyển sang cam kết thực hiện, không bị tác vụ hết hạn chờ hủy lúc 10:20:00 |
| R-04 — Gửi lại | REQ-R đã có O-R; khách gửi cùng nội dung sau khi R1 hiện hành đổi | Nhận lại REQ-R hoặc kết quả thu đã ghi | Trả O-R và trạng thái hiện tại; không chọn lại bảng, tạo giữ mới, gia hạn hoặc thu thêm. Bằng chứng là mã đơn, các mã giữ và tham chiếu thu không nhân đôi |
| R-05 — Trả một phần | O-R đã giao đủ; một B500-D được chấp thuận trả; chưa có hoàn khác | Tiếp nhận yêu cầu trả và lập RF-R1 | Lượng trả một; nghĩa vụ 270.000đ từ phân bổ gốc. Một B500-D và hai C350-T giữ nguyên quyền lợi; phí giao 30.000đ không hoàn theo giả định |
| R-06 — Kết quả tiền | RF-R1 đang xử lý | Nhận xác nhận hoàn thành công, kể cả khi thông báo đến hai lần | Hoàn lũy kế 270.000đ một lần; thu ròng 660.000đ = tiền hàng giữ 630.000đ + phí 30.000đ. Lưu cùng nghĩa vụ và tham chiếu kết quả; không coi lần gửi lại là lượng trả mới |

**Vì sao chọn thiết kế này?**

1. **Quyền trước con số:** RETAIL có lượng đủ cho bậc sỉ vẫn không trở thành WHOLESALE. Lưu nhóm và quy tắc thắng giúp chứng minh mức giá thay vì chỉ trình một tổng đúng ngẫu nhiên.
2. **Giá và ưu đãi có hai phạm vi:** R100 chỉ tính tập R1 đủ điều kiện, còn L1 là đường giá thay thế. Tách hai lớp ngăn đếm giảm hai lần và cho phép ca M phân bổ đúng dòng.
3. **Cam kết phải có cả hàng lẫn quyền:** Một bảng giá đúng chưa bảo đảm còn tồn hay suất. Nhận nguyên giỏ và lưu lượng giữ cho phép kiểm thử kết quả quan sát, không phụ thuộc cách chia tác vụ nội bộ.
4. **Sau mua dùng hồ sơ đã nhận:** Phân bổ 540.000đ cho hai B500-D là căn cứ hoàn 270.000đ. Nếu chỉ lưu tổng hoặc tính lại bằng bảng hôm nay, không thể bảo toàn quyền của lượng giữ lại và giới hạn hoàn.

**Nhánh ngoại lệ độc lập — tiền sau kết thúc:** Giả sử một lần đặt R khác đã kết thúc hợp lệ lúc hết hạn, các quyền giữ đã được giải phóng đúng một lần và khi đó không có khoản thanh toán chưa rõ đang cần chặn kết thúc. Sau đó mới ghi nhận tiền 930.000đ đến muộn. Không phục hồi O-R của nhánh này, không tái giữ hàng hoặc tự nhận đơn mới; ghi khoản thu thật và nghĩa vụ hoàn khoản đến muộn 930.000đ. Trước kết quả hoàn thực tế chỉ được báo phải hoàn/đang xử lý/chưa rõ kết quả. Đây không phải khoản hoàn 270.000đ của ca R đã giao; hai nhánh không cộng dồn tiền.

## 7. Từ bảng giá đến một luồng chấp nhận có thể kiểm chứng

```mermaid
flowchart TD
    A["Nhận đề xuất cùng mã yêu cầu"] --> B{"Mã đã có kết quả?"}
    B -->|"Có, cùng nội dung"| C["Trả giao dịch cũ và trạng thái hiện tại"]
    B -->|"Có, khác nội dung"| D["Báo xung đột, không thực thi thêm"]
    B -->|"Chưa có"| E["Chuẩn hóa biến thể, lượng, khách và kênh"]
    E --> F{"Đủ ngữ cảnh và có giá hợp lệ?"}
    F -->|"Không"| G["Nêu lý do hoặc yêu cầu bổ sung"]
    F -->|"Có"| H["Tính ưu đãi, phân bổ và tổng mới"]
    H --> I{"Khớp nội dung khách đã xác nhận?"}
    I -->|"Không"| J["Đề nghị xác nhận lại, chưa chốt"]
    I -->|"Có"| K{"Đủ tồn, suất và hạn mức tại điểm nhận?"}
    K -->|"Không"| G
    K -->|"Có"| L["Nhận nguyên giỏ, lưu giá và giữ quyền đúng một lần"]
    L --> M["Theo dõi thanh toán và hạn giữ"]
    M --> N["Thực hiện đơn hoặc kết thúc theo kết quả có thật"]
```

Luồng không yêu cầu một cách triển khai kỹ thuật duy nhất. Điều bắt buộc là người kiểm thử có thể quan sát cùng một tập bất biến: tổng khách xác nhận đúng, tồn và suất không vượt giới hạn, một yêu cầu không nhân đôi giao dịch và dữ kiện giá của đơn không bị thay bằng bảng hiện tại.

Một báo giá tính đúng tiền nhưng không còn suất tại điểm nhận chưa phải đơn hợp lệ. Ngược lại, một yêu cầu gửi lại đã thành công không được rơi lại vào nhánh xét suất mới rồi bị báo “hết suất” như thể giao dịch cũ không tồn tại.

## 8. Kiểm tra biên số lượng, thời gian và tranh quyền

### 8.1. Bảng ca biên tối thiểu

Mỗi hàng dưới đây là một ca mới, đủ tồn trừ khi nêu khác. Với các ca giá lẻ, khách chọn R1; với các ca L1, khách RETAIL đã đăng nhập và chưa có quyền dùng trước đó trừ khi nêu khác.

| Mã | Dữ kiện kiểm soát | Kết quả bắt buộc |
|---|---|---|
| Q01 | B500-D R1, lượng 5 | 300.000đ/chiếc; tiền hàng 1.500.000đ trước R100 |
| Q02 | B500-D R1, lượng 6 | 285.000đ/chiếc; tiền hàng 1.710.000đ trước R100 |
| Q03 | B500-D R1, lượng 11 | 285.000đ/chiếc; tiền hàng 3.135.000đ trước R100 |
| Q04 | B500-D R1, lượng 12 | 270.000đ/chiếc; tiền hàng 3.240.000đ trước R100 |
| Q05 | WHOLESALE, B500-D lượng 11/12 | 11 không đạt; 12 dùng W-B1, 2.880.000đ tiền hàng |
| Q06 | WHOLESALE, B500-D lượng 23/24 | 23 × 240.000 = 5.520.000đ; 24 × 225.000 = 5.400.000đ |
| Q07 | WHOLESALE, C350-T lượng 23/24 | 23 không đạt; 24 × 160.000 = 3.840.000đ |
| Q08 | WHOLESALE, C350-T lượng 47/48 | 47 × 160.000 = 7.520.000đ; 48 × 150.000 = 7.200.000đ |
| Q09 | L1 B500-D lượng 2/3 | 2 có thể hợp lệ; 3 vượt hạn mức, không tự chia giá |
| Q10 | L1 B500-D đang giữ 1, xin thêm 2 | Vượt hạn mức 2 dù cả hai giỏ riêng đều không quá 2 |
| Q11 | L1 lúc 09:59:59 / 10:00:00 | Trước đầu không nhận; đúng đầu có thể nhận nếu điều kiện khác đủ |
| Q12 | Yêu cầu L1 mới lúc 10:29:59 / 10:30:00 | Trước cuối có thể nhận; đúng cuối không nhận mới |
| Q13 | Đơn L1 nhận 10:29:50, trả hợp lệ 10:31:00 | Bảo lưu L1, không đổi thành R1 chỉ vì cửa sổ bán đã đóng |
| Q14 | Cùng một ý định đặt hợp lệ được gửi hai lần | Một đơn, một tập giữ quyền, một tổng phải thu |
| Q15 | Lượng 0, số âm, 1,5 hoặc chuỗi không chuyển được sang số nguyên | Từ chối dữ liệu lượng; không tự làm tròn hay thay bằng 1 |

Bậc toàn lượng có thể làm tổng tiền hàng ở lượng 24 thấp hơn lượng 23. Q06 và Q08 thể hiện đúng kết quả của bảng đã chọn, không phải lỗi số học. Khi nghiệm thu, cần yêu cầu chủ chính sách xác nhận họ chấp nhận đặc tính này. Không tự sửa sang bậc lũy tiến để làm tổng tăng đều rồi vẫn gắn nhãn W1.

### 8.2. Tranh suất cuối khác tranh tồn cuối

**Ca C1 — suất cuối:** Tồn B500-D khả dụng là 20; L1 chỉ còn 2 suất chưa cấp. Hai khách RETAIL A và B, đều đủ quyền, cùng xin 2 B500-D theo L1. Chính sách nguyên giỏ và nguyên lượng được giữ.

Kết quả chấp nhận được là một khách được nhận 2, khách còn lại không được nhận L1 cho yêu cầu đó. Tổng lượng quyền L1 mới tối đa 2; không được nhận cả hai rồi “trừ âm suất”. Người thua được đề xuất R1 nhưng chỉ mua sau khi chủ động xác nhận mức mới. Không tự chia mỗi khách 1 chiếc khi họ đã xác nhận lượng 2.

**Ca C2 — tồn cuối:** L1 còn 10 suất nhưng tồn B500-D khả dụng chỉ 1. Hai khách cùng xin 1. Tối đa một đơn vị hàng được cam kết; người thua nhận lý do thiếu khả dụng hiện tại. Không báo chiến dịch hết 10 suất vì chỉ có một chiếc tồn.

**Ca C3 — cùng khách hai giỏ:** Một khách chưa dùng L1 gửi đồng thời hai yêu cầu khác mã, mỗi yêu cầu 2 B500-D, tồn và suất đều dư. Tổng lượng quyền được nhận cho khách vẫn không quá 2. Chống trùng mã yêu cầu không thay cho kiểm soát hạn mức vì đây là hai mã khác nhau.

Ở cả ba ca, cần thu bằng chứng từ kết quả đơn, quyền giữ tồn và quyền L1 sau khi các nhánh hoàn tất. Chỉ nhìn hai thông báo trên màn hình không đủ chứng minh không có giữ tạm bị bỏ quên.

## 9. Lưu dấu vết giá và tính hoàn không chạy lại bảng hiện hành

### 9.1. Hồ sơ tối thiểu của dòng đã nhận

| Nhóm dữ kiện | Nội dung cần tái hiện | Câu hỏi được trả lời |
|---|---|---|
| Đối tượng | Biến thể, nhà bán, đơn vị, lượng gộp và lượng của dòng | Đã bán đúng thứ gì và bao nhiêu? |
| Quyền | Nhóm khách, kênh, đường giá đã chọn, phiên bản quyền | Vì sao người này được dùng bảng đó? |
| Giá | Mã bảng/quy tắc, phiên bản, đơn giá, thời điểm xét | Vì sao không dùng mức khác? |
| Ưu đãi | Mã ưu đãi, phạm vi đủ điều kiện, số tiền phân bổ theo dòng/lượng | Vì sao thực trả thấp hơn giá nền? |
| Tổng | Tiền hàng gốc, khoản giảm, tiền hàng thực trả, phí giao, tổng đã xác nhận | Đã thỏa thuận thu bao nhiêu? |
| Giữ và thu | Mã giữ tồn, mã quyền L1, hạn giữ, trạng thái tiền có tham chiếu | Đang có cam kết hàng và tiền nào? |
| Sau mua | Lượng hủy/trả, nghĩa vụ hoàn, hoàn thành công và phần còn có thể hoàn | Còn phải xử lý tiền cho phần nào? |
| Chống lặp | Mã yêu cầu cùng nội dung đã xác nhận; liên kết nghĩa vụ hoàn | Gửi lại có đang lặp cùng một việc? |

Không cần lưu dư thông tin cá nhân để giải thích giá. Định danh tham chiếu và bằng chứng quyền ở mức cần thiết có thể đủ; quyền truy cập hồ sơ giá sỉ và thông tin vận hành cần tách khỏi thông báo công khai cho người mua.

### 9.2. Phân bổ và làm tròn

Với R100, phân bổ theo tỷ trọng tiền hàng trước R100 của các dòng đủ điều kiện. Tổng khoản phân bổ phải đúng 100.000đ. Nếu tính tỷ trọng tạo phần lẻ đồng, bộ đề dùng phương pháp: lấy phần nguyên xuống cho từng dòng, rồi cấp các đồng còn thiếu theo phần lẻ lớn nhất; đồng hạng dùng thứ tự mã dòng đã lưu.

Khi một dòng có nhiều đơn vị đồng nhất và khoản thực trả không chia hết, cũng phải lưu cách phân bổ phần dư theo đơn vị hoặc theo lượng hoàn lũy kế. Không lấy đơn giá hoàn làm tròn độc lập rồi nhân nhiều lần đến vượt số thực trả gốc.

Ví dụ riêng: một dòng 3 chiếc có thực trả 100.000đ, phân bổ lưu là 33.334đ, 33.333đ, 33.333đ theo thứ tự đơn vị. Ba lần trả lần lượt đúng ba đơn vị đó hoàn tổng cộng 100.000đ, không phải 100.002đ. Khi không định danh từng chiếc, đặc tả phải có quy tắc lấy phần và phần dư tương đương, cùng cách tính lũy kế nhất quán.

### 9.3. Một nghĩa vụ hoàn không được phát sinh hai lần vì gửi lại

Với ca R, yêu cầu trả một B500-D đã được chấp thuận tạo nghĩa vụ RF-R1 là 270.000đ. Gửi lại cùng yêu cầu trả không tạo thêm một lượng trả. Gửi lại yêu cầu xử lý RF-R1 khi kết quả chưa rõ phải tra cùng tham chiếu, không tạo RF-R2 để “thử lại cho chắc”.

Trạng thái cần được gọi đúng: phải hoàn, đang xử lý, kết quả chưa rõ hoặc đã hoàn thành công. Chỉ ghi đã hoàn 270.000đ khi có bằng chứng tiền tương ứng; một phản hồi tiếp nhận yêu cầu hoàn chưa phải kết quả tiền đã về cho khách.

Kiểm soát lũy kế phải tính cả các nghĩa vụ/đang xử lý có thể còn hiệu lực để không cấp hai khoản hoàn song song cho cùng một lượng. Khi một lần hoàn thất bại được phép thực hiện lại, phải nối vào cùng nghĩa vụ và phân biệt các lần xử lý, không tính thất bại như thành công và không bỏ qua lần đang chưa rõ kết quả.

## 10. Bộ tiêu chí nghiệm thu có thể tái hiện

Các tiêu chí sau dùng đúng dữ kiện ở trên. Khi kiểm thử tiền, cần so cả số tiền từng dòng và các tác động giữ/thu/hoàn, không chỉ so tổng đơn.

1. **Đúng nhóm:** Cho tài khoản RETAIL mua 12 B500-D theo R1. Khi tính giá, dùng R-B3 270.000đ, không dùng W-B1 240.000đ dù lượng đủ cho bậc sỉ.
2. **Đủ quyền sỉ:** Cho tài khoản còn quyền WHOLESALE mua 12 B500-D. Khi chấp nhận, dùng W-B1; một tham số nhóm giả từ trình duyệt không đủ để khách RETAIL nhận kết quả này.
3. **Không fallback ngầm:** Cho WHOLESALE mua 11 B500-D. Khi xác nhận, trả lỗi lượng tối thiểu sỉ; không tạo đơn theo R1 hoặc nâng lượng thành 12.
4. **Gộp đúng phạm vi:** Cho RETAIL có hai dòng B500-D lượng 3 và 3 cùng phạm vi. Khi tính giá, cả 6 dùng 285.000đ; thêm C350-T không làm thay đổi lượng bậc của B500-D.
5. **Bậc toàn lượng:** Cho WHOLESALE tăng B500-D từ 23 lên 24 trước cam kết. Khi tính lại, tiền hàng B500-D là 5.400.000đ; khách thấy tổng mới trước khi nhận đơn.
6. **Biên giờ:** Cho hai yêu cầu L1 mới được quyết định tại 10:29:59 và 10:30:00. Khi điều kiện khác đủ, chỉ yêu cầu trước mốc cuối được nhận L1.
7. **Giữ đúng giá đã nhận:** Cho đơn L1 nhận 10:29:50 và còn quyền giữ, tiền được xác nhận hợp lệ 10:31:00. Khi xử lý, dùng giá L1 của đơn, không dùng giờ thanh toán để sửa giá.
8. **Không gia hạn bởi gửi lại:** Cho đơn đã giữ đến 10:39:50. Khi nhận lại cùng mã và nội dung, trả giao dịch cũ với hạn cũ, không tạo 10 phút giữ mới.
9. **Xung đột nội dung:** Cho mã đặt đã dùng cho 2 B500-D L1. Khi cùng mã gửi lại lượng 1 hoặc chọn R1, trả xung đột; không sửa giao dịch cũ hay tạo giao dịch mới ngầm.
10. **Suất và tồn độc lập:** Cho C1 và C2 chạy riêng. Khi hai khách cùng xin nhận, tổng quyền mới không vượt suất còn lại và tổng lượng cam kết không vượt tồn tương ứng.
11. **Hạn mức liên giỏ:** Cho C3 với hai mã khác nhau. Khi quyết định đồng thời, tổng B500-D L1 của khách tối đa 2 kể cả phần đang giữ; không chỉ đếm đơn đã trả.
12. **Nhận nguyên giỏ:** Cho giỏ L1 có B500-D đủ quyền nhưng C350-T thiếu suất. Khi không nhận được toàn bộ đề xuất, không để giữ tồn/suất của B500-D treo từ lần thử thất bại.
13. **Ngưỡng đúng dòng:** Cho giỏ L1 B500-D 500.000đ và R1 C350-T 600.000đ. Khi nhập R100, không được giảm dù tổng tiền hàng là 1.100.000đ.
14. **Phân bổ đúng phạm vi:** Cho ca M. Khi áp R100, chỉ C350-T nhận 100.000đ giảm; tổng thanh toán là 1.180.000đ, dòng B500-D vẫn thực trả 250.000đ.
15. **Trước và sau cam kết:** Cho ca R. Bỏ một B500-D trước nhận tạo tổng mới 730.000đ; trả một B500-D sau giao theo giả định bảo lưu tạo nghĩa vụ hoàn 270.000đ, không dùng cùng phép tính cho hai thời điểm.
16. **Giá hiện tại không sửa hoàn:** Cho ca R đã nhận và sau đó R1 đổi giá B500-D lên 350.000đ. Khi hoàn một chiếc thuộc đơn cũ, căn cứ vẫn là 270.000đ thực trả phân bổ, không 350.000đ hoặc 300.000đ.
17. **Kết quả tiền không nhân đôi:** Cho RF-R1 270.000đ được xác nhận thành công hai lần. Khi xử lý, lượng trả, tiền hoàn thành công và tiền thu ròng chỉ đổi một lần.
18. **Tiền đến muộn:** Cho quyền chờ đã kết thúc hợp lệ, sau đó ghi nhận tiền đến. Khi đối soát, ghi tiền thực đến và nghĩa vụ xử lý phù hợp; không phục hồi đơn, không tái giữ suất/tồn hoặc tự thu thêm theo giá mới.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả quan sát được | Cách sửa trong gói bàn giao |
|---|---|---|
| Mỗi nhóm chỉ có một cột tiền, không có điều kiện áp dụng | Khách không có quyền vẫn nhận giá sỉ hoặc giá đợt | Gắn nhóm, kênh, lượng, thời gian và phạm vi vào từng quy tắc |
| Dùng giá nhỏ nhất trong mọi bảng | Bỏ qua quyền sỉ và giới hạn L1 | Sàng điều kiện, xác định đường giá rồi mới chọn bậc |
| Gộp lượng giữa các biến thể khác nhau | Một chiếc B500-D được hưởng bậc lượng nhờ cốc | Quy định đơn vị và khóa gộp, kiểm thử ca chéo mã |
| Hiểu bậc toàn lượng thành lũy tiến | Sai toàn bộ tổng W1 ở ngưỡng 24 hoặc 48 | Lưu cách áp bậc và cung cấp kết quả số mẫu |
| Đếm hạn mức bằng số đơn đã trả | Nhiều giỏ giữ cùng lúc vượt quyền đợt | Tính cả quyền giữ còn hiệu lực, chuyển trạng thái không đếm hai lần |
| Đồng nhất hết suất với hết hàng | Từ chối cả giá lẻ hoặc hứa L1 khi không còn suất | Theo dõi suất và tồn độc lập, thông báo đúng nguyên nhân |
| Thấy tổng giỏ đạt 1.000.000đ là giảm R100 | Dòng L1 góp sai vào ngưỡng và nhận giảm chồng | Tách tập dòng đủ điều kiện trước khi xét ngưỡng/phân bổ |
| Cửa sổ bán kết thúc thì đổi mọi đơn chờ sang giá lẻ | Sửa giá của giao dịch đã được chấp nhận hợp lệ | Tách mốc nhận đơn mới với hạn giữ và giá lịch sử của đơn |
| Gửi lại yêu cầu luôn tạo báo giá/đơn mới | Nhân đôi đơn, gia hạn quyền giữ hoặc giữ thêm suất | Gắn kết quả với mã và nội dung của ý định đã nhận |
| Khi trả hàng thì chạy lại bảng giá và bậc mới | Thu hồi ưu đãi hoặc làm sai tiền hoàn từng phần | Dùng dòng đơn, phân bổ gốc và chính sách sau mua đã xác định |
| Phát lệnh hoàn đồng nghĩa đã hoàn | Thông báo sai và có nguy cơ hoàn trùng khi kết quả đến muộn | Tách nghĩa vụ, lần xử lý và bằng chứng kết quả tiền |
| Chỉ kiểm tổng cuối mà không kiểm thành phần | Hai sai sót bù nhau, đến lúc trả một phần mới lộ | Đối chiếu giá nền, ưu đãi, phí, thu và hoàn theo từng dòng/lượng |

Một gói đặc tả đáng tin không che những điểm chưa được quyết định. Chẳng hạn, nếu chưa chốt có khôi phục suất sau hủy đơn đã trả hay không, phải ghi rõ điểm cần chủ chính sách chọn trước khi nghiệm thu; không để đội phát triển tự suy từ trạng thái kho.

## Bài thực hành

### Bài 1. Hoàn thiện ba bảng giá và bắt lỗi quyền áp dụng

Dùng nguyên bảng R1, W1 và L1 trong bài. Mỗi yêu cầu dưới đây độc lập, mua trên WEB, đủ tồn và suất trừ khi dữ kiện nói khác. Không áp R100 và chưa tính phí giao trong phần tiền hàng được hỏi.

1. Khách RETAIL đặt 6 B500-D theo R1. Chọn quy tắc và tính tiền hàng.
2. Khách WHOLESALE hợp lệ đặt 24 B500-D. Tính tiền hàng và giải thích toàn lượng hay lũy tiến.
3. Khách WHOLESALE đặt 12 B500-D và 23 C350-T. Xác định kết quả chấp nhận nguyên giỏ, nêu đúng dòng cần sửa.
4. Khách RETAIL đã đăng nhập chọn L1 cho 3 B500-D lúc 10:05. Quyết định quyền mua và đề xuất hành động, không tự đặt thay khách.
5. Khách RETAIL đã đăng nhập chọn L1 cho 2 B500-D lúc đúng 10:30:00. Giá nào có thể được xác nhận cho yêu cầu L1 này? Nếu đề xuất R1 thì phải làm gì trước khi nhận?

<details>
<summary>Tự đối chiếu Bài 1</summary>

1. R-B2: 6 × 285.000 = **1.710.000đ** tiền hàng. Sáu chiếc cùng biến thể đạt bậc 6–11.
2. W-B2: 24 × 225.000 = **5.400.000đ**. Đơn giá 225.000đ áp cho toàn bộ 24 chiếc, không tách 23 chiếc đầu theo bậc trước.
3. B500-D đạt W-B1, nhưng C350-T thiếu lượng tối thiểu 24. Nguyên giỏ chưa được nhận; không tự nhận phần B500-D và không đổi C350-T sang giá lẻ. Cần khách tăng C350-T lên ít nhất 24 hoặc sửa giỏ khác rồi xác nhận lại.
4. Đề xuất L1 vượt hạn mức 2 B500-D/người/đợt. Có thể đề nghị giảm còn 2 theo L1 nếu còn đủ điều kiện, hoặc chủ động chọn toàn bộ 3 theo R1. Không tự chia 2 L1 + 1 R1.
5. Yêu cầu L1 mới ngoài hiệu lực nên không được nhận theo L1. Có thể hiển thị R1 cho 2 chiếc với tiền hàng 600.000đ; tổng có phí là 630.000đ. Chỉ nhận sau khi khách chọn và xác nhận đề xuất R1, không âm thầm đổi mức thu.

</details>

### Bài 2. Tính giỏ trộn và hoàn đúng dòng

Một khách RETAIL đã đăng nhập, chưa dùng L1, xác nhận lúc 10:10:00. Giỏ gồm 1 B500-D chọn L1 và 6 C350-T chọn R1. Tất cả điều kiện tồn, quyền và suất đủ. R100 có đủ điều kiện theo chính sách đã nêu. Phí giao là 30.000đ. Không có thuế tách riêng hoặc khoản tiền khác.

1. Tính tiền hàng trước R100, phần đạt ngưỡng R100, khoản giảm từng dòng và tổng cần thanh toán.
2. Giả sử đơn đã trả đủ, giao đủ. Khách được chấp thuận trả 2 C350-T; phần ưu đãi của hàng giữ lại được bảo lưu và phí giao không hoàn. Tính nghĩa vụ hoàn, lưu ý phần lẻ đồng khi chia thực trả cho 6 chiếc.
3. Sau khi hoàn thành công, đối chiếu tổng hoàn và phần giữ lại với tiền đã thu.
4. Nếu bảng R1 hiện tại đổi C350-T thành 220.000đ/chiếc trước khi trả, số tiền hoàn có đổi không? Nếu thông báo hoàn thành công bị gửi lại thì thay đổi lũy kế thế nào?

Quy tắc phân bổ đơn vị của ca này: lấy phần nguyên xuống của thực trả dòng chia cho 6, rồi cấp các đồng còn thiếu theo thứ tự đơn vị 1 đến 6. Hai chiếc được trả là đơn vị 1 và 2. Đây là dữ kiện để đáp án duy nhất, không yêu cầu theo dõi số sê-ri vật lý của sản phẩm.

<details>
<summary>Tự đối chiếu Bài 2</summary>

1. B500-D L1: 250.000đ, không thuộc R100. C350-T R1: 6 × 200.000 = 1.200.000đ, riêng dòng này đạt ngưỡng. R100 phân bổ toàn bộ 100.000đ cho C350-T, dòng còn 1.100.000đ. Tiền hàng sau giảm là 1.350.000đ; tổng có phí giao **1.380.000đ**.
2. 1.100.000/6 = 183.333 đồng và dư 2 đồng. Theo thứ tự đã cho, đơn vị 1 và 2 mỗi chiếc 183.334đ; đơn vị 3–6 mỗi chiếc 183.333đ. Hai chiếc trả có nghĩa vụ hoàn **366.668đ**. Không làm tròn mỗi chiếc lên 183.334đ cho cả sáu vì sẽ vượt thực trả dòng.
3. B500-D giữ lại 250.000đ; 4 C350-T giữ lại 733.332đ; phí giao 30.000đ. Phần giữ là 1.013.332đ. Cộng 366.668đ hoàn = **1.380.000đ** đã thu. Giới hạn còn có thể hoàn tiền hàng C350-T là 733.332đ nếu chưa có nghĩa vụ khác còn hiệu lực.
4. Giá hiện tại 220.000đ không đổi số hoàn lịch sử 366.668đ. Kết quả thành công gửi lại không tăng lượng trả hoặc tiền hoàn lần hai; cần cùng nghĩa vụ và tham chiếu kết quả để đối soát.

</details>

### Bài 3. Thiết kế bằng chứng cho suất cuối và hạn thanh toán

Các nhánh A, B, C độc lập. Phí giao mỗi đơn là 30.000đ; không áp R100; các khách đều RETAIL đã đăng nhập, chưa dùng L1 trừ phần đang giữ được nêu.

- **Nhánh A:** Lúc 10:29:50, L1 B500-D còn 2 suất, tồn khả dụng 5. Khách X và Y đồng thời xin 2 B500-D L1, mỗi người một mã đặt riêng. Giỏ không có dòng khác.
- **Nhánh B:** X đã được nhận 2 B500-D L1 lúc 10:29:50, giữ đến 10:39:50. Thanh toán được xác nhận hợp lệ 10:31:00. Sau đó cùng mã đặt, cùng nội dung được gửi lại lúc 10:32:00.
- **Nhánh C:** Một đơn khác đã được nhận 2 B500-D L1 với tổng 530.000đ. Quyền chờ đã kết thúc hợp lệ khi hết hạn: lúc đó thanh toán được xác định chưa thành công và không có khoản chưa rõ kết quả đang chặn việc kết thúc. Sau đó mới nhận được bằng chứng đã thu 530.000đ đến muộn. Chưa có hàng bàn giao hoặc hoàn tiền nào.

1. Với A, nêu hai kết quả người mua có thể thấy và các tổng lượng bắt buộc không vượt. Có được tự chia mỗi người 1 chiếc không?
2. Với B, xác định đơn giá, tổng cần thu, hạn giữ ban đầu và tác động của yêu cầu gửi lại. Có được đổi giá vì L1 đã đóng giờ không?
3. Với C, tách trạng thái đơn, hàng/suất và tiền. Nêu nghĩa vụ cần theo dõi; khi nào được thông báo đã hoàn?
4. Viết tối thiểu bốn tiêu chí Given–When–Then cùng bằng chứng kiểm tra, bao phủ A, B, C và trường hợp gửi lại cùng mã nhưng khác lượng.

<details>
<summary>Tự đối chiếu Bài 3</summary>

1. Một khách được nhận 2 với tiền hàng 500.000đ, tổng 530.000đ; khách còn lại không được nhận L1 cho yêu cầu đó. Tổng quyền L1 mới tối đa 2, tổng tồn cam kết mới cũng 2, không nhận cả hai. Không chia mỗi người 1 vì yêu cầu đã xác nhận là 2 và chính sách nguyên lượng. Người thua có thể chọn R1 nhưng phải xác nhận tổng mới.
2. B500-D vẫn 250.000đ/chiếc, tổng thu cho đơn **530.000đ**. Hạn giữ ban đầu 10:39:50 không bị yêu cầu gửi lại gia hạn. Thanh toán hợp lệ lúc 10:31 nằm trong quyền còn hiệu lực nên tiếp tục đơn đã nhận; sau khi trả, quyền giữ chuyển sang cam kết thực hiện, không bị tác vụ hết hạn chờ xóa. Yêu cầu gửi lại trả cùng mã đơn và trạng thái đã thanh toán, không tạo đơn hoặc khoản thu thứ hai.
3. Đơn đã kết thúc không tự phục hồi; không tái giữ 2 hàng hoặc 2 suất bằng báo giá cũ. Ghi một khoản tiền thực đến 530.000đ và một nghĩa vụ hoàn khoản đến muộn 530.000đ theo chính sách ca, theo dõi tới kết quả. Chỉ thông báo đã hoàn khi có xác nhận thực tế thành công; trước đó là phải hoàn/đang xử lý/chưa rõ kết quả. Kết quả gửi lặp không nhân đôi thu hoặc hoàn.
4. Ví dụ bộ ca: (a) Cho chỉ còn 2 suất, khi X/Y cùng xin 2 thì tối đa một đơn được nhận, bằng chứng sổ quyền và tồn; (b) Cho đơn B đã nhận trước đóng giờ và tiền hợp lệ trong hạn, khi thanh toán thì giá/tổng giữ 530.000đ, bằng chứng dòng giá và giao dịch thu; (c) Cho C đã kết thúc, khi tiền đến muộn thì đơn không phục hồi và có đúng một nghĩa vụ 530.000đ, bằng chứng trạng thái/giữ/thu/hoàn; (d) Cho mã đặt đã dùng cho lượng 2, khi gửi lại lượng 1 thì báo xung đột, không đổi đơn cũ và không tạo đơn mới. Có thể bổ sung ca kết quả hoàn lặp để chứng minh lũy kế không tăng lần hai.

</details>

### Bài 4. Thiết kế hợp đồng cho bảng giá và quyền của từng dòng

Đây là cửa hàng N, độc lập với Mộc và không dùng R1/W1/L1/R100. Nhà bán S2 bán hai biến thể X và Y theo đơn vị chiếc, bằng VND, đã gồm phần thuế giả định. Phí giao 20.000đ/đơn; không có khoản tiền khác. Quyền nhóm được xác định từ hồ sơ có thẩm quyền; không tự chuyển sỉ sang lẻ.

- Lẻ: X từ 1–5 chiếc giá 100.000đ; từ 6 chiếc giá 90.000đ cho toàn lượng. Y giá 180.000đ/chiếc. Chỉ gộp cùng mã trong một lần xác nhận tại S2.
- Sỉ: X tối thiểu 10 chiếc, đơn giá 60.000đ; khách sỉ chỉ dùng đường sỉ. Không có bảng sỉ cho Y trong ca này.
- Đợt F: chỉ RETAIL đã đăng nhập, X giá 70.000đ, tối đa hai chiếc/người/đợt, không chia một lần mua X thành phần F và phần lẻ. F có cửa sổ nhận [14:00:00, 14:15:00), theo giờ có thẩm quyền; suất, tồn và hạn mức xét riêng.
- Mã N90 giảm 90.000đ nếu riêng các dòng lẻ thông thường đạt 900.000đ trước mã, không gồm phí. Dòng F không góp ngưỡng và không nhận giảm. Phân bổ theo tỷ trọng; các ca dưới đây không có phần lẻ đồng.
- Toàn bộ giỏ được nhận hoặc không nhận; chưa nhận thì chưa có giữ. Đơn nhận hợp lệ bảo lưu phân bổ; khi trả sau giao được bảo lưu ưu đãi phần giữ lại, phí giao đã thực hiện không hoàn. Không có nghĩa vụ hoàn trước đó. Các nhánh là ca độc lập.

1. RETAIL chọn 6 X lẻ và 2 Y lẻ, dùng N90, đủ tồn. Lập bảng tiền từng dòng, khoản giảm phân bổ và tổng có phí; nêu dữ kiện phải lưu khi chấp nhận.
2. RETAIL đã đăng nhập chọn 2 X theo F và 2 Y lẻ lúc 14:05:00, đủ suất/tồn/quyền, nhập N90. Mã có đạt không, tổng là bao nhiêu, thông điệp nào không được hiển thị?
3. WHOLESALE chọn 6 X. Nêu kết quả và hành động cho khách; vì sao không dùng đơn giá 90.000đ hoặc tự tăng lên 10?
4. Đơn nhánh 1 đã trả đủ, giao đủ; sau đó giá X tăng lên 120.000đ và một X được chấp thuận trả. Tính nghĩa vụ hoàn và phần giữ lại. Kết quả hoàn đến hai lần phải tác động thế nào?
5. Hai khách độc lập cùng xin 2 X theo F khi còn 2 suất và 5 chiếc tồn; chưa ai dùng hạn mức. Viết một Given–When–Then có bằng chứng lượng và một ca gửi lại cùng mã nhưng khác lượng.

<details>
<summary>Tự đối chiếu Bài 4</summary>

1. X: 6 × 90.000 = 540.000đ; Y: 2 × 180.000 = 360.000đ; tổng trước mã 900.000đ. N90 đủ ngưỡng, phân cho X 54.000đ và Y 36.000đ; thực trả X 486.000đ, Y 324.000đ; cộng phí 20.000đ thành **830.000đ**. Lưu nhóm, nhà bán, mã biến thể, lượng gộp, bảng/bậc/phiên bản, thời điểm xét, mã N90, phân bổ, tổng đã xác nhận và các tham chiếu giữ/thu. Không chỉ lưu tổng 830.000đ.
2. X F là 140.000đ; Y lẻ 360.000đ. Phần đủ xét mã chỉ 360.000đ nên N90 không đạt. Tổng là **520.000đ** có phí. Nêu chưa đạt ngưỡng cho các dòng áp dụng; không hiển thị “đã giảm 90.000đ”, không lấy tổng 500.000đ gồm F làm ngưỡng và không âm thầm đổi X sang lẻ để tìm cách áp mã.
3. Sáu X không đạt lượng tối thiểu sỉ 10; chưa nhận đơn hoặc giữ hàng. Đề nghị khách sửa lượng nếu muốn dùng bảng sỉ rồi xác nhận lại. Đơn giá lẻ không phải quyền được tự chọn của WHOLESALE trong ca; tự tăng lượng thay khách làm thay đổi hàng và tiền chưa được đồng ý.
4. Một X thực trả 486.000/6 = **81.000đ**. Sau hoàn thành công, phần giữ là 5 X × 81.000 + 324.000đ của Y + phí 20.000đ = **749.000đ**. Cộng hoàn 81.000đ khớp thu 830.000đ. Giá mới không đổi căn cứ cũ; thông báo thành công lặp không tăng lượng trả, số hoàn hoặc trừ tiền thu ròng lần hai. Trước xác nhận thực tế chưa ghi đã hoàn.
5. Cho chỉ còn 2 suất, đủ 5 tồn, khi hai khách cùng xin 2 F thì tối đa một yêu cầu được nhận 2; yêu cầu còn lại không được F và không giữ treo. Bằng chứng gồm hai kết quả đơn, tổng quyền F mới bằng 2, tổng giữ hàng mới bằng 2, cùng tổng thu tương ứng; không tự chia mỗi người 1. Ca khác: cho mã đã nhận lượng 2, khi cùng mã xin lượng 1 thì báo xung đột nội dung, giữ nguyên giao dịch cũ và không tạo quyền/thu mới. Đổi sang giá lẻ cần lựa chọn và xác nhận riêng của khách.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lượng đủ bậc sỉ chưa chứng minh khách được dùng giá sỉ?
2. Hết suất L1 khác thiếu tồn bán ở đâu, và thông điệp sai sẽ gây hậu quả gì?
3. Tại sao cửa sổ nhận đơn đợt giới hạn không nhất thiết trùng hạn thanh toán của từng đơn?
4. Vì sao mã R100 phải xét tập dòng đủ điều kiện trước khi xét tổng giỏ?
5. Chống lặp mã đặt có thay được hạn mức cho cùng người mua ở nhiều giỏ không?
6. Vì sao tổng đã thu bằng tổng đã hoàn cộng phần giữ lại chưa đủ chứng minh hoàn đúng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Lượng là một điều kiện của bảng, không phải bằng chứng quyền nhóm. Phải có hồ sơ WHOLESALE còn hiệu lực và đúng phạm vi; nếu bỏ bước đó, khách lẻ mua nhiều sẽ nhận giá không được phép.
2. Suất kiểm soát quyền giá của đợt, tồn kiểm soát lượng hàng có thể cam kết. Hết suất vẫn có thể còn hàng giá lẻ; gọi là hết hàng làm mất lựa chọn hợp lệ, còn coi đủ suất là đủ hàng dẫn tới bán vượt tồn.
3. Cửa sổ quyết định có được nhận một yêu cầu mới hay không; hạn giữ thuộc đơn đã nhận. Vì vậy đơn nhận trước đóng giờ có thể thanh toán sau đóng giờ nhưng trước hạn của nó, còn yêu cầu mới không thừa hưởng quyền đó.
4. Ngưỡng và phân bổ phải cùng phạm vi. Dòng L1 không có quyền dùng R100; nếu góp dòng L1 vào ngưỡng sẽ cấp ưu đãi sai dù chỉ phân tiền cho R1 hoặc tổng số học vẫn khớp.
5. Không. Hai giỏ khác mã có thể là hai yêu cầu mới hợp lệ về hình thức; hạn mức vẫn phải tính tổng quyền đang giữ và đã tiêu dùng của cùng khách/biến thể/đợt. Chống lặp chỉ ngăn thực hiện lại cùng ý định đã nhận.
6. Hai khoản sai có thể bù nhau. Cần kiểm đúng dòng và lượng trả, phân bổ lịch sử, phí được hoàn hay không, nghĩa vụ đang xử lý và kết quả thực tế; hoàn thừa cho dòng này rồi giữ thiếu dòng khác vẫn có thể cho tổng khớp.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bảng ghi rõ nhóm có quyền, kênh, nhà bán, biến thể, đơn vị và phiên bản; có ca khách đủ lượng nhưng sai nhóm.
- [ ] Bậc giá nói rõ toàn lượng hay lũy tiến; kiểm các mốc 5/6, 11/12, 23/24 và 47/48 với tiền kỳ vọng.
- [ ] Khóa gộp lượng loại việc cộng chéo biến thể, nhà bán hoặc đơn độc lập; giỏ hai dòng cùng mã có kết quả đã tính sẵn.
- [ ] Khoảng hiệu lực có múi giờ, mốc có thẩm quyền và dấu bằng; yêu cầu mới đúng mốc cuối không nhận giá đợt.
- [ ] Hết suất, thiếu tồn, vượt hạn mức và thiếu dữ kiện quyền có kết quả/thông điệp riêng, không tự fallback hoặc nâng lượng.
- [ ] Giỏ trộn chỉ tính ngưỡng và phân bổ R100 cho tập R1 hợp lệ; tổng từng thành phần khớp tiền khách xác nhận.
- [ ] Nhận nguyên giỏ được kiểm bằng lượng giữ tồn, suất và hạn mức sau thất bại; không có cam kết lẻ bị bỏ quên.
- [ ] Ca tranh suất, tranh tồn và cùng người nhiều giỏ chứng minh các tổng quyền không vượt mức, không chỉ so thông báo giao diện.
- [ ] Gửi lại cùng mã/cùng nội dung trả giao dịch hiện hữu; đổi nội dung với mã cũ bị phát hiện, không gia hạn giữ hoặc thu thêm.
- [ ] Đơn trả trong hạn được giữ giá lịch sử; kết thúc quyền chờ và tiền đến muộn không tự phục hồi đơn hoặc kéo dài đợt bán.
- [ ] Trả một phần dùng đúng dòng/lượng, phân bổ phần dư và chính sách giữ ưu đãi; đối chiếu cả nghĩa vụ đang mở và hoàn thành công.
- [ ] Một nghĩa vụ hoàn có tham chiếu xuyên các lần xử lý; kết quả gửi lặp không tăng lượng/tiền, chưa có bằng chứng thì chưa báo đã hoàn.

## Kết luận và gói bàn giao

Trước khi bàn giao, người học cần đặt ba bảng giá, bảng quyết định và bảng tính tiền cạnh nhau. Một người khác phải chọn được quy tắc thắng từ cùng dữ kiện, tính ra cùng tiền từng dòng và giải thích được vì sao một yêu cầu bị từ chối mà không cần hỏi người soạn.

Gói hoàn chỉnh nên có danh sách phiên bản và phạm vi áp dụng; bộ dữ liệu đầu ca độc lập; kết quả kỳ vọng của các biên; chuỗi sự kiện tranh suất, gửi lại và tiền đến muộn; hồ sơ giá đã nhận; cùng bằng chứng đối chiếu khoản hoàn từng phần. Những quy tắc giả định như nguyên giỏ, hạn giữ 10 phút và không khôi phục quyền L1 sau trả phải được chỉ rõ, không ẩn trong công thức.

Bảng giá tốt không chỉ trả lời “một chiếc bao nhiêu tiền”. Nó xác định **ai được mua theo mức nào, lượng nào đã được cam kết, khi nào cần xác nhận lại và số tiền nào còn thuộc về từng phần đơn**. Giữ được các ranh giới đó giúp giá lẻ, giá sỉ và đợt bán giới hạn cùng tồn tại mà không làm sai tồn, nhân đôi quyền ưu đãi hoặc thay đổi tiền lịch sử của khách.


## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm và cách đặc tả, không biến R1/W1/L1, hạn giữ 10 phút hoặc chính sách sau trả của bài thành mặc định của nền tảng.

1. [Shopify Help Center — Quantity rules and volume pricing in B2B](https://help.shopify.com/en/manual/b2b/catalogs/quantity-pricing). Tra cứu lượng tối thiểu/tối đa, bước lượng và bậc giá cho biến thể để rà hợp đồng bảng giá sỉ.
2. [Shopify Help Center — Combining discounts](https://help.shopify.com/en/manual/discounts/discount-combinations). Tra cứu lớp ưu đãi và quyền kết hợp; dùng để đặt câu hỏi về tập dòng, ngưỡng và giảm chồng thay vì mặc định mọi mức giá cộng dồn.
3. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds). Tra cứu hoàn toàn bộ/từng phần, trạng thái xử lý và giới hạn tổng hoàn để đối chiếu nghĩa vụ với kết quả tiền.
4. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra cứu ý nghĩa gửi lại cùng yêu cầu và xung đột tham số; không dùng cơ chế chống lặp thanh toán thay cho sổ hạn mức hoặc hồ sơ đơn của nghiệp vụ.
