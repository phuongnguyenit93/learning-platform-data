# Quản lý giá, hình ảnh và tồn kho riêng cho từng biến thể

> Trọng tâm là bảo đảm khách đang thấy, trả tiền và được hứa giao cùng một biến thể đã chọn, không phải ba dữ kiện rời rạc ở cấp sản phẩm cha. Nguyên tắc cốt lõi: giá có hiệu lực, hình ảnh áp dụng và lượng có thể cam kết phải nối được với đúng mã biến thể trong cùng ngữ cảnh mua; thay đổi lựa chọn không được giữ lại giá, ảnh hoặc quyền giữ hàng của lựa chọn cũ.

## Mục tiêu học tập

- Xác định dữ liệu nào dùng chung ở sản phẩm và dữ liệu nào phải gắn với từng biến thể để chốt đúng cam kết mua.
- Lập quy tắc xác định giá và ưu đãi cho dòng giỏ khi khách đổi màu, cỡ, lượng hoặc ngữ cảnh nhận hàng.
- Phân biệt ảnh dùng chung, ảnh đại diện và ảnh đúng cấu hình; mô tả cách hiển thị khi thiếu hoặc chưa tải được ảnh biến thể.
- Tính lượng khả dụng và lượng giữ cho từng mã biến thể tại hai kho, không dùng tồn của cỡ khác hoặc trừ cùng một giữ chỗ hai lần.
- Viết tiêu chí nghiệm thu cho tranh đơn vị cuối, yêu cầu gửi lại và hoàn một phần theo biến thể đã chốt.

## 1. Ba nhóm dữ liệu khác nhau nhưng phải cùng chỉ về một lựa chọn

Một trang áo có thể giới thiệu chung chất liệu, thương hiệu và cách bảo quản. Nhưng khi khách chọn “Be, cỡ M”, hành động mua phải xác định được đúng mặt hàng cửa hàng cung ứng. “Áo mẫu A” chưa đủ làm khóa nghiệp vụ để tính giá, giữ hàng hoặc nhận trả.

Ví dụ giả định trong bài dùng sản phẩm `SP-AO`, có ba biến thể hợp lệ:

| Mã biến thể ổn định | Màu | Cỡ | Giá niêm yết của ngữ cảnh ví dụ | Ảnh đại diện riêng |
|---|---|---|---:|---|
| `AO-BE-M` | Be | M | 250.000 đồng/chiếc | Ảnh áo be cỡ M hoặc ảnh be được xác nhận áp dụng cho M |
| `AO-BE-L` | Be | L | 300.000 đồng/chiếc | Ảnh áo be được xác nhận áp dụng cho L |
| `AO-XANH-M` | Xanh đậm | M | 350.000 đồng/chiếc | Ảnh áo xanh đậm |

Giá trên là dữ kiện học tập, không phải quy tắc cho rằng cỡ L luôn đắt hơn cỡ M. Một cửa hàng khác có thể đặt giá bằng nhau cho mọi cỡ. Điều cần đặc tả là **căn cứ áp giá**, không phải ép giá phải khác nhau.

Ba câu hỏi cần trả lời riêng:

1. **Giá:** khách phải trả bao nhiêu cho `AO-BE-M`, với lượng và điều kiện hiện tại?
2. **Hình ảnh:** hình nào thực sự mô tả lựa chọn `AO-BE-M`, hình nào chỉ minh họa chung?
3. **Tồn:** bao nhiêu chiếc `AO-BE-M` thuộc nguồn được phép giao cho lần mua này và chưa bị dành cho cam kết khác?

Một ảnh đẹp không chứng minh còn hàng. Giá hiển thị không chứng minh đã giữ giá. Một lượng tồn tổng dương không chứng minh cỡ đang chọn có thể mua. Trong hồ sơ phân tích, không dùng kết quả của câu hỏi này thay cho bằng chứng của câu hỏi khác.

### 1.1. Phân định mức sản phẩm và mức biến thể

| Thông tin | Mức quản lý có thể chọn | Điều cần kiểm chứng |
|---|---|---|
| Giới thiệu dòng áo, chất liệu chung | Sản phẩm | Các biến thể có thực sự cùng chất liệu, hay có ngoại lệ cần ghi đè? |
| Tổ hợp màu–cỡ hợp lệ | Biến thể | Không tạo tổ hợp xanh đậm–L chỉ vì giao diện có cả màu xanh và cỡ L |
| Giá bán cụ thể | Biến thể và ngữ cảnh giá | Có thể dùng mặc định chung, nhưng kết quả áp dụng phải xác định cho mã được chọn |
| Ảnh chất liệu, hướng dẫn bảo quản | Dùng chung có phạm vi | Không biến ảnh chung thành bằng chứng đúng màu của biến thể |
| Ảnh màu hoặc chi tiết khác nhau | Biến thể hoặc nhóm biến thể được chỉ rõ | Một ảnh be có thể dùng cho M/L nếu nội dung và chính sách hiển thị cho phép |
| Tồn vật lý, giữ chỗ, cách ly | Mã nguồn hàng và kho | Hai biến thể chỉ dùng chung nguồn khi có ánh xạ được phê duyệt, không suy từ tên gần giống |
| Giá và cấu hình đã chốt trong đơn | Dòng đơn lịch sử | Không thay theo dữ liệu sản phẩm đang được sửa hôm nay |

Cho phép kế thừa giá hoặc ảnh từ sản phẩm cha là một lựa chọn quản trị. Nó không xóa nhu cầu biết biến thể đang dùng bản mặc định nào, có ngoại lệ nào và cách xử lý khi bản mặc định đổi. Ngược lại, lưu riêng không có nghĩa là nhân bản tùy tiện cùng một nguồn tồn cho mỗi cách trưng bày.

## 2. Định danh và phạm vi hiệu lực trước khi tính giá

### 2.1. Mã biến thể phải đi suốt từ lựa chọn đến hậu mãi

Một dòng giỏ nên xác định ít nhất mã biến thể, mô tả lựa chọn có ý nghĩa với khách, đơn vị bán và số lượng. Nếu có nhiều nhà bán thì phải xác định thêm chào bán; cùng một biến thể của sản phẩm gốc có thể đi với giá, tồn và trách nhiệm khác nhau của từng bên.

Trong phạm vi bài, cửa hàng tự nhận cam kết bán và mỗi mã biến thể có một nguồn hàng chuẩn tại từng kho. Không gộp hai dòng khác cỡ chỉ vì chúng cùng sản phẩm cha. Cũng không tạo hai dòng thương mại cho cùng biến thể, giá và điều kiện chỉ vì hàng được cấp từ hai kho; cách chia kho là lớp đáp ứng, trừ khi hợp đồng mua thực sự coi đó là hai lựa chọn khác nhau.

Tên và nhãn có thể thay đổi. Mã định danh dùng để truy vết không được tự mang nghĩa mới. Nếu cửa hàng sửa tên “Xanh đậm” thành “Xanh hải quân”, đơn cũ vẫn phải chứng minh được khách đã mua cấu hình nào. Nếu hàng thực tế đổi quy cách hoặc thành phần làm nó không còn thay thế tương đương, không chỉ sửa nhãn rồi coi mọi giao dịch cũ đều mua bản mới.

