# Phân biệt tồn thực tế, tồn khả dụng, tồn đã giữ và tồn cách ly

> Một trăm sản phẩm đang có trong kho không có nghĩa kho có thể nhận thêm một đơn một trăm sản phẩm. Muốn biết phần nào còn được phân bổ, phải xác định đúng chủ hàng, mã hàng, lô, vị trí, đơn vị tính, điều kiện chặn và những nghĩa vụ đã giữ trước đó; không lấy một số “tồn” chung để trả lời mọi câu hỏi vận hành.

## Mục tiêu học tập

- Phân biệt lượng kho thực giữ, nghĩa vụ đã giữ, phần bị chặn và lượng có thể cấp mới trong cùng phạm vi.
- Tính lượng khả dụng khi phần đã giữ giao với phần bị chặn mà không trừ hoặc cộng một lượng hai lần.
- Lập bảng trước/sau cho giải phóng chặn, hủy giữ, đổi nguồn, lấy và bàn giao ra khỏi kho.
- Kiểm chứng báo cáo theo mốc dữ liệu khi xác nhận xuất đến muộn hoặc được gửi lại từ thiết bị ngoại tuyến.
- Thiết kế tiêu chí nghiệm thu nối lượng sản phẩm với kiện, lần giao và COD nhưng không dùng kết quả tiền để sửa sổ hàng.

Bài học tập trung vào cách phân tích và đối chiếu các lượng tồn trong kho logistics. Đối tượng có thể là sản phẩm của chủ hàng được lưu để hoàn tất đơn, hoặc kiện đang được nhận giữ để vận chuyển tiếp. Hai mục đích này cần được quản lý rõ, không cộng kiện chuyển tiếp vào lượng sản phẩm có thể bán hay cấp cho một đơn khác.

Các mã, mốc thời gian, số lượng và chính sách trong ví dụ là dữ liệu giả định của một dịch vụ học tập. Công thức trong bài áp dụng cho phạm vi được nêu, không phải công thức mặc định của mọi phần mềm kho hoặc chuẩn mực kế toán.

## 1. Bốn câu hỏi khác nhau đằng sau bốn tên gọi

| Khái niệm trong bài | Câu hỏi nghiệp vụ | Căn cứ cần có | Điều không được suy ra |
|---|---|---|---|
| Tồn thực tế trong phạm vi kho | Kho đang thực sự nhận giữ bao nhiêu đơn vị của đúng phần hàng? | Kiểm nhận, kiểm đếm, dịch chuyển, bàn giao ra và kết quả sửa sai có căn cứ | Tất cả số đang giữ đều đạt chất lượng hoặc được cấp cho đơn mới |
| Tồn đã giữ cho nhu cầu | Bao nhiêu lượng đã được dành cho một nhu cầu còn hiệu lực? | Hồ sơ giữ có phạm vi, số lượng, đơn/dòng nhu cầu, mốc hiệu lực và lịch sử giải phóng | Hàng đã được lấy khỏi vị trí, đóng kiện, giao hãng hoặc giao khách |
| Tồn cách ly hoặc bị chặn | Bao nhiêu lượng đang bị cấm dùng cho công đoạn được xét? | Lý do chặn, phần lượng bị chặn, người có quyền quyết định và điều kiện giải phóng | Hàng không còn trong kho, đã mất hoặc sẽ bị loại bỏ chắc chắn |
| Tồn khả dụng cho phân bổ mới ngay lúc xét | Bao nhiêu lượng đã có trong kho, phù hợp và chưa vướng nghĩa vụ/chặn để cấp cho nhu cầu mới? | Phạm vi tra cứu, điều kiện của nhu cầu, lượng thực giữ, các giữ chỗ và các hạn chế cùng hiệu lực | Mọi lượng này đều có thể đến khách đúng hẹn hoặc đều thuộc cùng một chủ hàng |

“Tồn thực tế” có thể được người dùng dùng theo hai nghĩa: kết quả đếm ngoài hiện trường hoặc số trên sổ thể hiện hàng thực giữ. Khi hai số khác nhau, báo cáo phải tách **lượng kiểm đếm** và **lượng trên sổ tại mốc chốt**. Không đặt cả hai dưới một cột rồi dùng qua lại tùy phép tính thuận tiện.

Tài liệu [Microsoft về danh sách tồn kho](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-on-hand-list) cho thấy kết quả hiển thị phụ thuộc bộ lọc và các chiều dữ liệu được chọn. Bài này rút ra yêu cầu phân tích: trước mỗi số tồn phải nêu phạm vi và cách tính; không coi tên một cột của một hệ thống là định nghĩa dùng chung cho mọi doanh nghiệp.

### Không nhầm sản phẩm với kiện chuyển tiếp

Một thùng có thể chứa 12 chiếc cốc của một chủ hàng. Kho hoàn tất đơn có thể cần theo dõi 12 chiếc theo mã hàng/lô, đồng thời giữ mã thùng để biết vị trí và mức kiểm. Một trung tâm chuyển phát nhận thùng đó để chuyển tiếp chỉ có căn cứ nhận một kiện niêm phong, không có quyền tự coi 12 chiếc cốc là lượng tồn có thể cấp cho khách khác.

Đơn hàng thể hiện nhu cầu; kiện là đơn vị vật lý được bàn giao; vận đơn xác định phạm vi dịch vụ vận chuyển; lần giao ghi một lượt thực hiện giao. Giữ 12 chiếc cho một dòng đơn chưa tạo ra 12 kiện, một vận đơn hay một lần giao.

## 2. Chốt phạm vi trước khi cộng hoặc trừ

Một số tồn chỉ có ý nghĩa khi gắn ít nhất với những chiều cần cho quyết định:

- **Chủ hàng hoặc chủ thể có quyền đối với lượng hàng:** cùng mã sản phẩm không đồng nghĩa được dùng hàng của A để thực hiện đơn của B.
- **Mã hàng và biến thể:** màu, cỡ, cấu hình có thể làm hai lượng không thay thế được nhau.
- **Đơn vị tính và quy đổi được duyệt:** chiếc, hộp, thùng, kg không được cộng như cùng một đại lượng.
- **Kho và vị trí hoặc mức cụ thể của việc giữ:** hàng ở kho khác không phải nguồn có thể lấy ngay tại cửa xuất đang xét.
- **Lô, số sê ri và điều kiện phù hợp:** hàng đúng mã nhưng sai lô hoặc chưa xác minh cá thể có thể không đủ điều kiện.
- **Mốc sự việc và mốc dữ liệu đã được chấp nhận:** cần phân biệt việc đã xảy ra với việc hệ thống đã biết tại lúc báo cáo.
- **Công đoạn và mục đích:** được chuyển sang khu kiểm không đồng nghĩa được lấy cho đơn bán; được nhận giữ không đồng nghĩa được xuất.

Ví dụ, kho hiển thị tổng 150 chiếc cùng mã hàng: chủ A có 100, chủ B có 50. Trong 100 của A, một lô có 60 chiếc và lô khác có 40 chiếc. Nhu cầu của A yêu cầu riêng lô thứ nhất. Không thể trả lời “còn 150” cho yêu cầu đó, cũng không thể lấy 100 của A làm mẫu số nếu lô thứ hai không được thay thế.

