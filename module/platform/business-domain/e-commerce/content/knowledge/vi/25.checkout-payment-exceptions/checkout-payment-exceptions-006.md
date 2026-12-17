# Phân tích tiền vào sau khi đơn đã hủy hoặc hàng đã được giải phóng

> **Trọng tâm bài học:** Phân tích khoản thu được phát hiện sau hủy hoặc giải phóng hàng, rồi xác định đúng tiền phải trả lại và phần đơn còn quyền thực hiện. **Nguyên tắc cốt lõi:** Đơn dừng không xóa tiền thật, còn tiền thật không phục hồi quyền hàng; mỗi khoản thu, lần hoàn và quyền giữ chỉ tạo tác động đúng một lần.

## Mục tiêu học tập

- Phân biệt yêu cầu hủy, hủy có hiệu lực, nhả quyền giữ, giữ hạn mức và khoản thu thật bằng bằng chứng của từng đối tượng.
- Đối chiếu mốc tiền tại nguồn, mốc nhận bằng chứng và mốc quyết định để xử lý thu muộn mà không sửa lịch sử hoặc giành hàng của khách khác.
- Tính giá trị được giữ, tiền còn phải trả và hạn mức hoàn thêm theo từng dòng, khoản thu và lần hoàn đang chờ.
- Thiết kế nhánh hủy toàn bộ, hủy một phần và hai khoản thu thật với kết quả tiền, lượng và quyền nhất quán.
- Viết tiêu chí nghiệm thu và thông tin khách cho hoàn chưa rõ, tác vụ lặp, sản phẩm cuối và đề nghị mua lại.

## 1. Đơn đã đóng nhưng câu chuyện tiền chưa kết thúc

Một khách mua chiếc bình cuối cùng, bắt đầu trả tiền rồi gặp màn hình chờ. Đến hạn, cửa hàng hủy đơn và giải phóng phần hàng đang giữ. Người khác mua chiếc bình đó. Sau đó, nguồn thanh toán xác nhận khoản tiền của khách đầu đã được thu. Nếu chỉ tin trạng thái đơn, cửa hàng có thể bỏ qua khoản thu và giữ tiền không có căn cứ. Nếu chỉ tin trạng thái tiền, cửa hàng có thể mở lại đơn và hứa giao cùng một chiếc bình cho hai người.

Bài toán không phải chọn giữa “tin đơn hàng” và “tin bên thu tiền”. Hai bên mô tả hai sự thật khác nhau. Cửa hàng có thể đã dừng nghĩa vụ bán của đơn cũ, đồng thời vẫn đang giữ tiền cần trả lại khách. Một thiết kế đúng phải biểu diễn và giải quyết được cả hai, không sửa sự thật này để làm sự thật kia trông nhất quán.

Trong bài, “tiền vào” được hiểu trước hết là **một khoản thu từ khách đã có bằng chứng hợp lệ**, không phải mọi thông báo có chữ thành công. Tiền quyết toán từ nhà cung cấp về tài khoản cửa hàng, giữ hạn mức trên thẻ và khoản thu từ khách là các mốc khác nhau. Chúng có thể liên quan tới cùng một giao dịch nhưng không tạo thành ba lần khách trả tiền.

Phạm vi phân tích tập trung vào các quyết định làm thay đổi quyền lợi: có còn được thực hiện đơn hay không, hàng đang thuộc quyền nào, phải giữ lại hoặc trả lại bao nhiêu tiền, và cần nói gì với khách. Không giả định mọi phương thức có cùng vòng đời hủy, thu và hoàn. Những thời lượng, chính sách phí và điều kiện phục hồi trong ví dụ đều là dữ kiện của ca học tập, không phải quy tắc chung cho mọi cửa hàng.

## 2. Tách những tình trạng thường bị gọi chung là “đã hủy”

### 2.1. Hủy yêu cầu, hủy đơn và dừng giao không phải cùng một quyết định

Khách nhấn nút hủy mới tạo ra một yêu cầu. Kho có thể chưa nhận được yêu cầu, đang kiểm tra khả năng dừng hoặc đã bàn giao hàng. Chưa có quyết định chấp nhận hủy thì không được coi toàn bộ giá trị đơn đã trở thành tiền phải hoàn.

| Tình trạng quan sát | Điều đã biết | Điều chưa được tự suy ra |
|---|---|---|
| Khách gửi yêu cầu hủy | Có ý định dừng một phạm vi mua | Đơn đã hủy, kho đã dừng, khách đã được hoàn |
| Hủy toàn bộ được chấp nhận trước giao | Phạm vi bán được dừng theo chính sách đã chốt | Mọi lệnh thu ở nguồn tiền đã bị hủy thành công |
| Hủy một dòng hoặc một số lượng | Quyền thực hiện của đúng phần đó đã thay đổi | Các dòng khác cũng bị hủy hoặc toàn bộ tiền phải trả về 0 |
| Đang kiểm tra dừng một kiện | Có phạm vi hàng đang tranh chấp | Hàng chắc chắn dừng được hoặc chắc chắn đã giao |
| Đơn hết hạn giữ chỗ | Quyền giữ tạm đã kết thúc theo hợp đồng thời hạn | Khách chưa từng trả tiền hoặc mọi nghĩa vụ sau bán đã hết |
| Đã giao rồi được chấp nhận trả | Có một nghiệp vụ hậu mãi theo phần hàng | Lịch sử giao và khoản thu trước đó phải bị xóa |

Một nhãn chung `CANCELLED` không đủ để tính quyền lợi. BA cần biết phạm vi, căn cứ, thời điểm quyết định, phần đã thực hiện, và quan hệ với các yêu cầu trước đó. Cùng một dòng có ba đơn vị hàng, hủy một đơn vị không cho phép hoàn tiền của cả ba.

### 2.2. “Giải phóng hàng” cũng cần bằng chứng và phạm vi

Giải phóng là chấm dứt một quyền giữ còn hiệu lực. Nó không đồng nghĩa tăng tồn vật lý bằng toàn bộ số lượng khách từng đặt. Nếu một phần đã xuất, một phần đã giải phóng và một phần còn giữ, tác vụ phải xác định đúng đoạn quyền chưa kết thúc.

Cần phân biệt ít nhất ba mốc:

1. Cửa hàng quyết định không tiếp tục giữ phần hàng.
2. Lệnh giải phóng được tiếp nhận nhưng kết quả chưa rõ.
3. Nguồn quản lý tồn xác nhận quyền giữ đã kết thúc.

Nếu mốc 2 chưa có kết quả, tác vụ gửi lại phải đối chiếu cùng quyền giữ. Không được cộng tồn thêm một lần mỗi khi chưa nhận được phản hồi. Nếu mốc 3 đã xảy ra, tiền đến sau không tự kéo quyền giữ cũ trở lại; có thể phần hàng đã được người khác giữ hoặc mua hợp lệ.

Giữ chỗ chuyển thành quyền phục vụ đơn đã xác nhận cũng không phải giải phóng ra khả dụng. Một tác vụ hết hạn của quyền tạm không được lấy lại hàng đã chuyển sang thực hiện chỉ vì nó vẫn nhớ thời hạn cũ.

## 3. Xác minh tiền nào thực sự đến và đến theo nghĩa nào

### 3.1. Không dùng một nhãn thành công cho mọi bước tiền

| Bằng chứng hoặc thông tin | Ý nghĩa có thể có | Quyết định cần tránh |
|---|---|---|
| Trang khách quay về có tham số thành công | Giao diện nhận một kết quả hoặc lời báo | Tự ghi tăng tiền và mở lại đơn |
| Nguồn xác nhận đã giữ hạn mức | Có quyền thu trong phạm vi và điều kiện nhất định | Gọi là khoản đã thu rồi đồng thời giải tỏa và hoàn |
| Yêu cầu thu được chấp nhận | Nguồn đã nhận việc xử lý | Báo tiền đã thu chắc chắn khi kết quả còn chờ |
| Khoản thu đã được xác minh | Khách đã bị thu theo ý nghĩa của phương thức | Suy ra đơn đã hủy lại có quyền giao |
| Nguồn chuyển tiền quyết toán cho cửa hàng | Một khoản thu được thanh toán giữa các bên | Cộng thêm một lần vào số khách đã trả |
| Khoản hoàn đã được tiếp nhận | Có một lần thực hiện hoàn đang xử lý | Đánh dấu khách đã nhận lại tiền |
| Khoản hoàn được xác nhận hoàn tất | Nghĩa vụ đã được thực hiện trong đúng số tiền | Xóa khoản thu gốc hoặc cho phép cùng khoản hoàn chạy lại |

Nếu mới giữ hạn mức, phương án có thể là hủy quyền thu hoặc giải tỏa phần chưa thu theo phương thức, không phải hoàn một khoản chưa tồn tại. Nếu đã thu thật, việc dừng đơn không thay thế nghiệp vụ trả tiền. Hai nhánh phải có cách quan sát kết quả riêng.

### 3.2. Xác định đúng giao dịch, đúng nghĩa vụ