### 2.2. Giá không chỉ phụ thuộc màu và cỡ

Cùng `AO-BE-M` có thể có kết quả giá khác nhau theo thời điểm, kênh, nhóm khách, tiền tệ, lượng mua hoặc hợp đồng. Vì thế “giá riêng cho biến thể” cần được hiểu là **quy tắc tra và tính giá của đúng biến thể trong ngữ cảnh**, không mặc nhiên là một ô giá duy nhất đủ cho mọi giao dịch.

Bộ quyết định nên chốt rõ:

- Giá nào là giá gốc cho lần tính: giá công khai, bảng giá khách doanh nghiệp hay một chương trình đã được xác nhận?
- Khoảng hiệu lực và thời điểm đánh giá là lúc xem, thêm giỏ hay gửi chốt đơn?
- Giá đã gồm thành phần nào trong ví dụ; phí giao hoặc khoản phải cộng thêm xuất hiện ở đâu?
- Số lượng áp dụng theo một dòng biến thể, toàn sản phẩm hay nhóm đủ điều kiện?
- Quy tắc ưu tiên khi nhiều bảng giá hoặc chương trình cùng khớp; không âm thầm lấy giá rẻ nhất nếu chính sách không nói vậy.
- Mốc nào bảo đảm giá, mốc nào chỉ là ước tính; trước khi có bảo đảm, thay đổi phải được đưa lại cho khách xác nhận ra sao?

Không có giá hợp lệ không đồng nghĩa với giá bằng 0. Nếu biến thể hoạt động nhưng chưa có bảng giá phù hợp, hệ thống cần kết quả “chưa thể đặt trong ngữ cảnh này” hoặc luồng xác nhận giá được thiết kế, không tự dùng giá một cỡ khác để cho qua.

## 3. Giữ giá và ưu đãi nhất quán khi khách thay đổi biến thể

### 3.1. Đổi lựa chọn là thay đầu vào của bản tính

Giả sử khách đang xem `AO-BE-M` giá 250.000 đồng rồi đổi sang `AO-BE-L` giá 300.000 đồng. Giao diện cần làm rõ cấu hình mới và kết quả giá của nó. Không giữ con số 250.000 đồng trong lúc nút mua đã chuyển sang L, rồi chỉ báo chênh ở bước cuối mà không giải thích.

Nếu dữ liệu đang tải hoặc chưa xác định được giá mới, trạng thái chờ phải ngăn hành động chốt dựa vào cặp dữ liệu không nhất quán. Cách trình bày cụ thể tùy sản phẩm, nhưng đầu ra nghiệp vụ phải kiểm chứng được: yêu cầu mua nói biến thể nào và khách đã chấp nhận bản tiền nào.

Điều này áp dụng cả khi các yêu cầu cập nhật về không đúng thứ tự. Phản hồi giá M đến chậm không được ghi đè bản giá L khi lựa chọn hiện tại đã là L. Nếu khách chủ động đổi trở lại M, đó là một lựa chọn hiện tại mới, không phải lý do chấp nhận mọi phản hồi M cũ bất kể hiệu lực.

### 3.2. Ưu đãi phải xác định phạm vi đến biến thể

Một chương trình quảng cáo “giảm cho áo be” cần được diễn giải đủ để kiểm thử:

| Câu hỏi | Ví dụ quyết định đã chốt |
|---|---|
| Áp dụng cho mọi cỡ hay một số mã? | Trong bài, giảm riêng 10% chỉ áp dụng `AO-BE-M`; `AO-BE-L` không được dùng |
| Kiểm tra theo màu hiển thị hay danh sách mã hợp lệ? | Dùng phạm vi đã phê duyệt cho chương trình, không suy từ chữ “Be” trong tên |
| Có cộng mã giảm toàn đơn không? | Có, tính giảm riêng trước rồi mới xét điều kiện và giảm toàn đơn |
| Ngưỡng tính trước hay sau giảm riêng? | Sau giảm riêng, chỉ trên tiền hàng đủ điều kiện |
| Phí giao có nằm trong nền tính không? | Không trong các ví dụ của bài |
| Trả một phần có thu hồi ưu đãi còn lại không? | Không theo chính sách học tập này; số tiền hoàn bám phần ưu đãi đã phân bổ |

Đổi M sang L có thể vừa tăng đơn giá vừa mất ưu đãi riêng. Nếu ưu đãi toàn đơn có ngưỡng, thay đổi đó còn có thể làm cả giỏ đạt hoặc mất ngưỡng. Vì vậy không chỉ tính phần chênh giá trên một chiếc rồi coi mọi khoản còn lại bất biến.

### 3.3. Bản tiền chốt và căn cứ hoàn theo dòng

Trên đơn đã được chấp nhận, cần truy vết được giá đơn vị, lượng, từng khoản giảm và căn cứ phân bổ. Ảnh hoặc bảng giá hiện tại có thể phục vụ tra cứu danh mục, nhưng không được tự viết lại tiền hàng thực trả của dòng cũ.

Nếu một dòng gồm hai đơn vị cùng điều kiện và khoản giảm được chia đều, tiền hàng thực trả một đơn vị có thể tính từ phần dòng chia hai. Với số tiền không chia hết, cần quy tắc làm tròn và phân bổ số dư xác định; tổng các phần phải bằng tổng dòng. Không làm tròn độc lập theo cách khiến hoàn hai lần vượt tiền khách thực trả.

Khi có yêu cầu hoàn mới, phần còn có thể hoàn phải xét cả tiền và lượng đã được dành cho các yêu cầu đang xử lý, không chỉ khoản đã hoàn thành. Mã yêu cầu khác không biến cùng một chiếc đã dành để trả thành một quyền hoàn mới.

## 4. Hình ảnh riêng phải mô tả đúng cam kết, không chỉ đổi thumbnail

### 4.1. Phân vai cho từng loại ảnh

Một bộ ảnh có thể gồm ảnh đại diện sản phẩm, ảnh màu, ảnh chi tiết, ảnh kích thước, ảnh người mẫu và ảnh quy cách đóng gói. Phạm vi của chúng khác nhau. Việc một ảnh xuất hiện trong thư viện sản phẩm không chứng minh ảnh đó áp dụng cho mọi biến thể.

| Loại ảnh | Phạm vi minh họa | Rủi ro nếu dùng không đúng |
|---|---|---|
| Ảnh be chính diện | Màu be và kiểu áo theo xác nhận | Khách chọn xanh nhưng tưởng mình đang mua be |
| Bảng cỡ chung | Các cỡ được công bố trong bảng | Dùng bảng cũ cho đợt quy cách mới làm sai lựa chọn cỡ |
| Ảnh đường may riêng của bản mới | Những mã/phiên bản có chi tiết đó | Đơn cũ hoặc cỡ khác bị mô tả là có tính năng chưa được cam kết |
| Ảnh hộp hai chiếc | Quy cách bán theo hộp | Khách thấy giá một chiếc nhưng suy ra sẽ nhận cả hộp |
| Ảnh người mẫu và đồ phối | Kiểu dáng, không mặc nhiên mọi món trong ảnh đều bán kèm | Khách kỳ vọng nhận thêm phụ kiện không thuộc dòng mua |

