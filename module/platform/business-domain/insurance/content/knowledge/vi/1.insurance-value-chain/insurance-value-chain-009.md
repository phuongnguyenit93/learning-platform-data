# Tình huống theo dấu một khách hàng qua toàn bộ vòng đời bảo hiểm

> Một khách hàng có thể đi qua tư vấn, phát hành, thay đổi hợp đồng, nhiều hồ sơ quyền lợi và nhiều kỳ tái tục trong khi một sự kiện cũ vẫn chưa xử lý xong. Muốn theo dấu đúng, cần nối được mỗi quyết định với chủ thể, kỳ bảo hiểm, phiên bản điều khoản và số tiền còn được sử dụng tại thời điểm ra quyết định.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Dựng lại hành trình bảo hiểm của một khách hàng bằng các mốc nghiệp vụ và bằng chứng bàn giao.
- Phân biệt bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng và người nhận khoản thanh toán trong cùng tình huống.
- Chọn phiên bản điều khoản theo ngày sự kiện, không theo ngày nộp chứng từ hoặc ngày nhân viên mở hồ sơ.
- Tính phần chi trả tăng thêm khi có chứng từ bổ sung, đồng thời kiểm soát yêu cầu trùng và hạn mức dùng chung.
- Phân biệt hết thời hạn bảo vệ, hoàn tất thanh toán, giải quyết khiếu nại và kết thúc xử lý một hồ sơ.

## 1. Bối cảnh: theo dấu Hà, không gom mọi người thành một “khách hàng”

Hà muốn mua bảo hiểm tai nạn cho chồng là Minh. Sản phẩm giả định có quyền lợi hoàn trả chi phí điều trị và một quyền lợi tử vong riêng. Bài học chỉ tính tiền cho quyền lợi điều trị; không phát sinh sự kiện tử vong.

Toàn bộ tên người, mã, ngày, mức phí và điều khoản dưới đây là dữ liệu học tập hư cấu. Chúng không mô tả sản phẩm đang bán, không phải quy định chung của bảo hiểm Việt Nam và không phải hướng dẫn giải quyết một hồ sơ thực tế.

| Chủ thể | Vai trò trong tình huống | Điều cần xác minh khi theo dấu |
|---|---|---|
| Hà | Bên mua bảo hiểm, người nộp phí và đầu mối liên hệ | Danh tính, quyền yêu cầu giao dịch và phạm vi được tiếp cận thông tin |
| Minh | Người được bảo hiểm | Danh tính, thông tin thẩm định, sự kiện và quyền lợi liên quan đến chính Minh |
| Linh, người trưởng thành | Người được chỉ định thụ hưởng quyền lợi tử vong theo hồ sơ đã được kiểm tra | Chỉ định thuộc quyền lợi nào, hiệu lực ra sao; không mặc nhiên là người nhận tiền điều trị |
| Doanh nghiệp bảo hiểm giả định | Bên nhận rủi ro và thực hiện cam kết theo hợp đồng | Thẩm quyền phát hành, thay đổi, quyết định quyền lợi và thực hiện thanh toán |
| Đại lý tiếp nhận | Hỗ trợ tư vấn và chuyển hồ sơ trong phạm vi được giao | Không biến lời giải thích hoặc việc nhận chứng từ thành quyết định nhận bảo hiểm |

Trong giả định này, người nhận khoản hoàn trả điều trị là Minh. Nếu Hà muốn nhận thay, phải có căn cứ hợp lệ đã được doanh nghiệp kiểm tra; việc Hà đóng phí không tự tạo quyền nhận mọi khoản tiền.