Cần lưu được cả **phạm vi tổng** lẫn **phần được chọn**. Nếu giữ 20 chiếc ở cấp kho nhưng chưa chỉ vị trí/lô, việc chọn cụ thể sau đó là làm rõ cùng một nghĩa vụ, không phải tạo thêm 20 chiếc giữ mới. Tài liệu [Microsoft về giữ tồn trong quản lý kho](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/reservations-in-warehouse-management) mô tả khả năng giữ ở các mức chi tiết khác nhau; quy trình của từng kho phải chốt khi nào cần gắn lô, vị trí hoặc đơn vị chứa.

### Lượng đang về không phải lượng đã có

Thông báo dự kiến nhập 40 chiếc tạo nguồn cung dự kiến. Nó có thể hỗ trợ hứa hẹn tương lai theo một chính sách riêng, nhưng chưa làm tăng tồn thực giữ hoặc lượng được phép lấy ngay. Nếu 30 chiếc được nhận và 10 còn thiếu, chỉ 30 có bằng chứng nhận được xét vào lượng trong kho.

Tương tự, 20 chiếc đã giao cho hãng và rời phạm vi kho có thể còn thuộc trách nhiệm dịch vụ của một bên hoặc còn quyền sở hữu thương mại theo hợp đồng. Điều đó không làm chúng tiếp tục nằm ở vị trí xuất của kho. Bài này quản lý nhận giữ vận hành, không dùng một mốc xuất để tự kết luận chuyển quyền sở hữu pháp lý.

## 3. Bốn lượng không phải bốn ngăn cộng thành tổng

Sai lầm dễ gặp là vẽ bốn ô “thực tế”, “khả dụng”, “đã giữ”, “cách ly” như bốn loại hàng tách rời. Thực tế, tồn thực giữ là phạm vi bao; đã giữ và bị chặn là hai chiều thông tin có thể giao nhau.

Một lượng đã dành cho đơn có thể bị phát hiện bất thường sau khi giữ. Kho vẫn cần biết đơn nào bị ảnh hưởng, nhưng không được cho xuất phần đang bị chặn. Có hai việc phải xử lý riêng:

1. Chặn đúng lượng và công đoạn để không cấp hàng không đủ điều kiện.
2. Rà soát nghĩa vụ giữ: chờ giải phóng, đổi nguồn theo thẩm quyền hoặc thông báo phần không thể thực hiện.

Không xóa liên kết với đơn chỉ để màn hình có vẻ hết tồn bị giữ, và không giải phóng chặn chỉ vì hàng đã có đơn chờ.

### Phân hoạch để kiểm đếm không trùng

Nếu tạm chỉ xét hai thuộc tính “có giữ còn hiệu lực” và “có chặn cấm cấp”, mỗi đơn vị lượng trong kho rơi vào một trong bốn nhóm sau:

| Có giữ? | Bị chặn? | Ý nghĩa | Có thể cấp cho nhu cầu mới? |
|---|---|---|---|
| Không | Không | Hàng phù hợp còn tự do trong phạm vi đang xét | Có, nếu qua các điều kiện bổ sung của nhu cầu |
| Có | Không | Hàng còn dành cho nhu cầu đã xác định | Không; phải giải phóng/đổi giữ hợp lệ trước |
| Không | Có | Hàng đang giữ tại kho nhưng chưa được cấp | Không |
| Có | Có | Nghĩa vụ cũ đang vướng chặn, cần xử lý nguồn hoặc căn cứ | Không |

Bốn nhóm trong **bảng giao nhau này** mới là một phân hoạch không trùng trong giả định đã nêu. Không lấy “đã giữ” cộng “bị chặn” để coi là hai nhóm độc lập.

Ví dụ tồn 100 chiếc, đã giữ 55, bị chặn 40, trong đó 15 vừa giữ vừa chặn. Phần bị loại khỏi phân bổ mới là `55 + 40 − 15 = 80`. Còn 20 chiếc, không phải năm chiếc.

Nếu còn một điều kiện loại trừ khác, chẳng hạn 8 trong 20 chiếc còn lại nằm ở vị trí không được lấy trong ca này, lượng đáp ứng ngay chỉ còn 12. Không được tự đưa mọi hạn chế mới thành một số cộng trừ độc lập vì chúng có thể trùng trên cùng phần hàng.

### Công thức có điều kiện

Trong một phạm vi thống nhất, đặt:

- `Q`: lượng thực giữ đã được xác nhận trong kho.
- `R`: phần trong Q có giữ còn hiệu lực cho nhu cầu khác.
- `B`: phần trong Q bị ít nhất một chặn có hiệu lực cấm cấp.
- `E`: phần trong Q không phù hợp với yêu cầu cụ thể vì các điều kiện còn lại.

Cách diễn đạt an toàn là **lấy phần Q còn lại sau khi loại hợp của R, B và E**, không trừ chồng các bản ghi.

Khi E bằng không và đã biết phần giao giữa R và B:

```text
Khả dụng mới = Q − lượng(R) − lượng(B) + lượng(R giao B)
```

Đây là công thức của mô hình minh họa, không phải yêu cầu ép mọi hệ thống dùng chung một cột. Nếu một hệ thống đã định nghĩa lượng “có thể giữ” sau khi loại chặn, trừ lượng chặn lần nữa sẽ sai. Nếu giữ được ghi ở cấp kho và cấp vị trí cho cùng nghĩa vụ, cộng hai cấp cũng sẽ trừ hai lần.

Tài liệu [Microsoft về trạng thái tồn](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-statuses) minh họa rằng hàng bị chặn vẫn có thể được tính trong tồn vật lý nhưng không được dùng cho một số giao dịch xuất. Quy tắc cụ thể trong bài là thiết kế giả định cần được đối chiếu với cấu hình của kho thực tế, không phải diễn giải lại toàn bộ sản phẩm đó.

## 4. Tồn đã giữ: dành quyền trên lượng hàng, không phải di chuyển hàng

Một hồ sơ giữ dùng được cần có:

| Thành phần | Cần ghi để giải thích điều gì? |
|---|---|
| Mã giữ và nhu cầu đích | Tránh hai bản gửi lại tạo hai nghĩa vụ giữ; truy được đơn/dòng hoặc lệnh xuất |
| Phạm vi nguồn | Chủ hàng, mã, đơn vị, kho và mức lô/vị trí/cá thể nếu đã chốt |
| Lượng ban đầu và còn mở | Một phần đã xuất hoặc đã hủy không tiếp tục chiếm nguồn như phần chưa xử lý |
| Mốc hiệu lực và kết thúc | Phân biệt đề nghị, được chấp nhận, hết hạn, giải phóng và đã sử dụng |
| Quy tắc sửa/giải phóng | Ai được sửa, lý do gì, công việc lấy/đóng đang mở phải được xử lý thế nào |
| Bằng chứng sử dụng | Nối việc giữ với lượng thực lấy/xuất, không suy từ trạng thái đơn tổng |

### Giữ sơ bộ và giữ trên hàng thực có

Có thể có lời hứa thương mại, giữ nguồn cung đang về, hoặc giữ mềm ở hệ thống nhận đơn trước khi kho chấp nhận. Những khái niệm này phải được đặt tên riêng và có cơ chế hết hạn/đối chiếu. Chúng không được tự tăng R trên lượng thực có rồi lại đồng thời trừ như một giữ khác khi kho xác nhận.

