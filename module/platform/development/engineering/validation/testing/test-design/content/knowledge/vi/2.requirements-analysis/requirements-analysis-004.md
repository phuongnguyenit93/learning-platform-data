# Chuyển acceptance criteria thành điều kiện có thể kiểm tra

## Mục tiêu

Acceptance criteria (tiêu chí chấp nhận) mô tả những điều phải đúng để một chức năng được xem là đáp ứng nhu cầu. Test case chỉ có giá trị khi từng tiêu chí quan trọng được chuyển thành điều kiện có thể quan sát, dữ liệu đầu vào xác định và kết quả kỳ vọng rõ ràng.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, công việc này là bước nối giữa yêu cầu nghiệp vụ và thiết kế kiểm thử: phân tích câu chữ, xác định quy tắc, chọn dữ liệu đại diện, mô tả hành vi mong đợi và giữ liên kết từ test case về tiêu chí nguồn. Mục tiêu của dịch vụ là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kỳ vọng và khả năng truy vết rõ ràng. Các kỹ thuật phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái và kiểm thử theo rủi ro giúp tạo độ bao phủ có ý nghĩa thay vì chỉ tăng số lượng test case.

## 1. Phân biệt tiêu chí chấp nhận và điều kiện kiểm thử

Acceptance criteria trả lời câu hỏi: **Điều gì phải xảy ra để người dùng hoặc nghiệp vụ chấp nhận chức năng?** Điều kiện kiểm thử diễn đạt câu trả lời đó theo cách có thể kiểm chứng: **Trong hoàn cảnh nào, với dữ liệu nào, thực hiện hành động gì và quan sát kết quả nào?**

Ví dụ, tiêu chí “mã ưu đãi hợp lệ được áp dụng cho đơn hàng” chưa đủ để viết test case. “Hợp lệ” có thể phụ thuộc vào thời hạn, nhóm khách hàng, loại sản phẩm, địa chỉ giao hàng hoặc giá trị đơn hàng. “Được áp dụng” cũng cần chỉ rõ phần tiền nào thay đổi và giao diện thể hiện điều gì.

Một tiêu chí có thể kiểm thử thường có các thành phần sau:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Chủ thể và phạm vi | Ai thực hiện? Chức năng, loại người dùng hoặc loại giao dịch nào thuộc phạm vi? |
| Điều kiện trước | Dữ liệu, trạng thái hoặc quyền nào phải tồn tại trước khi thao tác? |
| Kích hoạt | Người dùng hoặc hệ thống thực hiện hành động gì? |
| Quy tắc quyết định | Điều kiện nào làm hệ thống chấp nhận, từ chối hoặc chọn một nhánh xử lý? |
| Kết quả quan sát được | Màn hình, dữ liệu, trạng thái, thông báo hoặc tác động nào phải xuất hiện? |
| Giới hạn và ngoại lệ | Giá trị tối thiểu, tối đa, thời điểm hiệu lực và trường hợp không hợp lệ là gì? |

Không phải mọi tiêu chí đều cần mọi thành phần. Tuy nhiên, nếu thiếu một chi tiết làm thay đổi kết quả kiểm thử, chi tiết đó cần được làm rõ trước khi chốt test case.

## 2. Quy trình chuyển đổi

### Bước 1: Xác định nguồn và phạm vi

Đọc user story, yêu cầu chức năng, quy tắc nghiệp vụ, prototype hoặc tài liệu giao diện liên quan. Ghi nhận mã định danh và phiên bản của nguồn để có thể truy ngược khi yêu cầu thay đổi. Xác định rõ chức năng nào nằm trong phạm vi, vai trò nào được sử dụng và điều kiện môi trường cần thiết.

Không tự bổ sung quy tắc chỉ vì chúng thường gặp ở sản phẩm khác. Nếu tài liệu không nói rõ cách làm tròn tiền, múi giờ tính hạn dùng hoặc thứ tự áp dụng giảm giá, hãy ghi thành câu hỏi cần xác nhận.

