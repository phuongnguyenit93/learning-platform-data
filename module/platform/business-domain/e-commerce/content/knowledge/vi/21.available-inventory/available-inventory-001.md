# Phân biệt tồn thực tế, tồn khả dụng, tồn giữ chỗ và tồn không được bán

> **Trọng tâm bài học:** Phân loại hàng đang có, hàng bị chặn, quyền giữ và lượng có thể cấp mới trên cùng biến thể, điểm tồn và mốc bằng chứng. **Nguyên tắc cốt lõi:** Giữ chỗ đổi quyền dùng chứ không tạo chuyển động vật lý; xuất, nhận trả, kiểm tra và hoàn tiền phải được đối chiếu riêng để không bán hoặc trừ cùng một đơn vị hai lần.

## Mục tiêu học tập

- Phân biệt tồn thực tế, hàng không được bán, giữ chỗ và khả dụng bằng phạm vi cùng bằng chứng của từng chỉ tiêu.
- Tính lượng cấp mới từ các nhóm không chồng lấn và phát hiện giữ chỗ thiếu bảo đảm dù màn hình đã chặn số âm.
- Lập bảng tác động của giữ, giải phóng, bàn giao, nhận trả và kiểm tra chất lượng lên từng số lượng.
- Đối chiếu một đơn tách giao, trả một phần với giữ chỗ nguồn, tiền thực trả và khoản hoàn mà không suy số hàng từ trạng thái tiền.
- Đặc tả kết quả tranh món cuối, gửi lại yêu cầu và tiền đến muộn để bảo vệ quyền đã cấp hợp lệ.

## 1. Cùng một sản phẩm nhưng bốn câu hỏi khác nhau

Khách thấy “còn hàng”, nhân viên kho đếm được một hộp trên kệ, còn nhân viên chăm sóc khách hàng nói hộp ấy đã dành cho đơn khác. Ba người có thể đều đang nói đúng, nhưng trả lời ba câu hỏi khác nhau. Nếu hệ thống chỉ có một trường `stock = 1`, đội sản phẩm sẽ không biết có được nhận thêm đơn, bàn giao hộp đó cho ai, hay phải xử lý khoản tiền vừa thu của khách thứ hai thế nào.

Trong thương mại điện tử, cần phân biệt ít nhất bốn khái niệm:

- **Tồn thực tế:** hiện có bao nhiêu đơn vị hàng trong phạm vi vật lý đang xét, theo bằng chứng và mốc cập nhật đã xác định?
- **Tồn không được bán:** trong số hàng đang có, phần nào không được dùng để đáp ứng một đơn bán thông thường vì chất lượng, quyền sở hữu hoặc hạn chế nghiệp vụ?
- **Tồn giữ chỗ:** phần hàng nào đã được dành cho một yêu cầu hoặc cam kết cụ thể, nên người mua khác không còn được tranh dùng?
- **Tồn khả dụng:** theo đúng sản phẩm, điểm tồn, kênh, điều kiện giao và chính sách hiện tại, còn bao nhiêu đơn vị có thể cấp cho một yêu cầu mới?

Bài này tập trung vào phân tích nghiệp vụ, không lựa chọn công nghệ khóa dữ liệu hay thuật toán quản trị kho. Đầu ra cần xây dựng là từ điển số lượng, ranh giới cập nhật, quy tắc quyết định và tiêu chí nghiệm thu để đội bán hàng, kho, thanh toán và hậu mãi cùng hiểu một cách.

Các số liệu và chính sách trong bài là tình huống giả định để luyện phân tích. Chúng không phải quy định mặc định của mọi nền tảng hay mọi doanh nghiệp.

## 2. Chốt hạt dữ liệu và thời điểm trước khi so sánh số tồn

### 2.1. Một con số tồn phải gắn với phạm vi

Câu “áo còn 10” chưa đủ để quyết định nhận đơn. Mười chiếc đó có thể gồm nhiều cỡ, nằm ở hai kho, hoặc một phần chỉ được bán tại cửa hàng. Một bản ghi số tồn tối thiểu cần được hiểu theo những chiều có liên quan:

| Chiều cần xác định | Câu hỏi nghiệp vụ | Ví dụ sai nếu bỏ qua |
| :--- | :--- | :--- |
| Biến thể có thể bán | Đúng mã hàng, màu, cỡ, quy cách nào? | Lấy tồn áo cỡ M hứa giao áo cỡ L. |
| Đơn vị đo | Con số là chiếc, hộp hay thùng? Có được tách quy cách không? | Cộng 2 thùng với 3 chiếc thành 5 chiếc. |
| Điểm tồn | Hàng nằm ở kho, cửa hàng hoặc khu vực chịu trách nhiệm nào? | Dùng hàng ở kho không phục vụ địa chỉ nhận. |
| Trạng thái chất lượng | Hàng mới, chờ kiểm tra, lỗi, hết hạn hay bị thu hồi? | Bán lại ngay hàng vừa trả về nhưng chưa kiểm tra. |
| Quyền sử dụng | Doanh nghiệp được phép bán hàng này qua kênh nào? | Hứa bán hàng ký gửi không thuộc phạm vi được phép. |
| Mốc hiệu lực | Số tồn phản ánh sau sự kiện nào, tại thời điểm nào? | So số đếm buổi sáng với số giữ chỗ phát sinh buổi chiều rồi kết luận mất hàng. |

Không nhất thiết mọi hệ thống đều có một cột cho từng chiều. Điều bắt buộc là đặc tả giải thích được vì sao hai số có hoặc không thể đem cộng, trừ và so sánh.

Ví dụ, 6 chiếc A ở kho Bắc và 4 chiếc A ở kho Nam chỉ tạo ra 10 chiếc trong báo cáo toàn mạng. Chúng không chứng minh có thể giao 7 chiếc trong một kiện từ kho Bắc. Nếu cho phép chuyển kho hoặc tách giao, đó là chính sách đáp ứng riêng, có chi phí và thời gian riêng.

### 2.2. Tồn trên sổ và kết quả kiểm đếm không phải lúc nào cũng trùng

“Tồn thực tế” dễ bị hiểu thành một sự thật tức thời tuyệt đối. Trong hệ thống, doanh nghiệp thường đang thấy **số lượng trên sổ phản ánh vị trí vật lý theo các chứng từ đã ghi nhận**. Kiểm đếm mới có thể phát hiện mất, thừa hoặc hàng nằm nhầm vị trí. Cần giữ riêng:

1. Số lượng theo sổ tại thời điểm khóa kiểm kê.
2. Số lượng kiểm đếm trong cùng phạm vi và cách đếm.
3. Các chuyển động trong khoảng kiểm đếm đã được xử lý theo quy ước.
4. Quyết định điều chỉnh sau xác minh, người duyệt và lý do.

Nếu sổ ghi 10, kiểm đếm 9, không được lặng lẽ sửa tồn còn 9 rồi coi mọi quyền giữ chỗ đều tự hợp lệ. Phải xác định đơn nào đang được bảo vệ, thiếu 1 đơn vị ảnh hưởng gì và có cần mở ngoại lệ thực hiện hay không.

### 2.3. Ba mốc thường bị nhập nhầm

- **Thời điểm sự kiện vật lý:** hàng thực sự nhập, rời kho hoặc được nhận trả.
- **Thời điểm ghi nhận chứng từ:** bằng chứng được chấp nhận vào sổ.
- **Thời điểm bản xem được cập nhật:** màn hình khách hoặc báo cáo đã phản ánh thay đổi.

Bản xem chậm không biến lời hứa bán vượt tồn thành hợp lệ. Ngược lại, một thông báo đến muộn cũng không được tạo lại chuyển động đã được ghi nhận trước đó.

## 3. Tồn thực tế: đang có hàng không có nghĩa được nhận thêm đơn

### 3.1. Định nghĩa làm việc

Trong mô hình của bài, **tồn thực tế tại điểm tồn** là tổng đơn vị hàng đang nằm trong trách nhiệm vật lý của điểm đó, gồm hàng đủ điều kiện bán và hàng không đủ điều kiện bán. Hàng đã được giữ cho đơn vẫn còn trong tồn thực tế cho tới sự kiện xuất vật lý được doanh nghiệp lựa chọn và đặc tả.