Ví dụ OMS đề nghị 20, kho chấp nhận 15 và 5 chờ nguồn. Kết quả phải trả đủ ba lượng `đề nghị 20 / đã giữ 15 / còn thiếu 5`. Không thể ghi “giữ thành công” cho toàn bộ 20 chỉ vì thông điệp đề nghị đã được nhận.

### Giữ, lấy, đóng gói và xuất là các mốc riêng

Trong chính sách minh họa của bài:

1. Giữ được chấp nhận làm giảm lượng còn dành cho nhu cầu mới.
2. Lấy từ kệ sang khu đóng chuyển vị trí của hàng nhưng chưa làm hàng rời Q.
3. Đóng thành kiện vẫn giữ quan hệ sản phẩm–kiện và nhu cầu đích; không trừ thêm lần hai.
4. Bàn giao thực tế được chấp nhận cho hãng và ra khỏi phạm vi kho mới giảm Q và đồng thời tiêu dùng phần giữ tương ứng.
5. Giao cho người nhận, thu COD và nộp tiền là các mốc tiếp theo của chuỗi dịch vụ.

Một kho khác có thể chốt một số mốc theo cách khác. Yêu cầu bắt buộc là lưu định nghĩa và đối chiếu được lượng qua từng mốc, không tùy ý đổi mốc giữa hai báo cáo.

### Hủy đơn không đồng nghĩa tự tăng khả dụng ngay

Nếu đơn hủy khi hàng còn nguyên trên kệ, có thể giải phóng giữ theo quyền và điều kiện đã chốt. Nếu hàng đã được lấy, phải dừng/thu hồi công việc và xác nhận vị trí, tình trạng, phần chưa xuất. Nếu hàng đã giao hãng, không dùng lệnh hủy để cộng hàng lại vào tồn kho; phải có luồng chặn, hoàn và nhận hoàn thực tế.

Giữ chỗ hết hạn cũng cần một kết quả được hệ thống chấp nhận. Khi chưa rõ nhân viên đã lấy hoặc đã bàn giao ngoại tuyến hay chưa, đưa phần lượng đó vào đối chiếu có chủ thể, không cấp lần hai chỉ vì đồng hồ giữ vừa hết.

## 5. Tồn cách ly: có hàng nhưng quyền dùng bị giới hạn

“Cách ly” trong bài là kiểm soát nghiệp vụ với hàng thông thường đang chờ quyết định, không phải hướng dẫn xử lý vật liệu nguy hiểm. Hàng chưa rõ hoặc có dấu hiệu không an toàn cần chuyển người chuyên trách theo quy trình của cơ sở.

Cần tách ba thông tin:

- **Vị trí vật lý:** hàng nằm ở đâu, ai nhận giữ.
- **Trạng thái/quyền công đoạn:** được kiểm, dịch chuyển, lấy cho đơn, xuất hay không.
- **Hồ sơ lý do:** vì sao chặn, người phải quyết định, bằng chứng và hạn xử lý.

Đặt hàng ở ô mang tên `Q-01` không tự chặn một lệnh lấy nếu hệ thống vẫn cho phép. Ngược lại, hàng bị chặn tại chỗ vẫn có thể nằm ở kệ thường trong khoảng chờ di chuyển có kiểm soát. Người vận hành phải nhìn được cả vị trí lẫn quyền.

### Nhiều lý do không làm tăng số hàng bị chặn

Mười chiếc vừa chờ xác minh nhãn lô vừa chờ kết quả kiểm ngoại quan vẫn là mười chiếc, không phải hai mươi. Nếu một lý do được đóng nhưng lý do khác còn hiệu lực cấm xuất, hàng chưa trở thành khả dụng.

Quyết định giải phóng cần chỉ rõ:

1. Phần mã hàng/lô/cá thể và lượng được kết luận.
2. Lý do nào đã được xử lý, lý do nào còn mở.
3. Công đoạn được phép tiếp tục và mốc có hiệu lực.
4. Người có quyền cùng hồ sơ kiểm hoặc xác minh.
5. Nghĩa vụ giữ và công việc đang bị ảnh hưởng.

Kết quả “kiểm đạt 15/25” không giải phóng cả 25. Chuyển hàng ra khỏi khu cách ly cũng không tự đóng lý do, giống như chuyển hàng vào khu ấy không tự xác định chúng hỏng.

### Bất thường kiểm đếm chưa phải điều chỉnh mất hàng

Sổ ghi 20, người kiểm đếm thấy 18 là một chênh lệch cần xác minh. Phải xem phạm vi vị trí, công việc đang di chuyển, mã thay và sự kiện chưa được chấp nhận. Nếu thực sự thiếu hai và được duyệt điều chỉnh, ghi điều chỉnh có căn cứ; nếu tìm ở khu đóng, ghi lại vị trí và liên kết công việc đúng, không tăng tổng Q thêm hai.

Đồng thời phải xử lý nguồn dành cho các đơn đang giữ trên phần thiếu. Không thể giảm Q rồi âm thầm để tổng giữ vẫn có vẻ được đáp ứng, cũng không lấy hàng chủ khác bù mà không có quyền.

## 6. Tính khả dụng theo quyết định, không theo một màu trạng thái

```mermaid
flowchart TD
    A["Xác định nhu cầu và mốc dữ liệu"] --> B["Chốt chủ hàng, mã, kho, lô và đơn vị"]
    B --> C["Đối chiếu lượng thực giữ có căn cứ"]
    C --> D["Loại lượng bị chặn đúng công đoạn"]
    D --> E["Đối chiếu giữ còn mở, không đếm trùng"]
    E --> F["Kiểm điều kiện phù hợp và vị trí có thể lấy"]
    F --> G{"Đủ lượng cho yêu cầu mới?"}
    G -->|Có| H["Chấp nhận giữ trong đúng phạm vi"]
    G -->|Không| I["Trả phần đã đáp ứng và phần thiếu có chủ thể"]
    H --> J["Lấy, đóng và bàn giao theo bằng chứng"]
    J --> K["Cập nhật lượng tồn và tiêu dùng giữ đúng mốc"]
    I --> L["Đổi nguồn hoặc chờ giải quyết được phê duyệt"]
    L --> B
    K --> M["Theo dõi kiện, POD và COD riêng"]
```

Khả dụng để **dành nguồn** khác với khả năng **hoàn tất lấy hàng ngay** và khả năng **giao đúng hẹn**. Một vị trí có thể chứa hàng đạt và chưa giữ nhưng đang không thể tiếp cận do công việc hợp lệ khác. Một kho khác có nguồn nhưng phải chuyển chặng mới tới được. Báo cáo nên nói “còn 20 đủ điều kiện cấp mới tại kho A, nhưng chưa có kế hoạch lấy hợp lệ trong ca” thay vì dùng “còn hàng” để ngầm hứa đúng hạn.