### Bước 2: Tách tiêu chí ghép thành các mệnh đề nguyên tử

Một tiêu chí thường chứa nhiều quy tắc nối bằng “và”, “hoặc”, “nếu”, “trừ khi”. Tách chúng thành các mệnh đề có thể kiểm tra riêng, nhưng vẫn giữ quan hệ giữa chúng.

Ví dụ: “Khách hàng đủ điều kiện có thể áp dụng mã còn hạn cho đơn nội địa đạt ngưỡng; nếu không, hệ thống thông báo lý do và giữ nguyên phí giao hàng.” Có thể tách thành:

1. Hệ thống xác định đúng khách hàng đủ điều kiện.
2. Hệ thống xác định mã còn hiệu lực tại thời điểm áp dụng.
3. Hệ thống xác định đúng phạm vi địa chỉ giao hàng.
4. Hệ thống so sánh giá trị đơn với ngưỡng quy định.
5. Khi mọi điều kiện đạt, phí giao hàng được miễn.
6. Khi có điều kiện không đạt, mã bị từ chối, lý do được hiển thị và phí giao hàng được giữ nguyên.

Việc tách mệnh đề giúp phát hiện các nhánh chưa được mô tả và tránh một test case dài nhưng không rõ đang xác minh quy tắc nào.

### Bước 3: Chuẩn hóa theo cấu trúc Given–When–Then

Với mỗi mệnh đề, diễn đạt lại bằng ba phần:

- **Given (Bối cảnh):** trạng thái ban đầu, dữ liệu, quyền và điều kiện trước.
- **When (Hành động):** thao tác hoặc sự kiện kích hoạt.
- **Then (Kết quả):** kết quả quan sát được, gồm cả dữ liệu và trạng thái liên quan.

Ví dụ: “Given đơn hàng có địa chỉ giao nội địa, giá trị hàng đủ ngưỡng và mã đang hiệu lực; When khách hàng áp dụng mã; Then phí giao hàng của đơn bằng 0 và tổng tiền được tính lại theo quy tắc đã công bố.”

Given–When–Then là cách diễn đạt giúp thống nhất ngữ cảnh, không phải lý do để bỏ qua dữ liệu cụ thể. Khi thiết kế test case, thay các cụm như “đủ ngưỡng” hoặc “đang hiệu lực” bằng giá trị, thời điểm và trạng thái xác định.

### Bước 4: Xác định biến đầu vào và kết quả cần quan sát

Liệt kê các yếu tố có thể làm thay đổi kết quả. Với mã ưu đãi, các yếu tố có thể gồm giá trị đơn, loại địa chỉ, trạng thái mã, nhóm khách hàng và thời điểm áp dụng. Với mỗi yếu tố, xác định:

- Miền giá trị hoặc các trạng thái có thể có.
- Giá trị đại diện cho từng trường hợp.
- Kết quả tương ứng nếu thay đổi riêng yếu tố đó.
- Quan hệ với các yếu tố khác, chẳng hạn một điều kiện chỉ được xét khi điều kiện trước đó đã đạt.

Đồng thời xác định nơi quan sát kết quả: thông báo trên giao diện, tổng tiền, bản ghi đơn hàng, trạng thái giao dịch hoặc sự kiện được ghi nhận. Một kỳ vọng như “xử lý thành công” thường quá chung; cần chỉ rõ dữ liệu nào thay đổi và dữ liệu nào phải được giữ nguyên.

### Bước 5: Chọn kỹ thuật thiết kế phù hợp

Chọn kỹ thuật dựa trên cấu trúc quy tắc, không chọn theo thói quen. Một tiêu chí có ngưỡng số phù hợp với phân lớp tương đương và giá trị biên; nhiều điều kiện kết hợp phù hợp với bảng quyết định; hành vi phụ thuộc trạng thái phù hợp với kiểm thử chuyển trạng thái.