Các định nghĩa về hợp đồng, phí, người được bảo hiểm, thẩm định và yêu cầu quyền lợi có thể đối chiếu ở [NAIC, How Does Insurance Work?](https://content.naic.org/consumer/how-does-insurance-work). Cách phân vai, điều kiện nhận thay và số tiền của tình huống vẫn phải căn cứ bộ điều khoản giả định, không suy từ một trang thuật ngữ.

## 2. Các sợi dây liên kết phải giữ xuyên suốt

Một màn hình mang tên Hà chưa đủ để giải thích hồ sơ. Người phân tích cần giữ được các liên kết sau:

| Đối tượng nghiệp vụ | Mã trong ví dụ | Liên kết cần giữ |
|---|---|---|
| Đề nghị bảo hiểm | `AP-2703` | Hà, Minh, thông tin đã khai và kết quả thẩm định |
| Hợp đồng | `P-2703` | Đề nghị được chấp nhận, các bên và các kỳ bảo hiểm |
| Kỳ bảo hiểm thứ nhất | `PER-27` | Từ 10/03/2027 đến hết 09/03/2028 theo quy ước ngày của ví dụ |
| Phiên bản quyền lợi | `V1`, `V2` | Khoảng hiệu lực và văn bản chấp thuận thay đổi |
| Hồ sơ quyền lợi | `CL-00`, `CL-01`, `CL-02` | Sự kiện, người được bảo hiểm, kỳ bảo hiểm và quyền lợi |
| Bộ chứng từ bổ sung | `SUP-01` | Hồ sơ gốc, chứng từ mới và kết quả kiểm chứng |
| Quyết định và lệnh trả tiền | Mã quyết định, mã thanh toán riêng | Số đã duyệt, số đã trả và số còn phải trả |
| Kỳ tái tục | `PER-28` | Kỳ trước, điều kiện tái tục, phiên bản mới và hạn mức của kỳ mới |

Ba điều cần đặc biệt giữ rõ:

1. **Một người có nhiều vai trò.** Hà có thể vừa là bên mua vừa là người nộp hồ sơ giúp Minh; hai vai trò đó vẫn phải phân biệt.
2. **Một sự kiện có nhiều lần gửi.** Gửi qua đại lý rồi qua ứng dụng có thể vẫn là một yêu cầu, không phải hai quyền lợi độc lập.
3. **Một hợp đồng có nhiều đồng hồ.** Ngày ký, ngày bắt đầu bảo vệ, ngày sự kiện, ngày điều trị, ngày nộp hồ sơ và ngày thanh toán có thể khác nhau.

Khi sản phẩm dùng ngày sự kiện để xác định phạm vi, phải lưu được căn cứ của ngày đó. Những sản phẩm có cơ chế kích hoạt khác cần một mô hình riêng, không sao chép máy móc cách tính của bài này.

## 3. Từ nhu cầu đến hợp đồng có hiệu lực

### 3.1. Tư vấn và tiếp nhận đề nghị

Ngày 01/03/2027, Hà trao đổi nhu cầu bảo vệ chi phí điều trị tai nạn cho Minh. Đại lý ghi nhận mục tiêu, giới thiệu phạm vi, mức khấu trừ, giới hạn và các loại chứng từ cần thiết. Ngày 02/03, Hà và Minh hoàn thành bộ đề nghị theo yêu cầu của sản phẩm giả định.

Đầu ra cần bàn giao cho bộ phận thẩm định gồm:

- Đúng người được bảo hiểm, không dùng toàn bộ thông tin của người đóng phí thay cho Minh.
- Bản khai và tài liệu của đúng lần đề nghị.
- Sản phẩm, phương án quyền lợi và mức phí đang được đề xuất.
- Những thông tin còn thiếu hoặc cần xác minh.
- Bằng chứng khách hàng đã nhận được tài liệu giải thích cần thiết.

**Báo phí không phải quyết định phát hành.** Trong tình huống này, việc đại lý tiếp nhận hồ sơ hoặc Hà chuyển tiền chưa đủ để kết luận mọi rủi ro đã được nhận bảo hiểm.

### 3.2. Thẩm định và chấp thuận

Ngày 05/03, bộ phận thẩm định yêu cầu bổ sung thông tin nghề nghiệp của Minh. Ngày 06/03, thông tin được cung cấp và kiểm chứng. Ngày 07/03, doanh nghiệp chấp nhận phương án được nêu trong quyết định thẩm định.

Yêu cầu bổ sung ở đây thuộc **đề nghị bảo hiểm**, không phải bổ sung chứng từ bồi thường. Cả hai đều có thể mang tên “bổ sung hồ sơ” nhưng phải được liên kết với đúng đối tượng gốc.

Nếu Minh thay đổi thông tin trước thời điểm chấp nhận mà thông tin đó có thể ảnh hưởng đến quyết định, không âm thầm cập nhật bản khai rồi giữ nguyên kết quả thẩm định. Cần xác định việc thay đổi có đòi hỏi đánh giá lại hay không.

### 3.3. Phát hành và thu phí

Ngày 08/03, doanh nghiệp phát hành `P-2703` và xác nhận phí đầu kỳ 1,2 triệu đồng đã được đối soát. Các điều kiện kích hoạt đã hoàn tất; ngày bắt đầu bảo vệ được thỏa thuận là 10/03/2027.

Trong sản phẩm giả định:

- `PER-27` có thời hạn bảo vệ từ 10/03/2027 đến hết 09/03/2028.
- Phí đầu kỳ được đóng một lần cho kỳ này.
- Mốc bảo vệ không tự lùi về ngày báo phí, ngày khai hồ sơ hoặc ngày chuyển tiền.
- Một sự kiện trước 10/03 không được coi là thuộc kỳ này chỉ vì ngày nộp hồ sơ ở sau 10/03.

Đây là quy tắc đã cho của bài tập, không phải kết luận về hiệu lực của mọi hợp đồng. Trong thực tế, bộ điều khoản và pháp luật áp dụng phải xác định đầy đủ điều kiện bắt đầu, tạm dừng hoặc chấm dứt trách nhiệm.

## 4. Bản đồ hành trình và các phiên bản điều khoản

### 4.1. Nhìn toàn bộ hành trình trước khi tính từng hồ sơ

```mermaid
flowchart TD
    A["Hà nêu nhu cầu bảo vệ Minh"] --> B["Tiếp nhận đề nghị và khai báo"]
    B --> C["Thẩm định và bổ sung thông tin"]
    C --> D["Chấp nhận và phát hành hợp đồng"]
    D --> E["Đối soát phí và xác nhận hiệu lực"]
    E --> F["Phục vụ hợp đồng và quản lý phiên bản"]
    F --> G["Ghi nhận sự kiện bảo hiểm"]
    G --> H["Tiếp nhận và kiểm chứng chứng từ"]
    H --> I["Chọn phiên bản và tính quyền lợi"]
    I --> J["Duyệt và giữ phần hạn mức"]
    J --> K["Thanh toán và đối soát"]
    K --> L["Thông báo hoặc giải quyết khiếu nại"]
    L --> M["Xem xét tái tục kỳ mới"]
    M --> N["Kết thúc bảo vệ hoặc tiếp tục kỳ mới"]
    N --> O["Theo dõi nghĩa vụ còn lại của kỳ cũ"]
```

Sơ đồ là đường đi chính, không phải hàng rào bắt mọi hồ sơ chạy lần lượt. Thay đổi hợp đồng, giải quyết yêu cầu cũ và chuẩn bị tái tục có thể diễn ra song song.

### 4.2. Một trục thời gian có đủ mốc và bằng chứng

Các ngày trong bảng đều là ngày/tháng/năm.

| Mốc | Diễn biến | Kết quả cần theo dấu |
|---|---|---|
| 01–08/03/2027 | Tư vấn, nộp đề nghị, bổ sung thẩm định, chấp nhận, phát hành và thu phí | `AP-2703` nối đúng với `P-2703`; lưu quyết định và biên nhận đã đối soát |
| 10/03/2027 | Bắt đầu kỳ `PER-27` | `V1` bắt đầu áp dụng cho sự kiện thuộc phạm vi của kỳ |
| 15/07/2027 | Một hồ sơ trước đó, `CL-00`, đã được chi trả 8 triệu đồng | Hạn mức năm đã sử dụng 8; không cần giả định lại cách tính của hồ sơ này |
| 20/08/2027 | Minh gặp sự kiện `EV-01` | Ghi nhận ngày sự kiện và căn cứ; chưa dùng ngày nộp hồ sơ để chọn phiên bản |
| 25/08/2027 | Minh có sự kiện độc lập `EV-02` | Tạo hồ sơ riêng `CL-02`, nhưng cùng dùng hạn mức điều trị của Minh trong `PER-27` |
| 28–30/08/2027 | `CL-01` được duyệt rồi trả 17 triệu đồng | Tách ngày duyệt, ngày thanh toán và kết quả đối soát |
| 31/08–01/09/2027 | Chấp nhận thay đổi quyền lợi, thu đủ phí bổ sung; `V2` có hiệu lực từ 01/09 | Không sửa hồi tố ngày sự kiện hay quyết định cũ |
| 05–07/09/2027 | `CL-02` được duyệt rồi trả 12 triệu đồng | Sự kiện 25/08 vẫn áp dụng `V1` |
| 15–18/09/2027 | Kiểm chứng chứng từ bổ sung `SUP-01` cho `CL-01`, duyệt và trả thêm 3 triệu đồng | Tính lại theo cùng sự kiện, trừ phần đã trả và kiểm tra số dư năm |
| Tháng 02/2028 | Hà nhận phương án tái tục và lựa chọn tiếp tục | Lưu phương án mới, chấp thuận và phí của kỳ mới; không coi thư mời là bằng chứng đã tái tục |
| 10/03/2028 | Kỳ `PER-28` bắt đầu sau khi đáp ứng điều kiện của phương án tái tục | Tạo kỳ và bộ đếm hạn mức mới; vẫn giữ lịch sử `PER-27` |
| 09/03/2029 | `PER-28` hết thời hạn bảo vệ và Hà không tiếp tục tái tục | Dừng bảo vệ cho sự kiện mới theo điều khoản; tiếp tục theo dõi nghĩa vụ cũ nếu có |

Hành trình này phù hợp với cách tiếp cận quan tâm đến khách hàng qua nhiều điểm tiếp xúc, thay vì chỉ tại thời điểm bán hàng. [IAIS, thông báo về tài liệu đối xử công bằng với nhiều nhóm người tiêu dùng](https://www.iais.org/2025/07/iais-publishes-application-paper-on-fair-treatment-of-a-wide-range-of-consumers/) nêu phạm vi xuyên suốt từ phân phối, tư vấn, hỗ trợ đến yêu cầu quyền lợi và khiếu nại. Các mốc và quy tắc cụ thể trong bảng là thiết kế của tình huống học tập.

### 4.3. V1, V2 và kỳ tái tục không được ghi đè lên nhau

Đơn vị tiền trong các bảng tính tiếp theo là **triệu đồng**.

| Nội dung | `V1` trong `PER-27` | `V2` trong cùng `PER-27` | Điều kiện mới của `PER-28` |
|---|---|---|---|
| Sự kiện thuộc thời gian áp dụng | Từ 10/03/2027 đến hết 31/08/2027 | Từ 01/09/2027 đến hết 09/03/2028 | Từ 10/03/2028 đến hết 09/03/2029 |
| Khấu trừ điều trị | 1 cho mỗi sự kiện, trừ một lần trên tổng chi phí hợp lệ của sự kiện | Không đổi | 1 cho mỗi sự kiện |
| Giới hạn chi trả điều trị mỗi sự kiện | 25, sau khấu trừ | Tăng lên 35, sau khấu trừ | 35, sau khấu trừ |
| Hạn mức điều trị mỗi kỳ | 40 cho Minh | Vẫn là 40; không đặt lại bộ đếm | 40 của kỳ mới, tách bộ đếm kỳ cũ |
| Phí | 1,2 đã thu đầu kỳ | Phí bổ sung giả định 0,3 đã thu trước ngày hiệu lực | Phí kỳ mới giả định 1,4 đã đối soát |
| Hiệu lực với sự kiện trước 01/09/2027 | Có, theo khoảng hiệu lực `V1` | Không tăng quyền lợi hồi tố cho sự kiện đó | Không chuyển sự kiện cũ sang kỳ tái tục |

`V2` chỉ tăng giới hạn mỗi sự kiện cho các sự kiện mới thuộc khoảng hiệu lực của nó. Khấu trừ và hạn mức năm không đổi. Vì vậy, mức mỗi sự kiện tăng không đồng nghĩa năm bảo hiểm được cấp thêm 40 triệu đồng.

Nếu sản phẩm thật có thay đổi hồi tố, tăng hạn mức tổng hoặc quy tắc đặt lại bộ đếm khác, phải mô tả rõ trong quyết định thay đổi. Không tự suy rằng mọi sửa đổi đều có cùng cơ chế.

## 5. Theo dấu yêu cầu quyền lợi từ sự kiện đến tiền đã trả

### 5.1. Bộ dữ kiện để tự tính

Cả `EV-01` và `EV-02` đều là tai nạn thuộc phạm vi `V1`. Chứng từ được xác minh là của Minh, không vướng điều kiện loại trừ hay cơ chế phối hợp với nguồn chi trả khác trong ví dụ. Chi phí hợp lệ dưới đây đã qua bước kiểm chứng.

- `CL-00`: đã trả 8, dùng chung hạn mức điều trị `PER-27`.
- `EV-01`: xảy ra 20/08/2027. Bộ chứng từ đầu của `CL-01` có chi phí hợp lệ 18.
- `EV-02`: xảy ra 25/08/2027, độc lập với `EV-01`. `CL-02` có chi phí hợp lệ 13.
- `SUP-01`: nộp 15/09/2027, thêm chi phí hợp lệ 10 của chính `EV-01`; không trùng các hóa đơn đã được tính.
- Không có khoản thu hồi hoặc điều chỉnh giảm nào trong chuỗi chính.
- Đến khi xét `SUP-01`, cả 8, 17 và 12 đều đã được thanh toán, đối soát thành công; không có khoản giữ hạn mức khác.

Sản phẩm giả định quy định thứ tự tính:

1. Gộp chi phí hợp lệ của **cùng sự kiện**.
2. Trừ khấu trừ của sự kiện một lần, không để kết quả âm.
3. Áp dụng giới hạn mỗi sự kiện của phiên bản đúng.
4. Khi bổ sung, xác định phần quyền lợi tăng thêm so với phần đã được cấp cho sự kiện.
5. Chặn số tăng thêm bằng hạn mức kỳ còn khả dụng.
6. Phê duyệt, giữ phần hạn mức cần dùng và tạo nghĩa vụ thanh toán.

### 5.2. Hồ sơ đầu của EV-01

Ngày 28/08, `CL-01` có đủ cơ sở quyết định.

```text
Chi phí hợp lệ ban đầu EV-01              = 18
Sau khấu trừ một lần                      = max(18 - 1, 0) = 17
Sau giới hạn mỗi sự kiện V1                = min(17, 25) = 17
Hạn mức kỳ còn trước quyết định            = 40 - 8 = 32
Số được duyệt lần đầu                      = min(17, 32) = 17
```

Khi duyệt, doanh nghiệp ghi nhận phần 17 đã dành cho nghĩa vụ này. Đến ngày 30/08, lệnh thanh toán được đối soát thành công; số 17 chuyển từ đã duyệt chưa trả sang đã trả, **không trừ hạn mức thêm một lần nữa**.

Lúc này, hạn mức điều trị đã sử dụng là `8 + 17 = 25`; còn 15 nếu không có phân bổ khác.

Hà gửi lại đúng bộ hóa đơn qua ứng dụng vì không biết đại lý đã chuyển. Bộ phận tiếp nhận phải kiểm tra, liên kết lần gửi này với `CL-01` và thông báo trạng thái hồ sơ. Không lập thêm nghĩa vụ 17 chỉ vì kênh hoặc mã lượt tiếp nhận khác.

### 5.3. Sự kiện EV-02 là hồ sơ khác, không phải bổ sung

`EV-02` xảy ra 25/08, trước ngày hiệu lực `V2`, dù quyết định được ban hành 05/09.

```text
Chi phí hợp lệ EV-02                       = 13
Sau khấu trừ riêng của EV-02               = 13 - 1 = 12
Sau giới hạn mỗi sự kiện V1                = min(12, 25) = 12
Hạn mức kỳ còn trước quyết định            = 40 - 8 - 17 = 15
Số được duyệt CL-02                        = min(12, 15) = 12
```

Hai sự kiện được trừ khấu trừ riêng vì điều khoản giả định áp dụng khấu trừ theo sự kiện. Nhưng chúng vẫn cạnh tranh cùng hạn mức năm của Minh, không có hai “ví tiền 40” chỉ vì có hai mã hồ sơ.

Ngày 07/09, sau thanh toán thành công, tổng đã trả là `8 + 17 + 12 = 37`. Hạn mức kỳ còn 3.

### 5.4. Chứng từ bổ sung sau ngày thay đổi quyền lợi

Ngày 15/09, Hà gửi `SUP-01` với chi phí mới 10. Người xử lý cần kiểm chứng:

- Có thuộc cùng tai nạn `EV-01` không?
- Có đúng Minh và đúng dịch vụ điều trị được bảo hiểm không?
- Có hóa đơn bị sửa, hủy hoặc đã nằm trong bộ 18 trước đó không?
- Các chứng từ có đáp ứng điều kiện, thời hạn và căn cứ xét bổ sung của sản phẩm không?
- Đã có quyết định hoặc lệnh trả tiền nào đang xử lý cho chính khoản này không?

Trong chuỗi chính, toàn bộ 10 được xác nhận là chi phí bổ sung hợp lệ. Ngày bổ sung ở sau 01/09 **không** làm `EV-01` chuyển sang `V2`.

```text
Tổng chi phí hợp lệ EV-01 sau bổ sung       = 18 + 10 = 28
Sau khấu trừ một lần cho cả sự kiện        = 28 - 1 = 27
Mức tính theo giới hạn mỗi sự kiện V1      = min(27, 25) = 25
Phần EV-01 đã được cấp và đã trả           = 17
Tăng thêm trước giới hạn kỳ                = max(25 - 17, 0) = 8
Hạn mức kỳ còn tại quyết định bổ sung      = 40 - 8 - 17 - 12 = 3
Số được duyệt tăng thêm                    = min(8, 3) = 3
Tổng thực trả cho EV-01                    = 17 + 3 = 20
```

Không tính `10 - 1 = 9` rồi coi đó là khoản bổ sung, vì cách đó vừa trừ lại khấu trừ, vừa bỏ qua tổng giới hạn của sự kiện.

Cũng không lấy `min(27, 35)` theo `V2` chỉ vì nhân viên đang nhìn màn hình quyền lợi hiện tại. Sự kiện 20/08 phải được nối với `V1`.

Sau khi trả thêm 3, tổng chi của hạn mức điều trị `PER-27` bằng:

| Hồ sơ | Đã trả |
|---|---:|
| `CL-00` | 8 |
| `CL-01`, gồm lần đầu và bổ sung | 20 |
| `CL-02` | 12 |
| **Tổng** | **40** |
| **Hạn mức kỳ còn lại** | **0** |

### 5.5. Giải thích số tiền bằng bảng đối chiếu, không chỉ bằng một kết quả

Với tổng chi phí hợp lệ 28 của `EV-01`, Hà muốn biết vì sao Minh chỉ nhận tổng cộng 20.

| Thành phần đối chiếu | Số tiền | Căn cứ |
|---|---:|---|
| Phần khấu trừ của sự kiện | 1 | Trừ một lần theo `V1` |
| Phần vượt giới hạn mỗi sự kiện | 2 | Sau khấu trừ còn 27 nhưng giới hạn là 25 |
| Phần chưa thể chi do hết hạn mức kỳ | 5 | Mức 25 của sự kiện, nhưng chỉ còn tổng cộng 20 khả dụng cho sự kiện này sau các hồ sơ khác |
| Tổng đã trả cho `EV-01` | 20 | 17 lần đầu và 3 bổ sung |
| **Đối chiếu tổng** | **28** | **1 + 2 + 5 + 20 = 28** |

Đây là giải thích về giới hạn số tiền trong sản phẩm giả định, không phải kết luận rằng 8 triệu còn lại là chứng từ giả hoặc sự kiện ngoài phạm vi. Lý do giảm chi phải đúng bản chất.

Nếu Hà khiếu nại, cần đọc lại quyết định gốc, phiên bản điều khoản, hồ sơ của cùng sự kiện và sổ sử dụng hạn mức. Việc tiếp nhận khiếu nại không tự mở thêm hạn mức hay tự hoàn trả 3 về quỹ khả dụng.

Việc giữ được chứng cứ, hóa đơn và lịch sử trao đổi cũng là một điểm quan trọng trong [hướng dẫn của NAIC về quá trình yêu cầu quyền lợi sau tổn thất](https://content.naic.org/article/navigating-claims-process-recover-and-rebuild). Hướng dẫn đó có bối cảnh bảo hiểm tài sản ở Hoa Kỳ; ở đây chỉ dùng để đối chiếu nhu cầu lưu vết chứng từ, không lấy quy tắc sản phẩm từ đó.

## 6. Những nhánh làm lộ lỗi của hành trình tưởng như đã hoàn tất

### 6.1. Một hóa đơn thuộc sự kiện khác

Giả sử kiểm chứng cho thấy một phần chứng từ trong `SUP-01` thuộc tai nạn mới ngày 12/09. Khi đó không được gộp phần này vào `EV-01` để tránh khấu trừ mới hoặc hưởng cách tính thuận tiện hơn.

Cần phân loại lại theo sự kiện đúng, xác định `V2`, kiểm tra phạm vi, khấu trừ và hạn mức chung còn lại. Các con số trong chuỗi chính không còn được dùng nguyên xi vì dữ kiện đã thay đổi. Không cộng cả phương án giả định này và chuỗi chính như thể hai phương án đều xảy ra.

### 6.2. Hai hồ sơ nhìn thấy cùng một số dư 3

Trước khi duyệt `SUP-01`, một hồ sơ độc lập khác có thể cũng đủ cơ sở chi 4. Nếu cả hai người xử lý cùng nhìn thấy số dư 3 và mỗi người duyệt 3, tổng cam kết sẽ vượt hạn mức.

Yêu cầu nghiệp vụ cần đạt:

- Thứ tự hoặc quy tắc phân bổ khi tranh chấp số dư phải được chủ sản phẩm thống nhất.
- Bước phê duyệt phải xác nhận lại số dư và ghi nhận phần phân bổ như một hành động không bị chen ngang.
- Hồ sơ đứng sau phải tính lại dựa trên phần khả dụng mới, không dựa trên màn hình cũ.
- Phải có dấu vết ai phê duyệt, cho hồ sơ nào, vào thời điểm nào và bao nhiêu.

Không thể giải quyết chuyện thiếu quy tắc ưu tiên chỉ bằng cách “cho hồ sơ nào vào hệ thống trước thì trả trước” nếu sản phẩm chưa chấp nhận quy tắc đó.

### 6.3. Chuyển tiền thất bại không có nghĩa nghĩa vụ chi trả biến mất

Giả sử lệnh trả thêm 3 bị ngân hàng trả về vì thông tin tài khoản sai:

- Nghĩa vụ 3 đã được phê duyệt vẫn cần xử lý, trừ khi có quyết định điều chỉnh hợp lệ.
- Xác minh lại người nhận và dữ liệu thanh toán.
- Tạo hoặc gửi lại lệnh theo cơ chế kiểm soát thanh toán lặp.
- Khi thành công, đối soát với đúng nghĩa vụ 3; không phê duyệt thêm quyền lợi 3.

Không giải phóng hạn mức rồi để một hồ sơ khác dùng mất 3 chỉ vì một lần chuyển tiền thất bại. Việc điều chỉnh hoặc hủy phân bổ phải đi cùng căn cứ về nghĩa vụ, không chỉ căn cứ trạng thái kỹ thuật của lệnh ngân hàng.

### 6.4. Thay đổi thông tin liên hệ không được đổi chủ thể nhận quyền lợi

Hà đổi số điện thoại trong tháng 10. Đây là giao dịch phục vụ hợp đồng. Nó không thay Minh thành người khác, không sửa người thụ hưởng và không thay người nhận tiền điều trị.

Nếu cùng một biểu mẫu vừa đổi số điện thoại vừa yêu cầu đổi người thụ hưởng, cần tách rõ nội dung, điều kiện chấp nhận và mốc hiệu lực của từng yêu cầu. Không dùng một nhãn “cập nhật thành công” để che các quyết định khác nhau.

## 7. Tái tục và kết thúc: đóng kỳ bảo vệ, không xóa lịch sử

### 7.1. Từ thư mời đến kỳ tái tục thực sự

Tháng 02/2028, doanh nghiệp gửi phương án tiếp tục bảo hiểm cho Minh. Hà lựa chọn tái tục; doanh nghiệp hoàn tất đánh giá theo quy tắc của sản phẩm, chấp thuận phương án và đối soát phí 1,4 trước ngày bắt đầu kỳ mới.

Bộ hồ sơ tái tục cần nối được:

- Kỳ cũ `PER-27` và kỳ mới `PER-28`.
- Nội dung quyền lợi được tiếp tục hoặc thay đổi.
- Mức phí, sự chấp thuận và kết quả thu phí.
- Ngày bắt đầu bảo vệ và khả năng có khoảng gián đoạn.
- Thông tin rủi ro được cập nhật và quyết định thẩm định nếu có.

Không suy rằng “khách hàng nhận email nhắc phí” đồng nghĩa hợp đồng đã tái tục hoặc đã thu tiền.

Trong ví dụ, `PER-28` bắt đầu 10/03/2028, có hạn mức điều trị 40 của kỳ mới. Đây không phải việc mở lại 40 cho `PER-27`. Một chứng từ hợp lệ nộp muộn cho `EV-01`, nếu còn được xem xét theo điều khoản, vẫn thuộc kỳ cũ và số dư kỳ cũ.

### 7.2. Không tái tục kỳ tiếp theo

Khi `PER-28` kết thúc ngày 09/03/2029, Hà quyết định không tiếp tục. Cần phân biệt:

| Đối tượng kết thúc | Điều được kết luận | Điều chưa được tự kết luận |
|---|---|---|
| Thời hạn bảo vệ `PER-28` | Dừng nhận sự kiện mới sau mốc hết hạn theo quy tắc của tình huống | Mọi quyền yêu cầu phát sinh từ sự kiện trong kỳ đều biến mất |
| Một hồ sơ quyền lợi | Đã có kết quả xử lý, thông báo và tình trạng nghĩa vụ rõ ràng | Không bao giờ có bổ sung, khiếu nại hoặc điều chỉnh hợp lệ |
| Một nghĩa vụ thanh toán | Đã trả và đối soát, hoặc đã được điều chỉnh có căn cứ | Chỉ cần có mã lệnh chuyển tiền là coi như đã trả |
| Quan hệ phục vụ khách hàng | Không còn hợp đồng bảo vệ đang tiếp tục trong ví dụ | Có thể xóa ngay lịch sử nhận bảo hiểm và chứng từ |

Hồ sơ cần được lưu, hạn chế truy cập và xử lý theo yêu cầu thực tế về pháp luật, hợp đồng và quản trị dữ liệu. Bài học không đặt một thời hạn lưu trữ chung cho mọi sản phẩm.

## 8. Sản phẩm mẫu hoàn chỉnh: bộ bàn giao hành trình bảo hiểm

Một bảng trạng thái cuối cùng chỉ ghi “Hà: đã hoàn tất” sẽ không đủ. Bộ bàn giao tối thiểu nên gồm bản đồ hợp đồng, trục thời gian, bảng tính quyền lợi và nhật ký quyết định có liên kết.

Ví dụ một mục quyết định bổ sung tự chứa:

```text
Khách hàng liên hệ: Hà
Bên mua: Hà
Người được bảo hiểm: Minh
Hợp đồng / kỳ: P-2703 / PER-27
Hồ sơ / sự kiện: CL-01 / EV-01
Ngày sự kiện: 20/08/2027
Phiên bản được dùng: V1
Giao dịch xét: SUP-01, nộp ngày 15/09/2027
Chi phí hợp lệ lũy kế của EV-01: 28
Khấu trừ một lần: 1
Giới hạn chi trả mỗi sự kiện: 25
Phần đã cấp cho EV-01: 17, đã trả
Hạn mức kỳ còn khả dụng: 3
Số tăng thêm được duyệt: 3
Người nhận khoản điều trị: Minh, đã xác minh
Kết quả thanh toán: 3, đối soát thành công ngày 18/09/2027
Lý do không dùng V2: EV-01 xảy ra trước ngày V2 bắt đầu áp dụng
Liên kết bằng chứng: quyết định gốc, bộ chứng từ đầu, SUP-01,
                    bảng sử dụng hạn mức và kết quả đối soát
```

Các điểm phân tích từ bộ bàn giao:

1. **Liên kết theo sự kiện bảo toàn cách tính.** Nếu chỉ nhìn một lượt nộp bổ sung, người xử lý sẽ không biết khấu trừ đã áp dụng hay chưa.
2. **Liên kết theo kỳ bảo toàn tổng hạn mức.** Một hồ sơ riêng lẻ hợp lệ chưa chắc còn toàn bộ số tiền để chi.
3. **Liên kết theo quyết định và thanh toán bảo toàn nghĩa vụ.** Người xem phân biệt được đã duyệt, đang chờ trả và đã trả thành công.
4. **Liên kết theo phiên bản giải thích được khiếu nại.** Cần chứng minh vì sao mức 25 được dùng, thay vì chỉ nói hệ thống tính như vậy.

Các tiêu chí nghiệm thu dưới đây nối phần tư vấn, phát hành, phục vụ hợp đồng, giải quyết quyền lợi và tái tục thành một bộ kiểm chứng đầu-cuối. Mỗi dòng là một ca độc lập hoặc một điểm kiểm tra của chuỗi chính; không cộng thêm khoản tiền của một nhánh ngoại lệ vào tổng 40 của chuỗi chính.

| Cho trước | Khi | Kết quả phải quan sát được |
|---|---|---|
| `AP-2703` đã được chấp nhận ngày 07/03, phát hành và đối soát phí ngày 08/03, ngày bảo vệ là 10/03 | Hoàn tất phát hành `P-2703` | Lưu liên kết đề nghị, quyết định, phí và ngày bảo vệ; không tự lùi hiệu lực về ngày nhận tiền |
| `EV-01` ngày 20/08, bổ sung ngày 15/09 | Xét `SUP-01` | Chọn `V1`, không chọn `V2` |
| Hóa đơn đầu đã được tính trong 18 | Cùng hóa đơn được gửi lại qua kênh khác | Không tăng chi phí hợp lệ hoặc tạo nghĩa vụ mới |
| Các khoản đã trả trong kỳ là 8, 17 và 12 | Duyệt bổ sung cho `EV-01` | Tăng thêm tối đa 3, tổng kỳ không vượt 40 |
| Nghĩa vụ bổ sung 3 đang chờ trả | Ngân hàng báo lệnh thất bại | Giữ được nghĩa vụ và xử lý lại thanh toán, không cấp thêm 3 |
| Kỳ mới có hạn mức 40 | Xét lại chứng từ của sự kiện thuộc kỳ cũ | Không lấy hạn mức kỳ mới trả cho sự kiện cũ |
| Hà là người đóng phí, Minh là người nhận điều trị đã xác minh | Nhập tài khoản của Hà | Yêu cầu căn cứ nhận thay, không tự chấp nhận chỉ từ vai trò đóng phí |
| `PER-27` đã dùng 40 và phương án `PER-28` được chấp thuận, phí đã đối soát | Bắt đầu kỳ tái tục 10/03/2028 | Mở hạn mức 40 của `PER-28`, giữ số sử dụng và liên kết sự kiện của `PER-27`; không chuyển hồ sơ cũ sang kỳ mới |
| `PER-28` hết hạn ngày 09/03/2029, không tái tục nhưng còn một nghĩa vụ đã duyệt chưa thanh toán | Kết thúc bảo vệ | Ngừng bảo vệ sự kiện mới theo điều khoản, vẫn theo dõi nghĩa vụ cũ và dấu vết thanh toán; không xóa lịch sử |

## 9. Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong hành trình | Cách sửa |
|---|---|---|
| Dùng mã khách hàng của Hà cho cả bên mua, người được bảo hiểm và người nhận tiền | Thẩm định nhầm người, trả sai đối tượng | Ghi rõ từng vai trò và liên kết có hiệu lực |
| Dùng quyền lợi đang hiển thị hôm nay cho mọi hồ sơ | Tăng hồi tố giới hạn của `EV-01` từ 25 lên 35 | Chọn phiên bản theo cơ chế kích hoạt đã quy định và bằng chứng thời gian |
| Xem mỗi lượt gửi là một hồ sơ được trả tiền riêng | Cùng hóa đơn có thể được tính hai lần | Đối chiếu sự kiện, chứng từ và nghĩa vụ đã có trước khi phân loại |
| Trừ khấu trừ lại trên khoản bổ sung | Giảm sai quyền lợi của cùng sự kiện | Tính lũy kế sự kiện rồi xác định phần tăng thêm |
| Chỉ nhìn hạn mức mỗi sự kiện | Tổng chi vượt hạn mức năm 40 | Kiểm tra đồng thời giới hạn sự kiện và phần khả dụng của đúng kỳ |
| Trừ hạn mức khi duyệt rồi trừ lần nữa khi chuyển tiền | Khách hàng bị mất hạn mức hai lần | Chuyển trạng thái từ đã duyệt chưa trả sang đã trả, giữ tổng sử dụng nhất quán |
| Đặt lại bộ đếm khi phụ lục thay đổi quyền lợi có hiệu lực | Tạo thêm quyền chi ngoài thỏa thuận | Tách điều khoản thay đổi và quy tắc kế thừa số đã sử dụng |
| Đồng nhất hết hạn với xóa mọi hồ sơ | Không giải quyết được chứng từ hoặc khiếu nại còn hợp lệ | Quản lý vòng đời bảo vệ, hồ sơ, thanh toán và lưu trữ riêng |

## 10. Bài thực hành

Các bài dưới đây là các ca độc lập. Không cộng kết quả của bài này vào số dư của bài khác.

### Bài 1. Lần theo vai trò và bằng chứng phát hành

Hà đóng phí cho hợp đồng bảo vệ Minh. Linh được chỉ định cho quyền lợi tử vong. Ngày 08/03 hợp đồng được phát hành và phí đã đối soát; ngày bắt đầu bảo vệ được thỏa thuận là 10/03.

1. Ai là người được bảo hiểm?
2. Linh có tự động nhận khoản hoàn trả điều trị không?
3. Chỉ có biên nhận tiền ngày 04/03 thì đã đủ chứng minh sự kiện ngày 05/03 thuộc trách nhiệm chưa?
4. Nêu hai bằng chứng cần liên kết để xác nhận mốc bắt đầu bảo vệ trong tình huống.

### Bài 2. Bổ sung khi còn đủ hạn mức kỳ

Giữ quy tắc `V1`: khấu trừ 1 mỗi sự kiện, giới hạn sau khấu trừ 25, hạn mức kỳ 40. Một sự kiện có chi phí hợp lệ đầu 18 và đã trả 17. Nay có thêm chi phí hợp lệ 10 của cùng sự kiện. Trong ca độc lập này, ngoài 17 của sự kiện đang xét, kỳ đó chỉ có 8 đã trả cho hồ sơ khác; không có khoản giữ hạn mức khác.

1. Mức tính lũy kế theo giới hạn mỗi sự kiện là bao nhiêu?
2. Phần tăng thêm trước giới hạn kỳ là bao nhiêu?
3. Số trả thêm và số dư kỳ sau khi trả thêm là bao nhiêu?
4. Vì sao không lấy 10 trừ 1 để tính phần tăng thêm?

### Bài 3. Hai đề nghị cùng dùng phần khả dụng cuối

Một hạn mức kỳ 40 đã có 37 được sử dụng. Hồ sơ A cần duyệt thêm 3, hồ sơ B cần duyệt thêm 4. Chủ sản phẩm đã quy định và xác nhận thứ tự xử lý trong ca này là A trước B. Không có điều chỉnh hay thu hồi nào.

1. Mỗi hồ sơ có thể được phân bổ thêm tối đa bao nhiêu theo thứ tự đã cho?
2. Cần kiểm soát gì tại bước phê duyệt?
3. Nếu lệnh trả tiền A thất bại do tài khoản sai, có thể tự chuyển 3 sang B không?

### Bài 4. Sự kiện cũ xuất hiện sau tái tục

Kỳ `PER-27` đã hết thời hạn bảo vệ và đã dùng hết hạn mức 40. Trong kỳ đó, `V1` áp dụng cho sự kiện từ 10/03 đến hết 31/08/2027; `V2` chỉ áp dụng cho sự kiện từ 01/09/2027 và không hồi tố. Kỳ `PER-28` vừa bắt đầu với hạn mức riêng 40, không dùng để thanh toán sự kiện của kỳ cũ. Một chứng từ điều trị mới được nộp cho sự kiện đã xảy ra ngày 20/08/2027. Trong ca này, chứng từ vẫn đủ điều kiện được xem xét theo điều khoản của kỳ cũ.

1. Cần liên kết chứng từ với kỳ nào và phiên bản nào?
2. Có thể lấy 40 của kỳ mới để chi không?
3. Nếu chi phí được kiểm chứng hợp lệ nhưng không còn hạn mức, thông báo cần phân biệt những điều gì?

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1**

1. Minh là người được bảo hiểm.
2. Không. Linh được chỉ định cho quyền lợi tử vong; quyền lợi đang xét là hoàn trả điều trị cho Minh theo giả định.
3. Chưa đủ. Biên nhận tiền không thay thế quyết định nhận bảo hiểm, điều kiện kích hoạt và mốc bắt đầu bảo vệ đã thỏa thuận.
4. Chẳng hạn: hợp đồng hoặc lịch quyền lợi ghi ngày bắt đầu 10/03; quyết định chấp nhận và kết quả đối soát phí xác nhận đã hoàn tất điều kiện. Các bằng chứng phải thuộc đúng `P-2703`, không phải một đề nghị khác.

**Bài 2**

1. `min(18 + 10 - 1, 25) = 25`.
2. `25 - 17 = 8`.
3. Hạn mức kỳ còn trước bổ sung là `40 - 8 - 17 = 15`. Trả thêm `min(8, 15) = 8`; còn `40 - 8 - 17 - 8 = 7`.
4. Khấu trừ áp dụng một lần trên cả sự kiện và giới hạn áp dụng lũy kế; khoản mới phải so với phần đã cấp cho sự kiện, không tính thành sự kiện độc lập.

**Bài 3**

1. A được phân bổ 3; B còn tối đa 0 sau khi A đã được phân bổ. Không phê duyệt thêm 3 cho B dựa trên số dư cũ.
2. Kiểm tra lại số dư và ghi phân bổ trong một bước không bị chen ngang; giữ dấu vết về thứ tự, căn cứ và quyết định.
3. Không tự chuyển. Nghĩa vụ với A vẫn tồn tại khi chỉ có lỗi chuyển tiền; cần xử lý tài khoản và thanh toán. Chỉ điều chỉnh phân bổ khi có căn cứ điều chỉnh nghĩa vụ hợp lệ.

**Bài 4**

1. Kỳ `PER-27`, sự kiện gốc ngày 20/08/2027 và `V1`.
2. Không theo quy tắc đã cho. Kỳ mới không cấp hạn mức hồi tố cho sự kiện cũ.
3. Phân biệt chứng từ được chấp nhận, sự kiện thuộc phạm vi và số còn có thể chi. Không dùng lý do “ngoài phạm vi” hoặc “chứng từ không hợp lệ” để thay cho lý do hạn mức kỳ cũ đã hết.

</details>

## 11. Câu hỏi tự kiểm tra

1. Vì sao không thể mô tả toàn bộ hành trình chỉ bằng một trạng thái của hợp đồng?
2. Vì sao ngày nhận chứng từ bổ sung không tự quyết định phiên bản quyền lợi?
3. Khác biệt nghiệp vụ giữa “gửi lại cùng hóa đơn” và “bổ sung hóa đơn mới của cùng sự kiện” là gì?
4. Vì sao phải tính cả khoản đã duyệt chưa trả khi xác định hạn mức còn khả dụng?
5. Khi khách hàng không tái tục, những đối tượng nào vẫn có thể cần tiếp tục xử lý?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Hợp đồng có thể còn hiệu lực trong khi một hồ sơ đang khiếu nại và một nghĩa vụ đang chờ thanh toán. Trạng thái bảo vệ không thể thay thế trạng thái từng hồ sơ, quyết định hay lệnh trả tiền.
2. Tình huống quy định dùng ngày sự kiện. Chứng từ chỉ bổ sung bằng chứng hoặc chi phí cho sự kiện gốc; nó không thay ngày sự kiện hay tự tạo hiệu lực hồi tố.
3. Gửi lại cùng hóa đơn không tạo thêm chi phí hợp lệ. Hóa đơn mới phải được kiểm chứng, liên kết đúng sự kiện và tính lại lũy kế, sau đó mới xác định có tăng quyền lợi hay không.
4. Khoản đã duyệt đã tạo nghĩa vụ cần được bảo đảm bằng phần hạn mức tương ứng. Nếu bỏ nó khỏi số sử dụng, nhiều hồ sơ có thể cùng chiếm một số dư; khi chuyển sang đã trả cũng không được trừ thêm lần nữa.
5. Hồ sơ gắn với sự kiện cũ, chứng từ bổ sung đủ điều kiện, khiếu nại, nghĩa vụ chưa thanh toán, điều chỉnh và việc lưu trữ có thể còn tiếp tục theo căn cứ áp dụng. Không kết luận mọi việc kết thúc chỉ từ mốc hết hạn bảo vệ.

</details>

## 12. Checklist theo dấu hành trình

- [ ] Bên mua, người được bảo hiểm, người thụ hưởng và người nhận khoản tiền đã được phân vai rõ.
- [ ] Đề nghị, kết quả thẩm định, hợp đồng phát hành và kết quả thu phí nối đúng với nhau.
- [ ] Mỗi sự kiện có ngày và căn cứ kiểm chứng, không chỉ có ngày nhập hồ sơ.
- [ ] Mỗi quyết định quyền lợi tham chiếu đúng phiên bản và kỳ bảo hiểm.
- [ ] Chứng từ bổ sung và lượt gửi trùng được phân loại trước khi tính tăng thêm.
- [ ] Khấu trừ và giới hạn mỗi sự kiện được tính theo đúng tổng lũy kế.
- [ ] Hạn mức dùng chung tính cả khoản đã duyệt chưa trả, không chỉ tiền đã chuyển.
- [ ] Thanh toán có người nhận, nghĩa vụ gốc và bằng chứng đối soát.
- [ ] Phụ lục thay đổi quyền lợi không âm thầm đặt lại bộ đếm.
- [ ] Tái tục có quyết định, điều kiện hiệu lực và hạn mức kỳ mới tách biệt.
- [ ] Hết hạn bảo vệ không làm mất liên kết của nghĩa vụ, bổ sung và khiếu nại kỳ cũ.
- [ ] Người khác có thể dựng lại số tiền cuối cùng từ dữ kiện, điều khoản và lịch sử quyết định.

## 13. Ghi nhớ

Theo dấu một khách hàng qua vòng đời bảo hiểm là theo dấu những cam kết và nghĩa vụ thay đổi theo thời gian. Bản đồ hành trình chỉ thực sự dùng được khi từ một khoản tiền đã trả có thể đi ngược về quyết định, hồ sơ, sự kiện, phiên bản điều khoản, kỳ bảo hiểm và đúng chủ thể.

Trong ca của Hà và Minh, kết quả không chỉ là “đã chi 40”. Điều quan trọng là giải thích được 40 gồm những khoản nào, vì sao chứng từ tháng 09 vẫn dùng `V1`, vì sao phần bổ sung chỉ thêm 3 và vì sao kỳ tái tục không thay đổi trách nhiệm của kỳ cũ.

## Tài liệu tham khảo

1. [NAIC, How Does Insurance Work?](https://content.naic.org/consumer/how-does-insurance-work): đối chiếu thuật ngữ về hợp đồng, phí, người được bảo hiểm, thẩm định và yêu cầu quyền lợi. Nguồn hướng tới người tiêu dùng Hoa Kỳ, không thay thế điều khoản hoặc luật áp dụng cho sản phẩm Việt Nam.
2. [IAIS, IAIS publishes Application Paper on fair treatment of a wide range of consumers](https://www.iais.org/2025/07/iais-publishes-application-paper-on-fair-treatment-of-a-wide-range-of-consumers/): giới thiệu phạm vi quan tâm đến khách hàng xuyên suốt nhiều điểm tiếp xúc và quá trình phục vụ. Không dùng tài liệu này làm nguồn cho các mức tiền giả định.
3. [NAIC, Navigating the Claims Process: Recover and Rebuild](https://content.naic.org/article/navigating-claims-process-recover-and-rebuild): tham khảo nhu cầu ghi nhận tổn thất, chứng từ và quá trình yêu cầu quyền lợi; bối cảnh gốc là tổn thất tài sản sau thiên tai, không phải bộ quy tắc tính quyền lợi điều trị trong bài.