Khi nhiều đơn cùng yêu cầu phần lượng cuối, mỗi lần chấp nhận phải xét kết quả mới nhất của những chấp nhận trước đó. Hai báo giá cùng nhìn 20 không tạo ra 40. Mô tả nghiệp vụ cần một tiêu chí quan sát được: tổng lượng mới đã chấp nhận không vượt phần nguồn còn được phép dùng, và yêu cầu chưa đủ phải nhận kết quả thiếu/đợi rõ ràng.

## 7. Ví dụ hoàn chỉnh: một trăm chiếc, giữ chồng với hàng bị chặn

### 7.1. Dữ kiện và chính sách đã chốt

Kho `WH-HN` lưu cốc nhựa thông thường của chủ hàng `CH-A`, mã `CP-01`, lô `L10`, đơn vị **chiếc**. Lượng được kiểm nhận đúng là 100; không có hàng chủ khác, hàng đang về hoặc hàng chuyển tiếp trong mẫu số này. Quyền và tình trạng hàng được quản lý theo từng phần lượng có nhận diện trong hồ sơ.

Lúc 08:00, 100 chiếc được nhận và đủ điều kiện cấp theo kết quả ban đầu. Lúc 08:10, kho chấp nhận ba hồ sơ giữ. Lúc 08:20, phát hiện căn cứ mới và chặn 40 chiếc; các giữ cũ vẫn được liên kết để biết đơn bị ảnh hưởng nhưng phần bị chặn không được xuất.

Tại mốc dữ liệu 08:30:

| Nhóm hàng thực giữ | Q | Giữ còn hiệu lực | Chặn cấm xuất | Vừa giữ vừa chặn | Khả dụng mới |
|---|---:|---|---:|---:|---:|
| Kệ `A-01` | 60 | DH1: 30; DH2: 10 | 0 | 0 | 20 |
| Khu `Q-01` | 25 | DH2: 10 | 25 | 10 | 0 |
| Khu kiểm `RC-01` | 15 | DH3: 5 | 15 | 5 | 0 |
| **Tổng** | **100** | **55** | **40** | **15** | **20** |

Trong 25 ở Q-01, 10 của DH2 còn đồng thời vướng hai lý do cấm xuất: ngoại quan chưa kết luận và thông tin lô đang được xác minh. Các dòng lý do không được cộng thành thêm hàng. Mã vị trí không phải căn cứ duy nhất; hồ sơ chặn mới chỉ rõ phạm vi nào chưa được phép xuất.

Đơn DH2 có nhu cầu 20, nhưng tại 08:30 chỉ 10 đã giữ trên hàng không bị chặn. Đơn DH3 có năm đã giữ, cả năm chưa đủ điều kiện xuất. Không báo hai đơn “đủ hàng sẵn sàng” chỉ vì tổng giữ khớp nhu cầu.

### 7.2. Nhật ký quyết định và biến động lượng

| Mốc | Sự việc có căn cứ | Tác động cần ghi | Điều không được ghi |
|---|---|---|---|
| 09:30 | Phê duyệt giải phóng 15 chưa giữ ở Q-01 và 10 ở RC-01, trong đó có năm của DH3 | Tổng chặn còn 15; giữ vẫn 55; phần giao giữa giữ/chặn còn 10; khả dụng tăng lên 40 | Giảm Q vì hàng chuyển khỏi khu kiểm, hoặc xóa giữ DH3 |
| 10:00 | DH1 được duyệt hủy 10 trong 30; lượng này còn ở kệ, chưa lấy | Giữ DH1 còn 20, tổng giữ 45; khả dụng 50 | Cộng Q thêm 10 như một lần nhập mới |
| 10:10 | DH4 đề nghị 25; kho chấp nhận giữ đúng 25 từ phần tự do phù hợp | Tổng giữ 70; khả dụng còn 25 | Chấp nhận thêm toàn bộ một yêu cầu 30 khác dựa vào ảnh chụp trước giữ |
| 10:20 | DH2 đổi nguồn của 10 đang bị chặn sang 10 tự do đạt, có phê duyệt và liên kết giữ cũ–mới | Tổng giữ vẫn 70; phần giao giữ/chặn về 0; khả dụng còn 15 | Vừa giữ nguồn mới vừa để nguồn cũ chiếm thêm 10; hoặc tự giải phóng chặn |
| 10:30 | Lấy 20 của DH1 và 10 của DH2 sang khu đóng gói | Q vẫn 100; giữ còn 70, trong đó 30 ở công việc lấy/đóng; khả dụng vẫn 15 | Trừ Q theo lấy rồi trừ lần nữa theo bàn giao |
| 10:40 | Hai bên xác nhận bàn giao 30 chiếc đã đóng thành K1/K2; hàng rời phạm vi kho | Q còn 70; tiêu dùng 30 giữ tương ứng, R còn 40; B còn 15; khả dụng vẫn 15 | Chỉ giảm Q mà không cập nhật giữ, hoặc giữ Q cũ cho đến khi khách nhận |

Giải phóng lúc 09:30 chỉ áp dụng 25 chiếc có kết luận đạt: Q-01 còn 10 bị chặn và RC-01 còn năm bị chặn. Cả 15 này vẫn do kho giữ. Tại 10:20, sau khi chuyển nguồn của DH2, chúng không còn giữ cho đơn nào nhưng chưa vì thế được cấp mới.

Tổng sau từng bước:

| Mốc đã chấp nhận | Q | R | B | R giao B | Khả dụng mới theo giả định |
|---|---:|---:|---:|---:|---:|
| 08:30 | 100 | 55 | 40 | 15 | 20 |
| 09:30 | 100 | 55 | 15 | 10 | 40 |
| 10:00 | 100 | 45 | 15 | 10 | 50 |
| 10:10 | 100 | 70 | 15 | 10 | 25 |
| 10:20 và 10:30 | 100 | 70 | 15 | 0 | 15 |
| 10:40 | 70 | 40 | 15 | 0 | 15 |

Không cộng các hàng theo thời gian thành tổng tồn hoặc tổng giữ; đây là các ảnh chụp liên tiếp của cùng lượng hàng.

### 7.3. Sản phẩm đầu ra: phiếu nguồn cấp và phần chưa giải quyết

Tại 10:40, người phân tích cần có một phiếu kết quả đủ để đối chiếu:

| Phạm vi | Kết quả hàng/giữ | Việc tiếp theo |
|---|---|---|
| DH1 | Nhu cầu sau hủy là 20; 20 đã xuất theo K1, giữ còn 0 | Theo dõi giao K1, không tiếp tục chiếm tồn kho |
| DH2 | Nhu cầu 20; 10 đã xuất K2, 10 đạt còn giữ trong kho | Tổ chức phần xuất còn lại theo công việc hợp lệ |
| DH3 | Năm đạt còn giữ, chưa xuất | Lập công việc lấy khi đủ các điều kiện đơn |
| DH4 | 25 đạt còn giữ, chưa xuất | Không cấp cho đơn khác nếu chưa giải phóng hợp lệ |
| Phần tự do | 15 chiếc đạt, chưa giữ | Có thể xét nhu cầu mới trong cùng phạm vi |
| Phần bị chặn | 15 chiếc, chưa được phép cấp | Giữ chủ hồ sơ xử lý, không xóa vì các đơn cũ đã đổi nguồn |

Đối chiếu bắt buộc:

```text
100 ban đầu = 30 đã xuất + 70 còn thực giữ
70 còn thực giữ = 40 đạt đã giữ + 15 đạt tự do + 15 bị chặn chưa giữ
40 giữ còn mở = DH2 10 + DH3 5 + DH4 25
```

Một lệnh đề nghị giữ mới 18 tại 10:41 không được nhận đủ: theo chính sách cho phép nhận một phần của ví dụ, kho chỉ chấp nhận 15 và trả thiếu 3. Nếu khách yêu cầu đủ một lần hoặc đơn không cho tách, trả chưa đủ nguồn cho toàn bộ yêu cầu; không tự ý đổi chính sách.

**Vì sao chọn thiết kế này?**

1. Phân nhóm theo đúng phần lượng giúp nhìn được 15 vừa giữ vừa chặn, tránh trừ hai lần.
2. Hồ sơ giữ liên kết nhu cầu và phần xuất giúp hủy một phần hoặc đổi nguồn mà không tạo tồn giả.
3. Quyết định chặn tồn tại độc lập với nghĩa vụ đơn, nên đổi nguồn không che mất việc kiểm hàng chưa xong.
4. Mốc nhận giữ ra khỏi kho được chốt bằng bàn giao, không bằng việc in nhãn hoặc dự kiến xe đến.

### 7.4. Nối tồn kho với kiện, lần giao và COD mà không trộn sổ

K1 chứa 20 chiếc của DH1, K2 chứa 10 chiếc đã xuất của DH2; cùng được chở trong chuyến ra kho. Trong ví dụ, K1 thuộc vận đơn VD1, K2 thuộc VD2. Đơn DH2 chưa được thực hiện đủ dù K2 đã rời kho, vì 10 còn giữ chưa xuất.

Chính sách COD giả định phân bổ 200.000 đồng cho K1 và 100.000 đồng cho K2, chưa gồm phần DH2 chưa xuất. Phí vận chuyển được thanh toán riêng. K1 giao thành công trong lần LG1, có POD1 đúng phạm vi và thu 200.000. K2 giao không thành công trong LG2, không thu; lần LG3 sau đó giao thành công, có POD2 và thu 100.000.

Nhân viên đồng bộ lại sự kiện thu của LG1; bảng kê thô có các dòng 200.000, 200.000 lặp cùng khoản thu, và 100.000. Kết quả đúng:

- Dòng thô cộng ra 500.000 nhưng **thực thu được chấp nhận là 300.000 đồng** sau loại bản gửi lại của cùng khoản thu.
- Nếu quỹ xác nhận nhận 290.000, có chênh thiếu nộp **10.000 đồng** cần hồ sơ riêng.
- Không sửa thực thu thành 290.000, không thêm hàng vào kho, không làm K1/K2 quay lại chưa giao để ép tiền khớp.
- K2 chưa giao ở LG2 không tự nhập lại Q: khi ấy hàng còn ở người giao, chưa có bàn giao nhận hoàn vào WH-HN.
- Q tại kho sau xuất vẫn 70 trong chuỗi này nếu chưa có một lần nhận hoặc xuất hợp lệ khác.

Nhánh độc lập: nếu sau LG2, K2 được duyệt hoàn thay vì giao LG3, chỉ khi WH-HN thực nhận đúng 10 chiếc của K2 mới xem xét tăng lượng trong kho. Hàng hoàn được chặn chờ kiểm theo chính sách, chưa khả dụng ngay; không ghi đồng thời cả giao thành công LG3 và nhận hoàn cho cùng nhánh nếu dữ kiện không cho phép.

## 8. Nhật ký quét và báo cáo phải giữ được thứ tự nghiệp vụ

Một sự kiện cần cho biết mã duy nhất của sự việc, đối tượng và phần lượng, công đoạn, thời điểm xảy ra, thời điểm tiếp nhận, người/thiết bị, bằng chứng và quyết định chấp nhận. Không cần mọi lượt quét đều trực tiếp làm biến động tồn.

Tài liệu [GS1 EPCIS ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent) phân biệt dữ liệu thời điểm sự kiện với thời điểm được kho sự kiện ghi nhận. Trong bài, thêm mốc chấp nhận nghiệp vụ để giải thích vì sao một báo cáo tại mốc dữ liệu cũ chưa dùng được bằng chứng đến sau. Đó là yêu cầu thiết kế của tình huống, không tuyên bố EPCIS tự quyết định lượng khả dụng hoặc kế toán tồn.

| Tình huống | Quy tắc nghiệp vụ cần chốt |
|---|---|
| Gửi lại cùng xác nhận xuất 30 chiếc sau khi thiết bị nối mạng | Đối chiếu đúng mã sự việc và phạm vi; không giảm Q lần hai hoặc tiêu dùng giữ lần hai |
| Bản quét lấy lúc 10:30 đến sau xác nhận xuất lúc 10:40 | Bổ sung lịch sử và đối chiếu công việc; không đưa 30 trở lại khu đóng như vị trí hiện tại |
| Hai bản ghi cùng mã nhưng khác lượng | Mở xung đột, bảo toàn nguồn và căn cứ đã chấp nhận; không tự coi giống mã là hợp lệ hoặc lấy bản đến sau |
| Hết hạn giữ khi thiết bị đã thực hiện lấy ngoại tuyến | Chưa cấp lại phần còn tranh chấp; xác minh thực trạng và chỉ dẫn theo quyền trước khi giải phóng |
| Bản giải phóng một lý do chặn tải lên sau quyết định thêm lý do khác | Đóng đúng lý do/phạm vi, không xóa mọi chặn hoặc cập nhật thành khả dụng toàn bộ |
| Kiểm đếm thấy hàng ở vị trí khác với sổ | Tách sai vị trí khỏi sai tổng lượng; đối chiếu di chuyển rồi mới đề nghị điều chỉnh |

Ví dụ, bàn giao ra thực hiện 10:40 nhưng hồ sơ chỉ được nhận 11:00 và chấp nhận 11:05. Báo cáo “đã biết và chấp nhận tại 10:50” chưa được lặng lẽ sửa thành kết quả như 11:05. Có thể phát hành báo cáo hồi cứu theo sự việc đã xác minh, nhưng phải ghi mốc dữ liệu và lần hiệu chỉnh để người dùng không hiểu đây là điều hệ thống đã biết từ trước.

Lưu cả lịch sử giữ, chặn và biến động tồn. Một lần sửa sai cần tham chiếu căn cứ cũ, lý do và người duyệt, cùng các đơn/công việc/báo cáo bị ảnh hưởng. Không chỉnh trực tiếp bốn số tổng rồi bỏ mất đường đi của hàng.

## 9. Quy tắc nghiệm thu cho các lượng tồn