Trước khi gán tiền muộn cho một đơn, hồ sơ cần đủ để trả lời:

- Nguồn và tài khoản nhận có đúng môi trường, đúng nhà bán không?
- Mã khoản thu thực tế là gì, thuộc lần thử nào và liên quan nghĩa vụ nào?
- Số tiền và tiền tệ có khớp bằng chứng nguồn không?
- Đây là lần đầu biết khoản thu hay cùng khoản đã xuất hiện qua kênh khác?
- Có khoản hoàn, giải tỏa hoặc biến động tiền liên quan nào đã được xác nhận?
- Đơn được tham chiếu là phiên bản nào, có bị thay đổi phạm vi sau khi tạo lệnh thu không?

Cùng số tiền và cùng mã đơn không chứng minh hai bản tin là một khoản thu. Ngược lại, hai mã thông báo khác nhau có thể cùng nói về một khoản thu. BA cần xác định danh tính nghiệp vụ của khoản thu thay vì đếm số thông báo.

Khoản tiền sai tiền tệ, sai nhà bán hoặc không nhận diện được đơn phải đi vào hồ sơ chưa phân loại đúng trách nhiệm. Không tự quy đổi, ghép vào đơn có số tiền gần giống hoặc hoàn tới tài khoản do một thông báo không xác minh chỉ định. Cũng không bỏ mất khoản tiền chỉ vì chưa tìm được đơn: vấn đề chưa liên kết được vẫn cần chủ sở hữu và bước xử lý tiếp.

## 4. Ba trục thời gian để giải thích vì sao tiền đến muộn

Tiền có thể đã được thu trước khi đơn bị hủy nhưng cửa hàng chỉ biết sau đó. Cũng có thể một lệnh cũ thực sự hoàn tất thu sau quyết định hủy. Hai tình huống có thể cùng cần hoàn tiền, nhưng nguyên nhân và căn cứ xử lý không giống nhau.

| Mốc | Câu hỏi được trả lời | Không thay thế được |
|---|---|---|
| Thời điểm sự kiện tiền tại nguồn | Khoản thu phát sinh khi nào theo bằng chứng nguồn? | Thời điểm cửa hàng đủ căn cứ chấp nhận đơn |
| Thời điểm cửa hàng nhận hoặc tra được kết quả | Khi nào có thể biết sự thật tiền? | Thời điểm khoản thu thực tế phát sinh |
| Thời điểm quyết định đơn hoặc quyền hàng có hiệu lực | Quyết định nhận, hủy, giải phóng nào đã thắng? | Thời điểm nguồn gửi một bản tin |

Ví dụ, tiền thu lúc 10:14, cửa hàng chốt hết hạn lúc 10:15 và chỉ xác minh được tiền lúc 10:17. Không thể tự kết luận “tiền trước hạn nên mở lại”. Phải đọc hợp đồng thời hạn đã công bố: cửa nhận có yêu cầu quyết định xác nhận trước hạn không; có khoảng bảo vệ quyền hàng cho thanh toán chậm không; quyết định hết hạn có hợp lệ không?

Nếu chính sách đã cam kết nhận mọi khoản trả đúng mốc nguồn, hệ thống phải có cách bảo vệ hoặc giải quyết quyền lợi tương ứng. Không được âm thầm đổi sang một chính sách thuận tiện hơn khi sự cố xảy ra. Nếu ca đã chốt rằng hết hạn có hiệu lực khi chưa đủ bằng chứng và hàng đã được giải phóng hợp lệ, tiền có mốc trước đó vẫn không tự cấp quyền lấy lại hàng của người khác. Sai lệch chính sách phải được nhận diện và xử lý có thẩm quyền, không che bằng việc sửa lịch sử thời gian.

Thứ tự nhận tin cũng không phải thứ tự thắng của quyết định. Hai thao tác gần nhau cần một kết quả có thể giải thích được: hoặc quyền hàng được chuyển hợp lệ sang thực hiện trước khi hết hạn, hoặc quyền đã kết thúc và tiền được xử lý theo nhánh thu muộn. Không chấp nhận kết quả vừa xác nhận giao vừa giải phóng cùng một quyền giữ.

## 5. Mô hình trạng thái và quyền cần giữ độc lập

### 5.1. Đơn đã hủy có thể đi cùng trạng thái có tiền phải xử lý

Một mô hình tối thiểu có bốn lớp:

| Lớp | Ví dụ trạng thái hoặc kết quả | Câu hỏi quyết định |
|---|---|---|
| Phạm vi bán | Còn hiệu lực, hủy một phần, hủy toàn bộ, đã thực hiện | Cửa hàng còn được hoặc phải thực hiện phần nào? |
| Quyền hàng | Giữ tạm, chuyển sang thực hiện, đang dừng, đã nhả, đã xuất | Số lượng nào có thể bàn giao mà không xâm phạm quyền khác? |
| Tiền thu | Chưa rõ, chỉ giữ hạn mức, đã thu, thu nhiều lần thật | Có bao nhiêu tiền thật và thuộc các nguồn nào? |
| Nghĩa vụ và thực hiện hoàn | Chưa xác định, đã xác định, đang hoàn, hoàn một phần, hoàn xong | Còn phải trả khách bao nhiêu và đã làm đến đâu? |

Với một đơn hủy trước giao đã nhận tiền muộn, tổ hợp hợp lệ có thể là:

```text
Phạm vi bán:       ĐÃ HỦY TOÀN BỘ
Quyền giữ:         ĐÃ GIẢI PHÓNG ĐÚNG PHẠM VI
Khoản thu:        ĐÃ THU 930.000
Nghĩa vụ hoàn:     CẦN TRẢ LẠI 930.000
Thực hiện hoàn:   ĐANG XÁC MINH KẾT QUẢ LẦN HOÀN HIỆN CÓ
Quyền giao:       KHÔNG CÓ
```

Không cần đổi đơn thành “đang xử lý” chỉ để có chỗ chứa hồ sơ hoàn. Cũng không đổi khoản thu thành thất bại để màn hình đơn hủy trông gọn. Cách tách trên giúp nhân viên trả lời đúng cả “đơn có giao không?” và “tiền của khách đang ở đâu?”.

### 5.2. Sự kiện cuối của một trục không kết thúc mọi trục

Hủy là kết thúc hoặc giảm một phạm vi bán theo quyết định. Nó không tự chấm dứt theo dõi các lệnh tiền đã gửi. Giải phóng là kết thúc quyền giữ được chỉ định, không kết thúc nghĩa vụ hoàn. Hoàn xong là kết thúc một nghĩa vụ tiền cụ thể, không được xóa chứng cứ đã hủy hoặc lịch sử hàng.

BA nên đặt điều kiện hoàn tất hồ sơ ngoại lệ riêng: quyết định đơn rõ, quyền hàng đã được đối chiếu, mọi khoản thu có liên kết, tiền cần trả đã được xử lý đúng tiến độ và khách nhận thông tin phù hợp. Hồ sơ có thể không còn việc ở kho nhưng vẫn còn việc ở nhóm tiền.

## 6. Luồng phân tích từ phát hiện tiền muộn đến kết quả có kiểm soát

Sơ đồ dưới đây tách việc tiếp nhận sự thật tiền khỏi quyết định thực hiện đơn và việc trả lại tiền. Các nhánh tiền chỉ áp dụng sau khi đã xác minh đúng nguồn, nghĩa vụ và tiền tệ như mục 3; khoản chưa liên kết được phải tiếp tục đối chiếu, không tự gán cho đơn gần giống.

```mermaid
flowchart TD
    A["Phát hiện bằng chứng tiền sau hủy hoặc nhả hàng"] --> B{"Đủ căn cứ đã thu thật, đúng nguồn và liên kết?"}
    B -->|Chưa| C["Phân loại và đối chiếu; phần chưa thu xử lý riêng"]
    C -->|Có thêm bằng chứng| B
    B -->|Đủ| D{"Khoản thu thật đã được ghi?"}
    D -->|Rồi| E["Bổ sung bằng chứng; không cộng tiền lần hai"]
    D -->|Chưa| F["Ghi một khoản thu thật, kể cả đơn đã đóng"]
    E --> G["Đọc quyết định đơn và quyền hàng hiện hành"]
    F --> G
    G --> H{"Toàn bộ phạm vi bán đã dừng hợp lệ?"}
    H -->|Có| I["Giữ đơn dừng; xác định D bằng 0 theo chính sách ca"]
    H -->|Không hoặc chỉ dừng một phần| J["Tính D từ phần còn hợp lệ, ưu đãi và phí đã chốt"]
    J --> K["Chỉ đánh giá giao đúng phần còn quyền; không lấy lại hàng đã nhả"]
    I --> L["Tính U; đối chiếu F, B và hạn mức từng nguồn"]
    K --> L
    L --> M{"Có lần hoàn chưa rõ hoặc còn hiệu lực?"}
    M -->|Có| N["Tra đúng lần cũ; giữ B, không mở chồng phần đã dành"]
    M -->|Không| O["Chỉ mở thêm trong phần U chưa dành, đúng nguồn và chính sách"]
    N --> O
    O --> P["Đối chiếu thu, hoàn, quyền hàng và thông tin trước khi đóng hồ sơ"]
```