BA cần chốt ảnh nào được ưu tiên sau khi chọn biến thể, ảnh nào vẫn ở thư viện chung và cách ghi chú các nội dung chỉ mang tính minh họa. Không cần mỗi cỡ một bộ ảnh khác nhau nếu hình ảnh không có khác biệt liên quan đến cam kết. Nhưng việc dùng chung phải có căn cứ, không lấy “thiếu ảnh” làm lý do dùng bất kỳ ảnh nào còn lại.

### 4.2. Thiếu ảnh không được làm sai biến thể

Có ba tình huống phải tách:

1. Biến thể không có ảnh riêng nhưng có ảnh chung được xác nhận phù hợp: có thể dùng ảnh chung, đồng thời vẫn thể hiện lựa chọn cụ thể bằng chữ và thông tin liên quan.
2. Biến thể có ảnh riêng nhưng tệp tạm chưa tải được: vẫn giữ mã và lựa chọn hiện tại; dùng cách hiển thị lỗi hoặc dự phòng không gây hiểu nhầm, không tự chuyển sang cỡ/màu có ảnh tải được.
3. Không có ảnh đủ tin cậy để công bố theo chính sách cửa hàng: chặn xuất bản hoặc đưa vào hàng chờ hoàn thiện nội dung nếu đó là điều kiện bán. Không thay bằng ảnh một màu khác mà bỏ cảnh báo.

Giá và trạng thái khả dụng cũng phải đi theo lựa chọn hiện tại trong cả ba tình huống. Lỗi ảnh không tạo quyền lấy tồn cỡ khác. Ngược lại, hết tồn không có nghĩa phải xóa dữ liệu ảnh và cấu hình cần dùng để khách tra lại đơn cũ.

### 4.3. Dấu thông tin hình ảnh trong giao dịch

Đối với giao dịch cần chứng minh khách đã thấy cấu hình nào, bộ bàn giao phải xác định cách giữ căn cứ nội dung tại thời điểm chốt: mã ảnh hoặc phiên bản nội dung, mô tả cấu hình và liên kết tới bản thông tin được chấp nhận. Không mặc định phải nhân bản mọi tệp ảnh cho mọi đơn, cũng không chỉ giữ URL luôn trỏ tới ảnh mới nếu điều đó làm mất khả năng đối chiếu.

Quyền và thời hạn lưu nội dung là quyết định riêng cần được chốt theo bối cảnh. Trong bài học này, yêu cầu nghiệp vụ là tra cứu được cam kết hình ảnh liên quan, không mở rộng thành một chính sách lưu dữ liệu vô hạn.

## 5. Tồn riêng theo mã và kho: biết có hàng chưa đủ, phải biết còn quyền cam kết

### 5.1. Không cộng tồn khác biến thể để nhận bán

Một sản phẩm cha có 100 chiếc không bảo đảm `AO-XANH-M` còn một chiếc. Khi khách chấp nhận xanh đậm M, giao be L là thay cấu hình. Chỉ khi có chính sách thay thế và khách đồng ý theo luồng đã thiết kế mới có thể đổi cam kết; không dùng thay thế làm cách che lỗi bán vượt tồn.

Tại một kho, bài dùng công thức giả định:

**Khả dụng để nhận cam kết mới = tồn vật lý − lượng giữ hợp lệ − lượng cách ly.**

Các tập lượng trong công thức không chồng lấn. Dữ liệu thực tế có thể có thêm hàng đang chuyển, đã phân bổ hoặc đang lấy hàng; khi dùng mô hình khác phải định nghĩa từng trạng thái để không trừ cùng một phần lượng hai lần. Không áp máy móc công thức này lên số liệu mà “đã giữ” vốn đã nằm trong “đã phân bổ” rồi trừ cả hai.

Hàng cách ly hoặc hàng khách trả chưa đạt kiểm tra không tự có thể bán. Hàng đang chuyển về cũng không mặc nhiên là tồn sẵn giao. Nếu cửa hàng cho đặt trước, đó là một loại cam kết với hạn mức và điều kiện riêng, không phải đổi nhãn tồn âm thành còn hàng.

### 5.2. Cấp từ hai kho nhưng vẫn giữ đúng dòng mua

Trong ví dụ, một dòng 2 chiếc `AO-BE-M` có thể được giữ 1 chiếc từ kho Hà Nội và 1 chiếc từ kho Thành phố Hồ Chí Minh. Cần nối từng phần giữ, phần giao và phần trả với dòng thương mại gốc. Khách vẫn mua 2 chiếc cùng điều kiện giá, không phải 4 chiếc vì hệ thống có hai bản ghi cấp kho và hai bản ghi giao.

Quy tắc chọn nguồn cần nêu rõ kho nào đủ điều kiện theo nơi nhận, có cho tách kiện không và ảnh hưởng đến phí/lịch giao. Tổng tồn toàn mạng chỉ là thông tin nền. Nếu kho còn hàng nhưng không được phép phục vụ địa chỉ đó, không cộng vào khả năng hứa giao của lần mua này.

### 5.3. Tranh chiếc cuối, hết hạn và gửi lại

Giữ chỗ phải có một kết quả nghiệp vụ duy nhất cho đúng yêu cầu. Khi hai khách cùng mua chiếc cuối của `AO-XANH-M`, không có nhánh cả hai cùng được giữ hợp lệ chiếc đó. Một yêu cầu thắng, yêu cầu kia nhận kết quả không đáp ứng hoặc phương án khác theo chính sách.

Gửi lại cùng mã và cùng nội dung vì mất phản hồi phải nối về giao dịch ban đầu, không giữ thêm. Cùng mã nhưng đổi biến thể hoặc lượng là xung đột nội dung, không phải bản gửi lại tương đương. Một yêu cầu mua mới độc lập cũng không được coi trùng chỉ vì khách và SKU giống nhau.

Nếu giữ chỗ có hạn, sự kiện hết hạn không được nhả hai lần. Kết quả thanh toán đến muộn phải kiểm tra khả năng đáp ứng và cam kết theo giao dịch gốc. Không lấy tiền đã thu làm bằng chứng tự tạo thêm chiếc cuối đã dành cho khách khác; cũng không bỏ quên khoản tiền vì đơn chưa thể đáp ứng.

```mermaid
flowchart TD
    A["Khách chọn đúng mã biến thể"] --> B["Lấy giá, phạm vi ảnh và khả dụng theo ngữ cảnh"]
    B --> C{"Thông tin cùng khớp lựa chọn hiện tại?"}
    C -->|Không| D["Chờ hoặc báo dữ kiện thiếu, không chốt bằng bản cũ"]
    C -->|Có| E["Tính giỏ và yêu cầu khách xác nhận điều kiện"]
    E --> F["Nhận diện yêu cầu đặt và nội dung đã chấp nhận"]
    F --> G["Giữ đúng mã tại nguồn được phép giao"]
    G --> H{"Giữ đủ theo chính sách?"}
    H -->|Không| I["Xử lý thất bại và nhả phần cần hoàn tác"]
    H -->|Có| J["Chốt dòng, giá, ảnh áp dụng và phần cấp kho"]
    J --> K["Theo dõi tiền và giao nhận riêng từng phần"]
    K --> L["Hậu mãi truy về cấu hình và phân bổ tiền đã chốt"]
```