| Mã | Dữ kiện thử | Kết quả đạt cần quan sát |
|---|---|---|
| TK-01 | Cùng mã hàng có ở hai chủ hàng | Tra nhu cầu CH-A không cấp hàng CH-B hoặc trộn hai lượng vào khả dụng của A |
| TK-02 | Có 100 thực giữ, R = 55, B = 40, phần giao = 15 | Trả tự do 20 trong giả định không có hạn chế khác; thể hiện riêng giữ bị chặn 15 |
| TK-03 | Hai hồ sơ chặn phủ cùng 10 chiếc | Tổng bị chặn tính hợp 10, không thành 20; bỏ một lý do chưa giải phóng nếu lý do khác còn |
| TK-04 | Đề nghị giữ mới 30 khi chỉ còn 20 | Không có hai chấp nhận khiến tổng vượt nguồn; trả đúng phần thiếu theo chính sách nhận tách |
| TK-05 | Chuyển chi tiết giữ từ cấp kho xuống vị trí cho cùng nghĩa vụ | Không làm tổng giữ tăng gấp đôi |
| TK-06 | Giải phóng 15/25 có người duyệt | Chỉ lượng 15 và công đoạn được phép thay đổi; phần 10 còn chặn giữ nguyên |
| TK-07 | Lấy hàng sang khu đóng nhưng chưa xuất | Tổng thực giữ không giảm; vị trí và phần lượng trong công việc đổi đúng |
| TK-08 | Bàn giao 30 ra khỏi phạm vi kho | Q giảm 30 và giữ tiêu dùng đúng 30 theo đơn/dòng, giữ còn mở không bị xóa toàn bộ |
| TK-09 | Đồng bộ lại cùng xác nhận xuất | Tổng Q/R không thay đổi lần hai; bản nhận lại có dấu vết |
| TK-10 | Hủy khi hàng đã ở người giao | Không tăng tồn kho trước nhận hoàn; giữ chuỗi dịch vụ theo kiện và bằng chứng |
| TK-11 | Kiểm đếm lệch tại một vị trí nhưng tìm thấy ở khu đóng | Sửa căn cứ vị trí/công việc; không tạo nhập mới cho hàng đã nằm trong Q |
| TK-12 | POD hợp lệ và khoản nộp thiếu 10.000 | Kết quả hàng và tồn kho không bị sửa để khớp tiền; hồ sơ chênh COD còn chủ xử lý |

Mỗi quy tắc phải được áp dụng tại cùng phạm vi và mốc dữ liệu. Nếu giao diện chỉ hiển thị một số “còn hàng”, người nghiệm thu cần yêu cầu đường mở xuống chi tiết để thấy phần chặn, phần giữ và hồ sơ căn cứ, không chấp nhận số tổng không giải thích được.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Gọi mọi hàng có mặt là khả dụng | Nhận thêm đơn trên hàng đã giữ hoặc chưa được cấp | Tách Q, giữ, chặn và điều kiện phù hợp; trả lượng đáp ứng cùng phần thiếu |
| Trừ R và B mà không xét phần giao | Giảm khả dụng giả, thiếu hàng dù còn nguồn đủ điều kiện | Tính trên phần lượng không trùng, hoặc dùng phân hoạch bốn nhóm có căn cứ |
| Cộng số giữ cấp kho với giữ chi tiết vị trí | Cùng một nghĩa vụ bị tính hai lần | Giữ một quan hệ phân rã và đối chiếu tổng; chi tiết hóa không tạo nghĩa vụ mới |
| Chuyển hàng vào khu cách ly nhưng không chặn công việc xuất | Vẫn lấy nhầm hoặc xuất hàng đang chờ quyết định | Ghi quyền công đoạn trên đúng phạm vi, xử lý nhiệm vụ mở và xác nhận áp dụng |
| Xóa giữ khi phát hiện hàng bị chặn | Không biết đơn nào thiếu nguồn hoặc bị trễ | Giữ liên kết ảnh hưởng và trạng thái chưa đáp ứng; đổi nguồn/giải phóng theo quyết định |
| Trừ tồn khi lấy, rồi trừ lần nữa khi giao hãng | Sổ âm hoặc báo thiếu giả; không khớp lượng thực giữ | Chốt mốc giảm Q và sơ đồ chuyển vị trí; tiêu dùng giữ cùng phạm vi xuất |
| Hủy đơn hoặc giao thất bại thì cộng hàng ngay về kho | Có nguồn giả dù kiện còn trên xe người giao | Chỉ ghi nhận nhập lại sau bàn giao hoàn, kiểm nhận và phân loại điều kiện cấp |
| Sửa tồn hoặc POD để cân bảng kê tiền | Mất lịch sử hàng thật, che chênh tiền và có thể thu/đếm trùng | Giữ sổ lượng hàng riêng; đối chiếu khoản thu–nộp theo chứng từ và hồ sơ chênh |

## Bài thực hành

Các bài sau là tình huống độc lập; không cộng các số này vào ví dụ 100 chiếc ở trên.

### Bài 1 — Nhìn phần giao giữa giữ và chặn

Một kho giữ 80 chiếc của cùng chủ hàng/mã/lô/đơn vị. Trong đó 35 đã giữ cho các đơn còn hiệu lực, 20 đang bị chặn cấm cấp; tám trong 20 cũng nằm trong 35 đã giữ. Không có hạn chế khác. Hãy lập bốn nhóm không trùng, tính lượng khả dụng mới và nêu dữ liệu bổ sung cần có để xác định đơn nào bị ảnh hưởng và lượng của mỗi đơn có thể xuất.

### Bài 2 — Hết một lý do chưa hết mọi chặn

Có 24 chiếc thực giữ, chưa giữ cho đơn nào. Mười chiếc thuộc nhóm A bị chặn vì cả ngoại quan và thông tin lô; sáu chiếc nhóm B chỉ chờ kiểm; tám chiếc nhóm C đạt. Sau đó người có quyền đóng lý do ngoại quan của A và giải phóng toàn bộ B; thông tin lô của A chưa giải quyết. Hãy lập bảng trước/sau của lượng thực giữ, lượng bị chặn và khả dụng, đồng thời viết kết quả được trả cho một yêu cầu mới 18 chiếc theo chính sách cho phép nhận tách.

### Bài 3 — Lấy ngoại tuyến và bản quét đến muộn

Lúc 14:00, Q=50, trong đó 20 đã giữ cho DH7, năm khác bị chặn và không giao với phần giữ; 25 còn tự do. Nhân viên lấy 20 sang khu đóng lúc 14:10 khi mất mạng. Hai bên xác nhận xuất đủ 20 lúc 14:30, máy chủ nhận hồ sơ 14:40 và chấp nhận 14:45; quét lấy 14:10 đến máy chủ 14:50. Một bản gửi lại xác nhận xuất đến 14:55. Không có nhận/xuất khác. Hãy trình bày lượng hàng thực giữ sau sự việc 14:30, báo cáo dựa trên dữ liệu đã chấp nhận tại 14:35 và 14:46, rồi kết quả sau 14:55. Chính sách chỉ giảm Q tại bàn giao ra, tiêu dùng giữ cùng lúc.

### Bài 4 — Đổi nguồn sau khi xuất ngoại tuyến và đóng một lý do chặn

Bài độc lập tại một kho của cùng chủ/mã/lô, đơn vị chiếc. Lúc 15:00 có Q=60, R=25 và B=18; phần giao R với B là sáu. R gồm DH8 giữ 15 chiếc đạt và DH9 giữ 10 chiếc, trong đó sáu bị chặn, bốn đạt. B gồm sáu của DH9 đang vướng **hai lý do độc lập** và 12 chưa giữ. Không có điều kiện loại trừ khác. Chỉ bàn giao ra khỏi kho mới giảm Q, đồng thời tiêu dùng giữ; không tự giải phóng giữ khi mất kết nối.