Bài dùng quy ước: hàng rời tồn thực tế khi kho ghi nhận bàn giao ra khỏi điểm tồn. Lấy khỏi kệ, đóng gói hoặc in nhãn chưa phải bàn giao. Một doanh nghiệp có thể chọn mốc chứng từ khác, nhưng phải điều chỉnh toàn bộ quy tắc liên quan cho nhất quán.

| Sự việc | Có thể làm thay đổi tồn thực tế tại kho? | Điều cần phân tích |
| :--- | :--- | :--- |
| Khách thêm hàng vào giỏ | Không theo chính sách không giữ tại giỏ của bài | Giỏ thể hiện mong muốn, chưa tạo quyền chiếm hàng. |
| Tạo giữ chỗ hợp lệ | Không | Chỉ chuyển quyền sử dụng một phần hàng đang có. |
| Kho chuyển hàng từ kệ sang bàn đóng gói | Không nếu cùng điểm tồn | Có thể đổi vị trí nội bộ; không được tính là xuất hai lần. |
| Bàn giao kiện ra khỏi kho | Có, giảm | Phải giải phóng hoặc tiêu thụ đúng giữ chỗ gắn với lượng xuất. |
| Nhận hàng trả vào khu kiểm tra | Có, tăng | Tăng tồn thực tế nhưng chưa mặc nhiên tăng khả dụng bán. |
| Phát hiện một chiếc lỗi | Thường không | Đổi phân loại đủ điều kiện bán sang không được bán; hàng vẫn ở kho. |
| Hủy đơn chưa xuất | Không | Thường giải phóng giữ chỗ, không tạo thêm hàng vật lý. |

### 3.2. Hàng đang về và hàng đang giao cần phạm vi riêng

Hàng mua từ nhà cung cấp mới có ngày dự kiến về không phải hàng đã có ở kho. Hàng đã rời kho để giao khách cũng không còn là tồn thực tế tại kho đó theo quy ước đã chọn. Tuy nhiên, doanh nghiệp vẫn cần theo dõi chúng ở đối tượng đang vận chuyển hoặc nghĩa vụ đang thực hiện.

Không nên đổi tên mọi con số thành “tồn thực tế” chỉ để báo cáo toàn mạng cộng được. Có thể lập báo cáo tài sản hoặc hàng trong trách nhiệm doanh nghiệp, nhưng phải chỉ rõ các nhóm và tránh đồng thời tính một kiện ở kho nguồn lẫn trạng thái đang vận chuyển.

Đặt trước hàng chưa về là một mô hình cam kết khác. Nó cần ngày hứa, hạn mức được bán trước và quy tắc thiếu hàng. Không lấy số dự kiến về cộng vào khả dụng giao ngay trong im lặng.

## 4. Tồn không được bán: phân loại nguyên nhân thay vì gom một số khó giải thích

### 4.1. Không được bán theo trạng thái hàng

Ví dụ về hàng đang có nhưng chưa được phép bán:

- Hàng trả về đang chờ kiểm tra chất lượng.
- Hàng hỏng, hết hạn hoặc không đạt điều kiện công bố.
- Hàng có yêu cầu tạm dừng bán hoặc thu hồi đã có hiệu lực.
- Hàng đang kiểm định hoặc chờ quyết định xử lý.
- Hàng không có quyền phân phối trong phạm vi đang xét.

Mỗi loại cần người chịu trách nhiệm, điều kiện đi vào/đi ra và bằng chứng. “Chờ kiểm tra” khác “loại bỏ”: hàng ở nhóm đầu có thể trở lại bán được sau khi đạt kiểm tra, nhóm sau phải có luồng xử lý phù hợp chứ không tự quay về bán khi có đơn mới.

### 4.2. Không bán cho yêu cầu này không đồng nghĩa hàng bị lỗi

Có những hạn chế thuộc **chính sách cấp hàng**, không thuộc chất lượng vật lý:

| Hạn chế | Bản chất | Cách biểu diễn cần làm rõ |
| :--- | :--- | :--- |
| Đệm an toàn 2 chiếc | Phần hàng tốt chưa mở cho yêu cầu mới | Giữ trong hàng đủ điều kiện, nhưng trừ khỏi lượng được cấp theo chính sách. |
| Chỉ bán tại cửa hàng | Hạn chế kênh | Không khả dụng cho web, nhưng có thể khả dụng tại quầy. |
| Không giao tới vùng Z | Hạn chế phương án đáp ứng | Hàng vẫn tốt; yêu cầu đến vùng Z không dùng được điểm tồn đó. |
| Dành hạn mức cho kênh đối tác | Phân chia quyền cấp | Cần biết đây là hạn mức cố định hay dùng chung, có được mượn chéo không. |
| Hàng trưng bày có điều kiện | Sản phẩm/quy cách bán khác | Không tự gộp với hàng mới nguyên hộp nếu cam kết khác nhau. |

Không thể cộng mọi cờ hạn chế thành nhiều số rồi trừ hết. Một chiếc vừa thuộc lô chờ kiểm tra vừa bị tạm dừng bán vẫn chỉ là **một chiếc không được dùng**, không phải hai chiếc bị chặn.

Cách phân tích an toàn là xác định đơn vị hoặc tập số lượng, xét điều kiện hợp lệ, rồi tổng hợp theo các nhóm không chồng lấn. Nếu báo cáo cho phép một món có nhiều nguyên nhân, cần phân biệt rõ **đếm số đơn vị** và **đếm lượt nguyên nhân**.

### 4.3. Ai được chuyển hàng trở lại bán?

Đặc tả cần trả lời:

- Bộ phận nào có quyền xác nhận hàng đạt chất lượng?
- Có cần kết quả kiểm tra theo từng đơn vị/lô hay cho phép một quyết định theo số lượng?
- Quyết định hiệu lực ở kho nào, biến thể nào và bao nhiêu đơn vị?
- Hàng vẫn có hạn chế khác sau khi bỏ một lý do chặn hay không?
- Nếu sự kiện đạt kiểm tra gửi lại, khả dụng có tăng lần hai không?

Không cho nút “mở bán” của nhân viên chăm sóc khách hàng thay cho bằng chứng nhập kho đạt chất lượng, trừ khi doanh nghiệp chủ động giao quyền đó và có kiểm soát tương ứng.

## 5. Tồn giữ chỗ: quyền sử dụng hàng cần chủ sở hữu và vòng đời

### 5.1. Giữ chỗ không phải một lần xuất kho

Giữ chỗ là quyền dành một lượng hàng cho một phạm vi nghiệp vụ, chẳng hạn lần xác nhận mua, dòng đơn hoặc phân bổ thực hiện. Trong mô hình giữ hàng đang có của bài, nó chuyển một phần hàng tốt từ **tự do** sang **đã dành**, không làm hàng biến mất khỏi kho.

Một giữ chỗ đủ nghĩa cần chỉ rõ:

| Thông tin | Vì sao cần |
| :--- | :--- |
| Mã giữ chỗ và tham chiếu ý định/đơn/dòng | Truy ai đang chiếm lượng hàng; tránh tạo giữ mới khi yêu cầu gửi lại. |
| Biến thể, đơn vị và điểm tồn | Không dùng giữ một biến thể/kho để chứng minh quyền ở nơi khác. |
| Số lượng và trạng thái hiện tại | Phân biệt đang giữ, đã tiêu thụ, đã giải phóng, hết hiệu lực. |
| Mốc bắt đầu và điều kiện hết hiệu lực | Biết lúc nào yêu cầu khác có thể được cấp hàng. |
| Phiên bản hoặc căn cứ quyết định | Phân xử chấp nhận đơn cạnh tranh với hết hạn/hủy. |
| Quan hệ với lần xuất | Chứng minh lượng xuất đã dùng đúng quyền, không vừa xuất vừa trả giữ chỗ vào bán. |

Đơn hàng có 3 chiếc nhưng đã tách giao 2 chiếc không có nghĩa giữ chỗ còn 3. Phải đối chiếu phần đã xuất, phần còn giữ và phần đã giải phóng theo từng phân bổ.

### 5.2. Chọn sự kiện tạo giữ chỗ