## 6. Ví dụ hoàn chỉnh: ba biến thể, hai kho và trả một phần

### 6.1. Dữ kiện và chính sách giả định

Cửa hàng Mộc bán ba biến thể trong bảng đầu bài. Lần mua này dùng đồng Việt Nam và giá đã là số tiền hàng khách cần tính, không cộng thêm khoản thuế khác trong ví dụ. Chính sách:

- Chỉ `AO-BE-M` giảm riêng 10%; hai mã còn lại không giảm riêng.
- Mã toàn đơn giảm 10% tiền hàng sau giảm riêng nếu nền đủ điều kiện đạt từ 1.000.000 đồng; trần 120.000 đồng. Cả ba mã đều thuộc nền tính này.
- Giảm toàn đơn phân bổ theo tiền hàng sau giảm riêng. Các phép tính của ca chính cho số tiền nguyên, không phát sinh số dư làm tròn.
- Phí giao cố định 30.000 đồng cho toàn đơn, đã bao gồm cách tách hai kho của ca này; không giảm thêm trên phí giao.
- Cửa hàng chỉ chấp nhận khi giữ đủ toàn giỏ. Cho phép chia kiện, không tự đổi màu/cỡ.
- Khi trả một phần được chấp thuận, giữ nguyên ưu đãi đã phân bổ cho hàng còn lại; không hoàn phí giao ban đầu của ca này. Không phát hành lại mã trong tình huống này.
- Mỗi lượng hàng đang xử lý trả được dành riêng để không mở thêm một yêu cầu khác cho cùng chiếc. Tiền chưa có kết quả hoàn thành vẫn phải được theo dõi là đang hoàn.

Tồn ngay trước yêu cầu của khách:

| Mã | Kho | Vật lý | Đang giữ hợp lệ | Cách ly | Khả dụng mới |
|---|---|---:|---:|---:|---:|
| `AO-BE-M` | Hà Nội | 3 | 1 | 1 | 1 |
| `AO-BE-M` | TP.HCM | 2 | 0 | 0 | 2 |
| `AO-BE-L` | Hà Nội | 1 | 0 | 0 | 1 |
| `AO-BE-L` | TP.HCM | 2 | 0 | 0 | 2 |
| `AO-XANH-M` | Hà Nội | 0 | 0 | 0 | 0 |
| `AO-XANH-M` | TP.HCM | 2 | 1 | 0 | 1 |

Hai kho đều được phép giao tới địa chỉ đã chọn. Ảnh be được xác nhận áp dụng cho hai cỡ be trong danh mục; ảnh xanh chỉ áp dụng mã xanh. Mã `AO-XANH-L` không được cung ứng, không có trong bộ biến thể hợp lệ.

### 6.2. Bản chốt giỏ và số tiền phải trả

Khách mua 2 chiếc `AO-BE-M`, 1 chiếc `AO-BE-L` và 1 chiếc `AO-XANH-M`.

| Dòng | Lượng | Giá/chiếc | Trước giảm | Giảm riêng | Sau giảm riêng | Giảm đơn phân bổ | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|---:|---:|
| L1: Be M | 2 | 250.000 | 500.000 | 50.000 | 450.000 | 45.000 | 405.000 |
| L2: Be L | 1 | 300.000 | 300.000 | 0 | 300.000 | 30.000 | 270.000 |
| L3: Xanh M | 1 | 350.000 | 350.000 | 0 | 350.000 | 35.000 | 315.000 |
| **Tổng** | **4** | | **1.150.000** | **50.000** | **1.100.000** | **110.000** | **990.000** |

Nền sau giảm riêng là 1.100.000 đồng, đủ ngưỡng 1.000.000 đồng. Giảm 10% bằng 110.000 đồng, chưa chạm trần 120.000 đồng. Cộng phí giao 30.000 đồng, tổng khách chấp nhận trả là **1.020.000 đồng**.

Cấp nguồn theo phương án đã chọn:

| Dòng | Giữ mới Hà Nội | Giữ mới TP.HCM | Tổng lượng giữ cho dòng |
|---|---:|---:|---:|
| L1 Be M | 1 | 1 | 2 |
| L2 Be L | 1 | 0 | 1 |
| L3 Xanh M | 0 | 1 | 1 |

Sau giữ mới, `AO-XANH-M` ở TP.HCM có tổng 2 chiếc giữ hợp lệ: 1 giữ có trước và 1 của đơn này. Khả dụng mới bằng 0, không phải 1. Be M còn 1 chiếc khả dụng tại TP.HCM; không có chiếc be M khả dụng tại Hà Nội theo dữ kiện hiện tại. Hàng cách ly của Hà Nội vẫn không được dùng.

### 6.3. Nhật ký đầu-cuối và kết quả quan sát được

| Mốc | Bằng chứng/đầu vào | Kết quả nghiệp vụ phải có |
|---|---|---|
| Chọn biến thể | Khách chọn lần lượt Be M, Be L, Xanh M | Mỗi dòng hiển thị đúng mã, giá và ảnh áp dụng; không có Xanh L để chọn mua |
| Xác nhận giỏ | Bản tiền 1.020.000 đồng và địa chỉ đủ điều kiện hai kho | Lưu căn cứ giá, ưu đãi, phí và cấu hình khách chấp nhận |
| Tiếp nhận `REQ-MOC-01` | Mã thuộc đúng khách/phạm vi và nội dung giỏ | Theo dõi một yêu cầu; gửi lại cùng nội dung không sinh lần đặt độc lập |
| Giữ đủ | Các phần giữ trong bảng 6.2 thành công | Chốt một đơn có ba dòng, bốn chiếc và hai phạm vi kho |
| Thu tiền | Bằng chứng đã thu đúng 1.020.000 đồng | Tiền đã thu; không tự coi cả bốn chiếc đã giao |
| Giao từ hai kho | Hà Nội giao 1 Be M + 1 Be L; TP.HCM giao 1 Be M + 1 Xanh M | Các phần giao nối đúng dòng; khách có thể nhận hai kiện vào các lúc khác nhau |
| Nhận đủ | Có bằng chứng đạt điều kiện nhận của cả hai kiện | Bốn chiếc đã được đáp ứng theo cấu hình đã chốt |
| Trả một Be M | Khách xác định chiếc thuộc phần giao TP.HCM, yêu cầu đã được chấp thuận | Dành 1/2 lượng L1 để trả; không thay L2/L3 hoặc ghi lại lịch sử thành chỉ từng mua 1 Be M |
| Gửi hoàn | Tính tiền thực trả của một Be M | Tạo nghĩa vụ hoàn **202.500 đồng**, không dùng giá niêm yết 250.000 đồng |
| Hoàn thành | Bằng chứng hoàn 202.500 đồng thành công | Tổng thu ròng **817.500 đồng**; gửi lại kết quả không hoàn thêm |
| Kiểm tra hàng trả | Kho kiểm tra chiếc nhận lại | Chỉ tăng khả dụng khi đủ điều kiện bán lại; hoàn tiền không tự chứng minh chiếc đó đã sẵn bán |