- 15:05: nhân viên lấy 15 của DH8 sang khu đóng khi ngoại tuyến; 15:12 bàn giao đủ 15 cho hãng, có chứng từ X8. Máy chủ chỉ tiếp nhận X8 lúc 15:24 và người có quyền chấp nhận lúc 15:25. Cùng chứng từ được gửi lại lúc 15:27.
- 15:10: kho chấp nhận kết quả giải phóng tám trong 12 chiếc bị chặn chưa giữ. Sáu của DH9 và bốn chưa giữ còn bị chặn.
- 15:15: DH10 đề nghị giữ 30; kho chấp nhận đúng 30 từ phần tự do theo dữ liệu đã chấp nhận lúc ấy. DH10 chưa có công việc lấy.
- 15:20: chấp nhận kết quả đóng một lý do của sáu chiếc DH9; lý do còn lại vẫn cấm cấp. Không có kết luận giải phóng bốn chiếc bị chặn chưa giữ.
- 15:30: DH10 được duyệt hủy năm trong 30 còn ở kệ, không có thực hiện ngoại tuyến; năm này được giải phóng giữ ngay theo chính sách.
- 15:35: người có quyền đổi nguồn cho sáu chiếc DH9 sang sáu chiếc tự do đạt; hồ sơ giữ cũ–mới nối được và nguồn cũ không còn chiếm giữ. Việc này không đóng lý do chặn còn lại.

Yêu cầu: (a) lập bảng Q/R/B/phần giao/khả dụng theo dữ liệu đã chấp nhận tại 15:00, 15:10, 15:15, 15:20, 15:25, 15:30 và 15:35; (b) giải thích kết quả thực giữ hồi cứu sau 15:12 khác báo cáo tại 15:15 thế nào; (c) nêu hai tiêu chí kiểm bản gửi lại X8 và đổi nguồn. Sau đó giả sử kiện chứa 15 chiếc DH8 giao thành công với POD8, thu 150.000 đồng và quỹ chỉ nhận 145.000 đồng: xác định hồ sơ còn mở và có được sửa Q hay không. Không có nhận/xuất khác hoặc hàng hoàn trong bài.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Bốn nhóm không trùng:** hai nhóm chỉ giữ và chỉ chặn lần lượt là 27 và 12; nhóm vừa giữ vừa chặn là tám; còn tự do 33. Tổng bốn nhóm phải về 80. Biết tổng giữ 35 chưa đủ xác định đơn nào bị ảnh hưởng nếu không có liên kết từng phần lượng. Cần danh tính nhu cầu/giữ, lượng còn hiệu lực, phần lượng đang bị từng lý do chặn và quan hệ với công việc lấy/xuất. Khi có dữ liệu này mới xác định 27 chiếc chỉ giữ nằm ở đơn nào và tám vừa giữ vừa chặn đang làm thiếu nguồn của đơn nào; tổng 33 chỉ trả lời khả dụng cấp mới trong giả định, không thay cho đánh giá từng đơn.

   | Nhóm | Lượng |
   |---|---:|
   | Chỉ giữ | 27 |
   | Chỉ chặn | 12 |
   | Vừa giữ vừa chặn | 8 |
   | Chưa giữ, không chặn | 33 |
   | Tổng thực giữ | 80 |

2. **Bài 2 — Hợp các lý do trên cùng phần hàng:** trước có 16 chặn, tám tự do. Sau chỉ còn 10 chặn, 14 tự do; Q không đổi 24. Có thể chấp nhận giữ 14 và trả thiếu 4 nếu mọi điều kiện khác đạt, không cấp 18 dựa vào việc một hồ sơ của A vừa được đóng. Đóng lý do ngoại quan của A không giải phóng 10 chiếc vì thông tin lô vẫn chặn. Sau khi giữ 14 cho yêu cầu mới, R=14, B=10, phần giao bằng không và khả dụng còn 0; bốn thiếu là nhu cầu chưa đáp ứng, không phải lượng mất. Bảng dưới là trước và sau giải phóng, **chưa** chấp nhận giữ mới.

   | Mốc | Q | B | R | Khả dụng |
   |---|---:|---:|---:|---:|
   | Ban đầu | 24 | 16 | 0 | 8 |
   | Sau quyết định giải phóng | 24 | 10 | 0 | 14 |

3. **Bài 3 — Sự việc và dữ liệu đã chấp nhận:** theo sự việc đã xác minh, sau xuất Q = 30, giữ 0, chặn 5, tự do 25. Báo cáo mốc dữ liệu 14:35 chưa được dùng hồ sơ chưa tới; cần nêu đang thiếu xác nhận, không tùy tiện hồi tố. Tại 14:46 đã chấp nhận xuất thì dùng 30/0/5/25. Quét lấy muộn và bản gửi lại không đưa hàng về khu đóng hoặc giảm tồn lần hai. Tại 14:35, nếu không có bằng chứng mới nào được chấp nhận ngoài dữ kiện đề bài, sổ vẫn thể hiện Q=50/R=20/B=5/khả dụng=25 kèm cảnh báo chờ kết quả công việc. Không gọi Q=50 là kết quả kiểm đếm mới tại hiện trường. Báo cáo hồi cứu sau 14:45 có thể trình bày Q=30 theo mốc xảy ra 14:30 nhưng phải nêu lần phát hành và mốc biết dữ liệu. Cả 14:46 lẫn sau 14:55 đều là 30/0/5/25; chỉ có một bàn giao, nên bản gửi lại không tạo biến động lần hai.

4. **Bài 4 — Cùng một phần lượng, ba lớp lịch sử:** bảng theo dữ liệu đã chấp nhận như sau. Lấy sang khu đóng 15:05 chưa làm giảm Q; tại 15:15, 25 chiếc giữ cũ vẫn bị loại khỏi nguồn cấp mới, vì thế DH10 không được cấp trên hàng DH8 đã lấy.

   | Mốc dữ liệu | Q | R | B | R giao B | Khả dụng mới |
   |---|---:|---:|---:|---:|---:|
   | 15:00 | 60 | 25 | 18 | 6 | 23 |
   | 15:10 | 60 | 25 | 10 | 6 | 31 |
   | 15:15 | 60 | 55 | 10 | 6 | 1 |
   | 15:20 | 60 | 55 | 10 | 6 | 1 |
   | 15:25 | 45 | 40 | 10 | 6 | 1 |
   | 15:30 | 45 | 35 | 10 | 6 | 6 |
   | 15:35 | 45 | 35 | 10 | 0 | 0 |

   Sau khi X8 được xác minh, thực giữ hồi cứu ngay sau bàn giao 15:12 là 45; với các quyết định đã xảy ra đến lúc ấy, R còn 10, B=10, phần giao=6 và tự do=31. Đây không phải điều hệ thống đã chấp nhận tại 15:15. Ở 15:35, giữ còn mở là DH9 10 + DH10 25 =35; 10 bị chặn chưa giữ, nên 45=35+10 và không còn tự do. Đổi nguồn dùng hết sáu tự do vừa được giải phóng, không tạo thêm sáu giữ hay bỏ chặn nguồn cũ.

   Hai tiêu chí nghiệm thu: gửi lại X8 lúc 15:27 giữ nguyên Q=45/R=40, không thành Q=30/R=25; chấp nhận đổi nguồn sáu giữ của DH9 giữ nguyên R=35, phần giao về 0, B vẫn 10 và truy được nguồn cũ–mới. Khi có POD8 và thu 150.000 nhưng quỹ nhận 145.000, mở chênh nộp 5.000 theo khoản thu/bảng kê và người xử lý tiền. Q vẫn 45 nếu không có bàn giao nhận/xuất khác; không dùng thiếu tiền làm một lần nhập kho hoặc đảo kết quả giao.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể cộng tồn thực tế, đã giữ, cách ly và khả dụng thành một tổng hàng?
