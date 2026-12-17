# Phân tích tồn kho của bộ theo từng linh kiện hoặc mã bộ độc lập

> **Trọng tâm bài học:** Phân tích lượng có thể hứa bán và lượng cần giữ cho từng dòng bộ, tùy bộ dùng linh kiện rời hay SKU hộp đã đóng sẵn. **Nguyên tắc cốt lõi:** Một đơn vị vật lý chỉ được cam kết một lần; giá và định mức đã chốt theo dòng đơn phải được truy vết độc lập với quyết định cộng tồn khi hủy, trả hoặc hoàn tiền.

## Mục tiêu học tập

- Phân biệt bộ ảo, hộp độc lập và mô hình kết hợp bằng đối tượng vật lý được giữ, xuất và nhận trả.
- Tính số bộ khả dụng theo định mức, đơn vị, kho và tổng nhu cầu dùng chung của bộ, hàng lẻ và quà.
- Thiết kế quy tắc giữ chỗ, chuyển nguồn và chống xử lý lặp mà không nhận vượt hàng cuối hoặc nhân đôi tồn.
- Đối chiếu lượng giữ, lượng xuất, lượng hủy và lượng nhận trả với từng dòng nguồn và phiên bản cấu hình.
- Viết tiêu chí nghiệm thu cho hủy hoặc trả một phần, trong đó tiền hoàn theo phân bổ cũ không tự làm tăng hàng có thể bán.

## 1. Một bộ bán ra chưa chắc là một đơn vị tồn kho

Trên trang bán hàng, “Bộ bình nước và hai cốc” có thể xuất hiện như một sản phẩm, có một mức giá và một nút thêm vào giỏ. Trong kho, bộ đó có thể chưa tồn tại: nhân viên chỉ lấy một bình và hai cốc rời khi xử lý đơn. Ngược lại, một bộ quà tặng đã đóng hộp, dán mã riêng và niêm phong thực sự là một mặt hàng tồn kho độc lập. Hai cách tổ chức có thể cho trải nghiệm mua tương tự, nhưng khác nhau ở thứ phải giữ chỗ, thời điểm trừ tồn, cách giải phóng và cách tiếp nhận hàng trả.

Bài học này phân tích hai mô hình đó trong thương mại điện tử. Trọng tâm không phải cách ghi sổ kế toán sản xuất, mà là câu hỏi: **khi cửa hàng hứa giao một bộ, những đơn vị vật lý nào không còn được hứa cho người mua khác?** Từ câu trả lời này mới xác định được số lượng cho phép đặt, quyền nhận quà, hành vi khi gửi lại yêu cầu và tác động của việc hủy hoặc trả một phần đơn.

Cần phân biệt bốn khái niệm ngay từ đầu:

| Khái niệm | Ý nghĩa trong bài | Không được mặc định |
|---|---|---|
| Bộ bán hàng | Cách trình bày và định giá một tổ hợp sản phẩm cho khách | Có hàng đóng sẵn trong kho |
| Mã bộ độc lập | SKU được kho kiểm đếm, giữ chỗ và xuất nhập như một đơn vị riêng | Còn được sử dụng đồng thời các linh kiện đã nằm trong bộ |
| Định mức bộ | Danh sách mã linh kiện và số lượng cần cho một bộ, có phiên bản áp dụng | Luôn bằng định nghĩa mới nhất trên danh mục |
| Khả dụng để hứa bán | Lượng hàng chưa bị chặn hoặc dành cho cam kết khác, tại phạm vi giao hàng phù hợp | Bằng tồn vật lý hoặc bằng số hiển thị trên trang sản phẩm |

“Linh kiện” ở đây chỉ thành phần của bộ, có thể là hàng hoàn chỉnh như bình, cốc, túi vải hoặc phụ kiện. Một linh kiện có thể đồng thời được bán lẻ, nằm trong nhiều bộ và được dùng làm quà tặng. Các vai trò thương mại khác nhau không tạo ra các kho vật lý riêng nếu chúng cùng tiêu thụ một nguồn hàng.

## 2. Chọn đối tượng quản lý tồn trước khi viết quy tắc bán

### 2.1. Bộ ảo: giữ linh kiện, không giữ thêm một lượng tồn bộ

Bộ ảo là cấu hình bán hàng được thực hiện bằng hàng rời. Ví dụ, `BO-BC` gồm một `BINH` và hai `COC`. Khi khách đặt hai bộ, nhu cầu kho là hai bình và bốn cốc. Mã `BO-BC` có thể vẫn xuất hiện trên đơn hoặc báo cáo doanh số, nhưng không vì thế có một sổ tồn vật lý thứ hai.

Ưu điểm là hàng rời được chia sẻ giữa bán lẻ và nhiều bộ, tránh phải đóng sẵn mọi cấu hình. Đổi lại, khả năng bán bộ phụ thuộc vào linh kiện khan hiếm nhất, các cam kết đang dùng chung hàng và khả năng lấy đủ hàng tại nơi thực hiện đơn.

Nếu một bộ ảo vừa bị giữ hai đơn vị ở mã bộ, vừa giữ các linh kiện, hệ thống đã tạo hai lần ràng buộc cho cùng một nhu cầu. Nếu chỉ giữ mã bộ ảo mà không ràng buộc linh kiện, đơn bán lẻ vẫn có thể lấy mất hàng đã hứa cho khách mua bộ.

### 2.2. Bộ đóng sẵn: giữ SKU bộ, không giữ lại linh kiện bên trong

Với bộ đã đóng gói, kho quản lý `HOP-BC` như một SKU riêng. Đóng một hộp là sự chuyển đổi từ hàng rời sang hàng bộ: lượng linh kiện rời giảm và lượng hộp hoàn thành tăng theo một nghiệp vụ được xác nhận. Tại thời điểm bán hộp, nguồn đáp ứng là tồn `HOP-BC`, không phải một phép tính giả định từ linh kiện rời.

Khách đặt hai hộp thì giữ hai `HOP-BC`. Một bình hoặc hai cốc trong hộp không còn là hàng rời có thể bán lẻ. Muốn bán lại chúng dưới dạng hàng rời phải có nghiệp vụ tháo bộ, kiểm tra tình trạng và nhập về đúng mã có thể bán. Không được chỉ sửa số tồn hiển thị để “mượn tạm” linh kiện.

Mã bộ độc lập cũng không đồng nghĩa với hàng không bao giờ được tháo. Điều cần chốt là ai được tháo, khi nào được tháo, bằng chứng hoàn tất và trạng thái hàng sau tháo. Nếu hộp đã được giữ cho một đơn, thao tác tháo không được làm mất quyền giao hàng của đơn đó.

### 2.3. Mô hình kết hợp phải là hai nguồn rõ ràng

Một cửa hàng có thể có hộp đóng sẵn và vẫn có khả năng soạn bộ từ hàng rời. Đây là mô hình kết hợp, không phải quyền cộng tùy ý hai con số. Cần mô tả:

- Hộp sẵn và bộ soạn mới có thật sự tương đương về thành phần, bao bì, hạn sử dụng và cam kết giao hay không.
- Đơn ưu tiên lấy hộp hay linh kiện; có được dùng cả hai nguồn cho nhiều bộ trong cùng dòng đơn không.
- Việc chuyển sang nguồn khác có được diễn ra sau khi giữ chỗ hoặc thanh toán không.
- Nguồn đã chọn được ghi ở đâu để hủy đơn chỉ giải phóng đúng nguồn đó.
- Các giới hạn dùng chung như quà tặng, vật tư đóng gói hoặc năng lực lắp bộ có bị tính hai lần không.

Ví dụ, có hai hộp sẵn và đủ hàng rời làm ba bộ thì tối đa có thể đáp ứng năm bộ nếu mọi điều kiện tương đương và không có nguồn lực dùng chung gây giới hạn. Nếu cả năm bộ đều phải kèm túi quà nhưng chỉ có bốn túi rời, giới hạn thực tế là bốn. Nếu mỗi hộp sẵn đã chứa túi và túi đó đã rời tồn hàng rời, không được trừ túi đó lần thứ hai.

## 3. Tính khả dụng từ đúng nguồn, đơn vị và địa điểm

### 3.1. Công thức cho bộ ảo

Trong phạm vi một kho có thể soạn trọn bộ, đặt:

- `A_i`: lượng vật lý đã xác nhận của linh kiện `i`.
- `Q_i`: lượng trong `A_i` chưa được bán, như hàng cách ly, hỏng hoặc chờ kiểm tra.
- `R_i`: lượng đã giữ cho mọi đơn và mọi kênh cùng dùng nguồn hàng.
- `B_i`: lượng đệm không hứa bán, nếu chính sách áp dụng.
- `q_i`: số đơn vị linh kiện `i` cần cho một bộ.

Các nhóm loại trừ phải được định nghĩa không chồng lấn. Nếu một hệ thống đã cung cấp con số khả dụng sau khi trừ giữ chỗ, không tiếp tục trừ `R_i` lần nữa.

```text
S_i = max(0, A_i - Q_i - R_i - B_i)
Khả_dụng_bộ_tại_kho = min trên mọi linh kiện bắt buộc i của floor(S_i / q_i)
```

Đây là lượng có thể hứa theo ảnh chụp dữ liệu hiện tại, không phải cam kết rằng mọi yêu cầu đồng thời sẽ được chấp nhận. Quyết định cuối cùng vẫn nằm ở nghiệp vụ giữ chỗ có kiểm soát tranh chấp.

Định mức phải dùng đơn vị quy đổi nhất quán. Nếu kho đếm cốc theo chiếc nhưng mua hàng ghi thùng sáu chiếc, số “hai” trong bộ phải nói rõ là hai chiếc hay hai thùng. Các lựa chọn màu và kích cỡ cũng phải được phân rã đến SKU cụ thể: một bình xanh không tự thay thế cho bình đỏ mà khách đã chọn.