Tiền hàng thực trả của mỗi Be M là `405.000 / 2 = 202.500 đồng`. Tổng sau hoàn đối chiếu độc lập: một Be M còn giữ 202.500 + Be L 270.000 + Xanh M 315.000 + phí giao 30.000 = **817.500 đồng**.

Nếu khách đang chờ hoàn, bảng đối soát phải thể hiện đã thu 1.020.000, đã hoàn thành 0 cho yêu cầu này và đang hoàn 202.500; không thông báo đã hoàn chỉ vì có nghĩa vụ. Sau xác nhận thành công mới chuyển số đó sang đã hoàn thành. Đây là hai thời điểm khác nhau của cùng ca, không cộng thành hai khoản hoàn.

### 6.4. Sản phẩm phân tích cần bàn giao và lý do thiết kế

1. **Bảng ánh xạ biến thể–giá–ảnh áp dụng:** giúp kiểm thử không dùng ảnh hoặc giá cũ sau khi khách đổi lựa chọn. Ảnh dùng chung có phạm vi, không tạo biến thể mới chỉ để gắn một ảnh.
2. **Bản tiền theo dòng và đơn vị:** chứng minh tổng 1.020.000 đồng và căn cứ hoàn 202.500 đồng. Không phải chờ đoán lại ưu đãi từ cấu hình đang hoạt động.
3. **Bảng nguồn và các phần lượng:** giải thích vì sao một dòng có thể đi hai kho mà không nhân đôi số mua; chứng minh giữ chiếc xanh cuối không vượt nguồn.
4. **Nhật ký liên kết giao dịch:** nối yêu cầu, đơn, thu, giữ, kiện, trả và hoàn. Dữ liệu đến muộn vẫn có chỗ đối chiếu, không bị một trạng thái tổng che lấp.
5. **Ma trận ngoại lệ:** cho biết trước chốt, sau chốt và đang hậu mãi phải dùng căn cứ nào. Đổi danh mục không âm thầm sửa cam kết của đơn cũ.

### 6.5. Các nhánh ngoại lệ độc lập

**Nhánh A — khách đổi Xanh M sang Be L trước khi xác nhận.** Giỏ mới gồm 2 Be M và 2 Be L. Tiền trước giảm là 1.100.000; giảm riêng Be M 50.000; nền còn 1.050.000, giảm toàn đơn 105.000; tiền hàng 945.000; cộng giao 30.000 bằng **975.000 đồng**. Phải đưa lại bản tiền, ảnh và lượng khả dụng đúng lựa chọn. Không thu 1.020.000 rồi giải thích rằng giao diện chưa cập nhật.

**Nhánh B — một khách khác thắng chiếc xanh cuối trước khi giữ.** Bản tính đúng không bảo đảm giữ thành công. Theo chính sách chốt toàn giỏ, yêu cầu không được chấp nhận đủ; xử lý nhả những phần giữ mới của nó nếu đã phát sinh. Không sử dụng chiếc xanh đang giữ của đơn khác, không đổi sang be hoặc cỡ L. Nếu đã có trạng thái tiền, theo dõi giải phóng/hoàn và kết quả chưa rõ theo giao dịch gốc.

**Nhánh C — ảnh xanh lỗi tải nhưng mã, giá và tồn còn hợp lệ.** Giữ lựa chọn Xanh M. Cách trình bày dự phòng không được cho khách tưởng ảnh be là màu đang mua; có thể hiện khung ảnh chưa tải cùng mô tả lựa chọn và điều kiện thao tác theo chính sách. Không tự đổi giỏ để tìm ảnh tải được.

**Nhánh D — giá hiện tại Be M đổi lên 280.000 sau khi đơn đã chốt.** Đơn cũ vẫn có căn cứ hoàn 202.500 đồng cho một Be M theo các điều kiện ban đầu. Một giỏ mua mới phải tính theo giá và chương trình có hiệu lực mới; không áp tiền hoàn đơn cũ làm giá bán mới hoặc ngược lại.

## 7. Tiêu chí nghiệm thu theo rủi ro của biến thể

### AC1 — Đổi lựa chọn không tạo cặp dữ liệu lai

**Given** khách đang chọn Be M và một phản hồi giá Be M chưa về, **When** khách chuyển sang Be L rồi phản hồi Be M đến muộn, **Then** dòng đang chờ chốt không được ghép mã Be L với giá hoặc ảnh chỉ áp dụng cho Be M. Hệ thống giữ lựa chọn hiện tại và yêu cầu dữ kiện hợp lệ của nó.

### AC2 — Không có giá hợp lệ không thành giá 0

**Given** một biến thể hoạt động nhưng chưa có giá phù hợp với ngữ cảnh mua, **When** khách yêu cầu thêm/chốt theo luồng của cửa hàng, **Then** không tạo cam kết giá 0 hoặc lấy giá biến thể khác; kết quả phải nêu rõ chưa thể đặt hoặc đi luồng báo giá đã được định nghĩa.

### AC3 — Hết cỡ khác với không cung ứng tổ hợp

**Given** Xanh M là tổ hợp hợp lệ nhưng tạm hết, còn Xanh L không tồn tại trong danh mục bán, **When** khách thao tác lựa chọn, **Then** hai trường hợp được mô tả đúng; không tạo SKU Xanh L hoặc cho đặt một tổ hợp không cung ứng để tận dụng ảnh xanh chung.

### AC4 — Chiếc cuối được giữ tối đa một lần

**Given** Xanh M chỉ còn 1 chiếc khả dụng và chưa có giữ mới, **When** hai yêu cầu độc lập cùng mua 1 chiếc, **Then** tổng giữ mới hợp lệ cho chiếc đó không vượt 1. Kết quả thiếu hàng không được bù bằng tồn Be M hoặc bằng hàng đang cách ly.

### AC5 — Gửi lại không giữ, thu hoặc tạo đơn thêm

**Given** `REQ-MOC-01` đã được tiếp nhận với bản giỏ xác định, **When** khách gửi lại cùng mã và cùng nội dung, **Then** trả giao dịch/kết quả cũ hoặc tiến độ của nó; không tạo thêm đơn, giữ thêm bốn chiếc hay thu thêm 1.020.000 đồng. Cùng mã nhưng đổi biến thể phải được nhận diện là nội dung xung đột.

### AC6 — Chia kho không nhân đôi dòng tiền

**Given** L1 có 2 Be M được cấp 1 từ Hà Nội và 1 từ TP.HCM, **When** hai kiện được tổng hợp, **Then** lượng mua L1 vẫn là 2, tiền hàng thực trả L1 là 405.000 đồng; phần cấp/giao không tạo hai lần giảm toàn đơn hoặc bốn chiếc đã mua.

### AC7 — Hoàn theo biến thể đã chốt và đúng phần lượng

**Given** đơn ca chính đã nhận đủ và 1 Be M được chấp thuận trả, **When** xác định nghĩa vụ hoàn, **Then** tiền hàng hoàn là 202.500 đồng theo bản chốt, không lấy giá mới hoặc ảnh đại diện hiện tại làm căn cứ. Phần lượng đang trả được bảo vệ để một yêu cầu khác không dành lại cùng chiếc.