### Bước 6: Viết test case và gắn liên kết truy vết

Mỗi test case cần có mã duy nhất, tiêu chí nguồn, điều kiện trước, dữ liệu, bước thực hiện và kết quả kỳ vọng cụ thể. Gắn mã tiêu chí hoặc mã quy tắc vào test case để khi yêu cầu đổi, nhóm có thể tìm ra các kiểm thử cần xem xét lại.

## 3. Ví dụ xuyên suốt: mã miễn phí giao hàng

Giả sử nhóm sản phẩm đã xác nhận quy tắc minh họa sau:

- Mã `SHIPFREE` chỉ áp dụng cho địa chỉ giao hàng trong nước.
- Giá trị hàng hóa đủ điều kiện sau giảm giá theo từng mặt hàng phải từ 300.000 đồng trở lên.
- Mã phải đang trong thời hạn hiệu lực và khách hàng phải thuộc nhóm được phép sử dụng.
- Khi đủ mọi điều kiện, phí giao hàng của đơn bằng 0 và tổng tiền được tính lại.
- Khi không đủ điều kiện, hệ thống từ chối mã, hiển thị lý do phù hợp và giữ nguyên phí giao hàng hiện tại.

Đây là các quy tắc giả định đã được xác nhận cho ví dụ. Trong dự án thực tế, phải dùng giá trị và cách tính từ tài liệu nghiệp vụ đã được phê duyệt.

### 3.1. Viết lại tiêu chí thành điều kiện kiểm thử

| Mã tiêu chí | Điều kiện | Hành động | Kết quả kỳ vọng |
|---|---|---|---|
| AC-SHIP-01 | Địa chỉ trong nước; giá trị hàng đủ điều kiện từ 300.000 đồng; mã còn hạn; khách hàng đủ điều kiện | Áp dụng `SHIPFREE` | Mã được chấp nhận, phí giao hàng bằng 0, tổng tiền được tính lại |
| AC-SHIP-02 | Giá trị hàng đủ điều kiện nhỏ hơn 300.000 đồng | Áp dụng `SHIPFREE` | Mã bị từ chối, thông báo nêu điều kiện giá trị đơn chưa đạt, phí giao hàng giữ nguyên |
| AC-SHIP-03 | Địa chỉ giao hàng ngoài phạm vi trong nước | Áp dụng `SHIPFREE` | Mã bị từ chối, thông báo nêu phạm vi giao hàng không phù hợp, phí giao hàng giữ nguyên |
| AC-SHIP-04 | Mã hết hạn hoặc khách hàng không thuộc nhóm được phép | Áp dụng `SHIPFREE` | Mã bị từ chối theo đúng nguyên nhân, phí giao hàng giữ nguyên |

Tiêu chí AC-SHIP-04 có hai nguyên nhân từ chối khác nhau. Khi thông báo hoặc cách xử lý của chúng khác nhau, hãy tách thành hai tiêu chí con để có thể kiểm tra độc lập.

### 3.2. Dùng phân lớp tương đương và giá trị biên

Phân lớp tương đương chia miền đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng xử lý giống nhau. Với ngưỡng 300.000 đồng, có hai lớp cơ bản:

- Không đạt: giá trị nhỏ hơn 300.000 đồng.
- Đạt: giá trị bằng hoặc lớn hơn 300.000 đồng.

Kiểm thử giá trị biên tập trung vào điểm chuyển giữa hai lớp. Các giá trị đại diện nên gồm:

| Dữ liệu giá trị hàng đủ điều kiện | Mục đích | Kết quả kỳ vọng |
|---:|---|---|
| 299.999 đồng | Ngay dưới ngưỡng | Từ chối mã do chưa đạt ngưỡng |
| 300.000 đồng | Đúng tại ngưỡng | Chấp nhận nếu các điều kiện còn lại đạt |
| 300.001 đồng | Ngay trên ngưỡng | Chấp nhận nếu các điều kiện còn lại đạt |