Ở nhánh dừng toàn bộ, `D = 0` chỉ đúng khi chính sách không giữ lại khoản nào như ca Mộc của bài; nếu có phần đã thực hiện hoặc phí được giữ hợp lệ thì phải tính đúng phạm vi thay vì ép về 0. Sơ đồ là hợp đồng kết quả nghiệp vụ, không cho phép dùng một lần đọc cũ để vượt quyết định hủy, giao hoặc hoàn mới phát sinh. Sáu bước dưới đây diễn giải bằng chứng và điểm kiểm tra của từng cửa.

### 6.1. Bước 1: tiếp nhận sự thật tiền mà không mở lại tác động bán

Khi có bằng chứng mới, xác minh nguồn và danh tính khoản thu. Nếu cùng khoản đã ghi nhận, bổ sung dấu vết thay vì cộng tiền. Nếu là khoản thu thật mới, ghi nhận một lần ngay cả khi đơn đã đóng. Chấp nhận sự thật tiền không đồng nghĩa chấp nhận một ý định mua mới.

Chặn các tác động tự động chỉ dựa vào nhãn thành công: tạo lại đơn, giữ lại sản phẩm, dùng lại lượt mã, phát lệnh giao, gửi thông báo chắc chắn sẽ giao. Nếu thực sự còn phần đơn hợp lệ, quyền giao của phần đó được đánh giá riêng sau khi biết số tiền phân bổ và quyền hàng hiện hành.

### 6.2. Bước 2: đọc quyết định đơn và hiện trạng quyền hàng

Đối chiếu yêu cầu hủy với kết quả chấp nhận, phạm vi lượng đã hủy, phần đã thực hiện và căn cứ hết hạn. Đọc trạng thái quyền giữ thực tế, không chỉ nhìn nhãn trên trang đơn. Một đơn có thể bị hủy nhưng lệnh nhả vẫn chưa rõ; hoặc đơn chưa cập nhật hiển thị nhưng nguồn quyền hàng đã kết thúc.

Nếu có mâu thuẫn chưa giải thích được, giữ quyền giao bị chặn và mở đối chiếu. Không cấp thêm quyền bán để “sửa” tình trạng thiếu dữ liệu. Tác vụ xử lý tiền vẫn tiếp tục ở phần đã đủ bằng chứng, không phải chờ mọi màn hình giống nhau mới nhận tiền thật.

### 6.3. Bước 3: xác định giá trị cửa hàng còn được giữ lại

Dựa vào ảnh chụp đơn, phân bổ ưu đãi, phí và quyết định thay đổi phạm vi. Hủy toàn bộ trước giao theo chính sách hoàn cả phí có giá trị giữ lại bằng 0. Hủy một dòng không đồng nghĩa bằng 0. Phần đã giao hợp lệ hoặc còn tiếp tục thực hiện có thể vẫn mang nghĩa vụ được giữ lại.

Không lấy tổng giỏ hàng hiện tại, bảng giá hôm nay hoặc giá niêm yết của hàng hủy làm căn cứ. Nếu chính sách có điều kiện thay đổi ưu đãi, cần quyết định và dữ liệu đã được chấp thuận; không tự thu hồi ưu đãi bằng một quy tắc mới xuất hiện sau khi tiền đến.

### 6.4. Bước 4: đối chiếu số tiền phải trả lại và lần hoàn đã có

Tổng hợp khoản thu thật, khoản hoàn thành công và các nghĩa vụ/lần hoàn đang xử lý theo từng nguồn. Tìm nghĩa vụ đã được tạo khi chấp nhận hủy hoặc khi phát hiện thu thừa. Tiền đến lại qua một thông báo không tạo thêm nghĩa vụ hoàn.

Nếu có hai khoản thu thật, phải nhận đủ cả hai; một đơn hủy có thể cần hoàn nhiều hơn tổng giá gốc vì khách đã thực sự bị thu hai lần. Giới hạn theo từng khoản thu và số đã hoàn, không dùng tổng đơn như một giới hạn giả che đi phần tiền thứ hai.

### 6.5. Bước 5: thực hiện hoặc tiếp tục hoàn đúng hồ sơ

Nếu chưa có lần hoàn, khởi tạo theo quyền hạn và chính sách đã xác định. Nếu đã có lần hoàn đang chờ hoặc chưa rõ, tra cứu cùng danh tính trước khi tạo lần thay thế. Nếu thất bại có kết luận, nghĩa vụ vẫn còn; lần thử tiếp theo phải gắn với cùng nghĩa vụ và hạn mức còn lại.

Không đưa trạng thái thành công của lời tiếp nhận yêu cầu sang “khách đã nhận tiền”. Cần quan sát nguồn trả về và ý nghĩa kết quả của phương thức. Trường hợp không thể hoàn qua nguồn ban đầu phải có luồng được phê duyệt, xác minh người nhận và kiểm soát hạn mức; không tự lấy tài khoản trong một tin nhắn làm đích hoàn mới.

### 6.6. Bước 6: kiểm tra tác động và đóng đúng phạm vi

Kết quả cần xem cùng lúc: đơn không bị phục hồi ngoài ý định, số hàng đã nhả không tăng thêm, quyền người mua sau không bị lấy lại, khoản thu không tăng giả, khoản hoàn không bị lặp, và thông tin khách đúng mức chắc chắn. Phần chưa xử lý cần người phụ trách, lý do chờ và cửa kiểm tra tiếp theo.

Nếu nguồn hoàn chưa có kết luận, hồ sơ không được đóng với lý do đơn đã hủy. Nếu hoàn đã xong nhưng còn lệnh kho cũ chưa bị vô hiệu theo phạm vi, vẫn phải kiểm tra để tránh giao hàng sau khi trả toàn bộ tiền.

## 7. Tính tiền phải trả lại từ dòng đơn, không từ nhãn đơn

### 7.1. Các đại lượng và giới hạn của công thức

Trong bộ dữ kiện của bài, chỉ xét các khoản thu đã liên kết đúng khách, đúng đơn, cùng tiền tệ; chưa có đảo thu hoặc tranh chấp làm thay đổi giá trị. Khi có biến động đó phải mở rộng hồ sơ bằng nghiệp vụ riêng, không áp dụng công thức thiếu thành phần rồi sửa khoản thu gốc.

- `C`: tổng các khoản thu thật đã xác minh; không cộng lần giao thông báo và không cộng thêm lần quyết toán.
- `F`: tổng tiền hoàn đã xác nhận hoàn tất từ các khoản thu đó.
- `D`: giá trị hợp lệ mà cửa hàng còn được giữ cho phần đơn đã hoặc sẽ thực hiện, gồm phí được giữ theo chính sách.
- `U`: tiền còn phải trả lại sau khi đã xác định đầy đủ phạm vi và quyền lợi của ca.
- `B`: phần của `U` đang được dành cho các lần hoàn còn hiệu lực hoặc chưa rõ kết quả; đây là một phần của nghĩa vụ chưa trả, không phải khoản phải cộng thêm vào nghĩa vụ.

```text
Tiền thu ròng theo lịch sử N = C - F
Tiền còn phải trả lại U      = max(0, N - D)
Hạn mức mở hoàn thêm         = max(0, U - B)
```

`D` không phải số dư khách còn nợ. Khi đã giao hợp lệ toàn bộ phần được giữ lại, `D` không tự về 0. Nếu xóa `D` sau giao, công thức sẽ kết luận phải hoàn cả phần hàng khách đang giữ.

Nếu `N < D`, cửa hàng chưa đủ tiền bảo đảm phần nghĩa vụ theo mô hình trả trước của ca. Không lấy giá trị âm của `U` làm một khoản hoàn âm; cần xét số còn thiếu, chính sách thực hiện và các bằng chứng đang chờ. COD phải theo chính sách thu khi giao, không mặc nhiên dùng cửa đủ tiền trả trước.

### 7.2. Giới hạn theo từng nguồn và tiến độ hoàn

Với nguồn thu `i`, cần biết `C_i`, số hoàn thành công `F_i` và phần đang dành cho lần hoàn chưa có kết luận `B_i`. Hạn mức an toàn để mở thêm trên nguồn đó không vượt `C_i - F_i - B_i`, đồng thời không vượt phần nghĩa vụ được phân bổ cho nguồn. Nếu nguồn có điều kiện hoặc hạn chế khác, phải đưa vào quyết định vận hành.

Một lần hoàn còn chờ không làm tăng `F`. Nó chiếm `B` để ngăn phát hành thêm. Khi hoàn thành công 360.000, `F` tăng 360.000 và `B` giảm 360.000 cùng phạm vi; khi thất bại đã có kết luận và không còn khả năng thực hiện, phần dành được giải quyết theo hồ sơ, nhưng nghĩa vụ `U` không biến mất chỉ vì lần thử lỗi.