### AC8 — Hoàn tiền không tự tăng tồn sẵn bán

**Given** đã xác nhận hoàn tiền cho một chiếc Be M nhưng chiếc trả chưa qua kiểm tra, **When** đối soát tiền và hàng, **Then** số tiền hoàn có thể đã hoàn thành trong khi hàng vẫn chưa khả dụng. Chỉ bước đạt điều kiện nhập lại phù hợp mới tăng đúng mã, đúng kho, một lần.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa trong đặc tả |
|---|---|---|
| Chỉ có một tổng tồn sản phẩm cha và cho mọi cỡ dùng tổng đó | Nhận Be L dù chỉ còn Be M, hoặc hứa chiếc xanh cuối cho nhiều khách | Quản lý và kiểm chứng khả dụng theo mã nguồn hàng, kho và phạm vi giao |
| Đổi màu trên giao diện nhưng chỉ cập nhật ảnh | Khách chấp nhận một giá rồi bị thu giá khác hoặc giữ sai cỡ | Xác định một kết quả lựa chọn gồm mã, bản tiền, ảnh áp dụng và khả dụng nhất quán |
| Lấy giá thấp nhất của các biến thể làm giá của biến thể đã chọn | Mức “từ” ở trang danh sách bị hiểu là giá phải trả | Tách giá giới thiệu khỏi giá cụ thể và chốt rõ cấu hình đủ điều kiện cho mức giá đó |
| Thiếu ảnh riêng thì dùng ảnh bất kỳ trong sản phẩm | Hình minh họa trở thành lời hứa sai màu hoặc quy cách | Lập phạm vi ảnh và quy tắc dự phòng, giữ mô tả cấu hình hiện tại rõ ràng |
| Tách mỗi phần cấp kho thành một dòng thương mại mới | Nhân lượng, ưu đãi, phí hoặc quyền hoàn | Giữ dòng mua và các phần lượng đáp ứng riêng, nối qua mã tham chiếu |
| Giữ tạm đã trừ tồn, khi xác nhận lại trừ thêm cùng lượng | Hết hàng giả, chặn bán dù hàng còn | Định nghĩa chuyển trạng thái của cùng phân bổ và các tập lượng không chồng lấn |
| Đổi giá hoặc ảnh hiện tại rồi dùng chúng để giải quyết đơn cũ | Hoàn sai tiền, không chứng minh được khách đã mua gì | Giữ căn cứ cấu hình, giá và nội dung có hiệu lực tại điểm chốt |
| Chỉ trừ tiền đã hoàn thành khi nhận yêu cầu hoàn mới | Hai yêu cầu đang chạy cùng hoàn vượt tiền một chiếc | Tính cả lượng và tiền đang được dành cho nghĩa vụ chưa kết thúc; nhận diện tác động lặp |

## Bài thực hành

### Bài 1 — Đúng biến thể nhưng thiếu một nhóm dữ liệu

Cửa hàng có Be M giá 220.000 đồng và Be L giá 260.000 đồng. Hai cỡ được dùng chung ảnh màu be đã xác nhận phù hợp. Kho chỉ còn 1 Be M; Be L có 3 chiếc nhưng bảng giá của kênh ứng dụng cho Be L đã hết hiệu lực. Khách trên ứng dụng chọn Be L, màn hình còn ảnh be và giá 220.000 đồng từ lựa chọn M trước đó.

Hãy lập bảng ba nhóm dữ liệu giá–ảnh–tồn cho Be L; chỉ rõ dữ kiện nào hợp lệ, dữ kiện nào chưa đủ để chốt. Đề xuất kết quả khi khách bấm đặt 1 Be L mà không tự cấp giá 0 hoặc chuyển sang Be M.

### Bài 2 — Hai kho và một phần hoàn

Giỏ có 2 đôi mã `GIAY-TR-40`, giá 400.000 đồng/đôi, giảm riêng 10%; không có ưu đãi toàn đơn. Phí giao 25.000 đồng. Cửa hàng được phép cấp mỗi kho 1 đôi cùng cấu hình và cùng điều kiện. Khách nhận đủ, sau đó được chấp nhận trả đúng 1 đôi; phí giao không hoàn và ưu đãi hàng còn lại không bị thu hồi. Chưa có hoàn nào khác, cũng không có yêu cầu đang xử lý trước đó.

Tính tổng ban đầu, số tiền hoàn và thu ròng sau khi hoàn thành. Mô tả dữ liệu cần giữ để biết đôi được trả thuộc phần giao nào và vì sao cấp hai kho không làm lượng mua thành 4. Nêu trạng thái tiền và tồn nếu hoàn đã xong nhưng đôi trả còn cách ly.

### Bài 3 — Lựa chọn nhanh, chiếc cuối và gửi lại

Mã `AO-DEN-S` có 1 chiếc khả dụng tại kho được phép giao; `AO-DEN-M` có 5 chiếc. Giá S là 180.000 đồng, giá M là 200.000 đồng, không giảm và miễn phí giao. Khách A vừa đổi M sang S; phản hồi giá M đến muộn. A gửi yêu cầu R-A mua 1 S, khách B gửi yêu cầu R-B độc lập cũng mua 1 S. Sau đó A gửi lại R-A cùng nội dung. Chưa có giữ mới trước hai yêu cầu này.

Viết kết quả hợp lệ cho hai khả năng ai thắng chiếc S cuối, nêu bất biến lượng giữ và thu tiền. Mô tả xử lý phản hồi M và trường hợp A dùng lại R-A nhưng đổi sang mua 2 M. Không giả định A thắng vì đề nhắc A trước.

### Bài 4 — Bàn giao dữ liệu biến thể khi giá mới và hoàn đang xử lý cùng tồn tại

Cửa hàng có hai mã hợp lệ `COC-BE-300` và `COC-XANH-300`, cùng dung tích 300 ml nhưng khác màu. Đơn O-24 đã chốt 2 cốc be giá 180.000 đồng/chiếc và 1 cốc xanh giá 220.000 đồng. Chỉ dòng be được giảm riêng 10%; sau đó cả hai dòng được giảm thêm 10% tiền hàng sau giảm riêng, không có ngưỡng hoặc trần. Phí giao cố định 20.000 đồng không được giảm. Đơn đã thu đủ tiền và khách nhận đủ hàng: một cốc be được cấp từ kho HN, cốc be còn lại và cốc xanh từ kho HCM.

Hôm nay giá mua mới của cốc be đổi thành 200.000 đồng, ưu đãi riêng và ưu đãi toàn đơn đều đã kết thúc. Ảnh màu be đã được xác nhận áp dụng cho `COC-BE-300` nhưng đang lỗi tải; ảnh xanh vẫn tải được. Khách đã được duyệt trả đúng cốc be cấp từ HN, yêu cầu R-24 đang hoàn và chưa có bằng chứng hoàn thành. Theo chính sách của đơn cũ, không tính lại ưu đãi hàng giữ lại, không hoàn phí giao. Cốc trả đã về HN nhưng đang cách ly chờ kiểm tra. Một nhân viên gửi yêu cầu R-25 khác mã cũng xin hoàn chính cốc đã thuộc R-24; chưa có yêu cầu nào cho cốc be cấp từ HCM.