### 3.2. Ví dụ tính theo linh kiện và quà bắt buộc

Dữ liệu dưới đây là tình huống giả định độc lập, tính tại kho A. Mọi số lượng đều là đơn vị bán lẻ; lượng đệm bằng không. Bộ `BO-BC-v1` gồm một bình và hai cốc. Trong chương trình đang xét, mỗi bộ còn được hứa chắc chắn một túi quà lấy từ tồn `TUI` riêng, không nằm sẵn trong bình hoặc cốc.

| SKU | Vật lý `A` | Chặn bán `Q` | Đã giữ `R` | Còn khả dụng `S` | Cần cho một bộ có quà |
|---|---:|---:|---:|---:|---:|
| BINH | 9 | 1 | 2 | 6 | 1 |
| COC | 16 | 0 | 5 | 11 | 2 |
| TUI | 4 | 0 | 1 | 3 | 1 |

Không xét túi, số bộ tạo được là `min(6, floor(11/2)) = 5`. Với lời hứa chắc chắn mỗi bộ có một túi, số bộ được nhận theo chương trình là `min(6, 5, 3) = 3`.

Cần phân biệt “bộ đã hết hàng” với “quà đã hết”. Nếu chính sách cho phép mua bộ không nhận túi, cửa hàng có thể vẫn bán bộ thường sau khi quà hết, nhưng phải thể hiện và xác nhận đúng quyền lợi trước khi khách chốt mua. Không được quảng cáo ba đơn vị khả dụng có quà rồi âm thầm nhận thêm đơn không quà với cùng lời hứa.

### 3.3. Ví dụ tính theo mã hộp độc lập

Trong tình huống khác, kho có bốn `HOP-BC`, một hộp đang chờ kiểm tra và một hộp đã được giữ. Khả dụng hộp là `4 - 1 - 1 = 2`.

Linh kiện đã nằm trong bốn hộp không còn nằm trong số hàng rời dùng để tính khả dụng. Dù kho còn mười cốc rời, cửa hàng vẫn chỉ hứa hai hộp nếu không cho phép đóng thêm trong thời gian cam kết giao. Dù hết cốc rời, hai hộp đạt điều kiện vẫn có thể bán được.

Nếu có cho phép đóng thêm, cần tách nguồn “hộp đã sẵn sàng” và “hàng rời sẽ được đóng”. Hàng rời chưa hoàn thành không được báo thành hộp có thể xuất ngay. Thời gian đóng bộ có thể làm thay đổi lựa chọn giao nhanh mà không làm thay đổi tên sản phẩm thương mại.

### 3.4. Không ghép tồn nhiều kho nếu không ghép được hàng

Với bộ cần một bình và hai cốc, kho A có một bình nhưng không có cốc; kho B có hai cốc nhưng không có bình. Tổng toàn mạng trông như đủ một bộ. Nếu không cho chia bộ thành nhiều kiện hoặc chuyển kho kịp cam kết, số bộ có thể nhận tại thời điểm đó vẫn là không.

Khi cho phép thực hiện bộ từ nhiều kho, phải mô tả cả hệ quả: số kiện, phí giao, lịch giao, điều kiện quà, việc hủy khi một kiện không thể giao và cách hiển thị trạng thái chưa đủ bộ. Không dùng phép cộng tồn toàn mạng để che đi những quyết định đó.

## 4. Định mức phải được chốt theo giao dịch, không chạy theo danh mục mới

Danh mục có thể đổi từ `BO-BC-v1 = 1 BINH + 2 COC` thành `BO-BC-v2 = 1 BINH + 1 COC + 1 NAP`. Đơn đã được xác nhận theo phiên bản v1 không tự chuyển sang v2 chỉ vì kho soạn hàng sau thời điểm cập nhật.

Đối với từng dòng bộ, tối thiểu cần lưu hoặc truy vết được:

| Thông tin | Vì sao cần |
|---|---|
| Mã dòng bộ và số lượng khách mua | Là liên kết thương mại cho giá, ưu đãi, hủy và hoàn |
| Mã/phiên bản định mức có hiệu lực khi chốt giao dịch | Khôi phục đúng nghĩa của lời hứa ban đầu |
| SKU thành phần, số lượng mỗi bộ, thuộc tính biến thể | Tránh lấy nhầm màu, cỡ hoặc số chiếc |
| Nguồn đáp ứng: hộp sẵn hay linh kiện | Giữ và giải phóng đúng đối tượng tồn |
| Kho hoặc phạm vi đáp ứng đã chấp nhận | Không sử dụng nhầm hàng ngoài phạm vi giao |
| Liên kết giữ chỗ và số lượng chưa dùng/đã dùng/đã giải phóng | Chặn giữ lặp, trừ lặp hoặc nhả quá lượng |
| Các dòng quà và điều kiện được hưởng | Phân biệt thiếu hàng bán với thiếu quyền lợi |
| Giá đã chốt và phân bổ đến thành phần nếu cần hoàn từng phần | Không dùng giá danh mục mới để hoàn đơn cũ |

Không nhất thiết hiển thị toàn bộ thành phần như những dòng khách mua lẻ. Tuy nhiên, hệ thống cần ánh xạ từ dòng bộ sang nhu cầu kho và các sự kiện hậu mãi. Một dòng “hai bộ” chỉ biết tổng tiền mà không biết bốn cốc thuộc giao dịch nào sẽ gây khó khăn khi một cốc bị trả hoặc một bộ bị hủy.

Thay thế linh kiện là thay đổi lời hứa nếu ảnh hưởng thuộc tính khách đã chọn, công năng hoặc giá trị được cam kết. Quy tắc “hết loại nào thay loại khác” không được để thành quyết định ngầm của kho. Cần xác định loại thay thế được chấp nhận trước, cách ghi nhận và trường hợp phải xin khách lựa chọn lại.

## 5. Từ giỏ hàng đến giữ chỗ và xuất kho

### 5.1. Mỗi thời điểm có một mức cam kết khác nhau

Thêm bộ vào giỏ có thể chỉ là tính giá và kiểm tra sơ bộ. Giỏ chỉ thật sự giữ hàng nếu chính sách có quy định thời hạn, phạm vi và cơ chế hết hạn. Dòng thông báo “đã thêm vào giỏ” không được bị hiểu thành bảo đảm hàng vô thời hạn.

Một luồng nghiệp vụ có thể tổ chức như sau:

```mermaid
flowchart TD
    A["Giỏ có bộ và các dòng mua lẻ"] --> B["Chốt định mức và gộp nhu cầu theo SKU, kho"]
    B --> C{"Có thể giữ đủ toàn bộ nhu cầu?"}
    C -->|Không| D["Báo thiếu; không để lại cam kết rời rạc"]
    C -->|Có| E["Giữ chỗ có thời hạn và liên kết dòng đơn"]
    E --> F{"Kết quả thanh toán hoặc xác nhận đơn"}
    F -->|Được chấp nhận| G["Tiếp tục cam kết; chuyển soạn hàng"]
    F -->|Hết hạn hoặc hủy hợp lệ| H["Giải phóng phần chưa sử dụng"]
    G --> I["Xuất hàng theo phần đã thực hiện"]
    I --> J["Trừ vật lý và tất toán giữ chỗ tương ứng"]
    I --> K["Trả hàng: tiếp nhận, kiểm tra, quyết định tồn khả dụng"]
```

Điểm thời gian chính xác phụ thuộc kênh và hình thức thanh toán, nhưng phải nhất quán. Thanh toán thành công không phải là bằng chứng hàng đã xuất kho. Bàn giao vận chuyển cũng không đồng nghĩa khách đã nhận đủ bộ. Các sự kiện này có thể thay đổi trạng thái đơn, nhưng chỉ những chuyển động hàng đã xác nhận mới thay đổi tồn vật lý theo quy tắc đã chọn.

### 5.2. Gộp nhu cầu toàn giỏ trước khi kiểm tra

Giỏ có hai bộ `BO-BC` và ba cốc mua lẻ cần hai bình và bảy cốc, không phải chỉ hai bình và bốn cốc. Nếu còn thêm quà là một cốc theo chương trình khác, tổng nhu cầu cốc còn phải tăng tương ứng.

```text
Nhu_cầu_SKU = tổng nhu cầu từ các dòng bộ
            + tổng nhu cầu từ các dòng mua lẻ
            + tổng nhu cầu từ các quà đã cam kết
```

Không kiểm tra độc lập từng dòng trên cùng một ảnh chụp tồn rồi nhận tất cả. Từng dòng có thể đủ nhưng tổng giỏ lại thiếu. Ngược lại, không giữ thêm một lần linh kiện chỉ vì nó xuất hiện trong cả danh sách thành phần lẫn danh sách lấy hàng của cùng một cam kết.

### 5.3. Lượng giữ thay đổi nhưng tổng vật lý chưa đổi

Tiếp tục đúng dữ liệu kho A ở mục 3.2, các bước sau đều là giữ chỗ, chưa xuất kho:

| Thời điểm | Sự kiện mới được chấp nhận | Khả dụng BINH | Khả dụng COC | Khả dụng TUI |
|---|---|---:|---:|---:|
| T0 | Trước yêu cầu mới | 6 | 11 | 3 |
| T1 | Giữ hai bộ có quà: 2 bình, 4 cốc, 2 túi | 4 | 7 | 1 |
| T2 | Đơn khác giữ ba cốc mua lẻ | 4 | 4 | 1 |
| T3 | Giữ thêm một bộ có quà | 3 | 2 | 0 |

Sau T3, lượng vật lý vẫn là chín bình, mười sáu cốc và bốn túi. Lượng đã giữ cộng dồn lần lượt là năm bình, mười bốn cốc và bốn túi; một bình vẫn bị chặn bán. Bộ thường còn có thể tạo được một bộ từ phần khả dụng, nhưng chương trình hứa túi cho mỗi bộ không thể nhận thêm nếu không có nguồn khác hợp lệ.