Không trừ cả `B` và cùng nghĩa vụ một lần nữa khi giải thích số còn phải trả. Ví dụ `C = 930.000`, `F = 0`, `D = 0`, `U = 930.000`, `B = 930.000` nghĩa là còn phải trả 930.000 và chưa được mở thêm một khoản hoàn độc lập; không phải đã trả xong và cũng không phải nợ 1.860.000.

### 7.3. Phân bổ ưu đãi và phí trước khi tính hoàn một phần

Giá thực trả theo đơn vị là căn cứ quan trọng của phần hàng hủy hoặc trả. Một mã giảm 100.000 phân bổ 60.000 cho dòng hai áo và 40.000 cho dòng một bình không có nghĩa mỗi áo được hoàn giá gốc. Nếu dòng áo trước giảm 600.000 thì sau giảm 540.000, tức 270.000 mỗi áo.

Phí vận chuyển cần một quy tắc riêng. Hủy hết trước giao và hủy một phần còn giao có thể cho kết quả phí khác nhau. Phí nhà cung cấp trừ khi quyết toán là chi phí giữa các bên theo hợp đồng; trong các ca của bài, không tự trừ khoản phí đó vào tiền phải trả khách.

Khi nhiều nguồn đã thu, phân bổ hoàn cần truy được cả lý do và nguồn. Hoàn do hủy một dòng và hoàn do thu thừa là hai nguyên nhân khác nhau, dù có thể cùng xuất hiện trên một đơn. Mỗi khoản tiền thật phải được xử lý đủ nhưng không hai lần.

## 8. Ví dụ hoàn chỉnh: tiền của đơn cũ đến sau khi chiếc bình cuối đã bán lại

### 8.1. Dữ kiện và chính sách riêng của ca

Cửa hàng Mộc nhận lần mua `MOC-606`. Giỏ được chấp nhận có hai áo và một bình. Một mã giảm 100.000 áp dụng toàn bộ giỏ, được phân bổ theo giá hàng trước giảm. Phí giao 30.000. Giá và phân bổ được giữ như sau:

| Dòng | Số lượng | Đơn giá trước giảm | Tiền trước giảm | Giảm đã phân bổ | Giá trị thực trả |
|---|---:|---:|---:|---:|---:|
| A: áo | 2 | 300.000 | 600.000 | 60.000 | 540.000, tức 270.000/áo |
| B: bình | 1 | 400.000 | 400.000 | 40.000 | 360.000 |
| Phí giao | Không áp dụng | Không áp dụng | 30.000 | 0 | 30.000 |
| Tổng | 3 sản phẩm | Không áp dụng | 1.030.000 | 100.000 | **930.000** |

Quyền giữ áo `H-A606` có lượng 2; quyền giữ bình `H-B606` có lượng 1. Bình chỉ còn một chiếc khả dụng trước khi cấp quyền giữ. Lần trả tiền `PAY-606` được tạo cho 930.000, nhưng cửa hàng chưa có kết quả thu.

Chính sách ca: đơn chưa đủ bằng chứng trả trước sẽ hết hạn theo cửa xác nhận đã công bố; quyết định hủy trước giao dừng toàn bộ đơn và hoàn cả phí. Khi quyết định hủy và giải phóng đã được chốt hợp lệ, không tự phục hồi từ kết quả tiền đến sau. Muốn mua lại cần một thỏa thuận và kiểm tra nguồn mới, không lấy lại quyền đã cấp người khác. Đây là chính sách của ca, không phải kết luận áp cho mọi hợp đồng thời hạn.

### 8.2. Chuỗi chính và kết quả cần đối chiếu

| Mốc quan sát | Sự việc có bằng chứng | Quyết định và tác động đúng |
|---|---|---|
| M1 | Tạo MOC-606, giữ A2 và B1; PAY-606 chưa rõ | Đơn chờ trả trước, không giao; giữ đúng hai quyền trong hạn |
| M2 | Quyết định hết hạn `STOP-606` chốt hợp lệ trước xác nhận tiền | Hủy toàn bộ, `D = 0`; yêu cầu giải phóng đúng H-A606 và H-B606; không gọi khoản thu là thất bại chỉ từ hết hạn |
| M3 | Nguồn tồn xác nhận hai quyền đã giải phóng | Trả lại 2 áo và 1 bình vào khả dụng theo đúng quyền; ghi kết quả một lần |
| M4 | Khách khác tạo đơn `MOC-607` và có quyền hợp lệ trên chiếc bình cuối | Bình thuộc quyền thực hiện của MOC-607; đơn cũ không còn quyền với chiếc đó |
| M5 | Nguồn tiền xác minh `CHG-606` đã thu 930.000 cho PAY-606 | Ghi C = 930.000 một lần, giữ MOC-606 đã hủy; U = 930.000; không phát lệnh giữ/giao hoặc dùng lại mã |
| M6 | Mở nghĩa vụ `OB-606`, dành hạn mức và gửi `RF-606` 930.000, nguồn đã tiếp nhận | B = 930.000; thông báo đang hoàn, F vẫn bằng 0 |
| M7 | Kết quả RF-606 chưa rõ; khách nhấn kiểm tra và nguồn gửi lại CHG-606 | C vẫn 930.000, U vẫn 930.000, B vẫn 930.000; tra cùng RF-606, không phát hành khoản hoàn mới |
| M8 | RF-606 được xác nhận hoàn tất 930.000 | F = 930.000, U = 0, B = 0; thu ròng 0; đơn vẫn hủy và không có quyền giao |
| M9 | Kết quả RF-606 và tác vụ nhả H-B606 được gửi lại | Không hoàn thêm, không tăng tồn thêm, không lấy bình của MOC-607 |

Kết quả cuối phải đúng ở cả hai đơn: MOC-606 không nhận hàng, đã thu rồi hoàn đúng 930.000; MOC-607 giữ quyền bình hợp lệ của mình. Tiền của khách đầu không trở thành quyền chiếm chiếc bình của khách sau. Khả dụng không tăng thêm ở M9 vì H-B606 đã kết thúc tại M3.

Nếu nguồn quyết toán về cửa hàng chỉ còn 920.700 sau phí, đó không phải một lần thu mới 920.700. Trong ca này vẫn ghi khách đã trả 930.000 và quyền hoàn là 930.000; không khấu trừ 9.300 phí khỏi quyền lợi chỉ để khớp số tiền quyết toán.

### 8.3. Những lựa chọn thiết kế làm kết quả giải thích được

1. **Không dùng trạng thái đơn làm bộ lọc bỏ tiền.** Nhờ vậy CHG-606 vẫn được nhận diện sau M2 và khách không mất khoản thu.
2. **Không dùng trạng thái tiền làm quyền bán.** Nhờ vậy M5 không làm mất quyền bình của MOC-607 và không mở lại ưu đãi hoặc lệnh kho của đơn cũ.
3. **Nhả theo danh tính quyền giữ.** Nhờ vậy tác vụ M9 không cộng thêm một chiếc bình không tồn tại.
4. **Tách nghĩa vụ khỏi lần thử hoàn.** OB-606 chỉ có một số tiền phải trả 930.000; nhiều lần kiểm tra RF-606 không làm tăng nghĩa vụ hoặc số lần chuyển tiền.
5. **Giữ lịch sử thay vì sửa thành chưa từng thu.** Báo cáo giải thích được vì sao đơn hủy từng có 930.000 đã thu và vì sao thu ròng cuối là 0.

### 8.4. Ba nhánh thay thế phải tách khỏi chuỗi chính

**Nhánh A — mới giữ hạn mức, chưa thu:** tại M5, bằng chứng chỉ cho biết giữ 930.000. Chưa ghi C = 930.000 và chưa lập hoàn từ khoản chưa thu. Xử lý chấm dứt quyền thu hoặc giải tỏa theo phương thức, theo dõi đến kết luận; nếu sau đó phát sinh thu thật thì mới chuyển sang nhánh tiền đã thu. Không thực hiện đồng thời giải tỏa và hoàn cùng một giá trị như hai cách “cho chắc”.

**Nhánh B — hai khoản thu thật:** ngoài CHG-606 có CHG-606-B độc lập cùng thu 930.000. Khi đơn hủy toàn bộ và chưa hoàn khoản nào, C = 1.860.000, D = 0, U = 1.860.000. Phải phân bổ nghĩa vụ theo hai nguồn, mỗi nguồn tối đa phần chưa hoàn hợp lệ. Không giới hạn tổng hoàn ở 930.000 chỉ vì đó là giá trị đơn. Nếu CHG-606 chỉ được thông báo hai lần thì C vẫn 930.000, không áp dụng nhánh này.

**Nhánh C — chưa có bằng chứng hủy thắng:** nguồn tiền đã được xác minh, nhưng hồ sơ cho thấy quyền giữ đã chuyển hợp lệ sang thực hiện trước khi tác vụ hết hạn chạy. Không dùng M2 của chuỗi chính một cách máy móc. Cần đối chiếu quyết định nào có hiệu lực và ngăn tác vụ tạm cũ nhả quyền của đơn đã nhận. Chỉ kết luận phải hoàn toàn bộ khi phạm vi bán thực sự đã dừng theo căn cứ hợp lệ.