Có thể gặp các chính sách khác nhau: giữ ngay khi vào giỏ, khi bắt đầu thanh toán, khi khách xác nhận hoặc khi cửa hàng chấp nhận. Không có một mốc đúng cho mọi mô hình. Đội phân tích phải chỉ rõ mốc được chọn và hệ quả.

Bài dùng chính sách:

1. Thêm giỏ và báo giá không giữ hàng.
2. Khi xử lý một lần xác nhận mua hợp lệ, hệ thống thử dành lượng cần thiết.
3. Quyền giữ tạm có thời hạn rõ nếu đang chờ điều kiện bắt buộc.
4. Khi chấp nhận đơn, quyền giữ được chuyển theo cam kết thực hiện; không tiếp tục áp dụng nhầm bộ đếm hết hạn của giữ tạm.
5. Bàn giao hàng tiêu thụ quyền giữ tương ứng; hủy chưa xuất hoặc kết thúc không chấp nhận sẽ giải phóng đúng phần còn hiệu lực.

Nút “đã thanh toán” không phải bằng chứng có giữ hàng. Nếu tiền đến sau khi giữ tạm hết hiệu lực, phải xử lý theo chính sách thu muộn và kiểm tra lại quyền hàng, không tự chiếm giữ đã cấp hợp lệ cho người khác.

### 5.3. Giữ chỗ cho hàng tương lai phải tách riêng

Nếu doanh nghiệp cho giữ theo đợt hàng sẽ về, đó là phân bổ đối với **nguồn cung tương lai**. Không đặt lượng đó vào cùng mẫu số hàng hiện có rồi kiểm tra bằng công thức của giữ hàng đang có. Cần thể hiện loại nguồn, ngày hứa, mức chắc chắn và xử lý thiếu nguồn.

Một bản tổng hợp có thể cho biết đã cam kết 20 chiếc cho đợt về sau, trong khi kho hiện có 5. Điều này không tự là bán vượt tồn nếu đúng mô hình đặt trước; nhưng sẽ gây hiểu sai nghiêm trọng nếu màn hình gọi 20 là “đang giữ từ kho hiện tại”.

## 6. Tồn khả dụng: kết quả của một câu hỏi cấp hàng

### 6.1. Mô hình số lượng không chồng lấn

Với một biến thể, một điểm tồn và một mốc đồng nhất, ký hiệu:

- `H`: tồn thực tế theo sổ.
- `B`: phần trong `H` không đủ điều kiện bán thông thường.
- `E`: hàng đang có đủ điều kiện bán, đã loại `B`.
- `R`: phần của `E` đang giữ chỗ có hiệu lực từ nguồn hiện có.
- `F`: phần hàng đủ điều kiện chưa giữ.
- `S`: phần chính sách chưa mở cho yêu cầu mới trong `F`, chẳng hạn đệm an toàn.
- `A`: lượng được cấp cho yêu cầu mới trong phạm vi chính sách đó.

Khi các nhóm đã được định nghĩa đúng:

```text
H = B + E
E = R + F
A = max(0, F - S)
```

Suy ra trong chính mô hình này:

```text
A = max(0, H - B - R - S)
```

Điều kiện quan trọng là `B`, `R` và `S` không đại diện ba lần đếm cùng một đơn vị. `S` chỉ nằm trong phần tự do `F`, không gồm hàng đã giữ hay đã bị chặn.

Nếu doanh nghiệp báo `available` là `E` đã trừ `R`, không được trừ `R` thêm lần nữa khi hiển thị cho web. Tên trường là không đủ; phải đọc định nghĩa, phạm vi và mốc cập nhật của nguồn.

### 6.2. Ví dụ ngắn

Kho có 12 bình: 3 bình đang chờ kiểm tra, 4 bình tốt đã giữ cho đơn, chính sách giữ đệm 2 bình trong số hàng tốt còn tự do.

| Chỉ tiêu | Số bình | Cách giải thích |
| :--- | ---: | :--- |
| `H` | 12 | Tất cả bình đang ở kho theo sổ. |
| `B` | 3 | Chưa được bán vì chưa đạt kiểm tra. |
| `E` | 9 | 12 − 3, gồm cả phần đã giữ. |
| `R` | 4 | Đã dành cho các cam kết hợp lệ. |
| `F` | 5 | 9 − 4, hàng tốt chưa giữ. |
| `S` | 2 | Phần đệm chưa mở cho người mua mới. |
| `A` | 3 | Có thể cấp thêm tối đa 3 theo chính sách đang áp dụng. |

Nhân viên nói “kho có 12” đúng ở cột `H`; khách không vì thế được đặt 12. Nhân viên nói “còn 5 hàng tốt chưa giữ” cũng chưa đủ để bán 5 nếu đệm vẫn hiệu lực.

### 6.3. Chặn số âm hiển thị không sửa được dữ liệu mâu thuẫn

Công thức `max(0, F - S)` chỉ diễn đạt việc không hứa một số lượng âm cho yêu cầu mới. Nó không cho phép che các bất biến bị phá vỡ.

Nếu `H = 5`, `B = 2` nhưng `R = 4`, hàng đủ điều kiện chỉ là 3 mà đang giữ 4. Màn hình hiển thị `A = 0` là chưa đủ. Phải tạo dấu hiệu thiếu bảo đảm 1 đơn vị, xác định các giữ chỗ bị ảnh hưởng và ngăn tiếp tục cấp hàng sai. Không tự âm thầm hủy một đơn để làm số đẹp lại.

Tương tự, nếu đặt đệm 5 trong khi `F = 2`, cần hiểu là chính sách không mở cấp mới, không phải đang có 5 chiếc vật lý để trừ. Quy tắc báo cáo phải nói rõ đệm cấu hình và lượng thực tế bị loại khỏi cấp mới.

### 6.4. Khả dụng phụ thuộc phương án thực hiện

Có 3 chiếc khả dụng toàn mạng không đảm bảo nhận được yêu cầu “3 chiếc, một kiện, giao ngày mai”. Cần kiểm tra:

- Có điểm tồn hợp lệ nào đáp ứng đủ nếu không cho tách giao không?
- Có được gom từ nhiều điểm không, và điều đó có đổi phí hoặc thời gian đã hứa?
- Một SKU thành phần có cần phục vụ nhiều bộ sản phẩm cùng lúc không?
- Các kênh có dùng chung nguồn, hay đã tách hạn mức không chồng lấn?
- Địa chỉ, phương thức giao hoặc giới hạn vận chuyển có làm một phần nguồn không dùng được không?

Nếu hai kênh đều nhìn thấy 3 chiếc từ một nguồn chung, không được cộng thành 6. Hai màn hình có thể cùng quảng bá một nguồn, nhưng mọi quyết định cấp cuối phải bảo vệ cùng một giới hạn.

Sơ đồ sau nối các quyết định về hàng hiện có. Mỗi nhánh chỉ áp dụng trên đúng lượng và chứng từ được xác nhận, không phải mỗi lần nhận bản tin:

```mermaid
flowchart TD
    S["Chốt biến thể, kho, đơn vị và mốc bằng chứng"] --> E["Tách hàng không được bán và hàng đủ điều kiện"]
    E --> F["Loại giữ hiệu lực và áp dụng chính sách cấp mới"]
    F --> G{"Đủ lượng cho yêu cầu mới?"}
    G -- "Không" --> X["Không hứa đủ; trả kết quả hoặc phương án khác"]
    G -- "Có" --> R["Cấp một quyền giữ: H không đổi, R tăng"]
    R --> D{"Sự kiện tiếp theo đã xác minh?"}
    D -- "Hủy hoặc hết giữ hợp lệ" --> L["Giải phóng phần chưa xuất: R giảm, H không đổi"]
    L --> F
    D -- "Bàn giao phần đã giữ" --> O["H và R cùng giảm đúng lượng xuất"]
    O -- "Nếu có hàng trả đã nhận" --> T["Nhận trả vào kiểm tra: H và B cùng tăng"]
    T --> Q{"Đạt và hết mọi hạn chế?"}
    Q -- "Có" --> A["B giảm; hàng tốt tự do tăng, H không tăng thêm"]
    A --> F
    Q -- "Không" --> B["Giữ phần không được bán và bằng chứng xử lý"]
```

Phê duyệt trả hoặc hoàn thành tiền hoàn không thay thế các bước nhận trả và kiểm tra trên sơ đồ. Một bản gửi lại của cùng chứng từ không đi lại nhánh tác động lần hai.