Khi một bộ ở T1 được xuất, vật lý giảm một bình, hai cốc, một túi; phần giữ tương ứng cũng được tất toán đúng một lần. Với riêng sự chuyển đổi từ giữ sang xuất, khả dụng không tăng đột ngột: hàng chỉ chuyển từ “đang cam kết trong kho” sang “đã rời kho”. Nếu hệ thống vừa trừ vật lý vừa giữ nguyên toàn bộ lượng giữ cũ, nó sẽ làm khả dụng giảm thêm một lần không đúng.

## 6. Tranh chấp hàng cuối và yêu cầu đặt hàng gửi lại

### 6.1. Tranh chấp có thể xảy ra giữa bộ và hàng lẻ

Giả sử chỉ còn một bình và hai cốc khả dụng. Khách An đặt một bộ; khách Bình cùng lúc đặt một bình lẻ. Cả hai trang có thể vừa hiển thị còn hàng. Kết quả hợp lệ là một yêu cầu giành được cam kết cần thiết và yêu cầu còn lại bị từ chối hoặc được đưa sang lựa chọn khác mà khách chấp nhận.

Kết quả không hợp lệ là nhận cả hai vì mỗi luồng đã kiểm tra trước khi luồng kia giữ. Cũng không hợp lệ nếu luồng mua bộ giữ được hai cốc, thất bại ở bình nhưng không trả lại cốc, khiến đơn không thành công vẫn chiếm hàng.

Yêu cầu nghiệp vụ nên diễn đạt theo kết quả có thể quan sát, không chỉ bằng tên một kỹ thuật xử lý đồng thời:

- Tổng lượng cam kết trên cùng nguồn không vượt lượng được phép hứa.
- Bộ chỉ được xác nhận khi đủ mọi thành phần bắt buộc và quà đã hứa.
- Nếu không giữ đủ, các phần giữ tạm của chính lần thử đó phải được hoàn tác hoặc hết hạn có kiểm soát; không được giải phóng phần của đơn khác.
- Khách thất bại nhận được kết quả rõ ràng và không bị thu tiền như thể đơn đủ hàng.
- Nếu thanh toán đã thành công trước khi phát hiện thiếu, đơn phải đi vào luồng xử lý ngoại lệ có đối soát, không tự coi là đã giao hoặc tự thay hàng.

Có thể có các bước giữ tạm khác nhau bên trong, nhưng trạng thái đơn đã xác nhận và thông tin trả cho khách phải tuân thủ nguyên tắc đủ bộ. Nếu doanh nghiệp cho phép nhận đơn thiếu hàng để giao sau, đó phải là lựa chọn được công bố với thời hạn mới, không phải cách giấu lỗi vượt tồn.

### 6.2. Gửi lại yêu cầu không được trở thành một đơn mua mới

Khách nhấn đặt hàng, mạng chậm rồi gửi lại cùng yêu cầu. Cổng thanh toán cũng có thể gửi lại thông báo thành công. Với cùng một ý định đặt hàng được hệ thống nhận diện là bản gửi lại, kết quả cần trỏ về giao dịch cũ hoặc trạng thái đang xử lý, không giữ thêm bộ, tạo thêm quà hay thu thêm tiền.

Cần phân biệt bản gửi lại với việc khách chủ ý đặt thêm lần nữa. Không dùng mỗi tên khách và tổng tiền để gộp: hai đơn mua thật có thể giống hệt nhau. Việc nhận diện phải gắn với ý định giao dịch đã chốt, có phạm vi và thời hạn rõ ràng. Nếu cùng định danh yêu cầu nhưng nội dung giỏ thay đổi, không được âm thầm coi đó là cùng một đơn đã thành công.

Đối với bộ ảo, chống lặp phải bao phủ cả dòng cha, các nhu cầu thành phần, quà và giữ chỗ. Chỉ chống tạo lặp dòng đơn nhưng vẫn tạo lặp giữ chỗ sẽ làm hàng “biến mất” khỏi khả dụng. Với hộp sẵn, vấn đề tương tự nằm ở giữ hộp lặp và các quà ngoài hộp.

### 6.3. Hết hạn giữ và thanh toán muộn

Khách thanh toán sau khi giữ chỗ đã hết hạn. Hàng có thể đã được người khác giữ hoặc mua. Không được chỉ phục hồi trạng thái giữ cũ bằng cách trừ tiếp vào nguồn đã hết. Cần kiểm tra quyền tiếp tục của giao dịch tại thời điểm xử lý kết quả thanh toán:

1. Nếu giữ còn hiệu lực và chưa sử dụng, tiếp tục đúng cam kết đó.
2. Nếu giữ đã hết nhưng còn đủ hàng và chính sách cho phép, thực hiện một cam kết mới được kiểm soát, liên kết với cùng đơn và không tạo đơn thứ hai.
3. Nếu không còn đủ hàng, đưa đơn vào trạng thái ngoại lệ thanh toán để xử lý theo chính sách đã công bố, chẳng hạn hoàn khoản đã thu hoặc đề nghị phương án khác có sự đồng ý của khách.

Hệ thống cần biết sự kiện nào đã được xử lý trước và lượng giữ nào còn hiệu lực. Một thông báo hết hạn đến muộn không được nhả lượng đã xuất kho; một thông báo thanh toán gửi lại không được hồi sinh lượng giữ đã tất toán.

## 7. Đóng bộ và tháo bộ: một lần chuyển đổi, không nhân đôi nguồn hàng

### 7.1. Chốt điểm chuyển quyền sử dụng hàng

Khi kho đóng hộp từ linh kiện, cần xác định thời điểm linh kiện không còn được dùng cho đơn lẻ và thời điểm hộp đủ điều kiện bán. Hai thời điểm này có thể không trùng nhau. Có thể tồn tại trạng thái đang đóng: linh kiện đã được dành cho công việc nhưng hộp chưa qua kiểm tra và chưa khả dụng.

Không được đợi đến khi đóng xong mới ràng buộc linh kiện nếu trong thời gian đó chúng vẫn bán được cho đơn lẻ. Cũng không được tăng hộp khả dụng ngay khi có kế hoạch đóng, rồi tiếp tục để linh kiện gốc khả dụng như cũ.

Ví dụ độc lập: ban đầu có tám bình rời, hai mươi cốc rời và không có hộp. Mỗi hộp cần một bình và hai cốc; bỏ qua vật tư bao bì trong ví dụ này. Không có hàng chặn bán hoặc giữ cho đơn khác.

| Trạng thái đã hoàn tất | BINH rời | COC rời | HOP-BC | Bình quy đổi `BINH + HOP` | Cốc quy đổi `COC + 2 × HOP` |
|---|---:|---:|---:|---:|---:|
| Trước đóng | 8 | 20 | 0 | 8 | 20 |
| Đóng xong ba hộp đạt điều kiện | 5 | 14 | 3 | 8 | 20 |
| Tháo một hộp chưa giữ, mọi thành phần đạt điều kiện | 6 | 16 | 2 | 8 | 20 |

Phép quy đổi ở đây phục vụ kiểm tra không nhân đôi vật chất, không phải quy tắc định giá hàng tồn. Nếu một cốc hỏng trong khi tháo, lượng tăng về cốc bán được không còn là hai; phần hỏng phải đi vào trạng thái phù hợp, có lý do và dấu vết. Không ép số khả dụng về đúng định mức lý thuyết bằng cách coi hàng hỏng là hàng bán được.

### 7.2. Đổi nguồn đáp ứng phải có chuyển giao cam kết

Giả sử một đơn đã giữ một hộp, sau đó kho muốn dùng linh kiện thay vì hộp. Kết quả cuối phải chứng minh được:

- Đơn vẫn được đáp ứng đúng cấu hình và quyền lợi khách chấp nhận.
- Nguồn mới đã được bảo đảm trước khi mất quyền dùng nguồn cũ, hoặc đơn được đặt vào trạng thái chuyển giao không thể xác nhận sai.
- Nguồn cũ được giải phóng đúng một lần sau khi chuyển giao hợp lệ.
- Không tồn tại hai đơn cùng tin mình sở hữu một hộp, hoặc một đơn chiếm cả hộp lẫn linh kiện vô thời hạn.

Nếu thay đổi nguồn làm chậm giao, khác bao bì hoặc mất niêm phong đã cam kết, đó không chỉ là tối ưu kho. Cần xử lý như thay đổi phương án thực hiện có ảnh hưởng khách hàng. Khả năng bán về mặt số lượng không thay thế được điều kiện đúng sản phẩm.

## 8. Sửa giỏ, hủy và giao một phần: giải phóng đúng lượng còn lại

### 8.1. Giảm số bộ trước khi xuất

Với bộ ảo, giảm từ hai bộ xuống một bộ trước khi xuất làm giảm nhu cầu một bình và hai cốc. Nếu mỗi bộ của đơn đó đã được giữ một túi quà, cần giải phóng thêm một túi, trừ khi chính sách quà không theo số bộ mà theo điều kiện khác vẫn còn thỏa.

Với hộp độc lập, giảm tương tự giải phóng một hộp, không giải phóng một bình và hai cốc rời. Nếu hộp có quà ở bên trong, không giải phóng riêng quà. Nếu quà ngoài hộp được giữ riêng thì xử lý riêng phần quà đó.

Tăng số bộ phải kiểm tra và giữ phần tăng thêm. Không vì đơn đã tồn tại mà bỏ qua tranh chấp hàng cuối. Sửa biến thể cũng là thay đổi nhu cầu: đổi bình đỏ sang bình xanh cần chuyển cam kết, không chỉ đổi nhãn trên dòng đơn.