## 9. Hủy một phần, hàng giải phóng một phần và tiền thu theo tổng cũ

### 9.1. Nhánh độc lập: chỉ hủy chiếc bình

Dùng giỏ Mộc nhưng đây là **một nhánh độc lập**, không nối sau việc hủy toàn bộ ở mục 8. Khi PAY-606 chưa rõ kết quả và kho chưa giao, cửa hàng chấp nhận hủy đúng dòng B. Hai áo vẫn có quyền giữ hợp lệ và khách vẫn muốn nhận. Theo chính sách nhánh, không tính lại mã giảm; phí giao 30.000 vẫn giữ vì tiếp tục giao áo.

Giá trị còn được thực hiện là `D = 540.000 + 30.000 = 570.000`. Quyền giữ bình được giải phóng một lần; quyền áo không bị giải phóng. Nguồn sau đó xác nhận thu theo tổng cũ 930.000.

| Mốc | C | F | D | U | B | Quyền hàng và thông tin |
|---|---:|---:|---:|---:|---:|---|
| Đã chấp nhận hủy bình, tiền chưa rõ | 0 | 0 | 570.000 | 0 theo tiền đã biết | 0 | Còn A2; không hứa đã hoàn 360.000 khi chưa có khoản thu xác minh |
| Xác minh thu đủ tổng cũ | 930.000 | 0 | 570.000 | 360.000 | 0 | Bình vẫn hủy; đánh giá giao đúng A2 trên quyền hiện hành |
| Gửi hoàn phần bình | 930.000 | 0 | 570.000 | 360.000 | 360.000 | Chưa được mở thêm khoản hoàn độc lập; báo đang hoàn |
| Giao đúng hai áo khi đủ điều kiện | 930.000 | 0 | 570.000 | 360.000 | 360.000 | Đã thực hiện A2; không giao bình đã nhả; D không tự về 0 |
| Hoàn bình thành công | 930.000 | 360.000 | 570.000 | 0 | 0 | Thu ròng 570.000 = áo 540.000 + phí 30.000 |
| Sau giao, chấp nhận trả một áo | 930.000 | 360.000 | 300.000 | 270.000 | 0 | Quyền hoàn mới 270.000 từ một áo thực trả; không liên quan khoản hoàn bình đã xong |
| Hoàn áo thành công | 930.000 | 630.000 | 300.000 | 0 | 0 | Giữ lại 270.000 của một áo + phí 30.000 |

Ở mốc đầu, chưa có quyền mở một khoản hoàn tiền đã thu theo hồ sơ hiện có; tuy nhiên quyết định hủy và căn cứ giá bình 360.000 phải được giữ để xử lý ngay khi có bằng chứng thu. `U = 0 theo tiền đã biết` không có nghĩa đã chứng minh khách không bị trừ tiền. Trạng thái PAY-606 vẫn cần tra soát.

### 9.2. Nếu toàn bộ phần còn lại cũng bị hủy trước khi giao

Giả sử khoản hoàn bình 360.000 đang chờ, chưa có F. Sau đó cửa hàng chấp nhận hủy nốt hai áo trước giao và bỏ cả phí theo chính sách. Khi đó D từ 570.000 về 0, C vẫn 930.000, U thành 930.000. Nếu B cho bình vẫn là 360.000 và chưa rõ kết quả, phần có thể mở thêm không quá 570.000, không phải một khoản hoàn mới 930.000 chồng lên khoản cũ.

Nếu hoàn bình đã thành công trước khi hủy nốt, F = 360.000 nên U = 570.000. Cả hai trình tự đều dẫn tới tổng hoàn cuối 930.000, không phải 1.290.000. Cần nhận diện sự thay đổi nghĩa vụ và các lần thực hiện có sẵn, không coi mỗi lần đổi nhãn đơn là một quyền hoàn toàn bộ mới.

### 9.3. Có tiền không giải quyết được tranh chấp dừng hàng

Nếu khách mới yêu cầu hủy bình nhưng kho chưa kết luận dừng, phải giữ trạng thái đang kiểm tra đúng phạm vi. Không lập ngay D = 570.000 như đã chấp nhận hủy. Cũng không cứ có 930.000 là cho giao bình đang tranh chấp. Phần đang chờ dừng cần cửa quyết định riêng; các phần không tranh chấp vẫn theo chính sách và quyền hiện hành.

Nếu hàng đã bàn giao trước khi chấp nhận hủy, chuyển sang đánh giá trả hàng hoặc xử lý ngoại lệ giao theo căn cứ phù hợp. Không diễn giải việc thu muộn thành quyền hủy hồi tố một phần đã thực hiện mà không có chính sách cho phép.

## 10. Phục hồi đơn hoặc mua lại: một thỏa thuận mới, không phải tác dụng phụ của tiền

Khách có thể muốn giữ đơn và nhận hàng thay vì hoàn. Mong muốn này cần được xác nhận trong đúng điều kiện hiện tại, nhưng không đủ để lấy lại quyền hàng của người khác hoặc lặp lại lần mua ban đầu.

Một luồng xem xét tiếp tục cần làm rõ:

- Khách đang yêu cầu phục hồi cam kết cũ hay đồng ý một đề nghị mua mới?
- Có nguồn hàng khả dụng hợp lệ sau khi tôn trọng mọi quyền đã cấp không?
- Giá, ưu đãi, phí, thời gian giao và phạm vi mới có khác điều khách từng chấp nhận không?
- Khoản thu cũ đang có nghĩa vụ hoàn hay đã có lần hoàn đang chạy?
- Cách chuyển hoặc sử dụng tiền có được phương thức và chính sách cho phép, với chứng cứ khách đồng ý phù hợp không?
- Hồ sơ nào ngăn vừa hoàn tiền cũ vừa coi cùng tiền đó đã trả cho đơn mới?

Không chỉ đặt lại trạng thái từ hủy sang xác nhận. Cần một quyết định có nguồn, phạm vi, quyền hàng, giá trị và quan hệ tiền rõ ràng. Nếu đã dành hạn mức cho một khoản hoàn chưa rõ kết quả, không coi tiền đó sẵn sàng bảo đảm một đơn khác. Trước hết phải biết khoản hoàn có thể còn thành công hay không và xử lý quan hệ nghĩa vụ theo chính sách.

Nếu chiếc bình cuối đang thuộc MOC-607, lựa chọn hợp lệ có thể là hoàn tiền, đề nghị một sản phẩm khác hoặc thời gian chờ mới sau khi có sự đồng ý. Không tự đổi sang mẫu khác, đẩy khách sau ra khỏi hàng hoặc dùng một lời hứa nội bộ chưa chắc chắn để đóng hồ sơ tiền.

Với đơn thu hộ, khách chưa trả trước thì việc hủy và dừng thu hộ thường không tự tạo khoản tiền phải hoàn. Nhưng nếu đối tác thực tế đã thu theo lệnh cũ, phải ghi nhận và xử lý khoản đó; việc đối tác chưa chuyển tiền về cửa hàng không chứng minh khách chưa trả. Cửa hủy lệnh thu hộ, chứng cứ khách trả và đối soát đối tác phải được kiểm tra riêng.

## 11. Bộ tiêu chí nghiệm thu theo tiền, lượng và quyền

Một ca đạt không chỉ có nhãn cuối đúng. Cần quan sát được số khoản thu, số tiền hoàn, hiệu lực quyết định, biến động quyền hàng và thông tin khách. Các tình huống dưới đây độc lập trừ khi nêu rõ đang nối tiếp.