Các giá trị này giả định đơn vị tiền được lưu và tính theo đồng nguyên. Nếu hệ thống hỗ trợ phần lẻ, cần xác nhận độ chính xác và quy tắc làm tròn trước khi chọn dữ liệu biên. Ngoài biên số, cũng cần kiểm tra biên thời gian như thời điểm ngay trước, đúng tại và ngay sau lúc mã hết hạn nếu quy tắc hiệu lực có quy định rõ độ chính xác thời gian.

### 3.3. Dùng bảng quyết định cho các điều kiện kết hợp

Một bảng quyết định thể hiện các tổ hợp điều kiện và hành động tương ứng. Với ví dụ này, chỉ cần một điều kiện sai là mã không được chấp nhận:

| Điều kiện | Quy tắc 1 | Quy tắc 2 | Quy tắc 3 | Quy tắc 4 | Quy tắc 5 |
|---|---:|---:|---:|---:|---:|
| Địa chỉ trong nước? | Có | Không | Có | Có | Có |
| Giá trị đạt ngưỡng? | Có | Có | Không | Có | Có |
| Mã còn hạn? | Có | Có | Có | Không | Có |
| Khách hàng đủ điều kiện? | Có | Có | Có | Có | Không |
| **Kết quả** | **Chấp nhận** | Từ chối | Từ chối | Từ chối | Từ chối |

Các cột là những quy tắc đại diện để kiểm tra từng nguyên nhân từ chối. Nếu nghiệp vụ có tương tác giữa điều kiện, ví dụ mã hết hạn chỉ được kiểm tra sau khi xác minh tài khoản, cần bổ sung quy tắc để xác minh thứ tự và nội dung thông báo. Không cần tạo mọi tổ hợp máy móc nếu một số tổ hợp không thể xảy ra hoặc không tạo thêm giá trị bao phủ; lý do loại trừ phải được ghi nhận.

### 3.4. Dùng chuyển trạng thái khi tiêu chí mô tả vòng đời

Nếu yêu cầu có quy định điều gì xảy ra sau khi mã được áp dụng, hãy mô hình hóa trạng thái và sự kiện chuyển trạng thái. Ví dụ, theo một quy tắc bổ sung đã được xác nhận, mã có thể chuyển từ `Chưa áp dụng` sang `Đã áp dụng`; khi khách hàng gỡ mã, mã trở lại `Chưa áp dụng`; khi giỏ hàng thay đổi khiến điều kiện không còn đạt, hệ thống chuyển sang `Không còn hợp lệ` và tính lại phí.

| Trạng thái hiện tại | Sự kiện | Điều kiện | Trạng thái kỳ vọng |
|---|---|---|---|
| Chưa áp dụng | Áp dụng mã | Tất cả điều kiện đạt | Đã áp dụng |
| Chưa áp dụng | Áp dụng mã | Có ít nhất một điều kiện không đạt | Chưa áp dụng; hiển thị lý do từ chối |
| Đã áp dụng | Gỡ mã | Mã đang được áp dụng | Chưa áp dụng; phí được tính lại |
| Đã áp dụng | Cập nhật giỏ hàng | Sau cập nhật không còn đủ điều kiện | Không còn hợp lệ; phí được tính lại |

Hai chuyển trạng thái cuối chỉ là ví dụ khi yêu cầu sản phẩm quy định hành vi gỡ mã và cập nhật giỏ hàng. Nếu acceptance criteria không đề cập, hãy hỏi chủ sở hữu nghiệp vụ thay vì mặc định hệ thống phải xử lý theo cách này.

## 4. Từ điều kiện kiểm thử đến test case có thể thực thi