### 8.2. Một phần đã xuất không còn là giữ chỗ để nhả

Đơn hai bộ gồm tổng hai bình và bốn cốc. Kho đã xuất đủ một bộ, còn giữ một bình và hai cốc cho bộ còn lại. Khi khách hủy phần chưa xuất, chỉ giải phóng một bình và hai cốc đang giữ. Lượng đã xuất không quay về kho bằng sự kiện hủy; nếu khách trả lại thì phải đi qua luồng trả hàng.

Nếu cửa hàng cho phép xuất linh kiện rời của cùng một bộ ở các thời điểm khác nhau, việc hủy khó hơn. Ví dụ bình đã đi, hai cốc chưa đi. Cần phân biệt:

- Cấm hủy một phần cấu hình và chuyển sang hỗ trợ hoàn tất bộ.
- Cho hủy cốc chưa xuất, định lại quyền lợi hoặc số tiền theo chính sách khách đã chấp nhận.
- Thu hồi bình đã gửi bằng luồng vận chuyển ngược, không coi là hàng đã nhập lại ngay.

Không tự chọn một trong ba cách sau khi có lỗi. Cần đưa vào quy tắc từ trước, cùng cách xử lý phí giao và quà nếu bị ảnh hưởng.

### 8.3. Theo dõi lượng, không chỉ một trạng thái cho toàn bộ

Một dòng bộ có thể đồng thời có phần đã giao, phần đang giữ và phần đã hủy. Vì vậy “đơn đang xử lý” không đủ để suy ra lượng cần giữ.

Trong mô hình không cho giao vượt số lượng đã chốt, với từng SKU theo dòng nguồn có thể theo dõi:

```text
Lượng cần thực hiện ban đầu sau lần sửa được chấp nhận
  = Lượng đã xuất lũy kế
  + Lượng hủy trước xuất lũy kế
  + Lượng còn phải thực hiện

Lượng trả đã tiếp nhận không vượt lượng đã xuất có thể trả.
Lượng giữ đang hiệu lực chỉ bảo đảm phần còn phải thực hiện, không bảo đảm lại phần đã xuất.
```

“Còn phải thực hiện” có thể lớn hơn lượng đang giữ nếu doanh nghiệp có quy trình chờ hàng được phép. Trả hàng không tự làm tăng lại lượng còn phải giao; chỉ tạo nhu cầu giao bù nếu có quyết định đổi hoặc thay thế riêng. Lượng trả cũng không được trừ ngược khỏi lịch sử đã xuất để làm mất dấu giao dịch ban đầu.

## 9. Trả một phần: tách quyết định tiền và quyết định tồn

### 9.1. Nhận một linh kiện không phải nhận lại một bộ

Khách trả một cốc trong bộ. Quyền được hoàn tiền, giá trị hoàn và việc cốc đó có được bán lại là ba quyết định liên quan nhưng khác nhau.

- Quyền hoàn phụ thuộc chính sách áp dụng cho giao dịch và lý do trả.
- Số tiền hoàn phụ thuộc giá đã thanh toán và quy tắc phân bổ, không mặc định bằng giá bán lẻ hiện tại.
- Tồn khả dụng chỉ tăng khi kho đã nhận đúng hàng và xác nhận đủ điều kiện, không phải ngay khi duyệt yêu cầu trả hoặc khi tiền hoàn thành công.

Với bộ ảo, cốc được nhận lại và đạt điều kiện có thể tăng tồn `COC` tại kho nhận. Điều đó chưa chắc làm số bộ khả dụng tăng: bình có thể đã hết, hoặc quà bắt buộc không còn.

Với bộ đóng sẵn, nhận một cốc không được tăng một `HOP-BC`. Nếu cho phép bán lại linh kiện rời, cần phân loại và nhập đúng SKU sau kiểm tra. Nếu chỉ nhận lại nguyên hộp niêm phong đạt điều kiện để bán như hộp, hộp mở hoặc thiếu linh kiện phải ở trạng thái khác cho đến khi có nghiệp vụ xử lý hợp lệ.

### 9.2. Ví dụ đối chiếu tiền hoàn theo dòng nguồn

Tình huống tiền dưới đây là giả định độc lập, nhằm minh họa phân bổ chứ không đặt ra chính sách chung cho mọi cửa hàng:

- Một bộ gồm một bình và hai cốc; giá mua lẻ tại lúc đặt là bình 200.000 đồng, mỗi cốc 100.000 đồng.
- Giá bán bộ là 320.000 đồng. Cửa hàng phân bổ số tiền này theo tỷ lệ giá mua lẻ: bình 160.000 đồng, mỗi cốc 80.000 đồng.
- Khách mua hai bộ và một cốc lẻ giá 100.000 đồng, trả tổng 740.000 đồng. Trong ví dụ không có phí giao, khoản giảm khác hoặc khoản thu cần tách riêng.
- Mỗi bộ có một túi quà giá thanh toán bằng không. Chính sách giả định cho phép trả linh kiện lỗi, giữ nguyên giá các phần còn lại và không thu hồi ưu đãi hay túi do việc trả linh kiện lỗi này.

| Dòng nguồn | Số lượng | Giá trị thanh toán mỗi đơn vị | Thành tiền |
|---|---:|---:|---:|
| Bình thuộc hai bộ | 2 | 160.000 | 320.000 |
| Cốc thuộc hai bộ | 4 | 80.000 | 320.000 |
| Cốc mua lẻ | 1 | 100.000 | 100.000 |
| Túi quà ngoài bộ | 2 | 0 | 0 |
| Tổng |  |  | 740.000 |

Khách trả một cốc lỗi **thuộc bộ thứ nhất**. Số tiền được hoàn theo giả định là 80.000 đồng, không phải 100.000 đồng. Sau hoàn, khoản thanh toán ròng còn 660.000 đồng. Nếu cốc được nhận nhưng xác nhận hỏng, tồn vật lý của hàng nhận trả có thể tăng trong vùng hàng hỏng hoặc chờ xử lý, còn tồn `COC` được hứa bán không tăng.

Nếu khách trả một cốc mua lẻ thay vì cốc thuộc bộ, giá trị được hoàn trong cùng giả định là 100.000 đồng. Do đó SKU giống nhau chưa đủ xác định tiền hoàn: phải biết đơn vị trả thuộc dòng mua lẻ hay thành phần của bộ nào. Không cho khách hoặc nhân viên hoàn lặp một cốc qua cả hai đường đi.

Nếu định mức và giá khiến phát sinh làm tròn, cần chốt cách phân bổ phần lẻ sao cho tổng thành phần bằng đúng tổng tiền bộ. Khi hoàn nhiều lần, tổng tiền hoàn cho một phần không vượt tiền đã phân bổ cho phần đó, trừ khoản bồi hoàn riêng được phê duyệt và ghi tách. Không làm tròn lại từ đầu theo từng lần trả rồi vô tình hoàn nhiều hơn số đã thu.

### 9.3. Hoàn tiền không được kích hoạt cộng tồn tự động

Các tổ hợp sau đều có thể có thật:

| Tình huống | Tác động tiền | Tác động tồn khả dụng |
|---|---|---|
| Chấp nhận bồi hoàn, không yêu cầu gửi hàng lỗi về | Có khoản hoàn theo quyết định | Không có hàng nhận lại để cộng |
| Đã nhận trả, còn chờ kiểm tra | Có thể chưa hoàn hoặc đã hoàn theo chính sách | Chưa tăng lượng được hứa bán |
| Nhận cốc đạt điều kiện bán lại từ bộ ảo | Hoàn theo phần tiền của dòng nguồn | Tăng cốc đúng kho; tính lại số bộ nếu cần |
| Nhận lại nguyên hộp đạt điều kiện bán như hộp | Hoàn theo điều kiện áp dụng | Tăng hộp, không cộng đồng thời các linh kiện |
| Nhận lại hộp thiếu một linh kiện | Xử lý theo chính sách đã xác nhận | Không tăng hộp hoàn chỉnh; phân loại phần thực nhận |

Thay thế hàng lỗi cũng cần cam kết mới cho hàng gửi bù. Không thể coi hàng trả đang trên đường về là nguồn chắc chắn để giữ cho đơn khác hoặc để hứa ngay cho chính giao dịch đổi.

## 10. Quà tặng và nguồn dùng chung có thể là nút thắt thật sự

### 10.1. Phân loại quà theo vị trí vật lý và lời hứa

Một túi có thể là thành phần cố định của hộp, quà ngoài hộp được bảo đảm, hoặc quà chỉ tặng khi còn hàng. Ba cách này dẫn đến ba quy tắc tồn khác nhau:

| Trường hợp | Khi nào ràng buộc tồn | Khi nào thiếu quà chặn mua |
|---|---|---|
| Túi đã nằm trong hộp độc lập | Trong nghiệp vụ tạo hộp; khi bán chỉ giữ hộp | Thiếu túi rời không chặn hộp đã hoàn tất |
| Túi rời được hứa chắc chắn theo bộ | Giữ túi cùng cam kết bộ | Chặn phương án có quà nếu không đủ và không có lựa chọn thay thế được chấp nhận |
| Túi rời theo chương trình còn hàng | Tại điểm xác nhận quyền nhận quà đã quy định | Phụ thuộc thông tin khách được xác nhận, không được bỏ quà sau khi đã hứa chắc chắn |

Mô tả “tặng khi còn hàng” không thay thế được quy tắc phân bổ quà cuối cùng. Vẫn cần biết lúc nào một khách có quyền nhận, thời gian quyền đó được giữ và khi nào quà được trả về cho khách tiếp theo.

### 10.2. Một quà cho mỗi đơn không giống một quà cho mỗi bộ