| Mã | Cho trước và sự kiện kiểm tra | Kết quả bắt buộc |
|---|---|---|
| AC01 | Đơn hủy toàn bộ hợp lệ, D = 0; lần đầu xác minh khoản thu 930.000 | Ghi một khoản thu 930.000, xác định quyền trả lại 930.000; đơn không mở lại và không có lệnh giao mới |
| AC02 | AC01 đã ghi nhận; cùng khoản thu đến bằng mã thông báo khác | C và nghĩa vụ không tăng; liên kết thêm bằng chứng, không tạo hoàn độc lập |
| AC03 | Đơn hủy; hai khoản thu thực sự khác nhau cùng 930.000 | Ghi đủ C = 1.860.000, U tương ứng phần chưa hoàn; phân bổ theo nguồn, không bỏ khoản thứ hai vì trùng đơn |
| AC04 | Hàng của đơn cũ đã nhả và chiếc cuối đang được đơn khác giữ hợp lệ; tiền cũ đến | Không lấy lại quyền của đơn khác, không giữ âm hoặc xuất thêm; xử lý tiền của đơn cũ riêng |
| AC05 | Đơn hủy; bằng chứng chỉ là giữ hạn mức 930.000 | Không ghi đã thu và không hoàn một khoản chưa thu; theo dõi hủy/giải tỏa đúng phương thức |
| AC06 | Tiền có mốc nguồn trước hạn nhưng xác minh sau quyết định hết hạn | Áp dụng đúng cửa thời gian đã công bố; không tự hồi sinh đơn chỉ từ mốc nguồn hoặc thứ tự nhận tin |
| AC07 | Lệnh giải phóng H-B606 đã thành công, sau đó được gửi lại | Không cộng thêm một bình vào khả dụng; cùng quyền chỉ kết thúc một lần |
| AC08 | C = 930.000, D = 0, F = 0, B = 930.000; hoàn chưa rõ | Hạn mức mở thêm bằng 0; tra cùng lần hoàn, khách chỉ được báo đang xử lý |
| AC09 | Nhận bằng chứng hoàn thành công 930.000 cho đúng lần hoàn | F = 930.000, B = 0, U = 0; bản tin lặp không tăng F hoặc làm thu ròng âm |
| AC10 | Lần hoàn thất bại có kết luận, chưa trả khách | Nghĩa vụ chưa trả vẫn còn; lần thay thế phải gắn cùng nghĩa vụ và đúng hạn mức, không đóng vì đơn đã hủy |
| AC11 | Chỉ hủy bình 360.000, còn A2 và phí 30.000; thu muộn 930.000 | D = 570.000, U = 360.000; không hoàn toàn bộ và không giao bình đã hủy |
| AC12 | AC11 đang hoàn bình 360.000; hủy nốt áo và bỏ phí trước giao | U tổng chưa trả là 930.000, B cũ vẫn được tính; không tạo thêm hoàn độc lập 930.000 chồng lên 360.000 |
| AC13 | Đã hoàn bình 360.000, giao A2; sau đó chấp nhận trả một áo | Quyền hoàn mới 270.000, không dùng giá gốc 300.000; tổng hoàn sau thành công 630.000, thu ròng 300.000 |
| AC14 | Tiền quyết toán ròng 920.700 xuất hiện sau khoản thu 930.000 | Không cộng thêm lần khách trả; phí 9.300 không tự giảm quyền hoàn 930.000 trong chính sách ca |
| AC15 | Khách mới gửi yêu cầu hủy, kho chưa kết luận dừng | Không giả định đã hủy toàn bộ; chặn đúng phạm vi đang tranh chấp, tính quyền theo quyết định hiện hành |
| AC16 | Khoản thu không khớp tiền tệ hoặc chưa xác định được đơn | Lưu hồ sơ chưa phân loại và người phụ trách; không tự ghép, tự quy đổi hoặc mở giao |
| AC17 | Khách đồng ý xem xét mua lại trong khi lần hoàn cũ chưa rõ | Không dùng cùng tiền cho cả hai nghĩa vụ; kiểm kết quả hoàn và quyền hàng trước quyết định mới |
| AC18 | Cùng yêu cầu hủy hoặc cùng kết quả hoàn được gửi lại sau khi hồ sơ đã xong | Trả kết quả cũ, không tăng lượng hủy, tồn, khoản thu hoặc khoản hoàn; giữ lịch sử nguồn |

Nên kiểm tra AC02 và AC07 cả khi hai kênh cùng phát hiện một sự việc, không chỉ gửi nối tiếp. Đích nghiệm thu là đúng một hiệu lực tiền và quyền trong phạm vi được phép, chứ không chỉ một dòng nhật ký mang cùng mã bản tin.

Một ca quan trọng cần đọc chéo: nếu nhóm tiền báo đã hoàn 930.000 nhưng nhóm kho vẫn có quyền giao A2, B1 của đơn hủy, không thể kết luận đạt chỉ vì hai báo cáo riêng đều có chữ hoàn tất. Tương tự, kho dừng đúng không bù cho việc bỏ mất khoản thu muộn.

## 12. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả hoặc nguyên nhân | Cách sửa ở mức đặc tả |
|---|---|---|
| Bỏ mọi tin tiền của đơn hủy | Tiền thật không được ghi nhận, khách mất quyền được xử lý | Nhận tiền độc lập trạng thái bán, sau đó xét quyền và nghĩa vụ |
| Có thu thành công là đổi đơn sang xác nhận | Tự phục hồi cam kết và có thể bán chiếc cuối hai lần | Đặt cửa quyền hàng và quyết định đơn hiện hành ngoài cửa xác nhận tiền |
| Thấy đã hủy là hoàn tổng gốc ngay | Có thể chưa thu hoặc chỉ hủy một phần | Xác minh thực thu và tính D từ phạm vi đã chấp nhận thay đổi |
| Đếm mã thông báo làm số khoản thu | Một khoản qua nhiều kênh thành thu thừa giả | Chốt danh tính khoản thu và cách hợp nhất bằng chứng |
| Chống trùng bằng mã đơn duy nhất | Bỏ mất khoản thu thật thứ hai | Cho phép nhiều khoản thu trên cùng nghĩa vụ, phân loại bản sao riêng |
| Hết hạn đồng nghĩa thất bại tài chính | Mời khách trả lại hoặc đóng hồ sơ trước khi biết tiền | Giữ trạng thái chưa rõ và theo dõi lệnh tiền cũ tới kết luận |
| Giải phóng bằng cộng số lượng đặt | Quyền đã nhả/chuyển/xuất bị cộng lần nữa | Theo dõi danh tính, lượng và lịch sử kết thúc từng quyền giữ |
| Chọn mốc thời gian có lợi sau sự cố | Cam kết khách và quyết định tồn không còn giải thích được | Chốt cửa thời gian, nguồn và quy tắc biên trước khi viết kết quả |
| Gửi yêu cầu hoàn là coi đã hoàn | Đóng nghĩa vụ khi khách chưa được trả | Tách nghĩa vụ, phần dành, lần thực hiện và bằng chứng hoàn tất |
| Chưa thấy kết quả hoàn là tạo khoản mới | Hai lần hoàn cùng có thể thành công | Giữ hạn mức cho kết quả chưa rõ, tra cùng danh tính trước khi thay thế |
| Thu phí nhà cung cấp bằng cách cắt tiền hoàn | Chuyển chi phí không được chấp thuận sang khách | Tách số khách trả và số quyết toán; dùng chính sách quyền lợi đã chốt |
| Dùng giá gốc khi hủy một dòng có giảm | Hoàn cả phần khách chưa trả, sai đối soát phần giữ lại | Dùng ảnh chụp phân bổ ưu đãi tới dòng và đơn vị |
| Hủy một phần rồi hủy nốt sinh hai lần hoàn toàn bộ | Các nghĩa vụ cũ không được tính vào quyết định mới | Đối chiếu F và B trước mỗi thay đổi, giữ giới hạn theo nguồn |
| Đã giao thì D tự về 0 | Tiền của phần hàng được giữ hợp lệ bị coi là tiền thừa | Định nghĩa D là giá trị còn được giữ, không phải số còn phải thu |
| Tự đổi sang hàng khác để tránh hoàn | Người mua bị thay thỏa thuận và có thể vẫn bị hoàn trùng | Lấy quyết định mới hợp lệ, kiểm quyền hàng và quan hệ tiền rõ ràng |
| Khách đã trả COD nhưng đối tác chưa chuyển nên đòi lại | Nhầm công nợ đối tác với nghĩa vụ khách | Tách bằng chứng thu hộ từ khách và quyết toán của đối tác |

Không nên sửa từng lỗi chỉ bằng một câu hiển thị. Nếu mô hình vẫn gộp đơn, quyền hàng và tiền, một thông báo dễ hiểu hơn vẫn có thể dẫn đến tác động sai. Bản đặc tả cần chỉ ra dữ kiện, điểm quyết định và kết quả quan sát được cho cả tiền và hàng.

## 13. Bài thực hành

Mỗi bài dưới đây là một ca riêng, không cộng số thu hoặc hoàn giữa các bài. Tự tính và viết quyết định trước khi mở đối chiếu.

### Bài 1. Chiếc bình đã thuộc người khác

Đơn X có một bình giá thực trả 420.000 và phí giao 20.000. Chính sách hoàn cả phí nếu hủy toàn bộ trước giao. X được hủy hợp lệ, quyền giữ đã nhả; đơn Y đã nhận quyền hợp lệ trên chiếc bình cuối. Nguồn xác minh khoản thu TX 440.000 sau đó. Có ba bản tin mang mã giao nhận khác nhau nhưng đều tham chiếu cùng TX. Lệnh hoàn RX 440.000 đã được tiếp nhận, chưa có kết luận cuối.

Yêu cầu: xác định C, D, F, U, B; cho biết có được giao X hoặc mở thêm khoản hoàn không. Viết ba kết quả phải quan sát khi TX đến lại, RX thành công và lệnh nhả cũ chạy lại.

<details>
<summary>Tự đối chiếu Bài 1</summary>

C = 440.000 vì chỉ một khoản TX. D = 0 vì X hủy toàn bộ trước giao theo chính sách ca. F = 0, U = 440.000 và B = 440.000 khi RX còn hiệu lực/chưa rõ. Hạn mức mở thêm là 0. X không có quyền giao; không lấy bình khỏi Y.