Một test case tốt cho biết người kiểm thử cần chuẩn bị gì, thực hiện thao tác nào và xác nhận kết quả ở đâu. Có thể dùng cấu trúc sau:

| Trường | Nội dung cần ghi |
|---|---|
| Test case ID | Mã duy nhất, ổn định |
| Liên kết yêu cầu | ID acceptance criteria, quy tắc hoặc yêu cầu nguồn |
| Mục tiêu | Hành vi hoặc quy tắc đang được xác minh |
| Tiền điều kiện | Tài khoản, cấu hình, trạng thái và dữ liệu ban đầu |
| Dữ liệu kiểm thử | Giá trị đầu vào cụ thể, bao gồm dữ liệu biên nếu có |
| Bước thực hiện | Các thao tác theo thứ tự có thể lặp lại |
| Kết quả kỳ vọng | Thông báo, trạng thái, số tiền và tác động dữ liệu chính xác |
| Mức ưu tiên | Mức độ quan trọng theo tác động và khả năng xảy ra |
| Bằng chứng | Ảnh chụp, log, mã giao dịch hoặc truy vấn xác minh được phép |

Ví dụ một test case:

**TC-SHIP-002 — Chấp nhận mã tại đúng ngưỡng**

- **Liên kết:** AC-SHIP-01.
- **Mục tiêu:** Xác minh điều kiện giá trị đơn dùng phép so sánh lớn hơn hoặc bằng 300.000 đồng.
- **Tiền điều kiện:** Khách hàng thuộc nhóm được phép; mã `SHIPFREE` đang hiệu lực; địa chỉ giao hàng trong nước; phí giao hàng ban đầu lớn hơn 0.
- **Dữ liệu:** Giá trị hàng đủ điều kiện sau giảm giá theo từng mặt hàng là 300.000 đồng.
- **Bước thực hiện:** Mở giỏ hàng; nhập mã `SHIPFREE`; chọn áp dụng mã.
- **Kết quả kỳ vọng:** Mã được chấp nhận; phí giao hàng bằng 0; tổng tiền được tính lại theo quy tắc thanh toán đã xác nhận; giá trị hàng hóa không bị thay đổi bởi thao tác miễn phí giao hàng.
- **Bằng chứng:** Mã đơn, ảnh phần tóm tắt thanh toán và dữ liệu phí giao hàng sau khi áp dụng.

Kết quả kỳ vọng nên có thể xác minh độc lập. “Hiển thị thành công” không đủ nếu quy tắc còn yêu cầu tổng tiền phải được tính lại. Ngược lại, không đưa vào kỳ vọng các chi tiết chưa có trong yêu cầu, chẳng hạn thứ tự tính thuế, cách cộng dồn với mã khác hoặc nội dung chính xác của thông báo, trừ khi chúng đã được xác nhận.

## 5. Ưu tiên kiểm thử theo rủi ro

Không phải mọi điều kiện đều có tác động như nhau. Khi nguồn lực hạn chế, ưu tiên kiểm thử dựa trên:

- **Mức độ tác động:** lỗi có thể gây sai tiền, mất dữ liệu, vi phạm quyền truy cập hoặc làm gián đoạn giao dịch đến mức nào?
- **Khả năng xảy ra:** quy tắc có được dùng thường xuyên, phụ thuộc nhiều hệ thống hoặc từng có lỗi tương tự không?
- **Khả năng phát hiện và phục hồi:** lỗi có dễ bị bỏ sót, khó truy vết hoặc khó khôi phục không?
- **Độ phức tạp:** có nhiều điều kiện kết hợp, trạng thái hoặc tích hợp bên ngoài không?

Với mã miễn phí giao hàng, điều kiện ngưỡng và tính toán tổng tiền có thể được ưu tiên cao vì sai lệch ảnh hưởng trực tiếp đến số tiền khách hàng phải trả. Điều kiện hết hạn cũng cần được kiểm tra kỹ vì có thể phụ thuộc thời gian và múi giờ. Một lỗi chỉ ảnh hưởng đến cách diễn đạt thông báo có thể có mức ưu tiên thấp hơn, trừ khi thông báo đó là yêu cầu pháp lý hoặc có vai trò quan trọng trong việc giúp người dùng khắc phục lỗi.