Hãy bàn giao: (a) bảng tiền theo từng dòng đã chốt và tiền mua mới một cốc be, giả sử phí giao mua mới cũng là 20.000 đồng; (b) bảng phân biệt tiền đã hoàn thành, tiền đang hoàn và thu ròng ở thời điểm hiện tại với thời điểm R-24 hoàn thành; (c) cách xử lý ảnh lỗi, R-25 và lượng cách ly; (d) ba tiêu chí Given–When–Then kiểm chứng bản giá/ảnh, hoàn chống chồng phần lượng và tồn sau hoàn. Không coi ảnh xanh là ảnh dự phòng phù hợp cho màu be; không tính khoản đang hoàn như một khoản hoàn thứ hai khi nó chuyển sang hoàn thành.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1:** Bảng đối chiếu cho lựa chọn Be L:

| Nhóm dữ liệu | Dữ kiện của đề | Kết luận trước chốt |
|---|---|---|
| Giá | Màn hình còn 220.000 của M; giá L được mô tả 260.000 nhưng bảng giá ứng dụng đã hết hạn | Chưa có giá hợp lệ cho ngữ cảnh ứng dụng; không dùng giá M, giá 0 hoặc tự coi giá danh mục là bảng giá còn hiệu lực |
| Ảnh | Ảnh be được xác nhận dùng chung cho M/L | Ảnh phù hợp với L, nhưng phải hiển thị rõ lựa chọn L bằng thông tin tương ứng |
| Tồn | L có 3 chiếc, M chỉ còn 1 | Tồn M không quyết định khả dụng L; cần xác nhận 3 chiếc L thuộc nguồn được phép cam kết, chưa giữ/cách ly trong ngữ cảnh này |

Ảnh và tồn không thay cho giá. Kết quả phải giữ lựa chọn Be L, thông báo chưa có giá hợp lệ cho lần đặt hoặc dẫn luồng báo giá được thiết kế; không thu 220.000, không tạo dòng 0 đồng và không tự đổi cỡ. Khi có bản giá hợp lệ, khách phải thấy và chấp nhận nó trước cam kết theo chính sách.

**Bài 2:** Tiền trước giảm `2 × 400.000 = 800.000`; giảm 80.000; tiền hàng thực trả 720.000; cộng giao 25.000 thành **745.000 đồng**. Mỗi đôi thực trả **360.000 đồng**. Sau hoàn thành 360.000, thu ròng **385.000 đồng** = một đôi giữ lại 360.000 + phí 25.000. Cần mã dòng, mã biến thể, phần cấp kho, phần giao, lượng nhận và định danh đôi/phần lượng được chấp thuận trả theo thiết kế. Hai bản ghi cấp mỗi bản 1 đôi cộng thành 2, không được cộng thêm 2 của dòng thương mại vào số đã mua. Tiền có thể đã hoàn thành trong khi đôi trả vẫn cách ly; chưa tăng khả dụng chỉ từ kết quả tiền.

**Bài 3:** Nếu R-A thắng, A có một giữ hợp lệ S và B nhận không đáp ứng; nếu R-B thắng thì ngược lại. Tổng giữ mới cho S không vượt 1, và chỉ giao dịch đáp ứng điều kiện mới được phép thu 180.000 theo luồng của ca; chưa có bằng chứng thu thì không ghi đã thu. Không lấy 5 chiếc M để coi cả hai đã mua được S. Phản hồi M không ghi đè giá S khi lựa chọn hiện tại là S. Gửi lại R-A cùng nội dung trả kết quả/tiến độ cũ dù R-A thắng hay thua, không tạo thêm giữ hoặc khoản thu. Dùng R-A nhưng đổi thành 2 M là xung đột nội dung; muốn mua mới phải được xử lý như yêu cầu mới có kiểm tra giá, lượng và xác nhận riêng, không âm thầm sửa giao dịch gốc.

**Bài 4:** Bản tiền của O-24 phải giữ theo điều kiện cũ, không cập nhật theo giá hôm nay:

| Thành phần | Trước giảm | Giảm riêng | Sau giảm riêng | Giảm toàn đơn | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|
| 2 cốc be | 360.000 | 36.000 | 324.000 | 32.400 | 291.600 |
| 1 cốc xanh | 220.000 | 0 | 220.000 | 22.000 | 198.000 |
| **Tổng hàng** | **580.000** | **36.000** | **544.000** | **54.400** | **489.600** |

Cộng giao 20.000 đồng, đã thu **509.600 đồng**. Mỗi cốc be cũ thực trả `291.600 / 2 = 145.800 đồng`; đó là tiền phải hoàn cho R-24. Một cốc be mua mới không được dùng ưu đãi cũ: 200.000 tiền hàng + 20.000 phí giao = **220.000 đồng**, nếu khách chọn một lần mua mới theo đúng giả định đề. Hai con số trả lời hai giao dịch khác nhau.

| Thời điểm | Đã thu | Hoàn đã hoàn thành | Đang hoàn cho R-24 | Thu ròng theo tiền đã hoàn thành |
|---|---:|---:|---:|---:|
| Hiện tại, chưa có kết quả cuối của R-24 | 509.600 | 0 | 145.800 | 509.600 |
| Sau khi R-24 được xác nhận thành công | 509.600 | 145.800 | 0 | 363.800 |

Số thu ròng 363.800 đồng sau hoàn đối chiếu bằng cốc be còn giữ 145.800 + cốc xanh 198.000 + phí giao 20.000. Ở thời điểm đang chờ, nghĩa vụ hoàn 145.800 vẫn mở; không được trình bày 509.600 đồng như số tiền cửa hàng chắc chắn được giữ sau khi kết thúc ca.

Ảnh be lỗi không làm `COC-BE-300` thành mã xanh: giữ mã và mô tả màu be; dùng trạng thái ảnh chưa tải hoặc nội dung chung đã được xác nhận phù hợp theo chính sách. Không thay bằng ảnh xanh gây hiểu nhầm. R-25 phải được phát hiện là chồng chính phần lượng đã dành cho R-24; không tạo nghĩa vụ hoàn 145.800 đồng lần nữa chỉ vì mã yêu cầu khác. Cốc be HCM còn lại vẫn có thể được xét trả bằng yêu cầu riêng nếu đủ điều kiện, không chặn mọi hậu mãi tiếp theo của dòng. Cốc HN đang cách ly không có khả dụng mới để bán; tiền hoàn thành cũng không tự đổi kết quả kiểm tra hàng.

Ba tiêu chí nghiệm thu có thể viết:

1. **Given** khách đang xem cốc be với giá mới và ảnh be lỗi, **When** ảnh xanh tải thành công hoặc một phản hồi giá cũ quay lại, **Then** lựa chọn be không được ghép với ảnh xanh hoặc giá cũ; đơn O-24 vẫn tra căn cứ đã chốt riêng với giỏ mua mới.
2. **Given** R-24 đã dành đúng một cốc be HN và 145.800 đồng để hoàn, **When** nhận R-25 cho cùng cốc hoặc nhận lại kết quả R-24, **Then** không mở nghĩa vụ thứ hai và không tăng tổng hoàn; quyền xét trả cốc HCM còn lại không bị mất theo.
3. **Given** R-24 đã hoàn thành nhưng cốc HN còn cách ly, **When** đối soát tiền và tồn, **Then** tiền hoàn là 145.800 đồng một lần, thu ròng 363.800 đồng, và cốc đó chưa làm tăng lượng sẵn bán. Chỉ kết quả kiểm tra đạt điều kiện mới cho nhập lại đúng mã/kho một lần.