Nếu mua từ hai bộ được một túi cho cả đơn, đơn ba bộ vẫn chỉ cần một túi, không phải ba. Khi giảm từ ba bộ còn hai, quà vẫn được giữ. Khi giảm từ hai còn một, quyền nhận quà có thể mất theo quy tắc chương trình và túi chưa xuất phải được giải phóng.

Nếu túi đã gửi còn hàng chính bị hủy một phần, đó là vấn đề quyền lợi và đối soát, không phải quyền tự cộng túi trở lại kho. Mọi khoản khấu trừ hoặc yêu cầu trả quà phải dựa trên điều kiện đã áp dụng cho giao dịch, được thể hiện rõ khi xử lý thay đổi. Không tự biến giá niêm yết của quà thành số tiền được thu hồi.

Nếu quà là chính SKU `COC` cũng đang nằm trong bộ, phải cộng nhu cầu vào cùng nguồn. Một bộ cần hai cốc và được tặng thêm một cốc thực tế cần ba cốc; không được kiểm tra hai cốc cho bộ rồi “thêm quà bằng không đồng” mà không ràng buộc chiếc thứ ba.

### 10.3. Bộ nhiều lựa chọn và linh kiện thay thế

Với “chọn hai trong ba mẫu cốc”, công thức lấy giá trị nhỏ nhất theo định mức cố định chỉ áp dụng sau khi khách đã chọn cấu hình cụ thể. Hai cấu hình có thể cạnh tranh cùng mẫu cốc khan hiếm. Không cộng số bộ tối đa của từng cấu hình như thể các cấu hình không dùng chung hàng.

Ví dụ chỉ có một cốc đỏ, một cốc xanh và không có cốc trắng. Hai cấu hình “đỏ + xanh” và “xanh + đỏ” đều trông như tạo được một bộ, nhưng thực chất chỉ tạo được một bộ tổng cộng. Cần chuẩn hóa cùng nhu cầu vật lý dù thứ tự hiển thị khác nhau. Với bộ cho phép kho tự chọn, phải xác định trước giới hạn thuộc tính và ghi nhận cấu hình thực tế đã dùng.

## 11. Mô tả quy tắc qua các sự kiện quan sát được

Bảng sau giúp nối quyết định thương mại với chuyển động tồn. “Xuất” trong bảng là thời điểm xuất kho được quy định trong nghiệp vụ, không phải mọi lần cập nhật trạng thái thanh toán hoặc vận chuyển.

| Sự kiện | Bộ ảo | Hộp độc lập | Điều cần giữ đúng |
|---|---|---|---|
| Xem sản phẩm hoặc giỏ chưa giữ | Tính lại từ các nguồn thành phần phù hợp | Đọc khả dụng hộp phù hợp | Không gọi kết quả hiển thị là cam kết chắc chắn |
| Chấp nhận đặt hàng | Giữ tổng nhu cầu linh kiện và quà ngoài bộ | Giữ số hộp và quà ngoài hộp | Đủ toàn bộ phần bắt buộc, không vượt nguồn |
| Gửi lại cùng yêu cầu | Dùng lại cam kết đã có | Dùng lại cam kết đã có | Không tạo thêm dòng, giữ hoặc thu tiền |
| Thanh toán được chấp nhận | Duy trì hoặc chuyển trạng thái giữ theo chính sách | Tương tự với hộp | Không tự trừ vật lý thêm một lần |
| Xuất một phần | Trừ đúng linh kiện xuất, tất toán giữ tương ứng | Trừ đúng hộp xuất | Không giải phóng phần đã xuất như hủy |
| Hủy phần chưa xuất | Giải phóng đúng linh kiện chưa dùng | Giải phóng đúng hộp chưa dùng | Tính lại quà theo dòng hoặc toàn đơn đúng phạm vi |
| Hoàn tiền | Theo phân bổ tiền và điều kiện áp dụng | Theo phân bổ tiền và điều kiện áp dụng | Không đồng nghĩa nhận hàng về kho |
| Nhận trả đủ điều kiện | Tăng thành phần thực nhận đúng mã | Tăng hộp hoặc hàng rời theo phân loại thực tế | Không cộng đồng thời hộp và linh kiện bên trong |
| Đổi cấu hình hoặc nguồn | Chuyển cam kết có kiểm soát | Chuyển cam kết có kiểm soát | Giữ được lời hứa và không chiếm đôi nguồn |

Dấu vết cần đủ để trả lời: đơn nào đang chiếm linh kiện cuối; cốc trả thuộc bộ nào; lần gửi lại nào đã được xử lý; việc đóng hộp nào đã chuyển hàng rời; và vì sao số bộ khả dụng thay đổi dù không có phiếu nhập hay xuất bộ. Đây là dữ liệu để hỗ trợ khách hàng và đối chiếu, không phải yêu cầu đưa toàn bộ thông tin kho lên giao diện mua.

Nếu khả dụng tính ra âm, cần phân biệt thiếu thật với sai dữ liệu, trễ đồng bộ hoặc ràng buộc bị lặp. Có thể tạm hiển thị không còn bán được để tránh hứa thêm, nhưng không được chỉ ép số về không rồi coi đã giải quyết xong chênh lệch.

## 12. Tiêu chí nghiệm thu theo tình huống e-commerce

Các tiêu chí dưới đây dùng để làm rõ kết quả nghiệp vụ. Mỗi tiêu chí phải được gắn với mô hình áp dụng và trạng thái đầu vào cụ thể, thay vì dùng một câu “đã trừ tồn đúng” cho toàn bộ bài toán.

| Mã | Điều kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| AC01 | Bộ ảo cần 1 bình và 2 cốc; khả dụng lần lượt 6 và 11 | Cho phép hứa tối đa 5 bộ tại cùng kho trước nhu cầu mới; không tạo tồn vật lý bộ |
| AC02 | Cũng dữ liệu AC01 nhưng mỗi bộ được hứa 1 túi; túi khả dụng 3 | Phương án có quà chỉ chấp nhận tối đa 3 bộ; không âm thầm bỏ quà ở bộ thứ tư |
| AC03 | Hộp có vật lý 4, chặn bán 1, giữ 1; cốc rời bằng 0 | Vẫn có thể nhận 2 hộp hợp lệ; không yêu cầu giữ thêm cốc trong hộp |
| AC04 | Giỏ có 2 bộ, mỗi bộ 2 cốc, cộng 3 cốc mua lẻ; chỉ còn 6 cốc | Không xác nhận toàn giỏ như thể đủ 7 cốc; không để lại phần giữ mồ côi khi từ chối |
| AC05 | Một bộ và một đơn bình lẻ đồng thời tranh bình cuối | Chỉ cam kết lượng có thể đáp ứng; không xác nhận cả hai; phần giữ tạm thất bại được xử lý đúng |
| AC06 | Hai khách đồng thời tranh túi cuối đã được hứa theo chương trình | Chỉ một quyền nhận túi được xác nhận; khách còn lại thấy lựa chọn hợp lệ trước khi chốt |
| AC07 | Khách gửi lại cùng ý định đặt hàng sau khi đã giữ bộ | Trả giao dịch hoặc trạng thái cũ; số bộ, linh kiện và quà đang giữ không tăng |
| AC08 | Cùng định danh yêu cầu nhưng số lượng hoặc cấu hình đã khác | Không lặng lẽ dùng kết quả cũ như thành công cho nội dung mới; yêu cầu thay đổi được xử lý rõ ràng |
| AC09 | Thanh toán thành công được thông báo hai lần cho một đơn còn hiệu lực | Chỉ một kết quả thanh toán được áp dụng; không giữ hoặc xuất hàng lần thứ hai |
| AC10 | Thanh toán đến sau khi giữ hết hạn, hàng đã được đơn khác lấy hết | Không phục hồi giữ bằng số âm; đơn đi vào xử lý ngoại lệ có thể đối soát |
| AC11 | Hủy một bộ chưa xuất trong đơn bộ ảo có 1 bình, 2 cốc, 1 túi cho mỗi bộ | Giải phóng đúng 1 bình, 2 cốc, 1 túi của phần hủy; không nhả cam kết của đơn khác |
| AC12 | Hủy một hộp chưa xuất, quà đã nằm trong hộp | Chỉ giải phóng hộp; không tăng khả dụng linh kiện hoặc quà rời |
| AC13 | Đơn hai bộ đã xuất đủ một bộ, hủy bộ còn lại | Nhả phần giữ chưa dùng; tồn vật lý không tăng do phần đã xuất |
| AC14 | Đổi định mức danh mục sau khi đơn được xác nhận theo phiên bản cũ | Nhu cầu lấy hàng và quyền lợi đơn cũ vẫn theo cấu hình đã chốt, trừ thay đổi hợp lệ có ghi nhận |
| AC15 | Đóng xong ba hộp từ 8 bình và 20 cốc rời, theo định mức 1 và 2 | Còn 5 bình, 14 cốc rời, có 3 hộp; không đồng thời giữ khả dụng của hàng đã đóng |
| AC16 | Trả một cốc thuộc bộ trong tình huống tiền ở mục 9.2 | Hoàn 80.000 đồng theo dòng nguồn; không hoàn như cốc lẻ 100.000 đồng; không cộng nguyên bộ vào tồn |
| AC17 | Hoàn tiền cốc lỗi đã duyệt nhưng kho chưa nhận hoặc xác nhận hàng hỏng | Không tăng tồn cốc có thể bán chỉ vì hoàn tiền thành công |
| AC18 | Kho A chỉ có bình, kho B chỉ có cốc; không cho chia kho hoặc chuyển kịp | Không báo đủ bộ từ tổng toàn mạng; phương án giao không tồn tại không được xác nhận |

Ngoài kết quả thành công, cần quan sát trạng thái sau thất bại: còn bao nhiêu lượng giữ, ai sở hữu lượng đó, khách đã bị thu tiền chưa và yêu cầu gửi lại sẽ nhận gì. Đây là nơi sai lệch thường ẩn sau giao diện báo lỗi chung chung.