## 7. Bảng tác động: sự kiện nào đổi số nào?

Bảng sau dùng mô hình hàng hiện có, đệm giữ nguyên và hàng xuất từ phần đã giữ. Ký hiệu `q` là lượng dương hợp lệ; mỗi dòng chỉ áp dụng một lần cho đúng chứng từ nguồn.

| Sự kiện được xác nhận | `H` | `B` | `R` | `F` | Khả dụng cần hiểu thế nào? |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Nhập `q` hàng tốt, không giữ trước | +q | Không đổi | Không đổi | +q | Có thể tăng sau khi các hạn chế khác đã kiểm tra. |
| Nhập `q` hàng chờ kiểm tra | +q | +q | Không đổi | Không đổi | Chưa tăng. |
| Thử giữ thành công `q` từ hàng tự do | Không đổi | Không đổi | +q | −q | Giảm tương ứng trong phạm vi nguồn. |
| Giải phóng `q` giữ chỗ còn hiệu lực | Không đổi | Không đổi | −q | +q | Có thể tăng, trừ khi có hạn chế khác. |
| Bàn giao `q` hàng đã giữ | −q | Không đổi | −q | Không đổi | Không giảm lần hai chỉ vì hàng rời kho. |
| Phát hiện `q` hàng tự do bị lỗi | Không đổi | +q | Không đổi | −q | Có thể giảm; không phải mất vật lý. |
| Xác nhận `q` hàng chờ kiểm tra đạt | Không đổi | −q | Không đổi | +q | Có thể tăng nếu không còn lý do chặn khác. |
| Nhận trả `q` vào khu kiểm tra | +q | +q | Không đổi | Không đổi | Chưa tăng. |
| Hoàn tiền cho khách | Không đổi | Không đổi | Không đổi | Không đổi | Không tự tạo hàng bán được. |
| Hủy phần chưa xuất | Không đổi | Không đổi | Giảm đúng giữ còn lại | Tăng phần được giải phóng | Không cộng thêm `H`. |

Nếu hàng bị lỗi nằm trong phần đã giữ, không dùng dòng “phát hiện hàng tự do bị lỗi” một cách máy móc. Phải xác định quyền giữ nào mất bảo đảm, tìm nguồn thay thế nếu được phép hoặc mở ngoại lệ thực hiện. Việc đổi phân loại không được để cùng một đơn vị vừa nằm trong `B` vừa tiếp tục được tính vào `R` hợp lệ mà không có cảnh báo.

Thông báo “đã giao khách” có thể cập nhật trạng thái thực hiện, nhưng nếu kho đã ghi nhận giảm `H` tại bàn giao thì không giảm lần nữa. Một hệ thống chọn mốc giảm khác phải ghi rõ, không áp dụng đồng thời cả hai.

## 8. Ví dụ hoàn chỉnh: một đơn tách giao rồi trả một phần

### 8.1. Dữ kiện và chính sách

Cửa hàng dùng một kho K1, không cho bán trước, không giữ tại giỏ. Các biến thể là hàng độc lập, đơn vị chiếc. Tất cả số tiền dưới đây bằng đồng, không có thuế hoặc phí bổ sung ngoài khoản đã nêu.

| Mã hàng | Tồn thực tế `H` | Không được bán `B` | Giữ cho đơn cũ `R` | Hàng tốt tự do `F` | Đệm `S` | Khả dụng `A` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Áo A | 10 | 2 | 3 | 5 | 1 | 4 |
| Bình B | 4 | 1 | 1 | 2 | 1 | 1 |

Khách tạo lần xác nhận `PI-2101`, mua 2 áo A và 1 bình B. Chính sách chấp nhận đủ toàn bộ đơn; nếu không giữ đủ cả hai dòng thì chưa chấp nhận một phần trong im lặng. Cùng `PI-2101` và cùng nội dung gửi lại chỉ khôi phục kết quả; không giữ thêm.

Giá đã chốt:

| Dòng | Lượng | Đơn giá | Tiền trước giảm | Giảm cấp đơn phân bổ | Tiền hàng thực trả |
| :--- | ---: | ---: | ---: | ---: | ---: |
| L1 — Áo A | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2 — Bình B | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | 3 | — | 800.000 | 80.000 | 720.000 |

Phí giao toàn đơn 30.000, không tăng khi kho tự tách giao. Tổng được thu là 750.000. Chính sách ca cho trả một phần theo phân bổ gốc; không thu hồi ưu đãi phần khách giữ, không hoàn phí giao. Mỗi áo có tiền thực trả 270.000.

### 8.2. Chấp nhận đơn và kiểm soát gửi lại

Hệ thống dành được 2 áo và 1 bình theo đúng phạm vi, sau đó chấp nhận đơn `O-2101`. Đây là tác động của một ý định mua, không phải một tác động cho mỗi lần truyền.

| Mốc | Áo A: `H/B/R/F/A` | Bình B: `H/B/R/F/A` | Điều đã xảy ra |
| :--- | :--- | :--- | :--- |
| T0 — Trước yêu cầu | 10 / 2 / 3 / 5 / 4 | 4 / 1 / 1 / 2 / 1 | Số ban đầu. |
| T1 — Giữ và chấp nhận O-2101 | 10 / 2 / 5 / 3 / 2 | 4 / 1 / 2 / 1 / 0 | Tồn vật lý không đổi; quyền cấp mới giảm. |
| T2 — Gửi lại PI-2101 | 10 / 2 / 5 / 3 / 2 | 4 / 1 / 2 / 1 / 0 | Trả O-2101, không tạo thêm giữ chỗ. |

Ở T1, khách khác vẫn có thể thấy trang sản phẩm cũ báo bình còn hàng. Khi thử cấp từ cùng nguồn, họ không còn được lấy một bình mới theo chính sách đệm. Không được dùng việc trang chưa cập nhật làm lý do phá giữ của O-2101.

Tiền thu thành công 750.000 được liên kết với đơn. Sự kiện thu không trừ `H` hoặc tạo thêm `R`: việc cấp hàng đã có bằng chứng riêng.

### 8.3. Hai lần giao không trừ khả dụng hai lần

Kho tách thực hiện thành:

- S1: 1 áo A và 1 bình B.
- S2: 1 áo A còn lại.

Khi chuẩn bị S1, các món vẫn trong kho và vẫn được giữ. Khi bàn giao S1, `H` và `R` của từng mã cùng giảm đúng lượng xuất. Các giữ chỗ của đơn cũ trong dữ kiện vẫn còn hiệu lực, không bị tác động bởi O-2101.

| Mốc | Áo A: `H/B/R/F/A` | Bình B: `H/B/R/F/A` |
| :--- | :--- | :--- |
| Sau bàn giao S1 | 9 / 2 / 4 / 3 / 2 | 3 / 1 / 1 / 1 / 0 |
| Sau bàn giao S2 | 8 / 2 / 3 / 3 / 2 | 3 / 1 / 1 / 1 / 0 |

Khả dụng không giảm thêm tại bàn giao vì hàng đã bị loại khỏi cấp mới khi giữ chỗ. Tồn thực tế giảm phản ánh hàng rời kho; tồn giữ giảm phản ánh quyền đã được tiêu thụ. Nếu chỉ giảm `H` mà giữ nguyên `R`, hệ thống sẽ trừ cùng lượng hai lần khỏi khả dụng. Nếu chỉ giảm `R` mà chưa giảm `H`, nó có thể mở bán trở lại hàng đang trên đường giao.

Thông báo bàn giao S1 gửi lại phải dẫn về cùng chứng từ. Không giảm lần nữa và không phát hành thêm một giao dịch kho độc lập chỉ vì có mã thông báo mới.

### 8.4. Nhận trả và kiểm tra chất lượng

Khách đã nhận đủ 2 áo, 1 bình. Sau đó được chấp thuận trả 1 áo thuộc S1; yêu cầu trả `RET-2101` không làm hàng tự quay về kho. Cửa hàng nhận áo vào khu chờ kiểm tra:

| Mốc | Áo A: `H/B/R/F/A` | Ý nghĩa |
| :--- | :--- | :--- |
| Đã chấp thuận trả, chưa nhận | 8 / 2 / 3 / 3 / 2 | Chưa có chuyển động vật lý. |
| Đã nhận vào khu kiểm tra | 9 / 3 / 3 / 3 / 2 | Có thêm hàng vật lý, nhưng chưa thêm hàng bán được. |
| Kiểm tra đạt, không còn hạn chế khác | 9 / 2 / 3 / 4 / 3 | Chuyển 1 từ không được bán sang tự do. |

Nhánh độc lập nếu kiểm tra xác nhận áo lỗi không được bán: sau nhận trả vẫn là `9 / 3 / 3 / 3 / 2` cho tới quyết định xử lý tiếp. Không cộng nhánh đạt và nhánh lỗi như hai lần nhận hàng.

Tiền được hoàn cho 1 áo là 270.000, dựa trên giá và ưu đãi đã chốt, không dựa trên giá áo hôm nay hay kết quả tăng `A`. Sau hoàn thành công, thu ròng là 750.000 − 270.000 = 480.000. Con số này bằng 1 áo giữ lại 270.000 + 1 bình 180.000 + phí không hoàn 30.000.

Trong ca này, đủ điều kiện hoàn theo chính sách khách hàng và đủ điều kiện bán lại theo kiểm tra kho là hai quyết định riêng. Không suy “đã hoàn tiền nên áo phải bán được”, cũng không dùng hàng lỗi để mặc nhiên phủ nhận một quyền hoàn đã được duyệt hợp lệ.

### 8.5. Bản bàn giao cần giải thích được cả hàng và tiền

Một bản tóm tắt cuối nhánh đạt có thể ghi:

> O-2101 phát sinh một lần từ PI-2101, giữ 2 A và 1 B; gửi lại không tạo thêm giữ. S1 và S2 bàn giao tổng 2 A, 1 B, mỗi lượng xuất tiêu thụ đúng giữ tương ứng. RET-2101 nhận lại 1 A vào chờ kiểm tra, sau đó chuyển đạt chất lượng một lần. Hiện tại kho có A: H=9, B=2, R=3, F=4, S=1, A=3; B: H=3, B=1, R=1, F=1, S=1, A=0. Khoản hoàn 270.000 đã thành công; thu ròng đơn 480.000. Không có phép cộng tồn từ riêng việc phê duyệt trả hoặc hoàn tiền.

Trong câu tóm tắt, chữ `B` ở mã hàng Bình B và ký hiệu `B` của lượng không được bán có thể gây nhầm. Khi làm màn hình hoặc tài liệu chính thức, nên dùng tên rõ như `sku` và `non_sellable_qty` thay vì dựa vào ký hiệu ngắn. Ký hiệu trong bài phục vụ tính toán, không phải đề xuất tên trường bắt buộc.

Các quyết định thiết kế quan trọng:

1. Tách số thực tế và số giữ để vừa giải thích vị trí hàng, vừa bảo vệ quyền đơn khác.
2. Giữ đơn vị và phạm vi từng dòng/lần giao để tách giao không biến thành xuất hoặc tính phí hai lần.
3. Nhận trả vào phần không được bán trước khi kiểm tra, để tiền và chất lượng kho không bị nhập nhầm.
4. Giữ phân bổ giá gốc cho hoàn một phần, vì tồn khả dụng hiện tại không quyết định quyền tiền của giao dịch trước.
5. Gắn tác động vào chứng từ nghiệp vụ để bản tin lặp không tạo thêm hàng hoặc tiền.

## 9. Sản phẩm cuối: tranh cấp hàng và khoản tiền đến muộn

Đây là ca độc lập với O-2101. Kho có một món X: `H=1`, không có hàng bị chặn, không giữ trước, không đệm. Do đó khả dụng ban đầu bằng 1. Hai khách P và Q cùng xem trang còn hàng.

Yêu cầu của P được cấp quyền giữ hợp lệ trước. Sau quyết định đó:

```text
H = 1
R = 1
F = 0
A = 0
```

Yêu cầu của Q không được tạo thêm giữ từ cùng nguồn. Các kết quả nghiệp vụ có thể là báo hết, chờ lựa chọn khác hoặc đề nghị đặt trước theo chính sách riêng. Không âm thầm chấp nhận đủ ngay chỉ vì giỏ của Q được tạo trước khi P đặt.

### 9.1. Quyền giữ của P hết hiệu lực trước khi tiền được xác nhận

Giả sử chính sách giữ tạm chờ thanh toán có thời hạn. Quyền của P hết hiệu lực hợp lệ, được giải phóng; sau đó Q được cấp món cuối và đơn Q được chấp nhận. Tiền của P mới tới sau.

Cần phân tích riêng ba sự thật:

- Nguồn hàng đang bảo vệ cam kết với Q.
- P thực sự đã có một khoản tiền thu thành công cần giải quyết.
- P chưa có quyền mới đối với món X chỉ từ việc tiền đến muộn.

Không tự lấy hàng của Q, không làm tồn âm để khớp tiền, không gọi thông báo tiền là “đã đặt thành công”. Nếu không có nguồn hợp lệ thay thế và P không chấp nhận phương án khác, phải xử lý nghĩa vụ hoàn hoặc phương án đã được công bố, theo đúng kết quả và phạm vi thanh toán.

### 9.2. Hết hạn và chấp nhận cùng cạnh tranh

Không được để luồng chấp nhận nói giữ của P còn hiệu lực trong khi luồng hết hạn đã giải phóng cùng lượng cho Q. Quy tắc cần có đúng một kết quả quyết định cho cùng quyền và phiên bản:

| Quyết định có hiệu lực | Hệ quả |
| :--- | :--- |
| Chấp nhận P thắng trước, giữ tạm đã chuyển thành giữ theo đơn | Tác vụ hết hạn cũ không giải phóng quyền đã chuyển; Q không được cấp món đó. |
| Hết hạn P thắng trước và quyền đã được giải phóng | Xác nhận muộn không tự khôi phục giữ; phải theo luồng khôi phục/kiểm tra lại được phép. |
| Chưa xác định được kết quả | Giữ trạng thái cần xác minh, không giả định đã giải phóng rồi cấp lại hoặc giữ lại lần hai. |

Đặc tả này nói về yêu cầu bảo toàn và kết quả cần chứng minh. Việc triển khai bằng cơ chế kỹ thuật nào thuộc thiết kế giải pháp, không thay thế quyết định nghiệp vụ.

## 10. Những bẫy làm công thức đúng nhưng kết quả bán vẫn sai

### 10.1. Trộn phạm vi và đơn vị

Một thùng có 12 chai không tự biến thành 12 đơn vị lẻ có thể bán nếu kho không cho phá thùng hoặc nhãn bán khác nhau. Chuyển quy cách phải có bằng chứng đổi và bảo toàn đơn vị gốc theo chính sách. Không được vừa giữ 1 thùng vừa giữ 12 chai từ cùng vật chứa.

Với bộ sản phẩm, nguồn của từng thành phần có thể dùng chung với hàng bán lẻ. Nếu bộ cần 1 A + 1 B và cùng B được bán lẻ, số bộ hiển thị từ tính toán không phải một kho mới độc lập. Quyết định cấp phải tránh dành cùng B cho cả bộ và đơn lẻ.

### 10.2. Cộng khả dụng của các kênh dùng chung

Website hiển thị 5, ứng dụng hiển thị 5 không phải doanh nghiệp có 10. Đó có thể là hai bản xem của một nguồn. Nếu chia hạn mức cho từng kênh, phải chỉ rõ tổng quyền cấp, cách chuyển hạn mức và thời điểm chuyển có hiệu lực.

### 10.3. Lỗi kiểm kê làm mất bảo đảm giữ chỗ

Khi giảm tồn do kiểm kê khiến hàng tốt còn ít hơn lượng đang giữ, hệ thống cần chỉ ra phần thiếu bảo đảm. Quy trình xử lý có thể gồm xác minh đếm, chuyển nguồn, đề nghị khách hoặc giải quyết nghĩa vụ, nhưng không tự sửa lịch sử giữ thành không tồn tại.

### 10.4. Chuyển kho và chuyển vị trí