Ghi rõ lý do xếp ưu tiên để nhóm có thể điều chỉnh khi mức độ ảnh hưởng hoặc dữ liệu sử dụng thay đổi. Ưu tiên không thay thế việc truy vết: một tiêu chí rủi ro thấp vẫn cần được ghi nhận và có quyết định kiểm thử phù hợp.

## 6. Quản lý điểm chưa rõ trong acceptance criteria

Một tiêu chí chưa đủ rõ không nên được biến thành kỳ vọng do người viết test tự suy đoán. Hãy ghi câu hỏi cụ thể, tác động đến kiểm thử và người cần xác nhận. Ví dụ:

| Điểm chưa rõ | Câu hỏi cần xác nhận | Vì sao ảnh hưởng đến kiểm thử |
|---|---|---|
| Giá trị đơn dùng trước hay sau giảm giá? | Ngưỡng 300.000 đồng được tính trên giá niêm yết hay giá sau giảm giá từng mặt hàng? | Thay đổi dữ liệu biên và kết quả chấp nhận |
| Thời hạn mã | Mã hết hạn theo múi giờ nào và có hiệu lực đến hết hay không đến thời điểm hết hạn? | Thay đổi các ca kiểm thử thời gian biên |
| Khách hàng đủ điều kiện | Nhóm khách hàng được xác định từ trường dữ liệu hoặc quy tắc nào? | Cần dữ liệu và trạng thái tài khoản xác định |
| Giỏ hàng thay đổi sau áp dụng | Hệ thống giữ mã, tự gỡ hay yêu cầu áp dụng lại? | Quyết định mô hình trạng thái và kết quả kỳ vọng |
| Thông báo từ chối | Có thông báo riêng cho từng nguyên nhân hay dùng một thông báo chung? | Ảnh hưởng đến bảng quyết định và xác minh giao diện |

Khi chưa nhận được câu trả lời, đánh dấu tiêu chí là chưa rõ hoặc bị chặn theo quy trình dự án. Nếu cần dùng giả định để tiếp tục phân tích, ghi giả định riêng, người xác nhận và thời hạn xác nhận; không trình bày giả định như yêu cầu đã được phê duyệt.

## 7. Duy trì truy vết và đánh giá độ bao phủ

Truy vết hai chiều giúp trả lời hai câu hỏi: mỗi acceptance criteria đã có kiểm thử nào xác minh, và mỗi test case đang xác minh yêu cầu nào? Một ma trận đơn giản có thể như sau:

| Acceptance criteria | Điều kiện kiểm thử | Test case | Trạng thái bao phủ |
|---|---|---|---|
| AC-SHIP-01 | Đủ điều kiện, giá trị đúng ngưỡng | TC-SHIP-002 | Có |
| AC-SHIP-01 | Đủ điều kiện, giá trị trên ngưỡng | TC-SHIP-003 | Có |
| AC-SHIP-02 | Giá trị ngay dưới ngưỡng | TC-SHIP-001 | Có |
| AC-SHIP-03 | Địa chỉ ngoài phạm vi | TC-SHIP-004 | Có |
| AC-SHIP-04 | Mã hết hạn | TC-SHIP-005 | Có |
| AC-SHIP-04 | Khách hàng không đủ điều kiện | TC-SHIP-006 | Có |

Không đánh giá độ bao phủ chỉ bằng số lượng test case. Hãy xem xét ít nhất các khía cạnh sau:

1. **Bao phủ tiêu chí:** mỗi tiêu chí đã được liên kết với một hoặc nhiều test case chưa?
2. **Bao phủ nhánh quyết định:** các kết quả chấp nhận và từ chối quan trọng đã được kiểm tra chưa?
3. **Bao phủ dữ liệu:** các lớp tương đương và giá trị biên có rủi ro đã được đại diện chưa?
4. **Bao phủ trạng thái:** các trạng thái và chuyển trạng thái được yêu cầu đã được kiểm tra chưa?
5. **Bao phủ rủi ro:** các luồng có tác động cao đã có kiểm thử với mức ưu tiên phù hợp chưa?

Khi acceptance criteria thay đổi, dùng liên kết truy vết để xác định test case cần sửa, thêm hoặc loại bỏ. Đồng thời kiểm tra các test case phụ thuộc vào cùng quy tắc để tránh một thay đổi nhỏ làm mất bao phủ ở nơi khác.

## 8. Lỗi thường gặp và cách khắc phục

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng từ mơ hồ như “nhanh”, “hợp lệ”, “dễ dùng” mà không có định nghĩa | Người kiểm thử diễn giải khác nhau | Chuyển thành ngưỡng, điều kiện hoặc hành vi quan sát được; hỏi chủ sở hữu khi chưa có quy tắc |
| Chỉ kiểm tra luồng thành công | Bỏ sót nhánh từ chối và dữ liệu bất thường | Phân lớp đầu vào, lập bảng quyết định và chọn trường hợp âm tính có ý nghĩa |
| Chọn dữ liệu ngẫu nhiên quanh ngưỡng | Có thể bỏ qua đúng điểm chuyển | Kiểm tra ngay dưới, tại và ngay trên biên theo độ chính xác dữ liệu |
| Gộp nhiều nguyên nhân vào một test case | Khó xác định nguyên nhân khi thất bại | Tách theo điều kiện quyết định và giữ liên kết tới tiêu chí nguồn |
| Kỳ vọng chỉ ghi “thành công” | Không biết phải xác minh điều gì | Nêu rõ thông báo, trạng thái, dữ liệu và tác động liên quan |
| Tự giả định phần yêu cầu còn thiếu | Test case có thể kiểm tra sai quy tắc | Ghi câu hỏi, giả định và trạng thái xác nhận rõ ràng |
| Không cập nhật liên kết khi yêu cầu đổi | Test case cũ tiếp tục chạy nhưng không còn đúng mục đích | Duy trì ma trận truy vết và rà soát tác động của thay đổi |

## 9. Checklist trước khi chuyển sang thực thi

- [ ] Mỗi test case có liên kết đến acceptance criteria hoặc quy tắc nguồn.
- [ ] Các tiêu chí ghép đã được phân rã thành điều kiện có thể kiểm tra.
- [ ] Điều kiện trước, hành động và kết quả kỳ vọng được diễn đạt rõ ràng.
- [ ] Dữ liệu kiểm thử đại diện cho các lớp tương đương và giá trị biên quan trọng.
- [ ] Các tổ hợp điều kiện và nhánh quyết định quan trọng đã được xem xét.
- [ ] Các trạng thái và chuyển trạng thái được yêu cầu đã có kiểm thử tương ứng.
- [ ] Kết quả kỳ vọng nêu rõ điều cần quan sát và có thể xác minh.
- [ ] Điểm chưa rõ và giả định được ghi nhận để xác nhận.
- [ ] Mức ưu tiên phản ánh tác động và khả năng xảy ra của rủi ro.
- [ ] Ma trận truy vết cho thấy tiêu chí nào đã có kiểm thử và tiêu chí nào còn thiếu.

Khi checklist này đạt yêu cầu, bộ test case có thể được chuyển sang bước chuẩn bị dữ liệu và thực thi. Nếu tiêu chí nguồn vẫn mơ hồ hoặc thiếu quy tắc quyết định, cần xử lý điểm chưa rõ trước khi xem kết quả kiểm thử là bằng chứng chấp nhận.