## 13. Ví dụ hoàn chỉnh: một giỏ bộ ảo từ giữ hàng đến trả cốc lỗi

### 13.1. Đầu vào và bộ quy tắc đã chốt

Cửa hàng bán bộ ảo `BO-BC-v1` gồm một `BINH` và hai `COC`; mỗi bộ có một `TUI` quà rời được bảo đảm. Đây là tình huống riêng, sử dụng đúng giá và chính sách trả lỗi của mục 9.2, không tiếp nối số tồn của mục 3.2. Kho A có vật lý lần lượt **2 bình, 6 cốc, 2 túi**, không chặn bán, không giữ trước và không có đệm. Mọi số lượng đều theo chiếc, không ghép kho.

Giỏ cần hai bộ giá 320.000 đồng/bộ và một cốc lẻ giá 100.000 đồng, tổng phải trả **740.000 đồng**. Không có thuế, phí giao hoặc khoản giảm khác trong dữ kiện này. Mỗi bộ được phân bổ 160.000 đồng cho bình và 80.000 đồng cho từng cốc; túi bằng không đồng. Cho phép hủy trọn bộ chưa xuất, hoàn đúng 320.000 đồng/bộ và nhả túi chưa xuất của bộ đó. Trả cốc lỗi sau giao không định giá lại phần giữ lại, không thu hồi quà và hoàn 80.000 đồng/cốc thuộc bộ.

Sản phẩm đầu ra cần bàn giao là bộ quy tắc và bảng chuyển tiếp dưới đây:

| Quy tắc | Giá trị áp dụng cho đơn mẫu |
|---|---|
| Phân rã dòng | `L1` có 2 bộ; truy vết đơn vị bộ `U1`, `U2` và thành phần của chúng. `L2` có 1 cốc lẻ. Quà của từng bộ liên kết tương ứng với `U1`, `U2`. |
| Cấu hình và tiền | Chốt phiên bản v1, nguồn linh kiện kho A, giá phân bổ và chính sách nêu trên; thay danh mục không sửa đơn này. |
| Điểm cam kết | Kiểm tra tổng nhu cầu (2 bình, 5 cốc, 2 túi), giữ đủ trước khi cho tiếp tục thanh toán; nếu thiếu bất kỳ SKU bắt buộc thì không xác nhận giỏ và không để lại giữ rời rạc. |
| Nhận diện gửi lại | Khóa ý định `K-BG003` gắn với nội dung giỏ đã chốt; gửi lại cùng nội dung trả đúng đơn cũ. Cùng khóa nhưng khác nội dung bị báo xung đột, không tạo giữ mới. |
| Thanh toán và xuất | Thanh toán được chấp nhận khi giữ còn hiệu lực; thông báo lặp không thu hoặc giữ lại. Xuất đã xác nhận mới trừ vật lý và tất toán đúng lượng giữ. |
| Hủy và trả | Hủy chỉ nhả giữ chưa dùng; nhận trả chỉ tăng trạng thái tồn thực nhận. Hoàn tiền có định danh riêng để không hoàn hai lần cùng phần hàng. |

### 13.2. Bảng nghiệm thu Given–When–Then đầu-cuối

Các bộ ba số dưới đây luôn theo thứ tự **BINH, COC, TUI**. `A` là vật lý gồm cả hàng chặn bán, `Q` là phần chặn trong `A`, `R` là giữ còn hiệu lực, `S = A - Q - R`. Bảng không bỏ qua cốc lẻ và không cộng túi thành một bộ hàng.

| Mã | Given — điều kiện | When — sự kiện | Then — kết quả có thể đối chiếu |
|---|---|---|---|
| CS01 | `A=S=(2,6,2)`; chưa có đơn của khóa K-BG003 | Chấp nhận giỏ hai bộ và một cốc lẻ | Một đơn phải trả 740.000 đồng; `R=(2,5,2)`, `S=(0,1,0)`; `A` chưa đổi. |
| CS02 | Đã giữ theo CS01 | Khách gửi lại K-BG003 cùng nội dung | Trả cùng đơn và cùng cam kết; vẫn `R=(2,5,2)`, không thêm bộ hoặc quà. |
| CS03 | Đơn CS01 chưa xuất | Gửi K-BG003 nhưng đổi thành ba bộ | Báo xung đột nội dung; đơn cũ giữ nguyên. Muốn sửa phải qua luồng thay đổi có kiểm tra phần tăng. |
| CS04 | Giữ CS01 còn hiệu lực, chưa thu tiền | Một thanh toán 740.000 đồng thành công được thông báo hai lần | Chỉ ghi nhận một khoản đã thu 740.000 đồng; `A`, `R`, `S` không đổi; chưa coi là đã xuất. |
| CS05 | Bình và túi đều đã hết khả dụng sau CS01 | Khách khác xin một bộ có quà từ cùng nguồn | Từ chối cam kết mới, không thu tiền, không giữ mồ côi cốc; đơn mẫu không mất hàng đã giữ. |
| CS06 | Đơn đã thanh toán, cả hai bộ còn giữ | Kho xác nhận xuất bộ U1, cốc lẻ L2 và túi của U1 | Xuất (1,3,1); `A=(1,3,1)`, `R=(1,2,1)`, `S=(0,1,0)`. U2 vẫn chưa xuất. |
| CS07 | Chỉ U2 cùng túi của U2 chưa xuất | Chấp nhận hủy U2 và hoàn một lần | Nhả (1,2,1), `R=(0,0,0)`; `A=S=(1,3,1)`; hoàn 320.000 đồng, thu ròng còn 420.000 đồng. |
| CS08 | U1 đã giao; chưa trả hoặc hoàn cốc nào thuộc U1 | Nhận đúng một cốc lỗi thuộc U1 vào vùng chặn bán và hoàn một lần | Hoàn 80.000 đồng, thu ròng còn 340.000 đồng; `A=(1,4,1)`, `Q=(0,1,0)`, `R=(0,0,0)`, `S=(1,3,1)`; không tăng hộp hay tồn bộ ảo. |

Kết thúc luồng, tổng đã hoàn là `320.000 + 80.000 = 400.000` đồng; `740.000 - 400.000 = 340.000` đồng còn lại tương ứng bình và cốc còn giữ của U1 trị giá 240.000 đồng, cộng cốc lẻ 100.000 đồng. Túi U1 đã giao không trở lại kho; túi U2 chưa xuất được nhả. Cốc lỗi đã về làm tăng hàng chặn bán chứ không tăng cốc có thể hứa. Từ `S=(1,3,1)` có thể hứa thêm một bộ có quà nếu chưa có giao dịch mới nào khác giữ nguồn đó.

### 13.3. Vì sao chọn thiết kế này và nhánh ngoại lệ

1. **Chốt nguồn và phiên bản ở dòng bộ:** kho có thể truy từ U1/U2 về đúng nhu cầu v1. Không phải suy ngược từ danh mục vừa đổi hoặc số bộ còn lại trên giao diện.
2. **Gộp nhu cầu toàn giỏ trước khi giữ:** cốc lẻ cũng dùng kho A nên nhu cầu là năm cốc, không phải bốn. Giữ đủ cùng cam kết giúp tránh đơn thất bại vẫn chiếm cốc hoặc quà.
3. **Tách bằng chứng tiền, giữ và xuất:** CS04 không thay vật lý; CS06 giảm vật lý và giữ cùng lượng nên khả dụng không tự tăng. Khách và kho không nhận một trạng thái “thành công” dùng lẫn cho mọi việc.
4. **Liên kết trả và hoàn tới đơn vị bộ:** hoàn cốc U1 theo 80.000 đồng thay vì giá cốc lẻ 100.000 đồng; một lần trả không thể đồng thời bị ghi nhận ở L1 và L2. Kiểm tra hàng về là điều kiện riêng để cộng khả dụng.

**Nhánh ngoại lệ — giữ hết hạn trước thanh toán:** nhánh này thay cho CS04 trở đi, không cộng tiếp vào bảng thành công. Nếu toàn bộ giữ CS01 đã được nhả và người khác đã lấy hết bình, thông báo thanh toán muộn dù thành công vẫn không được phục hồi `R=(2,5,2)`. Đơn chuyển sang “đã thu tiền, thiếu hàng cần xử lý”; trong phương án giả định này cửa hàng chọn hoàn toàn bộ 740.000 đồng, không xuất và không đổi hàng ngầm. Thông báo thanh toán hoặc hoàn gửi lại chỉ đối chiếu giao dịch cũ. Nếu muốn giao sau thay vì hoàn, phải có phương án giao mới được khách chấp nhận, không coi ảnh chụp giỏ cũ là đủ hàng.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hệ quả | Cách phân tích lại |
|---|---|---|
| Có mã bộ nghĩa là phải có tồn vật lý bộ | Giữ hoặc trừ hai lần cùng hàng | Xác định mã thương mại hay SKU kho |
| Còn mười linh kiện là bán được mười bộ | Vượt lượng thành phần khan hiếm | Dùng định mức, chia lấy phần nguyên theo từng SKU |
| Mỗi dòng giỏ tự đủ là cả giỏ đủ | Bộ, hàng lẻ và quà giành cùng nguồn | Gộp toàn bộ nhu cầu trước khi cam kết |
| Tổng tồn mọi kho bằng tồn có thể giao | Nhận bộ không thể hoàn tất | Đưa giới hạn nơi thực hiện và thời gian vào quyết định |
| Hộp sẵn phải phụ thuộc lại vào tồn linh kiện rời | Chặn bán hàng thật đang có | Giữ trực tiếp hộp đã hoàn tất |
| Đang lên kế hoạch đóng bộ là đã có hộp | Hứa hàng chưa hoàn tất hoặc đếm đôi | Tách đang đóng và hộp đạt điều kiện |
| Hủy đơn luôn cộng hàng về kho | Tạo hàng ảo sau khi đã xuất | Tách nhả giữ trước xuất và nhận trả sau xuất |
| Đã hoàn tiền thì hàng phải khả dụng | Bán lại hàng chưa nhận hoặc hàng hỏng | Tách trạng thái tiền, hàng nhận và kiểm tra |
| Một cốc ở đâu cũng có cùng giá hoàn | Hoàn sai phần giảm giá của bộ | Gắn trả hàng với dòng nguồn và giá phân bổ đã chốt |
| Quà bằng không đồng thì không cần quản lý tồn | Hứa quà đã hết hoặc bỏ quà sau khi chốt | Giữ quà vật lý theo quyền đã xác nhận |
| Đổi định mức là cập nhật mọi đơn đang mở | Kho lấy khác cấu hình khách mua | Chốt phiên bản hoặc ảnh chụp thành phần theo đơn |
| Trang sản phẩm đã kiểm tra đủ nên đặt hàng chắc chắn đủ | Bán vượt khi mua đồng thời | Ra quyết định tại bước giữ chỗ được kiểm soát |