</details>

## Câu hỏi tự kiểm tra

1. Hai cỡ được dùng chung một ảnh màu đã xác nhận có đồng nghĩa phải dùng chung giá và tồn không? Vì sao?
2. Vì sao giá “từ 250.000 đồng” trên danh sách sản phẩm chưa phải giá được phép thu cho mọi biến thể?
3. Một biến thể có tồn tại kho xa nhưng kho đó không phục vụ địa chỉ đã chọn. Tại sao tổng tồn dương vẫn có thể không đủ căn cứ nhận đơn?
4. Vì sao ảnh mới của biến thể không được dùng làm bằng chứng duy nhất về nội dung khách đã chấp nhận ở đơn cũ?
5. Cùng một dòng được cấp từ hai kho, một chiếc đang trả và một chiếc còn khách giữ. Vì sao không thể chỉ dùng một trường trạng thái tổng để quyết định lượng còn được hoàn?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Không.** Phạm vi ảnh, ngữ cảnh giá và nguồn hàng là ba quyết định độc lập. Ảnh chung có thể mô tả đúng hai cỡ, nhưng một cỡ vẫn có thể hết hàng hoặc áp bảng giá khác; mỗi kết quả phải truy về mã đang chọn.
2. **Đó là mức giới thiệu có điều kiện.** Có thể chỉ một mã hoặc một ngữ cảnh được giá đó. Cần lấy giá hợp lệ cho đúng cấu hình, lượng, kênh và thời điểm rồi cho khách chấp nhận bản tiền; không ghép mức thấp nhất với bất kỳ lựa chọn nào.
3. **Khả năng sở hữu hàng khác quyền cam kết giao cho lần mua này.** Quy tắc nguồn theo địa chỉ, lịch và phương án tách kiện có thể loại kho đó. Chỉ phần nguồn được phép dùng mới góp vào khả dụng của yêu cầu; không lấy tồn ngoài phạm vi để hứa một cam kết không thể thực hiện.
4. **Nội dung hiện tại có thể đã được sửa sau giao dịch.** Cần dấu thông tin áp dụng ở điểm chốt, chẳng hạn mã/phiên bản ảnh và mô tả cấu hình, cùng quan hệ tới bản khách chấp nhận. Điều đó cho phép đối chiếu cam kết cũ mà không mặc định sao chép mọi tệp vô hạn.
5. **Quyền hoàn gắn với phần lượng và nghĩa vụ đã phát sinh.** Trạng thái chung không chỉ ra chiếc nào thuộc kho/kiện nào, đang được dành cho yêu cầu nào và còn tiền thực trả nào chưa dành để hoàn. Cần theo từng phần để không hoàn chồng chiếc đang trả, đồng thời không khóa quyền hợp lệ của chiếc còn lại.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lựa chọn mua được nhận diện bằng đúng mã biến thể, đơn vị bán và chào bán nếu có nhiều nhà bán.
- [ ] Bản giá xác định được ngữ cảnh, hiệu lực và mốc được bảo đảm; thiếu giá không thành giá 0 hoặc giá của cỡ khác.
- [ ] Đổi màu/cỡ không ghép phản hồi giá hay ảnh cũ với lựa chọn hiện tại, kể cả khi dữ liệu đến không đúng thứ tự.
- [ ] Ảnh riêng, ảnh dùng chung và nội dung minh họa có phạm vi áp dụng rõ; ảnh lỗi không tự đổi biến thể.
- [ ] Phạm vi và thứ tự ưu đãi được kiểm theo đúng biến thể, có quy tắc phân bổ và làm tròn giữ tổng tiền.
- [ ] Khả dụng được tính theo đúng mã, kho và phạm vi giao; các tập giữ/cách ly không chồng lấn hoặc bị trừ hai lần.
- [ ] Hai khách tranh chiếc cuối không tạo tổng giữ hợp lệ vượt nguồn; không bù bằng màu/cỡ khác khi chưa có chấp nhận mới.
- [ ] Gửi lại cùng mã/cùng nội dung không tạo thêm đơn, giữ hoặc thu; cùng mã/khác nội dung có kết quả xung đột rõ.
- [ ] Tách cấp và giao từ nhiều kho khỏi dòng thương mại để không nhân lượng mua, ưu đãi hoặc quyền trả.
- [ ] Đơn cũ giữ căn cứ cấu hình, giá và nội dung đã chốt; khoản hoàn tính cả lượng/tiền đang xử lý để tránh chồng nghĩa vụ.
- [ ] Hoàn tiền, kiểm tra hàng trả và nhập lại khả dụng là các kết quả riêng; chỉ tăng đúng mã/kho khi đủ điều kiện.

## 8. Ghi nhớ khi bàn giao yêu cầu

Một bộ dữ liệu biến thể tốt không chỉ có ba cột “giá, ảnh, tồn”. Nó phải trả lời được từng giá và ảnh đang áp dụng cho lựa chọn nào, nguồn hàng nào còn quyền cam kết và dấu thông tin nào cần giữ khi giao dịch đã chốt. Tách đúng phạm vi giúp khách đổi lựa chọn mà không bị ghép sai dữ kiện, đồng thời giúp cửa hàng giao, hủy và hoàn đúng từng phần của đơn.

Khi rà lại bài toán, hãy theo một chiếc cụ thể từ giỏ đến giữ kho, thu tiền, kiện giao và trả hàng. Nếu chiếc đó không còn nối được với biến thể cùng căn cứ giá và lượng đã chốt, một tổng tồn dương hoặc một tổng tiền có vẻ đúng vẫn chưa chứng minh giao dịch nhất quán.

## Tài liệu tham khảo

1. [Shopify Help Center — Editing variants for an existing product](https://help.shopify.com/en/manual/products/variants/edit-variants). Tra cứu cách quản lý thông tin giá và lượng ở mức biến thể, cùng việc giữ biến thể để tra cứu lịch sử. Đây là ví dụ triển khai chính thức, không thay thế chính sách giá/giữ hàng giả định trong bài.
2. [Shopify Help Center — Adding images to product variants](https://help.shopify.com/en/manual/products/product-media/add-images-variants). Đối chiếu việc gắn ảnh với biến thể để đặc tả phạm vi hình minh họa và hành vi khi thay lựa chọn; quy tắc dự phòng vẫn cần được xác định theo cam kết của cửa hàng.
3. [Shopify Help Center — Using SKUs to manage inventory](https://help.shopify.com/en/manual/products/details/sku). Tra cứu nhận diện mã hàng và quan hệ theo nhiều địa điểm, dùng để rà việc giữ đúng biến thể qua các kho thay vì cộng nhầm tồn của sản phẩm cha.