Chuyển vị trí trong cùng điểm tồn không nhất thiết đổi khả dụng. Chuyển giữa hai kho có thể làm nguồn không phục vụ được đơn trong khoảng đang đi. Không cộng hàng đó vào cả kho nguồn và kho đích; cũng không gọi hàng đang đi là sẵn giao tại đích khi chưa được nhận theo quy tắc.

### 10.5. Chấp thuận trả, nhận trả và bán lại

Ba mốc này độc lập. Phê duyệt quyền gửi trả không tạo ra vật thể; nhận trả tạo hàng trong khu kiểm tra; đạt điều kiện bán mới có thể mở cấp. Nếu miễn gửi trả nhưng vẫn hoàn, không có sự kiện nhập kho tương ứng.

### 10.6. Sửa trạng thái tiền để “sửa tồn”

Một khoản thu thất bại không tự nói phải giải phóng ngay mọi giữ của đơn nếu chính sách cho đổi phương thức hoặc còn lần thử khác. Ngược lại, có tiền không chứng minh có hàng. Cần quy tắc phối hợp rõ, không dùng một nhãn toàn đơn thay thế các chứng từ độc lập.

## 11. Dữ liệu và màn hình cần để mọi bên hiểu cùng một con số

### 11.1. Từ điển số lượng

Bản đặc tả của một chỉ tiêu nên có các trường mô tả sau, không nhất thiết là trường lưu trong cơ sở dữ liệu:

| Thành phần đặc tả | Nội dung cần điền |
| :--- | :--- |
| Tên nghiệp vụ | Tồn thực tế, hàng không được bán, giữ hiệu lực, khả dụng cấp mới. |
| Phạm vi | Biến thể, đơn vị, điểm tồn, kênh hoặc phương án đáp ứng. |
| Bao gồm / loại trừ | Có hàng chờ kiểm tra không? Có giữ tương lai không? Đã trừ giữ chưa? |
| Mốc cập nhật | Sự kiện nào làm số thay đổi; mốc hiệu lực và mốc phản ánh. |
| Nguồn và bằng chứng | Nhập, xuất, giữ, giải phóng, kiểm tra, điều chỉnh. |
| Quy tắc trùng / đính chính | Tác động nhận lại được nhận diện thế nào; sửa sai bằng bằng chứng nào. |
| Cách tổng hợp | Cộng được qua chiều nào, chiều nào chồng nguồn. |
| Ngoại lệ | Số âm, giữ thiếu bảo đảm, chứng từ chưa rõ, dữ liệu quá cũ. |

### 11.2. Không buộc mọi người xem cùng một màn hình

- Khách cần biết yêu cầu của mình có thể được đáp ứng và điều kiện hứa, không cần danh sách đơn đang giữ của khách khác.
- Nhân viên bán cần phân biệt hết hàng tốt, hàng còn nhưng đã giữ, và hàng chưa mở cho kênh.
- Kho cần lượng phải chuẩn bị, vị trí, giữ chỗ nguồn, lượng đã xuất và phần chờ kiểm tra.
- Nhân viên hỗ trợ cần thấy trạng thái phục hồi của đúng lần mua, không được giải phóng giữ của đơn khác chỉ để làm một khách hài lòng.
- Người đối soát cần đi từ số tổng đến chứng từ, phát hiện nguồn sai hoặc tác động bị lặp.

Có thể chỉ hiển thị “còn ít” cho khách thay vì số chính xác, nhưng điều kiện cấp hàng ở bước xác nhận vẫn phải bảo vệ nguồn thật. Tránh thông điệp “đã giữ cho bạn” khi hệ thống mới chỉ hiển thị số tồn tham khảo.

### 11.3. Ví dụ hợp đồng đầu ra nghiệp vụ

```json
{
  "sku": "A",
  "location": "K1",
  "unit": "piece",
  "scope": "web_delivery_from_K1",
  "quantity_snapshot": {
    "on_hand": 9,
    "non_sellable": 2,
    "reserved_current_supply": 3,
    "free_eligible": 4,
    "policy_buffer": 1,
    "available_for_new_request": 3
  },
  "meaning": "Current on-hand supply only; inbound supply excluded",
  "evidence_cutoff": "STOCK-SNAPSHOT-2101-AFTER-QC",
  "exceptions": []
}
```

Đây là mẫu bàn giao để thảo luận, không phải API bắt buộc. Điểm quan trọng là tên số và phạm vi không gây hiểu nhầm, có mốc bằng chứng, có chỗ thể hiện ngoại lệ. Không đưa dữ liệu cá nhân của người đang giữ hàng vào bản xem công khai.

## 12. Tiêu chí nghiệm thu theo kết quả có thể đối chiếu

Các tiêu chí dưới đây dùng chính sách và mô hình của bài. Khi chính sách đổi, sửa dữ kiện và kỳ vọng tương ứng, không sao chép mù quáng.

| Mã | Cho trước | Khi | Kết quả cần chứng minh |
| :--- | :--- | :--- | :--- |
| AC01 | H=12, B=3, R=4, S=2 cùng phạm vi | Tính cấp mới | E=9, F=5, A=3; không hiển thị 12 là lượng có thể cấp. |
| AC02 | Giỏ chưa giữ theo chính sách | Khách thêm 2 sản phẩm | H và R không đổi; không nói đã dành hàng. |
| AC03 | Một quyền cấp mới 2 A đã thành công | Nhận lại cùng ý định/cùng nội dung | Cùng kết quả và giữ chỗ; không thêm đơn hoặc R. |
| AC04 | Một món cuối, hai yêu cầu độc lập | Cùng tranh cấp | Tổng giữ hiệu lực từ món đó không vượt 1; bên không được cấp có kết quả rõ. |
| AC05 | Hàng đã giữ 1, vẫn trong kho | In nhãn và đóng gói | Không giảm H chỉ vì có nhãn; giữ vẫn bảo vệ lượng cần giao. |
| AC06 | Bàn giao 1 hàng đã giữ | Ghi chứng từ hợp lệ | H và R cùng giảm 1; F không tăng; không trừ khả dụng lần hai. |
| AC07 | Chứng từ bàn giao đã có tác động | Nhận thông báo trùng | Không giảm H/R lần hai, dù mã lần gửi khác. |
| AC08 | Hủy 1 đơn vị chưa xuất có giữ hiệu lực | Chấp thuận hủy | Giải phóng đúng 1, H không tăng; phần đã xuất không bị “nhập lại” bằng hủy. |
| AC09 | Đã cho phép khách trả 1 | Chưa nhận hàng | H/B/F không tăng từ riêng phê duyệt. |
| AC10 | Nhận 1 hàng trả vào kiểm tra | Xác nhận nhận | H và B tăng 1, A chưa tăng. |
| AC11 | Một hàng trả đạt, còn nguyên ở khu kiểm tra | Quyết định chuyển đạt có hiệu lực | B giảm 1, F tăng 1; thông báo lặp không tăng lần nữa. |
| AC12 | Hoàn tiền một áo của O-2101 | Hoàn thành công 270.000 | Thu ròng 480.000; không tự đổi số tồn. |
| AC13 | Cùng nguồn chia sẻ cho web và ứng dụng | Cả hai kênh thử cấp | Không cộng đôi nguồn; giữ tổng đáp ứng giới hạn chung. |
| AC14 | Kiểm kê làm E=3 nhưng R=4 | Chốt điều chỉnh đã duyệt | Cảnh báo thiếu bảo đảm 1, không chỉ che bằng A=0; có phạm vi xử lý. |
| AC15 | Hàng P hết giữ hợp lệ, đã cấp cho Q | Tiền P đến muộn | Không tước hàng Q hoặc tự tái giữ; xử lý nghĩa vụ tiền riêng. |
| AC16 | Một chiếc có hai lý do không được bán | Tổng hợp tồn | Hàng đó chỉ bị loại một lần; bỏ một lý do chưa chắc mở bán. |