## Bài thực hành

Các bài dưới đây độc lập, không mang tồn kho hoặc tiền từ bài trước sang bài sau.

### Bài 1: bộ ảo tranh nguồn với hàng lẻ

Một bộ cần một đèn `DEN` và ba pin `PIN`. Tại một kho, đèn có vật lý bảy, một chiếc chặn bán và hai chiếc đã giữ. Pin có vật lý mười chín, hai viên chặn bán và bốn viên đã giữ. Không có lượng đệm. Bộ không kèm quà. Trước khi đơn mua bộ mới được xác nhận, một đơn lẻ đã giữ thành công hai đèn và một pin.

Hãy xác định số bộ khả dụng trước đơn lẻ, số bộ còn có thể giữ sau đơn lẻ và nhu cầu khi khách đặt hai bộ. Giả sử giữ hai bộ được chấp nhận, nếu khách hủy một bộ trước xuất thì cần giải phóng gì?

<details>
<summary>Đối chiếu bài tập 1</summary>

Ban đầu đèn khả dụng `7 - 1 - 2 = 4`; pin khả dụng `19 - 2 - 4 = 13`. Số bộ là `min(4, floor(13/3)) = 4`.

Sau đơn lẻ, khả dụng còn hai đèn và mười hai pin. Số bộ còn nhận là `min(2, floor(12/3)) = 2`. Khách đặt hai bộ cần giữ hai đèn và sáu pin. Sau khi giữ, khả dụng đèn bằng không, pin còn sáu.

Hủy một bộ chưa xuất giải phóng một đèn và ba pin của chính đơn đó. Không thay đổi vật lý và không nhả lại lượng giữ của đơn lẻ. Sau giải phóng, khả dụng là một đèn và chín pin, chỉ đủ thêm một bộ do giới hạn đèn.

</details>

### Bài 2: đóng sẵn và bộ ảo cùng bán

Một hộp sẵn gồm một chai và hai ly, không có quà bên trong. Kho có ba hộp đạt điều kiện, trong đó một hộp đã giữ; hàng rời khả dụng có năm chai và bảy ly. Cửa hàng cho phép soạn thêm bộ tương đương, cùng thời gian giao, từ hàng rời. Mỗi bộ hoặc hộp bán mới đều được hứa một túi quà ngoài hộp, nhưng chỉ còn bốn túi khả dụng. Không có nguồn lực dùng chung nào khác.

Tính số bộ mới tối đa có thể nhận. Nếu bỏ qua túi thì số lượng là bao nhiêu? Vì sao không lấy hai chai và bốn ly bên trong hai hộp sẵn cộng vào hàng rời để tính tiếp?

<details>
<summary>Đối chiếu bài tập 2</summary>

Hộp sẵn khả dụng là hai. Hàng rời tạo được `min(5, floor(7/2)) = 3` bộ. Không xét quà thì hai nguồn đáp ứng tối đa năm bộ, vì đề đã cho phép coi chúng tương đương và không trùng nguồn hàng.

Túi là nguồn dùng chung cho cả hai cách thực hiện nên tối đa chỉ nhận bốn bộ mới có quà. Có thể thực hiện hai hộp cộng hai bộ soạn từ hàng rời nếu ưu tiên hộp; phương án khác cũng có thể hợp lệ nếu tuân thủ quy tắc chọn nguồn.

Chai và ly trong hộp đã được chuyển khỏi hàng rời. Cộng chúng vào hàng rời trong khi vẫn giữ hai hộp khả dụng là đếm hai lần. Chỉ khi tháo hộp hợp lệ mới tăng được hàng rời, đồng thời phải giảm hộp tương ứng; thao tác đó không tạo thêm vật chất.

</details>

### Bài 3: nhận trả nhưng không hoàn lại nguyên bộ

Một bộ ảo gồm một bình và hai cốc có giá thanh toán 320.000 đồng, đã phân bổ 160.000 đồng cho bình và 80.000 đồng cho mỗi cốc. Khách được phép trả một cốc; không định giá lại phần giữ lại và không có phí hoặc khoản thu hồi ưu đãi. Cửa hàng đã xuất đủ một bộ. Khách yêu cầu trả một cốc, hệ thống duyệt hoàn nhưng kho chưa nhận. Sau đó kho nhận đúng cốc và xác nhận có thể bán lại.

Ở từng thời điểm, số tiền có thể hoàn theo giả định là bao nhiêu, tồn khả dụng thay đổi thế nào và có được tăng một đơn vị bộ không? Nếu kho không còn bình khả dụng thì số bộ tăng bao nhiêu sau khi cốc được nhập?

<details>
<summary>Đối chiếu bài tập 3</summary>

Giá trị hoàn cho cốc thuộc bộ là 80.000 đồng; tiền ròng của bộ sau hoàn còn 240.000 đồng. Duyệt hoàn hoặc hoàn tiền không làm tăng tồn khả dụng vì hàng chưa về.

Khi nhận và xác nhận cốc đạt điều kiện, tăng một cốc khả dụng tại đúng nơi nhận theo nghiệp vụ. Không tăng bình và không tăng một “đơn vị tồn bộ” vì đây là bộ ảo. Số bộ chỉ là kết quả tính lại từ toàn bộ thành phần. Nếu bình khả dụng bằng không, số bộ có thể hứa vẫn bằng không dù số cốc tăng một.

Với bộ đóng sẵn, nhận một cốc riêng cũng không làm tăng hộp hoàn chỉnh. Phải phân loại đúng hàng thực nhận và xử lý theo quy tắc cho linh kiện trả lẻ của loại hộp đó.

</details>

### Bài 4: đặc tả luồng hộp độc lập, gửi lại và hủy một phần

Kho có SKU `HOP` đã đóng sẵn, mỗi hộp chứa một bình và hai cốc. `HOP` có vật lý 12, chặn bán 2 và giữ 4 cho các đơn khác; không có đệm. Một túi quà rời khả dụng, chưa có ai giữ. Không dùng hoặc cộng linh kiện trong hộp vào hàng rời. Khách đặt ba hộp giá 300.000 đồng/hộp; không thuế, phí giao hay giảm khác. Mỗi hộp đã phân bổ 160.000 đồng cho bình và 70.000 đồng cho mỗi cốc.

Đơn có từ hai hộp còn hiệu lực được một túi cho cả đơn; số hộp còn hiệu lực tính cả đã xuất và chưa hủy, không tính hộp đã hủy. Chỉ giữ một túi ở bước nhận đơn. Chính sách đề bài cho phép giao túi cùng hộp đầu; nếu sau đó hủy khiến mất ngưỡng thì không thu hồi hoặc tính tiền túi đã giao. Cho phép hủy hộp chưa xuất và trả riêng cốc lỗi; không định lại giá phần giữ lại, không thu hồi quà vì trả lỗi.

Các sự kiện theo thứ tự: nhận ý định `K4` đặt ba hộp và gửi lại cùng nội dung; thanh toán đủ 900.000 đồng được thông báo thành công hai lần trong lúc giữ còn hạn; xuất một hộp kèm túi; hủy hai hộp chưa xuất và hoàn tiền; nhận một cốc lỗi thuộc hộp đã giao vào vùng chặn bán và hoàn tiền phần cốc. Các thao tác hủy, xuất và hoàn đều có định danh để nhận diện bản gửi lại.

Hãy bàn giao: (a) bảng ít nhất sáu chuyển tiếp Given–When–Then, nêu vật lý/giữ/khả dụng của HOP và túi; (b) số tiền hoàn từng lần và tiền ròng cuối; (c) quy tắc khi yêu cầu K4 hoặc thông báo thanh toán được gửi lại; (d) quyết định tồn đối với chiếc cốc lỗi, không tạo lại nguyên hộp.

<details>
<summary>Đối chiếu bài tập 4</summary>