2. Nếu hai hồ sơ chặn cùng phủ tám chiếc, đóng một hồ sơ có tự làm tám chiếc khả dụng không?
3. Giữ 12 ở cấp kho rồi chọn đủ 12 theo vị trí có làm lượng giữ thành 24 không? Cần căn cứ nào để trả lời?
4. Một yêu cầu hủy đến khi hàng đang ở người giao làm thay đổi Q của kho ngay hay không?
5. Khi nào dùng công thức Q−R−B+phần giao là đủ, và điều gì xảy ra nếu có thêm hạn chế vị trí trên phần tự do?
6. Vì sao POD hợp lệ và quỹ thiếu tiền không phải lý do sửa số tồn hoặc tạo nhận hoàn?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Không phải bốn ngăn rời:** Q là phạm vi bao; R và B có thể giao nhau, còn khả dụng là phần còn được dùng cho mục đích cụ thể. Cộng chúng sẽ đếm cùng sản phẩm nhiều lần; chỉ cộng các nhóm đã phân hoạch không trùng trong cùng phạm vi.
2. **Chưa tự khả dụng:** cần kiểm lý do còn hiệu lực trên tám chiếc và công đoạn bị cấm. Nếu hồ sơ còn lại vẫn chặn xuất thì lượng bị chặn vẫn là tám; đóng một hồ sơ chỉ đổi căn cứ, không tạo thêm hàng hay quyền dùng.
3. **Không nếu là chi tiết của cùng nghĩa vụ:** phải nối mã giữ, nhu cầu đích, phần lượng cấp kho và các chi tiết vị trí. Tổng chi tiết 12 mô tả cùng 12 đã giữ; chỉ một nghĩa vụ mới được chấp thuận cho phần hàng khác mới có thể tăng R theo nguồn còn đủ.
4. **Không tăng Q trước nhận hoàn:** kho phải xác minh hàng đã xuất hay chưa và xử lý chặn/giao lại/hoàn theo thẩm quyền. Hàng còn trên xe không nằm trong nhận giữ kho; chỉ nhận hoàn thực tế, đúng phạm vi và căn cứ mới tạo lần tăng Q theo chính sách.
5. **Chỉ đủ trong giả định cùng phạm vi, không có loại trừ khác:** R và B phải là các phần của Q và phần giao đã biết đúng. Nếu một số hàng tự do không thể lấy tại ca đang xét, phải loại hợp của hạn chế đó với R/B, không cứ trừ một số vị trí rồi đếm trùng; nêu rõ khả dụng dành nguồn khác sẵn sàng lấy ngay.
6. **Tiền và hàng là hai chuỗi bằng chứng:** POD xác nhận kết quả giao của kiện/lần cụ thể; chênh quỹ cần đối chiếu thu–nộp. Không có căn cứ hàng quay lại kho thì không được tăng Q; sửa tồn để cân tiền vừa tạo nguồn giả vừa che hồ sơ thiếu nộp.

</details>

## Checklist nghiệm thu

- [ ] Mọi số Q/R/B/khả dụng gắn cùng chủ, mã, đơn vị, phạm vi kho/lô và mốc dữ liệu đủ cho quyết định.
- [ ] Tách số kiểm đếm ngoài hiện trường khỏi số sổ dựa trên hồ sơ đã chấp nhận, không dùng qua lại tùy ý.
- [ ] Có bốn nhóm giao nhau đối chiếu về Q; cùng phần lượng không bị cộng/trừ hai lần.
- [ ] Nhiều lý do chặn tính hợp theo lượng; giải phóng một phần không xóa lý do hoặc lượng còn mở.
- [ ] Hồ sơ giữ liên kết nhu cầu, chi tiết nguồn và phần còn hiệu lực; chi tiết hóa không nhân đôi nghĩa vụ.
- [ ] Lấy/đóng chỉ đổi vị trí theo chính sách; bàn giao ra giảm Q và tiêu dùng đúng phần giữ một lần.
- [ ] Hủy, hết hạn hoặc đổi nguồn đối chiếu công việc ngoại tuyến và có quyết định, không tự cấp lại phần tranh chấp.
- [ ] Bản tin xuất trùng hoặc lấy đến muộn không giảm tồn lần hai hay đưa hàng về vị trí cũ.
- [ ] Báo cáo theo mốc biết dữ liệu và bản hồi cứu ghi rõ căn cứ/lần hiệu chỉnh, không âm thầm thay lịch sử.
- [ ] POD, COD và nhận hoàn có phạm vi, chứng từ và người xử lý riêng; thiếu nộp không sửa Q hoặc bằng chứng giao.

## 10. Ghi nhớ khi đọc một màn hình tồn

Đừng hỏi “còn bao nhiêu” trước khi hỏi **còn cái gì, của ai, ở đâu, cho công đoạn nào và tại mốc dữ liệu nào**. Sau đó tách ba lớp: hàng kho thực giữ, nghĩa vụ đã dành và các điều kiện đang cấm dùng. Khả dụng là kết quả của một quyết định trên các lớp ấy, không phải chứng minh rằng mọi đơn đều có thể giao ngay.

Khi hàng ra khỏi kho, nối phần lượng với kiện và lần bàn giao. Khi giao một phần hoặc có COD không khớp, giữ riêng bằng chứng giao, thực thu và nộp tiền. Một số tồn chỉ đáng tin khi có thể lần ngược đến các hồ sơ tạo ra nó, không phải vì bốn cột tổng trông có vẻ cân nhau.

## Tài liệu tham khảo

1. [Microsoft Learn — Inventory on-hand list](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-on-hand-list): tra cách phạm vi bộ lọc và chiều hiển thị ảnh hưởng kết quả tồn; dùng để đặt câu hỏi về phạm vi, không áp đặt công thức của một hệ thống lên mọi kho.
2. [Microsoft Learn — Inventory statuses](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-statuses): tra phân biệt tồn vật lý và khả năng dùng cho giao dịch khi có trạng thái chặn; đối chiếu trạng thái với quyền công đoạn của giải pháp đang phân tích.
3. [Microsoft Learn — Reservations in Warehouse management](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/reservations-in-warehouse-management): tra mức chi tiết của việc giữ và quan hệ các chiều kho; hỗ trợ kiểm soát không cộng trùng một nghĩa vụ ở nhiều cấp.
4. [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra trường thông tin sự kiện, đối tượng và thời gian để thiết kế dấu vết nhận/di chuyển/xuất; không dùng chuẩn chia sẻ sự kiện thay cho quy tắc tính khả dụng hoặc đối soát COD riêng của doanh nghiệp.