Không chỉ kiểm tra nhãn “hết hàng” hay “còn hàng”. Mỗi ca cần đối chiếu tác động vào sổ hàng, giữ chỗ, đơn và tiền theo đúng phạm vi có liên quan.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Dùng tồn thực tế làm số bán mới | Nhận thêm đơn từ hàng lỗi hoặc đã giữ. | Tách B/R/chính sách cấp và chỉ rõ khả dụng của yêu cầu. |
| Trừ giữ chỗ khỏi số đã trừ giữ sẵn | Báo hết giả, bỏ lỡ đơn hợp lệ. | Lập từ điển số; chứng minh công thức của trường nguồn trước khi dùng. |
| Cộng lại vật lý khi hủy chưa xuất | Tạo hàng ảo. | Hủy chỉ giải phóng phần giữ chưa tiêu thụ; H giữ nguyên. |
| Giảm khả dụng ở giữ rồi giảm lại ở bàn giao | Trừ cùng quyền hai lần. | Bàn giao đồng thời giảm H và R theo chứng từ; đối chiếu F. |
| Mọi hàng trả về đều bán lại | Hứa hàng chưa kiểm tra hoặc lỗi. | Nhận vào nhóm chặn; chỉ chuyển đạt bằng quyết định hợp lệ. |
| Giảm tồn thêm ở “đã giao khách” sau khi đã giảm ở bàn giao | Mất tồn trên sổ dù không mất thêm hàng. | Chọn một mốc xuất kho, còn giao khách cập nhật trục thực hiện. |
| Xem cùng giỏ là cùng lần mua | Gộp nhầm đơn mua thêm có chủ ý. | Dùng danh tính xác nhận và nội dung bất biến, tách yêu cầu mới. |
| Xem thu thành công là giữ thành công | Lời hứa thiếu hàng sau thanh toán muộn. | Đối chiếu quyền cấp hàng và giải quyết tiền theo nhánh thực tế. |
| Cộng tồn hai kênh dùng chung nguồn | Bán gấp đôi nguồn. | Mô tả nguồn chia sẻ/hạn mức độc lập và cửa cấp chung. |
| Trừ một món nhiều lần theo nhiều cờ chặn | Khả dụng thấp giả hoặc âm. | Tổng hợp tập hàng không chồng lấn; lý do là quan hệ riêng. |
| Chỉ chặn số âm hiển thị | Che giữ chỗ không còn bảo đảm. | Theo dõi bất biến và mở ngoại lệ có chủ thể chịu trách nhiệm. |
| Cho nhân viên sửa số tổng để xử lý khiếu nại | Mất chứng từ và quyền của đơn khác. | Điều chỉnh có phạm vi, lý do, quyền và readback tác động. |

## Bài thực hành

Các ca sau độc lập với nhau và độc lập với O-2101. Tự dựng bảng trước khi mở phần đối chiếu.

### Bài 1. Con số 18 có bán được 18 không?

Một kho có 18 hộp C. Trong đó 4 hộp chờ kiểm tra, 2 hộp hỏng, hai nhóm không chồng nhau. Có 5 hộp tốt đang giữ cho đơn; giữ đệm 2 hộp trong phần hàng tốt còn tự do. Không có hàng đang về được phép bán trước.

Yêu cầu:

1. Tính H, B, E, R, F, S và A.
2. Khách mới muốn 6 hộp: theo chính sách đủ toàn bộ, có thể chấp nhận ngay không?
3. Sau đó 2 hộp chờ kiểm tra đạt và không còn hạn chế khác. Tính lại khả dụng.
4. Vì sao việc mở trạng thái “đạt” cho cùng 2 hộp lần nữa không tăng thêm khả dụng?

<details>
<summary>Tự đối chiếu bài 1</summary>

Ban đầu H=18; B=4+2=6; E=12; R=5; F=7; S=2; A=5. Không đủ cấp 6 theo chính sách đủ toàn bộ. Có thể đề nghị số lượng/phương án khác nhưng cần quyết định khách, không tự giảm đơn.

Khi 2 hộp đạt: H vẫn 18, B=4, E=14, R=5, F=9, A=7. Đây là chuyển phân loại, không phải nhập thêm 2 hộp. Cùng quyết định chất lượng lặp lại không có thêm tác động, vì hai hộp đã chuyển khỏi nhóm chờ; phải nhận diện đúng phạm vi và bằng chứng, không chỉ số lần nhận bản tin.

</details>

### Bài 2. Tách giao, hủy phần còn lại

Mã D tại K2 có H=9, B=1, R=2 của đơn cũ và đệm S=1. Một đơn mới O-D cần 3 chiếc, giữ thành công đủ 3. Sau đó kho bàn giao 2 chiếc của O-D; khách hủy chiếc còn lại trước khi xuất. Các chứng từ đều hợp lệ, không phát sinh hàng lỗi mới.

Yêu cầu:

1. Tính chuỗi H/B/R/F/A tại bốn mốc: ban đầu, sau giữ, sau bàn giao 2, sau hủy 1.
2. Giải thích vì sao hủy không tăng H.
3. Nhận lại thông báo bàn giao 2 chiếc phải dẫn đến kết quả gì?

<details>
<summary>Tự đối chiếu bài 2</summary>

| Mốc | H | B | R | F | A |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Ban đầu | 9 | 1 | 2 | 6 | 5 |
| Giữ thêm 3 | 9 | 1 | 5 | 3 | 2 |
| Bàn giao 2 đã giữ | 7 | 1 | 3 | 3 | 2 |
| Giải phóng 1 do hủy | 7 | 1 | 2 | 4 | 3 |

Chiếc bị hủy chưa rời kho, nên không có gì nhập thêm. Chỉ bỏ quyền giữ của O-D còn hiệu lực; R cuối là 2 của đơn cũ. Bản tin bàn giao lặp phải trả cùng chứng từ hoặc kết quả đã ghi, không giảm H xuống 5 và không tiêu thụ giữ của đơn cũ.

</details>

### Bài 3. Hoàn tiền rồi hàng vẫn chưa bán được

Đơn O-E đã thu 660.000: hai sản phẩm E giá thực trả sau phân bổ là 300.000 mỗi chiếc, phí giao 60.000. Khách trả một chiếc; chính sách ca cho hoàn 300.000 và không hoàn phí. Trước khi nhận trả, kho có H=5, B=1, R=2, S=0. Hàng trả được nhận vào khu kiểm tra, sau đó xác nhận không đạt để bán lại. Không có chuyển động kho khác.

Yêu cầu:

1. Tính tồn trước và sau nhận trả, rồi sau kết luận chất lượng.
2. Tính thu ròng nếu khoản hoàn thành công; so với giá trị khách giữ và phí.
3. Khi nhận lại thông báo hoàn thành công của cùng giao dịch, những số nào không được tăng/giảm lần nữa?
4. Có thể suy tiền hoàn bằng giá hiện tại 350.000 của E không?

<details>
<summary>Tự đối chiếu bài 3</summary>

Ban đầu E đủ bán=4, F=2, A=2. Nhận trả làm H=6, B=2, E=4, R=2, F=2, A=2. Kết luận không đạt giữ nguyên các số đó trong phạm vi chưa xử lý vật lý tiếp; nó không biến hàng thành bán được.

Thu ròng là 660.000−300.000=360.000, bằng một sản phẩm giữ lại 300.000 và phí 60.000. Thông báo hoàn lặp không tạo khoản hoàn mới, không giảm thu ròng thêm và không tăng H/F/A. Tồn không thay đổi chỉ từ kết quả tiền. Giá 350.000 hiện tại không thay cam kết 300.000 của đơn cũ theo chính sách đã cho.

</details>

### Bài 4. Món cuối có hai màn hình và ba kết quả

Một món F có H=1, B=0, R=0, S=0. Web và ứng dụng cùng dùng nguồn này. Giữ tạm của khách M được cấp, nhưng phản hồi tới máy M bị mất. Một bản gửi lại dùng đúng ý định mua và dữ kiện cũ. Sau đó xuất hiện thông báo thu tiền của M, trong khi kết quả cạnh tranh giữa hết hạn giữ và chấp nhận đơn cần xác minh. Khách N cũng muốn món F.

Yêu cầu bàn giao:

1. Viết quy tắc cho bản gửi lại của M và kết quả cấp mới cho N khi giữ M vẫn hiệu lực.
2. Tách hai nhánh độc lập: chấp nhận M thắng trước hết hạn; hoặc hết hạn M thắng rồi N được cấp hợp lệ trước khi tiền M tới.
3. Nêu cách xử lý khi chưa xác định nhánh nào đã xảy ra.
4. Viết ba tiêu chí Given–When–Then chứng minh không có giữ trùng, không tước hàng sai và tiền đến muộn không tự tạo quyền hàng.