| Chuyển tiếp | Given → When | Then — HOP, túi và tiền |
|---|---|---|
| 1. Nhận đơn | HOP có A=12, Q=2, R=4; túi A=1, Q=R=0 → đặt ba hộp | HOP khả dụng đầu là 6, giữ thêm 3 làm R=7 và S=3; túi R=1, S=0. Một đơn 900.000 đồng. Không giữ bình hoặc cốc trong hộp thêm lần nữa. |
| 2. Gửi lại | K4 đã được nhận → gửi cùng nội dung | Trả cùng đơn; HOP vẫn R=7, túi R=1. Cùng khóa khác nội dung phải báo xung đột thay vì âm thầm tăng đơn. |
| 3. Thanh toán | Giữ còn hạn → nhận hai thông báo của cùng khoản thanh toán | Chỉ ghi thu một lần 900.000 đồng; không đổi A/R/S và chưa xuất hàng. |
| 4. Xuất một hộp | Ba hộp của đơn còn giữ → xác nhận xuất một hộp kèm túi | HOP A=11, Q=2, R=6, S=3. Túi A=0, R=0, S=0. R của HOP gồm 4 của đơn khác và 2 của đơn này. |
| 5. Hủy hai hộp | Hai hộp chưa xuất → hủy và hoàn một lần | HOP R=4, S=5; A=11 và Q=2 không đổi. Hoàn 600.000 đồng, thu ròng 300.000 đồng. Không nhả bốn hộp của đơn khác. Không cộng túi đã giao; áp dụng ngoại lệ giữ quà miễn thu hồi đã nêu trong đề. |
| 6. Nhận trả cốc lỗi | Một hộp đã giao, cốc chưa từng trả → nhận cốc lỗi và hoàn một lần | Hoàn 70.000 đồng, thu ròng 230.000 đồng; HOP vẫn A=11, Q=2, R=4, S=5. Nhận một COC vào chặn bán theo mã thành phần, không làm tăng COC khả dụng, không tăng HOP. |

Tổng hoàn `600.000 + 70.000 = 670.000` đồng; phần tiền giữ lại `900.000 - 670.000 = 230.000` đồng bằng bình 160.000 đồng và cốc còn lại 70.000 đồng trong hộp đã giao. Việc nhận một thành phần lỗi không chứng minh đã nhận nguyên hộp. Nếu kho quản lý tổng vật lý COC gồm cả vùng chặn, ghi tăng A và Q của COC cùng một đơn vị; không trừ từ HOP đang còn ở kho vì chiếc cốc này đến từ hộp đã xuất.

Mỗi chuyển tiếp gửi lại phải đối chiếu định danh và lượng đã xử lý để không giữ, xuất, nhả hoặc hoàn thêm. Một ý định mua mới dùng khóa mới vẫn phải kiểm tra tồn hiện tại; không lấy số hiển thị trước đó làm quyền mua chắc chắn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một SKU hiển thị trên đơn chưa đủ để kết luận có tồn vật lý bộ?
2. Khi thay một lần giữ bằng xuất cùng lượng hàng, tại sao khả dụng không tự tăng?
3. Vì sao không cộng số bộ tối đa của hai cấu hình cùng dùng một mẫu cốc cuối?
4. Hộp độc lập đã đủ linh kiện bên trong nhưng hết túi rời: khi nào vẫn bán được, khi nào phải chặn phương án bán?
5. Một cốc trả đã đạt điều kiện bán lại có luôn làm số bộ ảo khả dụng tăng một không? Vì sao?
6. Cùng SKU cốc nhưng thuộc hai dòng nguồn khác nhau ảnh hưởng thế nào đến chống hoàn lặp và số tiền hoàn?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **Mã thương mại và đối tượng kho có thể khác nhau.** Bộ ảo vẫn có mã để định giá nhưng giữ linh kiện; hộp độc lập chỉ có tồn riêng khi kho thật sự quản lý đơn vị hộp và đã chuyển linh kiện sang nguồn đó.
2. **Vật lý và giữ cùng giảm một lượng.** Trong `S=A-Q-R`, giảm A và R tương ứng giữ nguyên S; nếu chỉ nhả R mà không ghi xuất A sẽ vô tình hứa lại hàng đã rời kho.
3. **Hai khả năng riêng không phải hai nguồn riêng.** Cả hai cấu hình đang dùng cùng một chiếc cốc; phải chốt cấu hình thực tế và kiểm soát tổng cam kết trên nguồn chung, không cộng hai ảnh chụp tối đa.
4. **Xét vị trí túi và quyền đã hứa.** Túi đã nằm trong hộp thì hết túi rời không chặn hộp. Nếu túi rời là quà bắt buộc đã cam kết, thiếu túi chặn phương án có quà; chỉ bán không quà khi chính sách và xác nhận với khách cho phép.
5. **Không.** Số bộ là giá trị nhỏ nhất theo mọi thành phần bắt buộc, định mức và kho; thiếu bình hoặc quà vẫn là nút thắt. Nhận một cốc cũng có thể chưa đủ thêm hai cốc cho một bộ mới.
6. **Phải giữ liên kết tới đơn vị đã mua và giá phân bổ.** Cốc thuộc bộ có thể chỉ được phân bổ 80.000 đồng còn cốc lẻ là 100.000 đồng như mục 9.2; ghi trả chỉ bằng SKU dễ hoàn nhầm giá hoặc ghi cùng một cốc ở cả hai dòng. Cần đối chiếu lượng đã xuất, đã trả và đã hoàn của chính dòng nguồn.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mã bộ xác định được là bộ ảo, hộp độc lập hay kết hợp; không tạo hai nguồn khả dụng cho cùng đơn vị vật lý.
- [ ] Công thức và dữ liệu thử nêu rõ A/Q/R/B, định mức, đơn vị và kho; không trừ giữ chỗ hai lần từ số đã là khả dụng.
- [ ] Trường hợp hàng nằm rải nhiều kho không bị xác nhận đủ nếu không có phương án giao bộ được phép trong cam kết.
- [ ] Dòng đơn truy vết cấu hình, biến thể, nguồn đáp ứng, phiên bản và phân bổ tiền đã chốt dù danh mục thay đổi.
- [ ] Giỏ có bộ, hàng lẻ và quà cùng SKU được gộp nhu cầu; quà theo đơn và quà theo bộ được tính đúng phạm vi.
- [ ] Thử hai yêu cầu tranh linh kiện hoặc quà cuối chỉ nhận cam kết đủ nguồn; luồng thất bại không giữ mồ côi.
- [ ] Gửi lại cùng ý định và cùng sự kiện thanh toán không tạo thêm đơn/giữ/thu; cùng khóa khác nội dung được phát hiện.
- [ ] Thanh toán muộn sau hết hạn có kết quả thiếu hàng rõ ràng, không phục hồi lượng giữ âm hoặc tự đổi hàng.
- [ ] Đóng, tháo và đổi nguồn bảo toàn lượng vật chất theo trạng thái thực tế; chỉ hộp đạt điều kiện mới được hứa bán như hộp.
- [ ] Xuất một phần và hủy phần còn lại tất toán/giải phóng đúng lượng của đúng đơn; không tăng vật lý do hủy hoặc nhả phần đã xuất.
- [ ] Trả một linh kiện được gắn dòng nguồn, kiểm tra tình trạng và đúng SKU; hoàn tiền không tự cộng khả dụng hoặc nguyên hộp.
- [ ] Các lần hoàn được đối chiếu với phân bổ lịch sử, số đã hoàn và xử lý phần lẻ; tổng thu trừ hoàn khớp các phần khách còn giữ theo chính sách của ca.

## Ghi nhớ

Quản lý tồn bộ bắt đầu bằng việc chọn đúng đối tượng vật lý: giữ linh kiện cho bộ ảo hoặc giữ SKU hộp cho bộ độc lập. Mọi quyền bán lẻ, bán bộ và nhận quà phải cùng tôn trọng nguồn hàng mà chúng thực sự tiêu thụ. Định mức và nguồn đáp ứng được chốt theo giao dịch giúp giữ đúng hàng, không tạo cam kết lặp khi khách gửi lại, và giải phóng đúng phần chưa dùng khi hủy.

Sau khi giao, tiền hoàn và hàng có thể bán lại không chuyển động đồng thời. Muốn xử lý trả một phần phải biết thành phần thuộc dòng nào, đã thu bao nhiêu cho phần đó và thực tế nhận lại hàng gì. Khi các mối liên kết này rõ ràng, số bộ có thể hứa là một kết quả kiểm chứng được, thay vì một con số trên danh mục không phản ánh lời hứa với khách.

## Tài liệu tham khảo

Các nguồn chính thức sau dùng để đối chiếu mô hình và giới hạn của từng nền tảng, không phải chứng cứ rằng mọi quy tắc giả định trong bài đều là mặc định của các sản phẩm đó. Các số tiền, quyền giữ quà, điểm giữ hàng và phương án hoàn do bài học quy định để thực hành phân tích nghiệp vụ.

1. [Shopify Help Center — Eligibility and considerations for using product bundles](https://help.shopify.com/en/manual/products/bundles/eligibility-and-considerations): Tra mục Inventory/Inventory calculation để đối chiếu số bộ theo linh kiện khan hiếm và số lượng mỗi bộ; xem cả ngoại lệ khi không theo dõi tồn hoặc cho bán vượt tồn.
2. [WooCommerce Product Bundles — Store Owner’s Guide](https://woocommerce.com/document/bundles/bundles-configuration/): Tra Managing Inventory, Managing Stock at Bundle Level và Notes on External Inventory Management Services để phân biệt tồn thành phần, giới hạn bổ sung cấp bộ và dữ liệu chuyển sang dịch vụ kho. Tùy chọn quản lý số lượng cấp bộ ở đây không tự có nghĩa là hộp đã được chuyển khỏi tồn linh kiện theo mô hình vật lý của bài.
3. [Shopify Developers — Start building bundles](https://shopify.dev/docs/apps/build/product-merchandising/bundles/start-building): Tra bảng Implementation để đối chiếu dòng cha–thành phần, phân bổ giá/giảm giá và xử lý trả/hoàn ở cấp thành phần; hữu ích khi xác định dữ liệu phải giữ từ dòng giỏ sang dòng đơn.

Lưu ý thuật ngữ: “virtual” ở tùy chọn vận chuyển của WooCommerce là không cần vận chuyển, không đồng nghĩa “bộ ảo dùng hàng rời” trong bài này. Khi triển khai, phải xác minh hành vi thực tế của cấu hình, phiên bản và tích hợp kho thay vì suy mô hình tồn chỉ từ tên nhãn.
