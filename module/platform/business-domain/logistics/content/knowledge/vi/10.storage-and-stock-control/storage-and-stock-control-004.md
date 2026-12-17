# Theo dõi tồn theo chủ hàng, lô, hạn dùng và số sê ri

> Hai gói hàng cùng mã sản phẩm và nằm cạnh nhau chưa chắc có thể dùng thay cho nhau: chúng có thể thuộc hai chủ hàng, hai lô hoặc hai điều kiện hạn dùng khác nhau. Muốn cấp đúng hàng và truy ngược khi có sai lệch, phải giữ được danh tính của phần tồn, các điều kiện được phép sử dụng và bằng chứng nối phần tồn đó với kiện đã xuất.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt các chiều chủ hàng, sản phẩm, đơn vị tính, lô, loại ngày, sê ri và tình trạng để giải thích một số tồn cụ thể.
2. Tính lượng đủ điều kiện cho từng yêu cầu theo đúng chủ, lượng chưa dành và hạn còn lại tại ngày nhận; chỉ rõ phần thiếu thay vì dùng tổng tồn để kết luận đủ hàng.
3. Thiết kế chuỗi đối chiếu từ phần tồn và nội dung kiện tới chứng từ xuất, vận đơn, từng lần giao, POD và khoản COD hợp lệ.
4. Xử lý quy tắc nghiệp vụ cho sê ri trùng vị trí, quét lặp, dữ liệu ngoại tuyến đến muộn và hiệu chỉnh hạn sau đóng mà không tự tạo thêm hàng hoặc xóa dấu vết.
5. Viết tiêu chí nghiệm thu kiểm chứng được cho giao một phần, nhận hoàn chờ kiểm và chênh nộp COD, tách rõ kết quả hàng hóa với kết quả tiền.

Một màn hình báo “còn 150 gói” có thể đúng về phép cộng nhưng không đủ để nhận một đơn của khách. Người điều phối còn phải biết trong 150 gói ấy, bao nhiêu thuộc đúng chủ hàng, bao nhiêu đã được xác minh lô, còn đủ hạn tại điểm nhận hay không, phần nào bị chặn và phần nào đã dành cho yêu cầu khác. Với hàng quản lý từng cá thể, một số lượng bằng hai cũng chưa trả lời được chính xác hai số sê ri nào đang ở kho.

Bài học tập trung vào phân tích nghiệp vụ kho đa chủ hàng và luồng giao nhận tiếp theo. Các sản phẩm, ngày tương đối, số tiền và điều kiện lựa chọn trong ví dụ đều là dữ liệu giả định. Không dùng ngưỡng minh họa để thay thế hướng dẫn nhà sản xuất, điều kiện hợp đồng hoặc yêu cầu chuyên ngành.

## 1. Mỗi chiều theo dõi trả lời một câu hỏi khác nhau

| Chiều theo dõi | Câu hỏi nghiệp vụ | Ví dụ | Điều không được suy ra |
|---|---|---|---|
| Chủ hàng theo hồ sơ | Phần hàng đang được ghi nhận cho tài khoản/chủ nào? | Chủ A hoặc chủ B trong cùng kho dịch vụ | Bên đang giữ hàng là chủ sở hữu, hoặc ai cũng được ra lệnh xuất |
| Mã sản phẩm và đơn vị tính | Đang đếm loại sản phẩm và cấp bao gói nào? | Gói giấy ảnh, chiếc máy quét | Một thùng tương đương một gói, hoặc cùng tên thương mại là cùng sản phẩm |
| Lô sản xuất/kinh doanh | Nhóm hàng nào có cùng mã lô theo phạm vi đã xác định? | SP-GA, lô L1 | L1 là mã duy nhất trên toàn kho, hoặc là số vận đơn |
| Thông tin ngày | Hạn hoặc ngày nào áp dụng cho phần hàng? | Hạn chất lượng theo hồ sơ nhà sản xuất, ngày nhận kho | Ngày nhận kho chính là ngày sản xuất/hạn dùng |
| Số sê ri | Chính xác cá thể nào được theo dõi? | SP-MQ, sê ri S001 | Số được đọc đúng định dạng là cá thể đã được xác minh |
| Vị trí và tình trạng | Hàng đang ở đâu, có được cấp dùng hay bị chặn? | A-01, chờ kiểm, đã dành | Hàng có mặt là hàng được xuất ngay |

Các chiều cần được giữ cùng nhau trong quyết định, nhưng không phải sản phẩm nào cũng buộc quản lý theo mọi chiều. Giấy ảnh của ví dụ quản lý theo lô và hạn; máy quét quản lý theo từng sê ri. Không tự tạo sê ri cho mỗi gói giấy ảnh chỉ để lấp một trường trống. Ngược lại, không bỏ sê ri của máy quét khi đã lựa chọn quản lý cá thể từ khâu nhận.

**Chủ hàng theo hồ sơ kho** là chiều quản trị được chứng minh bằng chứng từ và thỏa thuận được áp dụng. Khi có tranh chấp quyền sở hữu, kho ghi rõ căn cứ, phần đang tranh chấp và người có quyền kết luận, không tự xác định quyền sở hữu pháp lý bằng việc đọc một nhãn kiện. Bài này không giải quyết pháp luật về chuyển quyền sở hữu.

Cần tách thêm **chủ hàng**, **khách ký hợp đồng kho**, **bên đang nhận giữ**, **bên được quyền ra lệnh** và **bên hưởng tiền thu hộ**. Các vai trò có thể trùng trong ví dụ đơn giản nhưng không được mặc định trùng trong mọi giao dịch.

## 2. Phạm vi định danh phải rõ trước khi cộng tồn

### 2.1. Lô không phải một chuỗi đứng độc lập

Mã `L1` có thể được hai nhà sản xuất hoặc hai sản phẩm khác nhau sử dụng. Một bản ghi chỉ chứa “lô L1, số lượng 30” không đủ cho việc truy vết. Cần xác định phạm vi cấp mã, sản phẩm, nguồn chứng minh và ánh xạ mã nếu các bên dùng cách gọi khác nhau.

Trong mô hình của bài, phần tồn theo lô được phân biệt tối thiểu bằng:

- Chủ hàng theo hồ sơ đã được chấp thuận.
- Mã sản phẩm và đơn vị tính gốc.
- Mã lô trong phạm vi cấp mã đã xác minh.
- Thông tin hạn áp dụng hoặc tình trạng chưa xác minh hạn.
- Vị trí và tình trạng sử dụng tại mốc xét.

Đây là **khóa phân tích nghiệp vụ**, không bắt buộc phải triển khai thành một khóa cơ sở dữ liệu duy nhất. Một lô có thể chia ra nhiều vị trí; cùng một vị trí có thể chứa nhiều phần tồn nếu chính sách cho phép và vẫn nhận diện được từng phần. Chuyển từ A-01 sang A-02 không làm phát sinh lô sản xuất mới.

Không gộp hai chủ hàng chỉ vì sản phẩm và lô khớp. Chuyển chủ là một nghiệp vụ được phê duyệt riêng với phạm vi, số lượng, thời điểm và chứng từ. Di chuyển hàng hoặc đổi nhãn vị trí không tự thực hiện chuyển chủ.

### 2.2. Sê ri cần gắn với đúng sản phẩm và phạm vi cấp mã