<details>
<summary>Tự đối chiếu bài 4</summary>

Bản gửi lại cùng ý định và nội dung phải khôi phục đúng lần xử lý của M; không thêm giữ, đơn hoặc khởi tạo thu độc lập. Khi giữ M còn hiệu lực, H=1/R=1/F=0/A=0; N không được cấp từ món đó chỉ vì ứng dụng còn hiện “còn hàng”.

- Nhánh chấp nhận M thắng: quyền giữ chuyển theo cam kết đơn. Tác vụ hết hạn cũ không giải phóng nó. N không được cấp cùng món; tiền M được đối chiếu với đơn M.
- Nhánh hết hạn M thắng và đã cấp N: giữ M đã kết thúc, giữ N có hiệu lực; tiền M tới không tự khôi phục quyền cũ. Nếu không có nguồn/phương án mới được khách chấp nhận, giải quyết nghĩa vụ tiền của M theo chính sách, không chiếm hàng N.
- Khi kết quả chưa rõ: xác minh quyết định, phiên bản và chứng từ của đúng quyền. Không cấp lại trên giả định “chắc hết hạn”, không tạo khóa mới để thử cho xong, không tuyên bố đặt thất bại tuyệt đối chỉ từ mất phản hồi.

Ba tiêu chí mẫu:

1. **Given** giữ M còn hiệu lực cho một F, **When** yêu cầu M gửi lại cùng nội dung và N thử cấp, **Then** chỉ một giữ M tồn tại và N không được cấp F từ nguồn đó.
2. **Given** M đã chấp nhận trước quyết định hết hạn, **When** tác vụ hết hạn cũ tới, **Then** lượng giữ theo đơn không được giải phóng và F không mở lại cho N.
3. **Given** giữ M đã giải phóng hợp lệ và N đã được cấp, **When** thu M được xác nhận muộn, **Then** giữ N không thay đổi; nghĩa vụ tiền M được ghi nhận và giải quyết riêng, không tạo thêm F hoặc hứa giao chưa có nguồn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai số tồn của cùng mã hàng vẫn có thể không cộng hoặc so sánh trực tiếp được?
2. Hàng đã đóng gói nhưng chưa bàn giao có nhất thiết rời tồn thực tế theo mô hình bài này không? Giữ chỗ của nó có còn ý nghĩa gì?
3. Nếu một món vừa chờ kiểm tra vừa bị thu hồi, bỏ cờ chờ kiểm tra có đủ để mở bán không? Vì sao không cộng hai nguyên nhân thành hai món bị chặn?
4. Vì sao H và R cùng giảm khi bàn giao hàng đã giữ, trong khi lượng tự do F không tăng?
5. Hiển thị A bằng 0 có chứng minh mọi đơn đang giữ đều được bảo đảm bằng hàng tốt không?
6. Một khoản hoàn thành công có chứng minh hàng đã về và có thể bán lại không? Cần những bằng chứng nào để tăng khả dụng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Chúng có thể khác biến thể, quy cách, kho, quyền kênh, cách tính hoặc mốc hiệu lực. Chỉ tổng hợp sau khi làm rõ chiều cộng được và loại phần chồng nguồn; cùng tên SKU không chứng minh cùng phạm vi đáp ứng.
2. Không. Bài chọn bàn giao ra khỏi điểm tồn làm mốc giảm H; đóng gói trong cùng điểm chỉ đổi vị trí hoặc tiến độ. Giữ vẫn bảo vệ lượng đó khỏi yêu cầu khác cho đến khi bị tiêu thụ hoặc giải phóng hợp lệ.
3. Chưa đủ nếu thu hồi vẫn hiệu lực. Hai cờ cùng mô tả một đơn vị nên chỉ loại một lần khỏi lượng có thể dùng; điều kiện mở bán phải kiểm tra toàn bộ hạn chế còn hiệu lực, không chỉ cờ vừa thay đổi.
4. Một lượng đã có chủ rời kho nên cả vật lý và quyền giữ tương ứng đều được tiêu thụ. Với E=R+F, hai số cùng giảm bảo toàn F; mở bán lại lượng đã xuất sẽ tạo khả dụng ảo, còn chỉ giảm H sẽ trừ cùng quyền hai lần.
5. Không. Ví dụ hàng tốt E=3 nhưng giữ R=4 vẫn cho A=0 sau chặn âm, trong khi thiếu bảo đảm 1. Cần kiểm tra bất biến, xác định giữ bị ảnh hưởng và xử lý ngoại lệ, không dùng giá trị hiển thị thay bằng chứng nguồn.
6. Không. Tiền hoàn là kết quả nghĩa vụ tài chính; hàng có thể chưa gửi trả, chưa nhận hoặc còn lỗi. Cần chứng từ nhận đúng phạm vi và quyết định chất lượng hợp lệ, đồng thời hết hạn chế khác; mỗi bằng chứng chỉ tác động một lần.

</details>

## Checklist nghiệm thu

- [ ] Mỗi số tồn có biến thể, đơn vị, điểm tồn, phạm vi kênh/phương án và mốc bằng chứng rõ ràng.
- [ ] Phân biệt số trên sổ với số kiểm đếm; điều chỉnh có lý do và không xóa quyền giữ đang bị thiếu bảo đảm.
- [ ] Các nhóm B, R và phần đệm trong F không đếm chồng cùng một đơn vị; nhiều lý do chặn không làm trừ nhiều lần.
- [ ] Tính lại được H=B+E, E=R+F và lượng cấp mới theo chính sách; đã kiểm tra ý nghĩa trường nguồn trước khi trừ giữ.
- [ ] Hàng đang về hoặc đang chuyển được theo dõi riêng, không cộng đồng thời vào hai kho hoặc vào giao ngay trái chính sách.
- [ ] Tạo giữ không làm giảm H; gửi lại cùng ý định và nội dung không thêm đơn, giữ hoặc tác động ưu đãi/tiền độc lập.
- [ ] Bàn giao hàng đã giữ giảm đúng H và R; bản tin giao khách hoặc bàn giao lặp không xuất kho lần hai.
- [ ] Hủy phần chưa xuất chỉ giải phóng đúng giữ còn hiệu lực, không tăng tồn vật lý hoặc tác động giữ của đơn khác.
- [ ] Nhận trả vào kiểm tra tăng H và B; chỉ quyết định đạt cùng việc hết hạn chế khác mới mở khả dụng, không suy từ hoàn tiền.
- [ ] Với O-2101, đối chiếu được các mốc tách giao, nhánh kiểm tra độc lập và thu ròng 480.000 sau hoàn 270.000.
- [ ] Tranh món cuối giữa các kênh và cạnh tranh hết hạn/chấp nhận có một kết quả hiệu lực; tiền muộn không tước quyền khách khác.
- [ ] Màn hình có ngoại lệ thiếu bảo đảm và truy chứng từ; bản xem công khai không lộ dữ liệu của người đang giữ hàng.

## Ghi nhớ

Phân tích tồn kho có ích khi giải thích được **đang có gì, phần nào được phép bán, ai đang có quyền dùng và còn được hứa thêm bao nhiêu**. Một tổng số đẹp không thay thế được bốn câu trả lời ấy, cũng không thay thế được chứng từ khi hàng hoặc tiền đi qua nhiều giai đoạn.

## Tài liệu tham khảo

1. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra cách một nền tảng phân biệt on hand, available, committed, unavailable và incoming; đối chiếu định nghĩa trước khi ánh xạ, không mặc định đệm S của bài được phân loại giống nền tảng.
2. [Shopify Admin GraphQL — InventoryLevel](https://shopify.dev/docs/api/admin-graphql/latest/objects/InventoryLevel): Tra quan hệ giữa mặt hàng, địa điểm và nhiều trạng thái số lượng để kiểm tra phạm vi của một số tổng; đây là ví dụ mô hình dữ liệu, không phải yêu cầu dùng Shopify.
3. [Microsoft Learn — Inventory on-hand list](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-on-hand-list): Tra ảnh hưởng của chiều sản phẩm, lưu trữ và theo dõi lên số tồn hiển thị, cùng khả năng lần về giao dịch để giải thích số tổng. Quy ước xuất, giữ và hoàn trong bài vẫn theo chính sách giả định đã công bố.