TX đến lại chỉ bổ sung dấu vết. RX thành công làm F = 440.000, B = 0, U = 0; thu ròng 0 và X vẫn hủy. Lệnh nhả cũ không tăng thêm một bình vì quyền giữ của X đã kết thúc. Nếu giao diện X có nhãn “đã thu” thì phải đi kèm việc đơn hủy và tiến độ xử lý tiền, không biến nhãn đó thành cam kết giao.

</details>

### Bài 2. Hai khoản thu thật, một khoản đã hoàn

Đơn P hủy toàn bộ trước giao, D = 0. Hai giao dịch TP1 và TP2 độc lập cùng thu 650.000. TP1 đã hoàn thành công 200.000; chưa có khoản hoàn nào khác. Nhân viên muốn mở một lần hoàn 650.000 vì đó là giá trị đơn, rồi đóng hồ sơ.

Yêu cầu: tính C, F, U; chỉ ra giới hạn còn lại theo từng nguồn. Giải thích vì sao kế hoạch của nhân viên chưa đủ và vì sao cũng không được hoàn 1.300.000 mới mà bỏ qua khoản đã hoàn.

<details>
<summary>Tự đối chiếu Bài 2</summary>

C = 1.300.000, F = 200.000, D = 0 nên U = 1.100.000. TP1 còn tối đa 450.000 chưa hoàn theo dữ kiện, TP2 còn 650.000. Không có B nên phần còn có thể mở được phân bổ đúng hai nguồn, tổng không quá 1.100.000 và theo điều kiện của phương thức.

Mở 650.000 rồi đóng còn thiếu 450.000 cho khách. Mở thêm 1.300.000 mà không tính F sẽ vượt số tiền còn phải trả 200.000. Tổng hoàn sau cùng phải là 1.300.000, gồm 200.000 đã xong và 1.100.000 còn xử lý. Không sửa hai khoản thu thành một để khớp tổng đơn.

</details>

### Bài 3. Thu theo tổng cũ sau khi hủy một phần

Đơn Q có hai khăn, giá 180.000 mỗi khăn, và một túi giá 240.000. Mã giảm 60.000 phân bổ theo tiền hàng: dòng khăn giảm 36.000, dòng túi giảm 24.000. Phí giao 24.000 chỉ bỏ nếu hủy hết trước giao. Chính sách giữ nguyên phân bổ khi hủy/trả một phần.

Khách được chấp nhận hủy một khăn trước giao; phần còn lại vẫn có quyền hàng hợp lệ. Lần thanh toán theo tổng cũ sau đó được xác minh đã thu đủ. Cửa hàng gửi hoàn phần khăn hủy, kết quả chưa rõ. Sau đó khách được chấp nhận hủy nốt phần còn lại trước giao và phí được bỏ.

Yêu cầu: tính tổng ban đầu, giá khăn thực trả, D sau lần hủy đầu, U và B khi hoàn đang chờ. Sau lần hủy hết, xác định nghĩa vụ còn phải trả và hạn mức có thể mở thêm, tránh chồng khoản hoàn cũ.

<details>
<summary>Tự đối chiếu Bài 3</summary>

Tiền hàng trước giảm 600.000, sau giảm 540.000; cộng phí 24.000 thành 564.000. Dòng khăn sau giảm 324.000, mỗi khăn 162.000; túi sau giảm 216.000. Hủy một khăn làm D còn 162.000 + 216.000 + 24.000 = 402.000.

Khi thu muộn đủ 564.000, C = 564.000, F = 0, U = 162.000. Lần hoàn khăn đang chờ dành B = 162.000. Hủy hết phần còn lại và bỏ phí làm D = 0, U = 564.000. Nếu lần hoàn cũ chưa rõ thì B vẫn 162.000, hạn mức mở thêm tối đa 402.000. Không mở thêm 564.000 độc lập.

Nếu lần hoàn khăn đã thành công ngay trước khi hủy hết, F = 162.000 và U = 402.000. Hai trình tự cần tổng hoàn cuối cùng bằng 564.000; không được vừa coi khoản đang chờ đã thành công vừa dùng lại hạn mức đó. Lệnh giao khăn và túi phải bị dừng theo quyết định hủy đã có, không tiếp tục chỉ vì khoản thu cũ đủ tiền.

</details>

### Bài 4. Có mốc tiền trước hạn nhưng quyền hàng không còn

Lần mua R có hạn xác nhận 15:00. Chính sách ca đã nêu: quyết định chấp nhận chỉ được chốt trước 15:00 khi đủ bằng chứng thu và đủ quyền hàng; không bảo đảm nhận hồi tố theo mốc thu tại nguồn. Lúc 15:00, quyết định hết hạn hợp lệ chốt khi chưa có bằng chứng thu; quyền giữ được giải phóng. Lúc 15:02, nguồn xác minh thu 780.000 có mốc nguồn 14:59. Đến 15:01, khách khác đã được cấp quyền hợp lệ với toàn bộ lượng hàng còn lại.

Nhân viên đề xuất sửa thời điểm xác nhận R về 14:59, lấy hàng từ khách sau và dùng khoản thu 780.000 làm bằng chứng. Khách R thực ra muốn nhận hàng, không muốn chờ hoàn. Toàn bộ đơn chưa giao; chính sách của ca hoàn đủ 780.000 gồm cả phí khi hủy toàn bộ trước giao, không giữ khoản nào. Chưa có lần hoàn, khoản thu hoặc điều chỉnh nào khác.

Yêu cầu: chỉ ra quyết định không được tự làm; xác định hồ sơ tiền và quyền cần giữ; nêu điều kiện nếu muốn đề nghị khách mua lại. Viết bốn tiêu chí nghiệm thu kiểm tra cửa thời gian, quyền người mua sau, tiến độ hoàn và yêu cầu mua lại.

<details>
<summary>Tự đối chiếu Bài 4</summary>

Không sửa lịch sử xác nhận và không lấy lại quyền của khách sau. Chính sách đã chốt cửa quyết định, nên mốc nguồn 14:59 không tự tạo chấp nhận trước hạn. Vẫn ghi nhận C = 780.000, liên kết R đã dừng. Theo chính sách hoàn đủ của ca: D = 0, F = 0, U = 780.000, B = 0 trước khi mở hoàn; hạn mức mở thêm tối đa 780.000 theo nguồn thu. Chưa báo đã hoàn khi chưa thực hiện xong. Nếu phát hiện quyết định hết hạn thực tế không hợp lệ thì phải điều tra căn cứ đó, không âm thầm dùng một chính sách khác.

Muốn tiếp tục cần nguồn hàng hợp lệ mới, nội dung đề nghị rõ và khách đồng ý phù hợp; không mặc nhiên dùng tiền đã dành cho một khoản hoàn còn có thể thành công. Có thể đề nghị chờ nguồn hoặc lựa chọn khác theo chính sách, nhưng không cam kết chắc chắn khi chưa có nguồn.