Với hàng quản lý cá thể, bản ghi cần nối được mã sản phẩm, bên cấp số và số sê ri gốc. Các chuỗi `S001`, `000123` phải được bảo toàn theo quy tắc nhận diện; không bỏ số 0 đầu hoặc tự đổi chữ hoa/thường nếu chưa có quy tắc của bên cấp.

Một cá thể hợp lệ chỉ được tính một lần trong cùng phạm vi tồn thực giữ đang xét. Nếu cùng mã sản phẩm và sê ri xuất hiện ở hai vị trí, không được cộng thành hai chiếc rồi xuất cho hai đơn. Có ít nhất ba khả năng cần phân biệt:

1. Cùng một vật thể bị quét hoặc đồng bộ lại.
2. Vật thể đã chuyển vị trí nhưng hồ sơ nguồn chưa được khép đúng.
3. Hai vật thể mang cùng dấu nhận diện hoặc bị gắn nhầm nhãn, cần xác minh.

Chỉ hai khả năng đầu mới có thể được giải quyết bằng đối chiếu lịch sử di chuyển và bản gửi lại có căn cứ. Khả năng thứ ba cần giữ riêng các vật thể/hồ sơ quan sát, chặn cấp dùng phần chưa rõ và giao người có thẩm quyền xử lý. Không tự sửa một ký tự sê ri để làm hai dòng trở nên “duy nhất”.

### 2.3. Không nhầm mã hàng với mã kiện

Một đơn hàng có thể yêu cầu 20 gói giấy ảnh; kho chọn lượng theo lô rồi đóng thành hai kiện; một vận đơn tham chiếu hai kiện; mỗi kiện có thể đi qua nhiều lần giao. Danh tính lô phải nối qua **dòng nội dung kiện** chứ không bị thay bằng mã vận đơn.

| Đối tượng | Phạm vi thông tin cần giữ |
|---|---|
| Dòng đơn | Chủ yêu cầu, sản phẩm, lượng, điều kiện lô/hạn/sê ri đã chấp thuận |
| Phần phân bổ tồn | Đúng chủ hàng, lô hoặc sê ri, lượng, căn cứ đủ điều kiện và phiên bản phân bổ |
| Kiện đóng gói | Danh sách nội dung thực đóng, lô/sê ri và lượng tương ứng |
| Vận đơn | Tập kiện/phạm vi dịch vụ được vận chuyển; không thay danh tính nội dung |
| Chi tiết lần giao | Kiện hoặc phần hàng được xác nhận giao trong lần đó và bằng chứng tương ứng |

Một lần giao thất bại không làm hàng tự quay trở lại tồn khả dụng. Kiện còn trên xe hoặc tại điểm phát thuộc luồng vận chuyển; chỉ khi có nghiệp vụ nhận hoàn, kiểm điều kiện và chấp thuận cấp dùng thì phần hàng mới có thể trở lại tập tồn được chọn theo chính sách.

## 3. Ngày và hạn dùng phải mang đúng ý nghĩa

### 3.1. Phân biệt các loại ngày

Ngày sản xuất, ngày đóng gói, ngày nhận kho, ngày “tốt nhất trước”, ngày hết hạn và ngày kiểm tra lại không phải các tên khác nhau của một mốc. Hợp đồng dữ liệu phải ghi rõ loại ngày, nguồn, phạm vi sản phẩm/lô/cá thể và quy tắc áp dụng.