Bốn tiêu chí tham khảo: (1) Khi tiền có mốc nguồn sớm nhưng quyết định hết hạn đã thắng đúng cửa của ca, R vẫn dừng và không có xác nhận lùi ngày. (2) Khi khách sau có quyền hợp lệ, tác vụ tiền muộn của R không thu hồi, làm âm hoặc nhân đôi quyền đó. (3) Khi hoàn mới được mở hoặc còn chưa rõ, chỉ hiển thị đang xử lý; bản tin thu lặp không tạo thêm hoàn. (4) Khi khách muốn mua lại, chỉ có quyết định mới sau kiểm nguồn, điều kiện giá/giao và quan hệ tiền; yêu cầu gửi lại không tạo thêm đơn hoặc giữ chỗ.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao khoản thu có mốc nguồn trước hạn không tự tạo quyền xác nhận hồi tố sau khi quyết định hết hạn đã chốt?
2. Vì sao đơn đã hủy có thể đồng thời có khoản thu hợp lệ, nhưng giữ hạn mức lại không được ghi thành tiền đã thu?
3. Khi một lần hoàn chưa rõ kết quả, quan hệ giữa `U` và `B` là gì? Nếu lần ấy thất bại có kết luận, quyền nhận lại tiền có tự mất không?
4. Vì sao tổng cần hoàn của đơn hủy có thể lớn hơn tổng giá đơn, trong khi mỗi nguồn vẫn phải có hạn mức riêng?
5. Vì sao bàn giao hết phần đơn còn hợp lệ không tự làm `D` bằng 0 hoặc tạo một khoản tiền thừa?
6. Khác nhau thế nào giữa mở lại hồ sơ xử lý tiền và phục hồi cam kết bán? Điều gì phải kiểm trước khi dùng tiền cũ cho một lần mua mới?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Mốc nguồn mô tả lúc tiền phát sinh, không thay thế cửa chấp nhận đã công bố hoặc quyết định quyền hàng có hiệu lực. Trong chính sách yêu cầu chốt trước hạn, phải giữ kết quả dừng và xử lý tiền riêng; không lùi ngày để lấy hàng đã thuộc khách khác. Nếu cam kết ban đầu khác, cần đối chiếu chính cam kết đó, không đổi quy tắc sau sự cố.
2. Hủy thay đổi phạm vi bán, còn khoản thu là một sự thật tiền độc lập vẫn cần ghi và giải quyết. Giữ hạn mức chỉ là quyền đề nghị thu theo điều kiện phương thức; có thể phải giải tỏa phần chưa thu, không hoàn một khoản chưa tồn tại và cũng không cộng cả giữ lẫn thu thành hai lần khách trả.
3. `B` là phần của `U` đã dành cho các lần hoàn còn khả năng thực hiện, không phải nghĩa vụ cộng thêm và không phải tiền đã trả. Kết quả chưa rõ giữ phần dành để không hoàn hai lần. Khi thất bại cuối cùng và không còn khả năng thực hiện, giải quyết phần dành theo hồ sơ rồi mới thử lại cùng nghĩa vụ; `U` vẫn còn nếu khách chưa được trả.
4. Một đơn có thể bị thu hai lần thật, nên hủy toàn bộ phải xử lý đủ tiền khách đã bị thu chứ không chỉ bằng giá bán. Mỗi khoản hoàn vẫn cần liên kết đúng khoản thu gốc, số đã hoàn và phần đang dành của chính nguồn đó; tổng hợp cấp đơn không cho phép hoàn vượt một nguồn hoặc bỏ nguồn thứ hai.
5. `D` là giá trị cửa hàng được giữ cho phần đã hoặc sẽ thực hiện, không phải số còn phải thu. Khi giao hợp lệ, căn cứ giữ giá trị hàng ấy vẫn tồn tại; xóa `D` sẽ khiến tiền của hàng khách đang giữ bị tính nhầm thành tiền phải trả lại. Chỉ quyết định hủy, trả hoặc điều chỉnh phù hợp mới đổi giá trị này.
6. Hồ sơ tiền được mở để ghi nhận khoản thu và giải quyết quyền nhận lại còn tồn tại; nó không cấp giữ chỗ, ưu đãi hoặc quyền giao mới. Muốn mua lại phải có nguồn hàng hợp lệ, điều kiện được chấp nhận và quan hệ tiền được phép; đặc biệt phải biết lần hoàn cũ có thể còn thành công hay không để không vừa trả tiền vừa dùng cùng tiền bảo đảm đơn mới.

</details>

## 15. Checklist nghiệm thu

- [ ] Phân biệt yêu cầu hủy với hủy đã chốt; lưu đúng dòng, số lượng, thời điểm và căn cứ thay đổi phạm vi bán.
- [ ] Xác minh nguồn, tài khoản nhận, tiền tệ, khoản thu và nghĩa vụ trước khi ghi tiền; giữ hạn mức và quyết toán không bị cộng thành khoản thu mới.
- [ ] Đối chiếu ba mốc thời gian theo cửa đã công bố; tiền có mốc sớm không tự sửa lịch sử xác nhận hoặc lấy quyền hàng của người mua sau.
- [ ] Gửi lại lệnh nhả cùng quyền không tăng khả dụng thêm; quyền đã chuyển sang thực hiện không bị tác vụ tạm cũ giải phóng.
- [ ] Thu được biết sau hủy vẫn có hồ sơ và người xử lý; không phục hồi đơn, lượt mã hoặc lệnh giao từ riêng nhãn tiền thành công.
- [ ] Tính `D` từ giá thực trả từng đơn vị, phạm vi còn hợp lệ và phí theo chính sách; bàn giao không tự xóa `D`.
- [ ] Phân biệt thông báo lặp với hai khoản thu thật; ghi đủ mọi khoản và tính quyền trả lại theo nguồn, không giới hạn giả bằng giá đơn.
- [ ] Đối chiếu `U = max(0, C - F - D)` và phần `B` đang dành; hạn mức mở thêm không vượt nghĩa vụ chưa dành hoặc hạn mức nguồn.
- [ ] Hoàn chưa rõ được tra cùng danh tính; chỉ bằng chứng hoàn hoàn tất mới tăng `F`, giảm phần dành tương ứng và giảm số còn phải trả.
- [ ] Hủy thêm sau một lần hoàn chờ tính cả `F` và `B` đã có; không tạo một lần hoàn toàn bộ mới chồng lên phần cũ.
- [ ] Đề nghị mua lại kiểm nguồn, giá, sự chấp nhận và quan hệ tiền; khoản hoàn còn có thể thành công không đồng thời bảo đảm cam kết mới.
- [ ] Kiểm tra đồng thời tiền, quyền hàng và thông tin khách trước khi đóng hồ sơ; không báo đã hoàn hoặc hứa ngày tiền về ngoài bằng chứng được phép.

## 16. Hồ sơ vận hành và thông tin cho khách

Hồ sơ ngoại lệ cần nối được các mảnh sự thật, không chỉ chứa ảnh chụp màn hình cuối. Một bộ thông tin đủ dùng thường bao gồm:

- Mã đơn hoặc lần mua và phiên bản giá được chấp nhận.
- Quyết định hủy/hết hạn, phạm vi dòng và số lượng, thời điểm hiệu lực và căn cứ.
- Các quyền giữ bị nhả hoặc chuyển, lượng tương ứng và kết quả nguồn tồn.
- Từng khoản thu thật, lần thử liên quan, số tiền, tiền tệ và bằng chứng xác minh.
- Giá trị D hiện hành và cách tính từ dòng, ưu đãi, phí cùng phần đã thực hiện.
- Nghĩa vụ hoàn, các lần thực hiện, phần đang dành, số đã hoàn và lý do phần còn chờ.
- Quan hệ với đơn khác nếu sản phẩm cuối đã có quyền mới, chỉ trong phạm vi cần cho xử lý; không tiết lộ dữ liệu khách khác.
- Người phụ trách bước tiếp theo, căn cứ chuyển xử lý và thời điểm kiểm tra theo cam kết vận hành đã có.

Thông tin cho khách nên tách kết quả mua khỏi kết quả tiền. Ví dụ phù hợp với MOC-606 tại M5: “Đơn đã hết hạn và không được giao. Cửa hàng đã xác nhận khoản thanh toán 930.000 đồng cho đơn này và đang xử lý việc trả lại theo hồ sơ.” Nếu chưa mở lần hoàn, không nói “đã gửi hoàn”. Nếu RF-606 đã được tiếp nhận nhưng chưa kết luận, nói đang xử lý hoàn; chỉ thông báo hoàn tất khi có bằng chứng phù hợp.

Không đưa ra một thời điểm tiền về cụ thể khi chưa có cam kết đủ căn cứ của phương thức. Nếu có thời hạn dự kiến, phân biệt thời hạn kiểm tra tiếp theo của cửa hàng với thời gian xử lý của bên tiền. Khi khách cần hỗ trợ, cung cấp mã hồ sơ có thể tra cứu thay vì yêu cầu trả lại từ đầu hoặc gửi lại thông tin nhạy cảm không cần thiết.

Chỉ số vận hành có ích gồm số hồ sơ thu muộn chưa phân loại, số nghĩa vụ hoàn còn chờ theo tuổi hồ sơ, số lần phát hiện thu thật nhiều lần và số xung đột giữa quyền hàng với quyết định tiền. Số bản tin gửi lại là một tín hiệu kỹ thuật khác; không báo cáo nó như số lần khách bị thu trùng.

Kết luận nghiệp vụ cần bảo vệ đồng thời ba điều: tiền thật không bị bỏ mất, quyền hàng không bị hồi sinh trái căn cứ và khách không bị thu hoặc hoàn nhiều lần vì cùng một sự việc được biết lại. Hủy đơn có thể kết thúc việc bán, nhưng chỉ sự đối chiếu đầy đủ giữa tiền, phần hàng và tiến độ xử lý mới kết thúc được hồ sơ ngoại lệ.

## 17. Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu vòng đời tiền và giới hạn kênh; chính sách hủy, phí, phân bổ ưu đãi và cửa nhận trong các ca vẫn là giả định đã nêu của bài, không phải mặc định do nhà cung cấp quyết định.

1. [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hủy phần chưa thu so với hoàn khoản đã thu, hoàn một phần, giới hạn tổng theo khoản gốc và tình trạng hoàn chờ/thất bại; dùng để kiểm tra nguồn và tiến độ trả lại tiền.
2. [Stripe Documentation — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra xác minh nguồn, bản tin gửi lại và thứ tự không được bảo đảm; dùng để nhận diện cùng khoản thu được biết muộn hoặc nhiều lần, không lấy thứ tự nhận làm quyền phục hồi đơn.
3. [Stripe Documentation — Manage limited inventory](https://docs.stripe.com/payments/checkout/managing-limited-inventory): Tra hết hạn phiên và sự kiện liên quan đến trả hàng giữ tạm về nguồn; khi áp dụng phải đối chiếu quyền giữ thực tế và cam kết đơn, không coi hết hạn phiên là bằng chứng không thu tiền.