GS1 phân biệt các thuộc tính lô, sê ri và các loại ngày bằng các mã định danh ứng dụng riêng. Khi dùng dữ liệu theo chuẩn đó, cần giữ ý nghĩa đã được mã hóa, không chuyển mọi ngày thành một trường chung tên “expiry” rồi để người dùng tự đoán. Bảng mã chuẩn chỉ cho biết thuộc tính là gì, không tự chứng minh hàng ngoài thực tế đủ điều kiện nhận hoặc xuất. Xem [GS1 Application Identifiers](https://ref.gs1.org/ai/).

Đối với một nguồn chỉ in tháng/năm hoặc hai chứng từ ghi hai ngày khác nhau, kho không tự bổ sung một ngày thuận tiện để vượt điều kiện nhận đơn. Cần có quy tắc diễn giải được phê duyệt hoặc hồ sơ chờ xác minh. Giữ lại chuỗi gốc, giá trị đã diễn giải, người chấp nhận và căn cứ để giải thích về sau.

### 3.2. Đủ hạn là điều kiện của một yêu cầu cụ thể

Một lô có thể còn trong khoảng chất lượng do nhà sản xuất công bố nhưng không đạt yêu cầu “còn ít nhất 45 ngày tại ngày khách nhận”. Ngược lại, một lô còn ít hạn hơn vẫn có thể phù hợp với yêu cầu khác nếu đủ các điều kiện đã thỏa thuận. Không suy tính hợp lệ chỉ từ nhãn “chưa hết hạn”.

Trong ví dụ giả định của bài:

- Ngày giao dự kiến đã được chấp thuận là D9.
- Hạn chất lượng của lô L1 là D40; số ngày còn lại theo quy tắc `D40 − D9` là 31.
- Yêu cầu X cần ít nhất 45 ngày: L1 không đủ điều kiện cho X.
- Yêu cầu Y cần ít nhất 20 ngày: L1 đạt điều kiện hạn cho Y nếu các điều kiện khác đều đạt.

Quy tắc của ví dụ xét đủ khi `số ngày còn lại >= số ngày tối thiểu`, không tính thêm một ngày ở hai đầu. Đây là cách đếm được chốt cho tình huống, không phải mặc định của mọi doanh nghiệp. Với giờ cụ thể, lịch địa phương hoặc mốc cuối ngày, phải ghi rõ múi giờ và biên so sánh.

Nếu ETA được cập nhật từ D9 sang D18, điều kiện hạn cần được kiểm lại trước công đoạn được chính sách chỉ định. Việc kiểm lại không được xóa quyết định phân bổ ban đầu. Cần lưu ai đã chọn lô, theo dự kiến nào, khi nào phát hiện không còn phù hợp và người xử lý phần đã lấy/đã đóng/đã xuất. Không tự gán một lô mới trên màn hình trong khi kiện cũ vẫn đang vận chuyển.

### 3.3. Ưu tiên hạn sớm không thay điều kiện đủ

Nguyên tắc “xuất lô có hạn gần hơn trước” chỉ là **ưu tiên giữa những lô đã đủ điều kiện**. Trước khi xếp thứ tự, vẫn phải kiểm đúng chủ hàng, loại hàng, trạng thái, lượng chưa dành, điều kiện lô đơn nhất/nhiều lô và hạn tại điểm chấp thuận.

Một số câu hỏi cần được chốt trong yêu cầu:

| Vấn đề | Quyết định cần có |
|---|---|
| Hai lô đều đủ hạn | Ưu tiên hạn sớm, ngày nhận trước hay chỉ định của chủ hàng? |
| Lô sớm nhất bị chặn chất lượng | Chọn lô đủ điều kiện khác hay chờ quyết định? Không tự bỏ chặn |
| Không đủ một lô | Có được dùng nhiều lô trong một đơn hoặc một kiện không? |
| Lượng thiếu nhưng chủ khác còn hàng | Không lấy chéo; cần nghiệp vụ chuyển chủ/ủy quyền riêng nếu được phép |
| Không biết hạn | Chờ xác minh hoặc xử lý theo chính sách riêng, không gán hạn xa |
| Điều kiện đủ hạn thay đổi sau đóng gói | Chặn đúng phạm vi, kiểm lại nội dung thực tế và ghi quyết định tiếp theo |

## 4. Theo dõi lượng, cá thể và các sự kiện thay đổi tồn

Một sổ tồn dùng được phải giải thích được **lượng vào, lượng ra, lượng còn và danh tính của phần lượng đó**. Không cần biến bài toán thành thiết kế kỹ thuật phức tạp, nhưng cần nói rõ mỗi nghiệp vụ thay đổi chiều nào và chiều nào phải giữ nguyên.

| Nghiệp vụ | Thay đổi có thể được ghi | Điều phải bảo toàn hoặc kiểm lại |
|---|---|---|
| Nhận hàng | Tăng thực giữ của phần hàng được xác nhận | Chủ, sản phẩm, lượng theo đơn vị, lô/sê ri/hạn và mức kiểm thực sự |
| Dành hàng | Giảm lượng còn được cấp cho yêu cầu khác | Không tự giảm thực giữ; không dành vượt phần đủ điều kiện |
| Chuyển vị trí | Đổi nơi giữ theo bằng chứng giao/nhận | Không tạo lượng mới, không đổi chủ/lô/hạn/sê ri |
| Lấy và đóng kiện | Nối phần tồn với nội dung thực đóng | Không làm mất dấu lô/sê ri khi thành kiện hỗn hợp |
| Xuất khỏi kho | Giảm đúng phạm vi thực giữ của kho theo mốc được chốt | Giữ lịch sử nguồn; không đồng nghĩa khách đã nhận hoặc COD đã thu |
| Nhận hoàn | Tăng thực giữ phần đã được kho nhận lại | Không tự tăng khả dụng; kiểm nhận diện, chủ, tình trạng và hạn |
| Chuyển chủ có phê duyệt | Giảm phần của chủ nguồn, tăng phần tương ứng chủ đích | Tổng vật lý không đổi; giữ cùng danh tính vật thể và hồ sơ phê duyệt |
| Sửa dữ liệu sai | Thu hồi/hiệu chỉnh kết luận với dấu vết | Không sửa nhãn quá khứ để che thiếu hàng; đánh giá lại các quyết định bị ảnh hưởng |

Với hàng theo sê ri, bên cạnh phép tính lượng cần có tập cá thể: “xuất hai chiếc” phải khớp với chính xác hai sê ri đã được xác nhận. Với hàng theo lô, lượng một lô được tách qua nhiều kiện vẫn phải cộng về đúng lượng nguồn.

Một phần tồn có thể vừa được dành cho đơn vừa bị chặn. Khi báo khả dụng, không trừ hai lần phần giao giữa hai tập. Bài này không thay bài học riêng về các loại tồn; điều cần giữ là mọi phép tổng hợp đều tính trong cùng chủ hàng/sản phẩm/lô hoặc tập sê ri, đơn vị và mốc dữ liệu.

```mermaid
flowchart TD
    A["Nhận yêu cầu và điều kiện phần hàng"] --> B["Xác định chủ, sản phẩm và đơn vị"]
    B --> C["Tìm lô hoặc sê ri đã được xác minh"]
    C --> D["Kiểm tình trạng, lượng còn được cấp và hạn"]
    D --> E{"Đủ phạm vi yêu cầu?"}
    E -->|Không| F["Giữ phần thiếu và giao người quyết định"]
    E -->|Có| G["Dành đúng lượng hoặc tập cá thể"]
    G --> H["Lấy và kiểm nội dung thực tế"]
    H --> I["Đóng kiện, lưu liên kết lô và sê ri"]
    I --> J["Xác nhận xuất theo chứng từ"]
    J --> K["Theo dõi từng kiện và lần giao"]
    K --> L["Nhận hoàn hoặc đối chiếu kết quả có bằng chứng"]
    F --> B
```

Sơ đồ không cho phép lấy chéo chủ hàng để làm nhánh “đủ”. Phần chờ có người quyết định và căn cứ; trường hợp cho xuất từng phần phải được chấp thuận, không do nhân viên tự giảm nhu cầu xuống bằng lượng kho đang có.

## 5. Hồ sơ nghiệp vụ tối thiểu và cách đọc báo cáo

### 5.1. Hồ sơ phần tồn và hồ sơ sự kiện

Không nên chỉ lưu ảnh chụp cuối cùng. Để tra soát, có thể yêu cầu bộ thông tin sau:

| Nhóm thông tin | Nội dung cần quan sát được |
|---|---|
| Danh tính phần hàng | Chủ theo hồ sơ, sản phẩm, đơn vị, phạm vi lô hoặc sê ri, nguồn cấp mã |
| Hạn và điều kiện | Loại ngày, giá trị gốc/được chấp thuận, nguồn và phiên bản điều kiện sử dụng |
| Trạng thái có hiệu lực | Vị trí/bên giữ, lượng thực giữ, phần bị chặn, phần đã dành và lý do |
| Sự kiện thay đổi | Mã sự kiện, loại thao tác, thời điểm phát sinh, thời điểm tiếp nhận, mốc chấp nhận |
| Bằng chứng | Phiếu nhận/xuất, xác nhận hai bên, kết quả kiểm, ảnh hoặc tệp nguồn đúng phạm vi |
| Quyết định | Người có quyền, lý do, đối tượng bị ảnh hưởng, trạng thái trước/sau và việc còn mở |
| Liên kết ra vận chuyển | Dòng đơn, nội dung kiện, vận đơn, lần giao, POD và các khoản COD liên quan |

Trường hạn có giá trị không đồng nghĩa hạn đã được xác minh. Tương tự, mã chủ có mặt trong tệp gửi đến không đủ để kết luận được quyền xuất. Dữ liệu cần mang cả tình trạng xác minh và căn cứ quyết định, không chỉ chuỗi ký tự.

### 5.2. Báo cáo phải chỉ rõ bộ lọc và mốc dữ liệu

“Tồn SP-GA” có thể là báo cáo toàn kho, báo cáo chủ A, báo cáo một lô hoặc lượng đủ cho yêu cầu Y. Những số đó khác nhau là bình thường nếu phạm vi rõ. Báo cáo cần cho biết:

- Đang tính vật lý còn giữ hay lượng đủ điều kiện cấp cho một yêu cầu.
- Phạm vi chủ hàng, sản phẩm và đơn vị tính.
- Lô/sê ri, loại hạn và quy tắc đánh giá tại ngày nào.
- Mốc sự việc và mốc dữ liệu được chấp nhận vào báo cáo.
- Phần thiếu danh tính, thiếu hạn hoặc bị tranh chấp, không lẫn vào phần đã xác minh.

Nếu 10:00 kho đã nhận hàng nhưng 11:00 chứng từ mới được chấp nhận, báo cáo phát hành 10:30 có thể chưa tính lượng đó vào phần được xác nhận. Bản hồi cứu sau 11:00 phải nói rõ đã cập nhật bằng chứng cho sự việc 10:00, không trình bày như người dùng 10:30 đã biết mọi dữ kiện.

## 6. Ví dụ hoàn chỉnh: một kho, hai chủ hàng và hai cách quản lý

### 6.1. Đầu vào và chính sách đã chốt

Kho W giữ hàng thông thường của chủ A và B. Toàn bộ hạn trong ví dụ là hạn chất lượng giả định của sản phẩm giấy ảnh; không liên quan thuốc, thực phẩm hoặc hàng nguy hiểm. Ngày hiện tại D0; các ngày Dn là số ngày lịch tính từ D0.

**Tồn giấy ảnh SP-GA tại đầu D0, đơn vị gói:**

| Chủ | Lô | Hạn | Lượng thực giữ | Trạng thái |
|---|---|---|---:|---|
| A | L1 | D40 | 60 | Đã xác minh, chưa dành |
| A | L2 | D90 | 40 | Đã xác minh, chưa dành |
| A | Chưa xác minh | Chưa xác minh | 20 | Nhận giữ tạm, chặn cấp dùng |
| B | L1 | D40 | 30 | Đã xác minh, chưa dành; không cấp cho A |
| **Tổng SP-GA** | | | **150** | A 120 gói; B 30 gói |

**Tồn máy quét SP-MQ, đơn vị chiếc:**

| Chủ | Sê ri | Thực giữ | Điều kiện cấp dùng |
|---|---|---:|---|
| A | S001 | 1 | Đủ điều kiện |
| A | S002 | 1 | Chờ kết quả kiểm, chưa được cấp |
| A | S003 | 1 | Đủ điều kiện |
| B | S004 | 1 | Đủ điều kiện cho B, không cấp cho A |

Có ba nhu cầu độc lập của A:

1. **X:** 70 gói SP-GA, dự kiến nhận D9, cần còn ít nhất 45 ngày chất lượng tại ngày nhận. Cho phép nhiều lô nhưng không cho dùng hàng của chủ khác hoặc hạn chưa xác minh.
2. **Y:** 20 gói SP-GA, dự kiến nhận D9, cần còn ít nhất 20 ngày. Được chọn hạn sớm trong phần đủ điều kiện; đơn vị xuất là gói, không mở gói.
3. **Z:** hai chiếc SP-MQ, phải ghi sê ri thực giao; không xuất cá thể đang chờ kiểm.

Quy tắc tồn của ví dụ ghi giảm thực giữ W khi chứng từ xuất và bàn giao cho bên vận chuyển đã được xác nhận. Dành hàng hoặc đóng gói chưa tự giảm thực giữ. Cả ba nhu cầu không được cộng COD chung vì X chưa được chấp thuận xuất; phần vận chuyển sau đây chỉ của Y và Z.

### 6.2. Quyết định cấp hàng và phần chưa được thực hiện

| Nhu cầu | Phân tích | Quyết định được phép |
|---|---|---|
| X | L1 còn 31 ngày tại D9, dưới 45; L2 còn 81 ngày và có 40 gói; 20 gói chưa rõ hạn không hợp lệ; B không đúng chủ | Chỉ có 40 gói đủ điều kiện. Không nhận đủ 70; hồ sơ thiếu 30 còn mở. Chưa tự dành hoặc xuất 40 khi chưa có chấp thuận giao tách |
| Y | L1 còn 31 ngày, đạt tối thiểu 20; đủ 60 gói chưa dành | Dành 20 gói A/L1, giữ lịch sử căn cứ ngày D9 và ngưỡng 20 |
| Z | S001 và S003 đủ điều kiện; S002 chờ kiểm | Dành chính xác tập {S001, S003}, không chỉ ghi số lượng 2 |

Tại điểm này, thực giữ vẫn là A 120 gói SP-GA/B 30 gói; A ba máy/B một máy. Lượng đã dành cho Y là 20 gói L1; X thiếu điều kiện nên không được đánh “đủ hàng” từ tổng 150. Với SP-MQ, hai cá thể đã được dành không thể được giao tiếp cho nhu cầu khác.

Sau đó chủ A chấp thuận giữ X ở trạng thái chờ bổ sung đúng chủ/đủ hạn, **không lấy hàng B và không giảm yêu cầu X xuống 40**. L2 vẫn nằm trong kho, chưa tự bị sử dụng cho Y khi L1 đã phù hợp.

### 6.3. Đóng kiện, xuất và giao theo đúng phạm vi

Y được đóng thành:

- Kiện `KY-1`: 10 gói A/SP-GA/L1, hạn D40.
- Kiện `KY-2`: 10 gói A/SP-GA/L1, hạn D40.
- Vận đơn `VD-Y` chứa KY-1 và KY-2.

Z được đóng thành:

- Kiện `KZ-1`: đúng máy A/SP-MQ/S001.
- Kiện `KZ-2`: đúng máy A/SP-MQ/S003.
- Vận đơn `VD-Z` chứa KZ-1 và KZ-2.

Hai vận đơn của hai đơn khác nhau có nhật ký và chính sách COD riêng. Ví dụ giả định cho phép giao từng kiện; Y thu 120.000 đồng/kiện, Z thu 300.000 cho KZ-1 và 400.000 cho KZ-2. Phí kho và cước không nằm trong các khoản COD này.

| Mốc | Sự việc và bằng chứng | Kết quả có hiệu lực |
|---|---|---|
| D1 08:00 | Kho kiểm thực đóng đúng các dòng nội dung trên | Chưa coi khách nhận; chưa coi COD đã thu |
| D1 08:30 | Chứng từ xuất `PX-01` và bên vận chuyển xác nhận nhận bốn kiện | W giảm 20 gói A/L1 và hai cá thể A/S001, S003; các kiện vào luồng vận chuyển |
| Gửi lại bản xuất | Thiết bị gửi cùng mã sự kiện nhận PX-01 hai lần | Giữ dấu vết truyền lại, không giảm tồn lần thứ hai |
| D9 10:00 | KY-1 và KY-2 được nhận, POD từng kiện và khoản thu tương ứng | Y đã giao 20 gói từ A/L1; COD thực thu 240.000 |
| D9 11:00 | KZ-1 được nhận trong LG-Z-01; KZ-2 chưa giao do người nhận vắng | S001 đã giao; S003 còn do bên vận chuyển giữ. Thu 300.000, chưa thu 400.000 |
| D9 16:00 | Bản tin “đang giao” cũ của KZ-1 tới muộn sau POD | Bổ sung lịch sử đã xác minh, không hạ kết quả giao S001 |
| D10 09:00 | KZ-2 giao lại trong LG-Z-02, POD đúng kiện và sê ri | S003 đã giao, thêm khoản thu 400.000 |
| D10 10:00 | Bản thu 300.000 của KZ-1 được gửi lại cùng mã khoản thu | Không tạo khoản thu mới hoặc lần giao mới |
| D10 16:00 | Quỹ xác nhận nhận 930.000 cho các khoản thu hợp lệ tổng 940.000 | Chênh nộp 10.000 còn mở; hàng giao không bị sửa để làm khớp tiền |

**Số tồn W sau khi PX-01 đã được chấp nhận:**

| Phạm vi | Đầu | Xuất xác nhận | Còn thực giữ |
|---|---:|---:|---:|
| A/SP-GA/L1 | 60 | 20 | 40 |
| A/SP-GA/L2 | 40 | 0 | 40 |
| A/SP-GA/chưa xác minh | 20 | 0 | 20, vẫn chặn |
| B/SP-GA/L1 | 30 | 0 | 30 |
| **Toàn kho SP-GA** | **150** | **20** | **130** |
| A/SP-MQ | 3 | S001 và S003, hai chiếc | S002, một chiếc vẫn chờ kiểm |
| B/SP-MQ | 1 | 0 | S004, một chiếc |

Không được cộng các kiện đang đi trên mạng trở lại tồn W chỉ vì chưa có POD. X vẫn có nhu cầu 70 gói, trong đó chỉ 40 gói L2 phù hợp về hạn tại D9 nếu các điều kiện khác không đổi; báo cáo cần nêu lượng có thể đáp ứng và lượng thiếu, không làm mất nhu cầu còn mở.

**Đối chiếu COD:** dòng thô 1.240.000 gồm 240.000 của Y, 300.000 của KZ-1, 400.000 của KZ-2 và một bản lặp 300.000. Loại bản lặp đúng căn cứ còn **940.000 thực thu**. Quỹ nhận **930.000**, chênh nộp **10.000**. Phần 400.000 của KZ-2 ở D9 là chưa thu chứ không phải tiền đã bị thiếu nộp; chỉ sau D10 mới có khoản thu hợp lệ đó.

### 6.4. Vì sao mô hình này không được rút gọn thành một số tồn

1. **Giữ chiều chủ hàng:** 30 gói B không được dùng để làm X “đủ 70”, dù cùng mã/lô với A. Nếu có giao dịch chuyển chủ hợp lệ, phải ghi sự kiện riêng trước khi cấp.
2. **Tách đủ hạn theo yêu cầu:** L1 đủ cho Y nhưng không đủ cho X. Một cờ “còn hạn” chung sẽ làm sai quyết định.
3. **Giữ cá thể đến nội dung kiện:** POD KZ-1 chỉ xác nhận S001, không kéo S003 thành đã giao. Số sê ri trong đơn là mong muốn, nội dung thực đóng và bằng chứng giao mới là chuỗi đối chiếu.
4. **Tách nhận giữ và tiền:** xuất khỏi W, giao cho khách, khách trả và quỹ nhận là các mốc khác nhau; một bản xuất không tự tạo khoản thu.
5. **Không che thiếu bằng sửa dữ liệu:** 20 gói chưa rõ hạn vẫn nằm trong thực giữ nhưng bị chặn; không gán D90 để tăng lượng đủ điều kiện cho X.

### 6.5. Nhánh ngoại lệ độc lập: phát hiện sai hạn sau khi đã đóng

Nhánh này thay thế một phần diễn biến trước xuất, **không cộng vào số tồn hoặc COD của luồng chính**. Giả sử chứng từ hạn của 10 gói trong KY-2 bị đối chiếu nhầm: nhãn gốc đọc D20 chứ không phải D40. Tại D9 chúng chỉ còn 11 ngày và không đạt yêu cầu Y tối thiểu 20.

Trước khi xuất, phải giữ KY-2 khỏi luồng bàn giao, xác minh đúng phần hàng/lô, kiểm xem sai hạn ảnh hưởng cả lô hay chỉ việc gắn nhầm nội dung, sau đó đưa ra quyết định có thẩm quyền. Không sửa dữ liệu thành D40 và không đổi dòng nội dung sang L2 nếu chưa mở/kiểm/đóng lại đúng quy trình.

Nếu đã xuất, tạo hồ sơ ngoại lệ tới đúng kiện, chủ và điều phối hiện giữ hàng; xác định phương án chặn/chuyển hoàn hoặc quyết định khác theo dịch vụ được phép. Sửa hồ sơ hạn không tự lấy lại được vật thể hoặc biến một POD cũ thành không tồn tại. Nếu nhận hoàn, ghi bằng chứng nhận lại và trạng thái chờ kiểm, không tự cấp dùng ngay.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong kho và giao nhận | Quy tắc sửa cụ thể |
|---|---|---|
| Cộng tồn hai chủ rồi cấp cho đơn của A | Xuất nhầm hàng, không giải thích được nghĩa vụ nhận giữ | Lọc đúng chủ trước; chuyển chủ phải có chứng từ và hiệu lực riêng |
| Chỉ lưu mã L1 không gắn sản phẩm/nguồn | Thu hồi hoặc truy vết nhầm lô | Giữ phạm vi định danh lô; tra cứu theo tập thuộc tính được xác minh |
| Dùng ngày nhập thay ngày hết hạn | Lô cũ nhập sau bị báo là còn dài hạn | Tách loại ngày và nguồn; thiếu hạn thì chờ, không suy từ ngày nhận |
| Gán một hạn chung cho cả kiện hỗn hợp | Xuất một phần lô không đạt điều kiện của khách | Giữ hạn theo nội dung; đánh giá từng phần hàng trước tổng hợp |
| Quét sê ri hai lần tăng tồn hai chiếc | Bán một cá thể cho hai người | Đối chiếu sự kiện và tập cá thể; không đếm số dòng quét |
| Gọi giao thất bại là nhập hoàn | Tăng khả dụng dù hàng còn tại điểm phát | Chờ xác nhận nhận hoàn và kết quả kiểm đúng phạm vi |
| Sửa mã lô/chủ trên số dư mà không xét lịch sử | Không truy ngược được hàng đã xuất và báo cáo cũ | Ghi quyết định hiệu chỉnh, nguồn sai, phần ảnh hưởng và việc theo sau |
| Gộp COD theo sê ri/kiện nhưng bỏ mã khoản thu | Gửi lại bản tin làm tăng thực thu và chênh tiền giả | Đối chiếu khoản thu đúng định danh/lần giao; tách phát sinh và truyền lại |

## 7. Quy tắc nghiệm thu theo dữ kiện

Các tiêu chí nghiệm thu có thể viết theo dữ kiện quan sát được:

1. Khi A còn thiếu 30 gói đủ hạn nhưng B còn đúng sản phẩm, hệ thống không cho xuất chéo chủ chỉ bằng quyền chọn vị trí.
2. Với X tối thiểu 45 ngày tại D9, lô D40 không được vào tập đủ điều kiện; với Y tối thiểu 20, lô đó có thể được xét.
3. Khi hạn chưa xác minh, lượng vẫn xuất hiện trong thực giữ với nhãn chờ, không biến mất và không được tính vào lượng cam kết xuất.
4. Gửi lại PX-01 không giảm tồn hoặc tăng số kiện thêm lần nữa; cùng thời điểm một sê ri không thuộc hai vị trí hiện tại đã xác nhận.
5. Nội dung KY-1/KY-2 cộng về 20 gói A/L1; nội dung KZ-1/KZ-2 đúng tập S001/S003, không chứa S002.
6. Tại cuối D9 chỉ KZ-1 có POD thành công; Z còn một kiện chưa giao và COD thực thu Z là 300.000, không phải 700.000.
7. Dữ liệu cũ đến sau POD được lưu với thời điểm gốc và quyết định xử lý, không tự làm lùi trạng thái.
8. Sửa lô/hạn sau đóng phải xác định các phân bổ, kiện, vận đơn và báo cáo bị ảnh hưởng; không chỉ đổi một ô rồi đóng hồ sơ.
9. Quyết định nhận hoàn không làm tăng khả dụng trước khi có thực nhận và kết quả kiểm theo chính sách.
10. Lịch sử chuyển chủ không làm tổng vật lý tăng; hồ sơ chủ nguồn và đích có cùng lượng, đơn vị và căn cứ.
11. Báo cáo tại một mốc phải tái dựng được điều đã được chấp nhận tại mốc đó và bản hiệu chỉnh về sau.
12. Đối chiếu COD từ 1.240.000 dòng thô về 940.000 hợp lệ chỉ loại bản lặp có căn cứ; chênh quỹ 10.000 còn đầu mối xử lý riêng.

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và với ví dụ mục 6. Không cộng số dư, kiện hoặc tiền giữa các bài. Các ngày Dn là ngày lịch tương đối; dùng phép trừ hạn trừ ngày nhận và coi bằng ngưỡng tối thiểu là đạt nếu đề không quy định khác.

### Bài 1 — Cùng sản phẩm nhưng không cùng phần tồn được phép cấp

Kho có SP-P đơn vị gói: chủ A/lô Q1 có 25 gói hạn D30, A/Q2 có 20 gói hạn D70; chủ B/Q1 có 15 gói hạn D30. Không có lượng đã dành hay bị chặn. A cần 30 gói, dự kiến nhận D10, tối thiểu 25 ngày còn lại; cho phép nhiều lô, không cho chuyển chủ trong phạm vi đề bài.

Yêu cầu: lập bảng lượng đủ/không đủ theo từng dòng; chỉ rõ thiếu bao nhiêu; nêu hai hành động không được tự làm và điều kiện để chấp nhận phương án xuất từng phần. Không đổi nhu cầu 30 xuống số đang đủ.

### Bài 2 — Một sê ri ở hai vị trí

Đơn của A cần hai máy SP-M, quản lý từng cá thể. Sổ kho có S010 tại P1, S011 tại P2 và thêm một dòng S010 tại P3. S010/P3 do thiết bị ngoại tuyến gửi lên 12:00, ghi thời điểm phát sinh 09:00; S010/P1 là kết quả nhận chấp nhận 10:00. Chưa có chứng từ di chuyển nối P3 và P1, chưa kiểm được hai bản ghi là cùng vật thể hay hai vật thể mang trùng nhãn. S011 đủ căn cứ.

Yêu cầu: xác định điều được/chưa được kết luận; lập công việc xác minh và lựa chọn an toàn cho đơn. Có được giao “S010 thứ nhất” và S011 ngay không? Nêu bằng chứng cần có trước khi cho S010 vào tập đủ điều kiện.

### Bài 3 — Từ lô trong kho đến kết quả giao và COD

A có 30 gói lô T, đã đủ hạn và chưa dành. Đơn R lấy 20 gói, đóng kiện R1 và R2 mỗi kiện 10. Chứng từ xuất E1 đã được bên vận chuyển chấp nhận, rồi được gửi lại cùng mã. R1 giao thành công thu 200.000; R2 thất bại ở lần đầu, thành công lần hai thu 300.000. Bản thu của R1 xuất hiện hai lần cùng mã khoản thu. Quỹ xác nhận nhận 490.000. Không phát sinh hoàn kho trong dữ liệu.

Yêu cầu: tính tồn thực giữ W, số kiện xuất, số lần giao gắn từng kiện, thực thu hợp lệ và chênh nộp; lập chuỗi liên kết cần lưu để chứng minh 20 gói lô T đã đi đâu. Không coi bản gửi lại là nghiệp vụ mới.

### Bài 4 — Đổi ngày nhận sau đóng và bản quét ngoại tuyến đến muộn

Kho W có giấy ảnh SP-G đơn vị gói: A/H1 có 24 gói hạn chất lượng D35, A/H2 có 16 gói hạn D80, B/H1 có 12 gói hạn D35. Tất cả đã xác minh, không bị chặn và không có yêu cầu khác dành hàng. Đơn U của A cần 20 gói, tối thiểu 25 ngày còn lại tại ngày nhận. Cho phép nhiều lô; xuất một phần chỉ khi có phê duyệt riêng, hiện chưa có phê duyệt đó.

Lúc 08:00, ngày nhận của U là D10 nên kho dành 20 gói A/H1 và đóng U1, U2, mỗi kiện 10 gói. Lúc 09:00, ngày nhận được chấp nhận đổi sang D11. Chính sách ca này quy định khi kế hoạch không còn đạt hạn thì hủy phân bổ cũ, giữ các kiện khỏi bàn giao và chờ phương án được duyệt; sửa phân bổ không tự di chuyển hàng. Lúc 10:20, thiết bị tải lên bản quét hoàn tất đóng U2 có thời điểm gốc 08:50, rồi gửi lặp cùng mã. Đến mốc báo cáo 10:30 chưa có phiếu xuất hay xác nhận nhận giữ của bên vận chuyển, không có POD, khoản thu hoặc nhận hoàn.

Yêu cầu đầu ra:

1. Lập bảng đánh giá H1/H2 tại D10 và D11, xác định lượng A đủ cho U và phần thiếu theo kế hoạch mới; phân biệt với tổng vật lý toàn W.
2. Lập bản ghi quyết định lúc 09:00 gồm phạm vi ảnh hưởng, phân bổ cũ/mới, việc xử lý U1/U2 và đề xuất cần chờ ai có quyền phê duyệt. Không tự sửa nhu cầu 20 hoặc hạn D35.
3. Chỉ rõ kết quả có hiệu lực tại 10:30, cách xử lý hai lần nhận bản quét 08:50 và bằng chứng còn thiếu để xuất theo kế hoạch mới.
4. Viết ít nhất bốn tiêu chí Given–When–Then phủ biên bằng ngưỡng, đổi ngày nhận, dữ liệu muộn và bản lặp; mỗi tiêu chí có kết quả quan sát được.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

### Đáp án Bài 1

| Phần tồn | Hạn còn lại tại D10 | Lượng được xét cho A | Căn cứ |
|---|---:|---:|---|
| A/Q1, 25 gói | 30 − 10 = 20 ngày | 0 | Dưới tối thiểu 25 ngày |
| A/Q2, 20 gói | 70 − 10 = 60 ngày | 20 | Đúng chủ, đủ hạn, chưa dành/chặn |
| B/Q1, 15 gói | 20 ngày | 0 | Sai chủ; đồng thời không đạt hạn |

Quyền sử dụng hàng không phát sinh từ việc chúng cùng mã SP-P. Nhu cầu vẫn là 30, lượng đủ điều kiện là 20 nên thiếu **10 gói**. Hai hành động bị cấm là lấy hàng B khi không có giao dịch chuyển chủ được phép và sửa hạn Q1 để hợp thức hóa. Không được âm thầm đổi nhu cầu thành 20.

Chỉ xuất từng phần 20 gói A/Q2 khi người có thẩm quyền theo thỏa thuận chấp thuận đúng đơn, đúng lượng và phương án phần 10 còn thiếu. Hồ sơ phải giữ phần chưa đáp ứng, người chịu trách nhiệm và mốc theo dõi; khi chưa được chấp thuận thì giữ yêu cầu chờ. Lượng đủ điều kiện không tự đồng nghĩa đã có quyền xuất.

### Đáp án Bài 2

Ba dòng sổ chỉ cho thấy **hai chuỗi sê ri khác nhau**, chưa chứng minh số vật thể hiện có. Cũng chưa thể kết luận S010 đang ở P1 chỉ vì bản ghi đó được chấp nhận lúc 10:00, hoặc ở P3 chỉ vì dữ liệu đến sau lúc 12:00. Thiếu chuỗi di chuyển và kiểm đếm vật thể nên cả hai cách chọn đều vượt quá bằng chứng.

Chặn cấp S010 trong phạm vi tranh chấp; giao người phụ trách đối chiếu nhãn gốc, đúng SP-M/nguồn mã, vật thể tại P1/P3, phiếu nhận và chứng từ di chuyển, thời điểm gốc/tiếp nhận cùng người thực hiện. Nếu là cùng vật thể, phải xác lập vị trí/nhận giữ hiện tại có căn cứ; nếu hai vật thể trùng nhãn, cần kết luận nhận diện theo quy trình được phép, không tự thêm hậu tố để biến chúng thành hai sê ri hợp lệ.

**Chưa được giao “S010 thứ nhất” cùng S011.** S011 có thể dành riêng nếu chính sách cho phép, nhưng xuất một chiếc cần chấp thuận giao phần thiếu. Chỉ giải phóng S010 sau quyết định xác minh có người chịu trách nhiệm, bằng chứng gắn đúng vật thể, vị trí hiện tại thống nhất và cập nhật các phân bổ bị ảnh hưởng. Cách làm này bảo vệ đơn khỏi việc cùng một máy được cấp hai lần.

### Đáp án Bài 3

| Kết quả | Giá trị | Vì sao |
|---|---:|---|
| Thực giữ W | 10 gói lô T | 30 − 20 đã bàn giao xác nhận; E1 gửi lại không xuất thêm |
| Kiện xuất | 2 | R1 và R2, mỗi kiện 10 gói |
| Lần giao của R1 | 1 thành công | Một kết quả có POD và khoản thu tương ứng |
| Lần giao của R2 | 2 | Lần đầu thất bại, lần sau thành công; không tạo kiện thứ ba |
| Tổng dòng thu thô | 700.000 đồng | 200.000 + 200.000 bản lặp + 300.000 |
| Thực thu hợp lệ | 500.000 đồng | 200.000 + 300.000, đối chiếu đúng mã khoản thu |
| Quỹ nhận / chênh nộp | 490.000 / thiếu 10.000 đồng | 500.000 − 490.000; không sửa kết quả giao để cân tiền |

Chuỗi chứng minh cần giữ: chủ A + sản phẩm/đơn vị + lô T → dòng đơn R/phân bổ 20 → nội dung R1/R2 → E1 và xác nhận bàn giao → vận đơn chứa từng kiện → lần giao gắn kiện/POD → mã khoản thu → bảng kê và xác nhận nộp quỹ. Đề không cho mã vận đơn hoặc mã khoản thu cụ thể nên nêu trường liên kết cần bổ sung, không bịa mã như bằng chứng đã có. R2 thất bại ngoài mạng không làm tồn W tăng vì chưa có thực nhận hoàn.

### Đáp án Bài 4

| Phần tồn | Tại D10 | Tại D11 | Lượng đủ điều kiện cho U ở kế hoạch mới |
|---|---|---|---:|
| A/H1, 24 gói | 35 − 10 = 25 ngày, đạt đúng biên | 35 − 11 = 24 ngày, không đạt | 0 |
| A/H2, 16 gói | 80 − 10 = 70 ngày, đạt | 80 − 11 = 69 ngày, đạt | 16 |
| B/H1, 12 gói | Không được dùng cho A | Không được dùng cho A; hạn cũng không đạt | 0 |

Tại kế hoạch D11, A có **16 gói đủ điều kiện**, thiếu **4 so với nhu cầu 20**. Thực giữ toàn W vẫn **52 gói**: A 40, B 12, vì chưa có bàn giao xuất. Không cộng 20 gói đã đóng thêm lần nữa vì chúng nằm trong 24 gói A/H1.

Bản ghi 09:00 phải lưu điều kiện cũ D10/mới D11, ngưỡng 25, căn cứ đổi lịch, đơn U, phân bổ 20 A/H1 và nội dung U1/U2 bị ảnh hưởng. Theo đúng chính sách đề bài, phân bổ cũ được hủy; phân bổ mới của U là **0** khi chưa có phương án được duyệt. U1/U2 bị giữ khỏi bàn giao dù vật thể vẫn ở khu vực đóng. Đề xuất có thể là chờ bổ sung đủ 20 gói đúng hạn hoặc xin người có quyền chấp thuận xuất 16 A/H2 và theo dõi 4 còn thiếu. Đây mới là đề xuất; không tự dành/xuất 16, không ghi nội dung kiện thành H2 khi chưa thực hiện lấy, kiểm và đóng lại.

Tại 10:30, U vẫn chờ xử lý theo kế hoạch D11, chưa xuất, chưa giao và chưa thu COD. Bản quét phát sinh 08:50 chỉ bổ sung lịch sử đóng trước khi đổi lịch, không đảo quyết định 09:00; lần gửi lặp cùng mã không tạo thêm kiện hoặc thao tác kho. Cần phương án được phê duyệt, phân bổ và nội dung thực đóng đạt hạn theo D11, kiểm lại trước bàn giao, phiếu xuất và xác nhận bên nhận giữ thì mới ghi giảm W theo quy tắc bài. Một bản quét hoàn tất đóng không thay thế các bằng chứng đó.

Các tiêu chí nghiệm thu mẫu:

1. **Given** H1 hạn D35, ngày nhận D10, tối thiểu 25 ngày; **When** đánh giá hạn; **Then** ghi 25 ngày và chấp nhận điều kiện hạn, không loại vì nhầm phép so sánh `>`.
2. **Given** U đã phân bổ 20 A/H1 và đóng U1/U2; **When** lịch D11 có hiệu lực; **Then** đánh giá H1 còn 24 ngày, hủy phân bổ cũ theo chính sách, chặn bàn giao cả hai kiện và giữ yêu cầu 20 còn mở; W vẫn 52.
3. **Given** quyết định 09:00 đang có hiệu lực; **When** nhận bản quét gốc 08:50 lúc 10:20; **Then** lưu cả hai thời điểm, nối vào U2 và giữ trạng thái chờ hiện hành, không khôi phục quyền xuất.
4. **Given** bản quét U2 đã được ghi nhận; **When** nhận lại cùng mã; **Then** ghi nhận lần truyền lại nhưng số kiện U vẫn 2, thực giữ W vẫn 52 và phân bổ mới của U vẫn 0.
5. **Given** chỉ 16 A/H2 đạt cho D11 và chưa được phép giao một phần; **When** đề xuất cấp U; **Then** báo thiếu 4, không lấy B, không xuất 16 hoặc làm biến mất nhu cầu còn thiếu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lô có hạn sớm nhất kho chưa chắc được chọn đầu tiên theo FEFO cho một đơn cụ thể?
2. “Chủ hàng theo hồ sơ” và “bên đang nhận giữ” khác nhau thế nào khi kho bàn giao cho bên vận chuyển?
3. Một mặt hàng có chuỗi sê ri đọc đúng định dạng đã đủ để khẳng định nó thuộc tập có thể xuất chưa? Vì sao?
4. Khi nhận một bản cập nhật cũ sau POD thành công, cần giữ hai loại thời điểm nào và tránh kết luận gì?
5. Việc hủy phân bổ hoặc ghi “chuyển hoàn” có tự làm lượng vật lý trong W tăng không? Nêu bằng chứng phải chờ nếu muốn ghi nhận hoàn.
6. Vì sao chênh giữa COD dự kiến và thực thu chưa chắc là chênh nộp quỹ? Cần tách những mốc nào?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. **FEFO xếp ưu tiên trong tập đủ điều kiện, không vượt rào điều kiện.** Lô sớm nhất có thể sai chủ, bị chặn, đã dành, thiếu hạn được xác minh hoặc không đủ ngày còn lại tại ngày nhận của đơn. Phải lọc các điều kiện này trước rồi mới chọn hạn sớm.
2. **Chủ theo hồ sơ là chiều xác định phần tồn thuộc tài khoản/chủ nào; nhận giữ mô tả ai đang chịu trách nhiệm giữ vật thể.** Khi bàn giao, bên vận chuyển có thể nhận giữ mà không có giao dịch chuyển chủ. Vì vậy không đổi chủ A thành hãng vận chuyển chỉ vì hàng rời W.
3. **Chưa đủ.** Định dạng chỉ giúp đọc mã; cần xác minh đúng sản phẩm/nguồn mã, chủ, cá thể và vị trí hiện tại, tình trạng kiểm, quyền cấp và phân bổ. Hai vật thể có thể mang nhãn trùng hoặc một vật thể bị quét lặp, nên không suy số cá thể từ số dòng.
4. **Giữ thời điểm phát sinh và thời điểm tiếp nhận**, kèm bằng chứng, phạm vi và quyết định xử lý. Không dùng thứ tự nhận bản tin để hạ một kiện đã có POD thành “đang giao”. Nếu có bằng chứng đính chính thực sự thì xử lý bằng sự kiện/quyết định hiệu chỉnh có thẩm quyền, không âm thầm xóa lịch sử.
5. **Không.** Hủy phân bổ giải phóng ràng buộc cho một nhu cầu; chỉ thị chuyển hoàn mô tả kế hoạch vận hành. Nhập hoàn phải có bằng chứng thực nhận đúng kiện/nội dung, bên bàn giao và bên nhận; phần đủ cấp dùng còn phải chờ kết quả kiểm theo chính sách, không chỉ có lệnh hoàn.
6. **Dự kiến là nghĩa vụ có thể còn chưa thu; chênh nộp chỉ so khoản thực thu hợp lệ với khoản quỹ đã nhận trong cùng phạm vi đối chiếu.** Tách giao từng kiện/lần giao, phát sinh khoản thu, gửi lại cùng mã khoản thu, bảng kê và xác nhận nộp. Nhờ vậy không gọi tiền chưa thu của kiện giao thất bại là tiền nhân viên đã thu nhưng thiếu nộp.

</details>

## Checklist nghiệm thu

- [ ] Chọn một dòng báo cáo và truy được đúng chủ, sản phẩm, đơn vị, lô/sê ri, vị trí/nhận giữ và tình trạng tại mốc báo cáo.
- [ ] Đối chiếu một yêu cầu với hàng của chủ khác cùng mã/lô và xác nhận phần sai chủ không được cấp khi chưa có giao dịch chuyển chủ hợp lệ.
- [ ] Tính lại hạn bằng đúng loại ngày và ngày nhận đã chấp nhận; thử cả bằng ngưỡng và thấp hơn ngưỡng một ngày với kết quả rõ ràng.
- [ ] Tách thực giữ, đã dành, bị chặn và đủ điều kiện; kiểm phần vừa dành vừa bị chặn không bị trừ hai lần khi lập báo cáo.
- [ ] Truy một sê ri trùng vị trí tới bằng chứng kiểm xác minh; xác nhận chưa được xuất chính cá thể tranh chấp hoặc tự tạo hậu tố.
- [ ] Cộng nội dung từng kiện về đúng phân bổ theo chủ/lô/sê ri và kiểm kiện hỗn hợp không dùng một hạn chung che phần không đạt.
- [ ] Gửi lại cùng sự kiện xuất hoặc quét mã và xác nhận tồn, số kiện, số cá thể không phát sinh thêm.
- [ ] Đưa bản tin cũ đến sau POD và xác nhận lưu đủ thời điểm gốc/tiếp nhận, không tự làm lùi trạng thái có bằng chứng.
- [ ] Đổi lịch nhận hoặc hiệu chỉnh hạn sau đóng và kiểm danh sách phân bổ, kiện, vận đơn, báo cáo bị ảnh hưởng cùng đầu mối quyết định.
- [ ] Mô phỏng giao một phần và nhận hoàn: chỉ kiện có bằng chứng được ghi giao, chỉ thực nhận hoàn có căn cứ mới cập nhật W, phần chờ kiểm chưa được cấp lại.
- [ ] Đối chiếu COD theo mã khoản thu và từng lần giao, loại đúng bản lặp; giữ riêng tiền chưa thu với tiền đã thu nhưng chưa nộp đủ.
- [ ] Tái dựng một báo cáo trước và sau hiệu chỉnh, đọc được dữ liệu đã biết tại từng mốc và quyết định bổ sung mà không ghi đè mất lịch sử.

## 8. Ghi nhớ khi đọc một con số tồn

Một số tồn chỉ có ý nghĩa khi biết **hàng của ai, loại gì, ở cấp nào, thuộc lô hoặc cá thể nào, ngày mang ý nghĩa gì và đủ cho quyết định nào**. Cùng sản phẩm có thể đủ cho khách này nhưng không đủ cho khách khác vì chủ hàng, hạn tại điểm nhận hoặc điều kiện lô/sê ri.

Hãy lần theo bằng chứng từ phần tồn được chấp thuận, qua nội dung kiện và xuất kho, đến từng lần giao và phần tiền liên quan. Tồn thực tế, lượng đủ điều kiện, kết quả giao và COD cần nối được với nhau nhưng không được dùng một kết luận để thay cho các kết luận còn lại.

## Tài liệu tham khảo

- [GS1 Application Identifiers](https://ref.gs1.org/ai/): tra cứu ý nghĩa riêng của lô, sê ri, ngày sản xuất, ngày tốt nhất trước và ngày hết hạn; không dùng bảng mã để suy điều kiện nhận/xuất của ví dụ.
- [GS1 Global Traceability Standard](https://ref.gs1.org/standards/global-traceability/): tham khảo cách xác định đối tượng và thông tin cần duy trì để truy ngược qua các hoạt động chuỗi cung ứng; ví dụ của bài là thiết kế học tập riêng.
- [Microsoft Learn — Inventory transaction details](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-transactions-details): đối chiếu việc xem giao dịch theo các chiều như lô, sê ri, vị trí, tình trạng và chủ; không coi giao diện của một sản phẩm là schema bắt buộc cho mọi kho.
- [Microsoft Learn — Reserve inventory quantities](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/reserve-inventory-quantities): tham khảo lựa chọn dành hàng và chính sách theo ngày/lô; điều kiện đủ hạn, chuyển chủ và cho xuất từng phần trong bài vẫn theo giả định đã nêu.
