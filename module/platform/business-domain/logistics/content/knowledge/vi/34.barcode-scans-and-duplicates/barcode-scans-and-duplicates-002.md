# Xác định một lượt thao tác hợp lệ từ mã kiện và ngữ cảnh công việc

> **Trọng tâm bài học:** Xác định lượt nhận, chia tuyến hoặc giao nhận có hiệu lực bằng mã kiện gắn với ý định, công việc và chặng xử lý cụ thể. **Nguyên tắc cốt lõi:** Chỉ tạo hiệu lực khi đủ điều kiện nghiệp vụ và bằng chứng; gửi lại hay quét lại cùng lượt không được làm tăng số kiện, chuyển trách nhiệm hoặc ghi nhận tiền lần hai.

## Mục tiêu học tập

- Phân biệt lần đọc mã, yêu cầu thao tác và lượt nghiệp vụ có hiệu lực trên cùng một kiện.
- Xác định bộ ngữ cảnh đủ để phân biệt gửi lại, quét lại và một lượt xử lý mới.
- Phân loại yêu cầu thành chấp nhận mới, đã ghi nhận, chờ đối chiếu, từ chối hoặc xung đột bằng quy tắc rõ ràng.
- Tính số kiện đã nhận hoặc đã chia từ kết quả còn hiệu lực, kể cả khi có quét trùng và dữ liệu đến sai thứ tự.
- Viết tiêu chí nghiệm thu cho thao tác đồng thời, ngoại tuyến và giao một phần mà không suy diễn kết quả COD từ nhật ký quét.

## 1. Tiếng “bíp” chưa phải là một nghiệp vụ đã hoàn thành

Một nhân viên quét cùng mã kiện ở cửa nhận hàng, bàn chia tuyến và cửa xuất kho. Ba lần đọc mã này có thể tương ứng với ba thao tác hợp lệ. Ngược lại, nhân viên quét hai lần tại cùng bàn chia tuyến vì chưa thấy màn hình phản hồi thì có thể chỉ có một thao tác được ghi nhận. Không thể kết luận bằng riêng mã kiện hay khoảng cách giữa hai lần quét.

Trong nghiệp vụ logistics, câu hỏi cần trả lời là:

> Kiện nào đang được ai xử lý, trong công việc nào, tại điểm nào của hành trình, và có đủ điều kiện để xác nhận kết quả của công việc đó chưa?

Bài học này tập trung vào cách đặc tả một lượt thao tác nghiệp vụ hợp lệ từ dữ liệu quét mã. Phạm vi là luồng hàng hóa thông thường: tiếp nhận đơn, nhận hàng vào kho, chia kiện, trung chuyển, giao nhận, thu hộ và hoàn hàng. Nhật ký quét là bằng chứng quan trọng nhưng không tự nó thay thế chứng từ bàn giao, bằng chứng giao hàng hoặc bảng kê COD.

Kết quả phân tích cần giúp vận hành phân biệt được năm tình huống: thao tác mới hợp lệ, gửi lại kết quả đã ghi nhận, dữ liệu chưa đủ để quyết định, thao tác không được phép thực hiện trong ngữ cảnh hiện tại và xung đột cần xử lý.

## 2. Xác định đúng đối tượng trước khi xét tính hợp lệ

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao không đồng nhất

| Đối tượng | Ý nghĩa trong bài học | Vì sao phải phân biệt khi quét |
|---|---|---|
| Đơn hàng | Nhu cầu giao hàng của khách, có thể gồm nhiều sản phẩm và nhiều kiện | Một kiện đã tới kho không chứng minh toàn bộ đơn đã tới kho |
| Kiện hàng | Đơn vị vật lý được đóng gói, có định danh kiện để theo dõi | Đây thường là đối tượng trực tiếp của một lần quét mã kiện |
| Vận đơn | Hồ sơ vận chuyển liên kết các bên, dịch vụ và các kiện theo mô hình của doanh nghiệp | Mã vận đơn không mặc nhiên xác định được một kiện khi có nhiều kiện |
| Lần giao | Một nỗ lực giao hàng cụ thể cho người nhận | Cùng kiện có thể được mang đi giao nhiều lần; lần giao trước không được ghi đè bằng lần sau |
| Công việc xử lý | Phạm vi vận hành được giao, như nhận từ chuyến xe, chia tuyến hoặc bàn giao cho người giao | Xác định người được làm, danh sách kiện, điểm thao tác và thời hạn thực hiện |

Mô hình một vận đơn tương ứng một hay nhiều kiện phải được xác nhận trong phạm vi triển khai. Không suy quan hệ này từ hình dạng mã vạch. Bài học dùng ví dụ một vận đơn có thể liên kết nhiều kiện để làm rõ rủi ro đếm nhầm.

Nếu màn hình yêu cầu quét **mã kiện** nhưng người dùng đọc **mã vận đơn**, hệ thống cần nhận diện đúng loại mã. Nếu mã đó liên kết nhiều kiện, không tự chọn một kiện hoặc đánh dấu tất cả đã xử lý. Có thể hướng dẫn người dùng quét nhãn kiện; chỉ cho phép mở rộng thành thao tác theo lô nếu quy trình đó được thiết kế và phê duyệt riêng.

### 2.2. Tách ba lớp ghi nhận

1. **Lần đọc mã:** máy đọc được một chuỗi ký tự. Chuỗi đó có thể sai loại, chưa ánh xạ được hoặc không thuộc công việc.
2. **Yêu cầu thao tác:** ứng dụng gắn lần đọc với ý định nghiệp vụ, chẳng hạn “xác nhận nhận kiện tại kho B trong công việc NH-07”.
3. **Lượt thao tác nghiệp vụ:** kết quả đã được đánh giá theo quy tắc và được ghi vào lịch sử nghiệp vụ. Chỉ kết quả được chấp nhận mới tạo hiệu lực tương ứng.

Một lần đọc bị từ chối vẫn đáng lưu trong nhật ký phục vụ xử lý sai sót, nhưng không được cộng vào số kiện đã nhận. Một yêu cầu gửi lại nhiều lần có thể chỉ tham chiếu đến một lượt thao tác đã được chấp nhận.

## 3. Ngữ cảnh tối thiểu của một yêu cầu thao tác

Không nên yêu cầu nhân viên nhập lại mọi trường sau mỗi lần quét. Phần lớn ngữ cảnh có thể lấy từ công việc đang mở, thiết bị và tài khoản đã đăng nhập. Tuy nhiên, đặc tả phải chỉ ra nguồn của mỗi trường và cách xử lý khi nguồn đó thiếu hoặc mâu thuẫn.

| Nhóm dữ liệu | Ví dụ | Câu hỏi nghiệp vụ cần trả lời |
|---|---|---|
| Định danh hàng | Mã nhãn được đọc, loại mã, định danh kiện sau ánh xạ | Có xác định duy nhất kiện đang xử lý không? |
| Ý định thao tác | Nhận vào kho, chia tuyến, xếp chuyến, bàn giao, xác nhận giao | Người dùng đang xác nhận việc gì, không chỉ đang đọc vật gì? |
| Công việc cụ thể | Mã việc nhận hàng, danh sách bàn giao, chuyến xe, tuyến giao | Kiện này có thuộc phạm vi được phép xử lý không? |
| Chặng hoặc vòng xử lý | Chặng kho A → kho B, vòng giao lại, luồng hoàn hàng | Có phải một hoạt động mới trên hành trình hay lặp lại kết quả cũ? |
| Điểm xử lý và bên liên quan | Kho nhận, cửa xuất, người bàn giao, người nhận trách nhiệm | Vật và trách nhiệm đang chuyển từ đâu sang đâu? |
| Người và thiết bị | Người thực hiện, vai trò, ca làm, thiết bị | Có quyền thực hiện đúng thao tác trong công việc này không? |
| Thời gian | Thời điểm thực hiện khai báo, thời điểm máy chủ nhận | Việc xảy ra khi nào và dữ liệu đến khi nào? |
| Dấu vết gửi nhận | Mã sự kiện, mã yêu cầu, mã kết quả đã xác nhận | Đây là yêu cầu mới hay bản gửi lại? |
| Trạng thái và phiên bản | Trạng thái kiện, phiên bản công việc hoặc bảng kê được dùng | Người thực hiện đang dựa trên dữ liệu nào? |
| Bằng chứng bắt buộc | Đối chiếu bảng kê, xác nhận hai bên, ảnh hoặc chữ ký theo quy trình | Đủ cơ sở xác nhận kết quả và trách nhiệm chưa? |

Chỉ thu thập dữ liệu, hình ảnh và thông tin cá nhân cần thiết cho quy trình. Không đưa toàn bộ chứng từ hay thông tin người nhận vào mọi dòng nhật ký quét; liên kết tới hồ sơ có quyền truy cập phù hợp khi cần đối chiếu.

### 3.1. Ngữ cảnh phải có ý nghĩa nghiệp vụ

“Cùng thiết bị” không phải là “cùng thao tác”. Một kiện có thể được bàn giao qua hai thiết bị khác nhau trong cùng một công việc. Ngược lại, một thiết bị có thể nhận kiện tại kho rồi sau đó dùng để xuất kiện trong công việc khác.

Một ví dụ về khóa nhận diện lượt thao tác ở mức nghiệp vụ:

```text
(định_danh_kiện, loại_thao_tác, mã_lượt_công_việc)
```

`mã_lượt_công_việc` ở đây phải phân biệt được lần nhận, chặng hoặc vòng xử lý liên quan. Nếu mã công việc quá rộng, có thể cần bổ sung mã chặng hoặc mã vòng. Ví dụ một tuyến giao dùng lặp lại hằng ngày không thay thế được định danh lần giao cụ thể.

Đây không phải công thức áp dụng nguyên xi cho mọi nghiệp vụ. Với bàn giao hai bên, khóa lượt bàn giao có thể chung cho cả hai xác nhận; vai trò xác nhận được lưu ở các thành phần của lượt đó. Với giao hàng một phần, phải gắn kết quả với phạm vi kiện hoặc dòng hàng thực sự được giao. Cần chốt đơn vị hiệu lực trước rồi mới chọn khóa nhận diện.

### 3.2. Không dùng thời gian làm căn cứ duy nhất

Quy tắc “cùng mã trong 30 giây là trùng” có thể giúp thiết bị giảm đọc lặp, nhưng không đủ để quyết định nghiệp vụ:

- Bản gửi lại sau mất mạng có thể tới sau nhiều phút hoặc nhiều giờ mà vẫn là kết quả cũ.
- Một lần nhận và một lần chia tuyến có thể diễn ra sát nhau nhưng là hai công việc khác nhau.
- Một kiện quay lại kho sau giao không thành có thể cần một lần nhận mới trong luồng hoàn hoặc giao lại.
- Đồng hồ thiết bị có thể lệch; thứ tự máy chủ nhận dữ liệu có thể khác thứ tự thực tế.

Thời gian là dữ kiện đối chiếu. Khi cần giới hạn hiệu lực công việc hoặc nhận dữ liệu muộn, phải đặc tả rõ mốc thời gian nào được sử dụng và cách xử lý sai lệch, không ngầm xem giờ thiết bị là sự thật duy nhất.

## 4. Một lượt hợp lệ cần vượt qua những điều kiện nào?

Có thể mô tả tính hợp lệ bằng một tập điều kiện đồng thời. Một mã kiện tồn tại chỉ đáp ứng điều kiện nhận diện, chưa đáp ứng toàn bộ nghiệp vụ.

### 4.1. Nhận diện đúng kiện

- Loại mã phù hợp với thao tác.
- Mã ánh xạ duy nhất tới kiện trong hệ thống hoặc trong phạm vi nhãn được quản lý.
- Nhãn thay thế, nếu có, cùng trỏ tới định danh kiện đã được xác minh; thay nhãn không tự tạo kiện mới.
- Mã không tồn tại hoặc ánh xạ mơ hồ phải có kết quả rõ ràng, không cộng tạm như đã nhận.

Nếu doanh nghiệp cho tái sử dụng một số loại nhãn, cần thêm phạm vi hiệu lực để phân biệt các đối tượng qua thời gian. Không áp dụng mặc định “chuỗi ký tự giống nhau nghĩa là cùng một kiện suốt đời” khi quy trình thực tế không bảo đảm điều đó.

### 4.2. Đúng việc, đúng điểm và đúng người

- Công việc đang ở trạng thái cho phép xử lý.
- Kiện thuộc danh sách hoặc đủ điều kiện được bổ sung theo quy trình đã duyệt.
- Người thực hiện có vai trò và phân công phù hợp.
- Điểm thao tác khớp với điểm nhận hoặc điểm xuất của công việc.
- Các bên liên quan đã được xác định nếu thao tác có chuyển trách nhiệm.

Ví dụ, kiện có mặt ở kho B nhưng thuộc một chuyến chưa được tiếp nhận là một sai lệch cần xử lý. Nhân viên không nên được xem là đã nhận hợp lệ chỉ vì chọn thủ công một chuyến bất kỳ cho vừa màn hình.

### 4.3. Đúng thứ tự và đúng điều kiện trạng thái

Phải xác định trạng thái cho phép của **kiện trong chặng liên quan**, không chỉ trạng thái tổng của đơn hàng. Một kiện có thể đã được nhận tại kho nhưng chưa được phân tuyến. Một đơn có thể có kiện đang giao và kiện còn tại kho.

Ví dụ quy tắc giả định:

| Thao tác | Điều kiện trước | Hiệu lực khi được chấp nhận |
|---|---|---|
| Nhận tại kho B | Có việc nhận từ chuyến T-07, kiện có trong danh sách, đủ bằng chứng nhận | Ghi nhận kiện đã được nhận tại B trong việc đó |
| Chia vào tuyến R-03 | Kiện đã được nhận tại B, tuyến nhận kiện đang mở | Ghi nhận kết quả chia tuyến cho vòng xử lý hiện tại |
| Bàn giao cho người giao | Kiện đúng tuyến, danh sách bàn giao đủ điều kiện, các xác nhận bắt buộc hoàn tất | Chuyển trách nhiệm theo quy tắc bàn giao đã chốt |
| Xác nhận giao thành công | Đúng lần giao, đủ bằng chứng giao, phạm vi thực giao rõ ràng | Ghi kết quả giao cho đúng kiện/phần hàng, không tự hoàn tất phần còn lại |

Các quy tắc trên là ví dụ học tập, không phải trạng thái chuẩn bắt buộc cho mọi hãng vận chuyển. Khi phân tích thực tế, phải chốt rõ thời điểm chuyển trách nhiệm: ngay khi một bên quét, sau khi hai bên xác nhận hay sau bước đối chiếu chứng từ. Không để phần mềm và vận hành hiểu khác nhau.

### 4.4. Đủ bằng chứng và chưa tạo hiệu lực trước đó

Một lần quét có thể chứng minh đã đọc nhãn tại một điểm, nhưng không tự chứng minh bên nhận đã kiểm đếm đủ, hàng nguyên vẹn hoặc người nhận cuối đã nhận hàng. Bằng chứng cần thiết phụ thuộc thao tác.

Ngoài ra, hệ thống phải kiểm tra kết quả tương đương đã có hay chưa. Nếu cùng kiện đã được xác nhận nhận trong cùng một lượt công việc, yêu cầu tiếp theo không được tạo thêm một kiện nhận hoặc một lần chuyển trách nhiệm nữa.

## 5. Phân loại kết quả thay vì chỉ trả về “thành công/thất bại”

| Kết quả xử lý | Ý nghĩa | Có tạo hiệu lực nghiệp vụ mới? | Phản hồi vận hành nên có |
|---|---|---|---|
| Chấp nhận mới | Đủ điều kiện, chưa có kết quả tương đương | Có | Việc gì đã được xác nhận, kiện nào, công việc nào |
| Đã ghi nhận | Cùng lượt thao tác đã được chấp nhận trước đó | Không | Tham chiếu kết quả cũ; không yêu cầu quét tiếp để “cho chắc” |
| Chờ đối chiếu | Chưa đủ dữ liệu, thứ tự hoặc bằng chứng để quyết định | Chưa | Lý do chờ, ai xử lý, hàng được đặt ở đâu theo quy trình |
| Từ chối | Sai loại mã, sai việc, không có quyền hoặc vi phạm điều kiện đã xác định | Không | Lý do cụ thể và bước xử lý được phép |
| Xung đột cần xử lý | Các yêu cầu cạnh tranh hoặc bằng chứng mâu thuẫn | Không tự tạo thêm hiệu lực | Kết quả hiện có, điểm mâu thuẫn và đầu mối giải quyết |

Tên mã phản hồi có thể khác, nhưng ý nghĩa phải thống nhất giữa màn hình quét, báo cáo và nhật ký. “Đã lưu trên thiết bị” hoặc “đã gửi” không được hiển thị giống “đã được hệ thống chấp nhận”.

Một phản hồi “đã ghi nhận” chỉ phù hợp khi có kết quả đã chấp nhận để tham chiếu. Nếu bản trước còn chờ đối chiếu, bản gửi lại vẫn đang chờ, không được nâng thành thành công chỉ vì tìm thấy mã sự kiện.

## 6. Phân biệt gửi lại, quét lại và thao tác mới

### 6.1. Cùng sự kiện được gửi lại

Nhân viên quét kiện, hệ thống đã ghi nhận nhưng phản hồi bị mất. Ứng dụng gửi lại cùng mã sự kiện. Nếu nội dung và ngữ cảnh nhất quán, hệ thống trả lại kết quả đã có, không tạo hiệu lực lần hai.

Mã sự kiện nhận diện bản ghi phát sinh; không phải bằng chứng duy nhất rằng nghiệp vụ hợp lệ. Một sự kiện chưa được xử lý vẫn phải qua các điều kiện nghiệp vụ. Nếu cùng mã sự kiện đi kèm dữ liệu khác nhau, cần báo mâu thuẫn và giữ dấu vết để đối chiếu, không âm thầm thay nội dung đã ghi nhận.

### 6.2. Hai lần đọc khác nhau cho cùng lượt nghiệp vụ

Nhân viên quét lại bằng thiết bị khác hoặc tạo lần đọc mới vì không thấy phản hồi. Hai mã sự kiện khác nhau vẫn có thể cùng xác nhận một kiện trong một lượt nhận hàng. Khi đó, lần sau có thể là “đã ghi nhận” ở mức nghiệp vụ, dù không phải cùng bản tin.

Đây là lý do phải phân biệt:

- **Nhận diện sự kiện:** tránh xử lý lặp một bản gửi.
- **Nhận diện lượt nghiệp vụ:** tránh ghi nhiều kết quả cho cùng đơn vị công việc.

Chỉ làm lớp đầu không đủ để ngăn đếm trùng. Chỉ làm lớp sau mà bỏ nhật ký sự kiện lại khiến vận hành khó biết lần đọc nào đã xảy ra và vì sao có nhiều phản hồi.

### 6.3. Cùng kiện nhưng thuộc một lượt hợp lệ mới

Kiện được nhận tại kho B trong việc NH-07, sau đó được chia tuyến trong việc CT-03. Hai thao tác có thể đều hợp lệ vì khác ý nghĩa và công việc.

Sau một lần giao không thành, kiện trở lại kho và được nhận trong việc nhận hoàn NH-H02 được mở đúng quy trình. Lần quét nhận này không bị coi là trùng với NH-07 chỉ vì mã kiện giống nhau. Tuy vậy, một mã công việc mới không tự làm thao tác trở nên hợp lệ: chặng, trạng thái và chứng từ vẫn phải phù hợp.

### 6.4. Cùng phạm vi nhưng đổi ý định không phải là bản trùng

Nếu kiện đã chia vào tuyến R-03 và có yêu cầu chia sang R-04 trong cùng vòng xử lý, đó là yêu cầu đổi kết quả hoặc xung đột, không phải một bản trùng vô hại. Cần quy trình điều chỉnh có quyền, lý do và lịch sử. Không dùng nguyên tắc “kết quả đến sau ghi đè kết quả đến trước”.

## 7. Mô hình hóa luồng quyết định và điểm tạo hiệu lực

Một luồng phân tích có thể diễn đạt như sau:

```mermaid
flowchart TD
    A["Đọc mã và lấy ngữ cảnh công việc"] --> B{"Đúng loại mã và xác định duy nhất kiện?"}
    B -->|Không| F["Từ chối và hướng dẫn xử lý đúng"]
    B -->|Có| C{"Đối chiếu mã sự kiện và nội dung"}
    C -->|Đã có, cùng nội dung| H["Trả trạng thái hiện có, không tạo thêm hiệu lực"]
    C -->|Đã có, khác nội dung| I["Xung đột, giữ dấu vết để đối chiếu"]
    C -->|Sự kiện mới| D{"Đúng quyền, công việc, điểm và phạm vi kiện?"}
    D -->|Không| F
    D -->|Có| E{"Kết quả của cùng lượt nghiệp vụ đã có?"}
    E -->|Đã chấp nhận và nhất quán| J["Đã ghi nhận, tham chiếu kết quả gốc"]
    E -->|Nội dung mâu thuẫn| I
    E -->|Chưa có hiệu lực| K{"Đủ trạng thái trước và bằng chứng?"}
    K -->|Chưa đủ, được phép bổ sung| L["Chờ đối chiếu, chưa cộng số kiện"]
    K -->|Vi phạm điều kiện đã chốt| F
    K -->|Đủ| M["Chấp nhận mới và ghi một hiệu lực"]
```

Luồng này diễn tả các câu hỏi nghiệp vụ, không bắt buộc một thứ tự triển khai kỹ thuật duy nhất. Việc tra kết quả cũ vẫn phải tuân thủ quyền xem. Quan trọng nhất là quyết định chấp nhận và ghi hiệu lực phải nhất quán khi hai thiết bị thao tác gần như đồng thời.

### 7.1. Hai thiết bị cùng quét

Hai người cùng quét kiện K-01 để nhận trong NH-07. Cả hai có thể chưa thấy kết quả của nhau trên màn hình. Yêu cầu nghiệm thu phải bảo đảm cuối cùng chỉ có một hiệu lực nhận cho `(K-01, NH-07, nhận vào kho)`. Yêu cầu còn lại tham chiếu kết quả đó, hoặc nhận trạng thái đang xử lý rồi được trả kết quả cuối cùng.

Không coi hai thiết bị là hai “lượt” độc lập để cộng hai kiện. Cũng không được đánh rơi cả hai yêu cầu chỉ vì chúng xảy ra gần nhau. Nếu hai yêu cầu khác nội dung, chẳng hạn khác điểm nhận, cần xử lý mâu thuẫn thay vì tự gộp.

### 7.2. Chấp nhận một phần của công việc

Một việc nhận có ba kiện, đã nhận hợp lệ hai kiện. Có thể hiển thị “đã nhận 2/3 kiện” mà chưa được đóng toàn bộ việc. Việc cho phép đóng thiếu phải có quy tắc riêng: ghi nhận thiếu, lý do, bên chịu trách nhiệm và người có quyền xác nhận ngoại lệ.

Không đặt trạng thái “đơn hàng đã nhận đủ” từ một lần quét thành công. Số kiện nhận được tính từ các kết quả hiệu lực khác nhau trong đúng phạm vi, không lấy tổng số dòng nhật ký hoặc tổng số tiếng bíp.

```text
Số kiện nhận hợp lệ của NH-07
= số định danh kiện khác nhau có hiệu lực nhận còn hiệu lực trong NH-07
```

Nếu một kết quả bị điều chỉnh theo quy trình, báo cáo phải phản ánh hiệu lực sau điều chỉnh và vẫn giữ lịch sử ban đầu. Không xóa dấu vết để làm các con số khớp nhau.

## 8. Mất kết nối và cập nhật sai thứ tự

### 8.1. Khi làm việc ngoại tuyến

Thiết bị có thể lưu lần đọc và ngữ cảnh tại thời điểm thực hiện. Nhưng nếu chưa thể kiểm tra quyền, tình trạng công việc hoặc kết quả đã ghi ở thiết bị khác, trạng thái nên là “đã lưu, chờ xác nhận” theo khả năng được phép của quy trình, không phải chắc chắn thành công.

Khi đồng bộ, cần đối chiếu ít nhất:

- Công việc và danh sách kiện mà thiết bị đã dùng có còn phù hợp không?
- Có kết quả tương đương đã được ghi nhận từ nguồn khác không?
- Công việc đã bị đóng, hủy hoặc đổi phân công trong thời gian mất mạng chưa?
- Bằng chứng bắt buộc có đi cùng hoặc có thể truy xuất được không?
- Thời điểm khai báo có đủ tin cậy để xét ngoại lệ dữ liệu tới muộn không?

Phải chốt trước cách xử lý công việc đã đóng nhưng dữ liệu được khai báo là phát sinh trước khi đóng. Có thể cần chờ đối chiếu với bảng kê và xác nhận người phụ trách. Không tự mở lại công việc chỉ theo giờ trên thiết bị, cũng không loại bỏ mọi dữ liệu muộn bất kể bằng chứng.

Trong thời gian chờ, vị trí đặt hàng và người đang giữ trách nhiệm phải rõ theo quy trình ngoại lệ. “Chưa cập nhật được phần mềm” không có nghĩa hàng hóa không có người chịu trách nhiệm.

### 8.2. Khi sự kiện tới sai thứ tự

Ví dụ hệ thống nhận yêu cầu “chia tuyến” trước yêu cầu “nhận vào kho”. Có ít nhất hai khả năng: nhận hàng đã thực hiện nhưng chưa đồng bộ, hoặc kiện thật sự bị xử lý sai bước.

Không tự sinh một lần nhận hàng giả để làm hợp lệ lần chia tuyến. Có thể giữ yêu cầu chia tuyến ở trạng thái chờ với lý do thiếu điều kiện trước. Khi dữ liệu nhận hàng tới, hệ thống đánh giá lại dựa trên công việc, chặng, thời gian và bằng chứng liên quan. Nếu được chấp nhận sau đối chiếu, chỉ tạo một hiệu lực chia tuyến. Nếu không chứng minh được quan hệ hợp lệ, chuyển xử lý ngoại lệ.

Thứ tự nghiệp vụ không chỉ là sắp xếp các dòng theo thời gian. Một sự kiện “nhận hoàn” tới muộn cũng không được tự kéo trạng thái của một vòng giao mới quay về quá khứ. Cần xác định sự kiện thuộc chặng hoặc vòng nào trước khi quyết định ảnh hưởng đến trạng thái hiện tại.

## 9. Sản phẩm mẫu: từ nhật ký quét đến bộ quy tắc nghiệm thu

### 9.1. Dữ kiện và quy tắc giả định

Đơn ĐH-341 có hai kiện K-341-A và K-341-B, cùng liên kết vận đơn VĐ-341. Việc NH-07 nhận hai kiện này từ chuyến T-07 tại kho B. Việc CT-03 chia các kiện đã nhận vào tuyến R-03. Cả hai việc đang mở; nhân viên Lan được phân công hợp lệ.

Quy tắc của tình huống:

1. Trong NH-07, mỗi kiện chỉ có một hiệu lực nhận tại kho B.
2. Trong CT-03, chỉ chia tuyến sau khi có hiệu lực nhận tại B cho đúng chặng; mỗi kiện có một kết quả tuyến đang có hiệu lực trong vòng này.
3. Quét mã kiện và đối chiếu bảng kê là điều kiện xác nhận nhận trong ví dụ. Không có tranh chấp vật lý hoặc thiếu bằng chứng ở những dòng được nêu là đủ điều kiện.
4. Yêu cầu chia tuyến đến trước dữ liệu nhận được giữ chờ đối chiếu. Khi điều kiện nhận được xác nhận, yêu cầu chờ được đánh giá lại, không yêu cầu nhân viên tạo thêm một lượt nghiệp vụ.
5. Số liệu dưới đây chỉ xét hai công việc này. Không suy từ kết quả nhận sang kết quả giao hoặc thu COD.

### 9.2. Nhật ký yêu cầu và kết quả kỳ vọng

| Thứ tự máy chủ nhận | Mã sự kiện | Yêu cầu | Kết quả kỳ vọng | Hiệu lực mới |
|---|---|---|---|---|
| 1 | EV-01 | Nhận K-341-A trong NH-07, đúng kho và đủ bằng chứng | Chấp nhận mới | Nhận A trong NH-07 |
| 2 | EV-01 | Gửi lại nguyên nội dung dòng 1 do mất phản hồi | Trả kết quả EV-01 đã có | Không |
| 3 | EV-02 | Thiết bị khác quét nhận K-341-A trong cùng NH-07, cùng nội dung nghiệp vụ | Đã ghi nhận, tham chiếu lượt nhận A | Không |
| 4 | EV-03 | Chia K-341-A vào R-03 trong CT-03 | Chấp nhận mới | Chia tuyến A trong CT-03 |
| 5 | EV-04 | Chia K-341-B trong CT-03; dữ liệu nhận B chưa có | Chờ đối chiếu điều kiện nhận | Chưa |
| 6 | EV-05 | Nhận K-341-B trong NH-07, đúng kho và đủ bằng chứng | Chấp nhận mới; kích hoạt đánh giá lại EV-04 | Nhận B trong NH-07 |

Theo quy tắc và dữ kiện đã cho, EV-04 sau khi được đánh giá lại có đủ điều kiện và được chấp nhận đúng một lần. Trước khi hoàn tất đánh giá lại, CT-03 vẫn hiển thị một kiện đã chia và một yêu cầu chờ. Sau khi hoàn tất, số liệu là:

- NH-07: **2/2 kiện được nhận**, dù có bốn lượt truyền yêu cầu nhận tới máy chủ ở các dòng 1, 2, 3 và 6.
- CT-03: **2/2 kiện được chia tuyến**, gồm kết quả EV-03 và EV-04 sau đối chiếu.
- ĐH-341: có thể suy được hai kiện đã tới kho B và được chia tuyến theo phạm vi ví dụ; **không** có căn cứ đánh dấu đã giao thành công hay đã thu tiền.

Nếu công việc nhận yêu cầu thêm xác nhận của bên giao mà chưa có, phải thay kết quả “chấp nhận mới” bằng trạng thái chờ tương ứng. Không dùng kết luận của ví dụ ngoài các giả định đã nêu.

### 9.3. Những biến thể không được gộp nhầm

| Biến thể độc lập | Cách hiểu |
|---|---|
| Quét VĐ-341 tại màn hình yêu cầu mã kiện | Có hai kiện liên quan; chưa xác định duy nhất kiện, không cộng nhận cả hai |
| Cùng K-341-A nhưng thao tác nhận tại kho khác với NH-07 | Sai ngữ cảnh hoặc xung đột; không phải bản trùng để âm thầm bỏ qua |
| Cùng K-341-A được nhận trong công việc hoàn hàng mới có đủ điều kiện | Có thể là lượt mới, không trùng với lượt nhận của chặng cũ |
| Cùng EV-01 nhưng nội dung đổi thành K-341-B | Mâu thuẫn định danh sự kiện và nội dung; không ghi đè EV-01 |
| Cùng K-341-A, cùng CT-03 nhưng đổi tuyến đích sang R-04 | Yêu cầu điều chỉnh kết quả, cần quyền và quy trình riêng |

### 9.4. Bộ đầu ra và lý do chọn thiết kế

Bộ đầu ra bàn giao của tình huống gồm: năm quy tắc ở mục 9.1, bảng quyết định cho toàn bộ EV-01 đến EV-05 ở mục 9.2, các nhánh ngoại lệ ở mục 9.3 và bộ tiêu chí nghiệm thu tại mục 11. Mỗi kết quả phải truy được kiện, loại thao tác, lượt công việc, mã sự kiện nguồn, bằng chứng liên quan và hiệu lực được tạo hoặc được tham chiếu. Khi EV-04 đổi từ chờ sang chấp nhận, lịch sử phải giữ cả lý do chờ ban đầu lẫn căn cứ đánh giá lại.

| Điểm phân tích thiết kế | Lựa chọn trong sản phẩm mẫu | Lý do và cách kiểm chứng |
|---|---|---|
| Đơn vị hiệu lực | Nhận theo từng kiện trong NH-07; chia theo từng kiện trong CT-03 | Hai kiện cùng vận đơn vẫn được xử lý riêng; quét VĐ-341 không làm số nhận tăng từ 0 lên 2 |
| Hai lớp nhận diện | Mã sự kiện nhận biết bản gửi lại; kiện + thao tác + lượt công việc nhận biết lượt nghiệp vụ | EV-01 gửi lại và EV-02 là hai loại lặp khác nhau nhưng đều không tạo thêm hiệu lực nhận A |
| Điểm tạo hiệu lực | Chỉ tính khi quyết định chấp nhận đã được ghi nhận; chờ không được tính | Trước khi EV-04 được đánh giá lại, CT-03 chỉ đạt 1/2; sau đó mới đạt 2/2 |
| Ranh giới trách nhiệm | Nhận và chia không tự xác nhận giao hoặc thu tiền | Báo cáo cuối ví dụ chỉ kết luận về kho và tuyến; phải có hồ sơ lần giao và khoản thu riêng cho bước sau |

## 10. Tác động đến giao một phần, bằng chứng giao và COD

Khi chuyển sang giao nhận cuối, đơn vị thao tác cần rõ hơn “quét vận đơn”. Một lần giao có thể mang nhiều kiện nhưng chỉ giao được một phần. Ví dụ K-341-A được giao thành công trong lần giao LG-01, còn K-341-B không được bàn giao cho người nhận. Lượt xác nhận phải chỉ ra A đã giao, B chưa giao, lý do phần chưa giao và bằng chứng tương ứng. Không lan kết quả thành công của A sang toàn bộ đơn hoặc tất cả kiện thuộc vận đơn.

Quét lại A trong LG-01 không tạo một lần giao thành công thứ hai. Nếu tổ chức lần giao LG-02 cho B, phải tạo phạm vi công việc mới phù hợp; không sửa kết quả cũ của LG-01 để mất lịch sử.

COD là một chiều nghiệp vụ liên quan nhưng khác với quét hàng:

- Quét xác nhận kiện không tự chứng minh đã nhận tiền.
- Bằng chứng giao hàng không tự chứng minh tiền đã được nộp về quỹ.
- Số tiền phải thu và số tiền đã thu phải gắn với phạm vi giao thực tế theo chính sách phân bổ của doanh nghiệp, không tự chia đều theo số kiện.
- Gửi lại sự kiện không được tạo thêm khoản thu; khoản thu cần định danh, đối chiếu và lịch sử riêng.
- Nếu tiền thực thu lệch số phải thu, ghi rõ phần lệch và chuyển đối chiếu bảng kê COD. Không sửa số kiện đã giao hoặc đánh dấu đã tất toán chỉ để xóa chênh lệch tiền.

Khi phân tích, nên thể hiện riêng kết quả vật lý, trách nhiệm giữ hàng, kết quả lần giao và đối soát tiền. Màn hình có thể trình bày chúng cạnh nhau, nhưng một tiếng bíp không được tự hoàn tất mọi chiều trạng thái.

## 11. Chuyển quy tắc thành tiêu chí nghiệm thu

Các tiêu chí dưới đây dùng dữ kiện giả định ở mục 9, trừ khi có nêu điều kiện khác. Chúng tập trung vào kết quả vận hành, không ép một thiết kế công nghệ cụ thể.

### 11.1. Lượt nhận hợp lệ đầu tiên

**Cho trước:** NH-07 đang mở, K-341-A chưa được nhận, Lan có quyền tại kho B và đủ bằng chứng theo quy tắc.

**Khi:** Lan quét đúng mã kiện và xác nhận nhận trong NH-07.

**Thì:** hệ thống ghi một hiệu lực nhận A, liên kết người thực hiện và công việc, tăng số kiện nhận hợp lệ từ 0 lên 1, đồng thời trả kết quả cho đúng yêu cầu. Không tự ghi kết quả chia tuyến, giao hàng hoặc COD.

### 11.2. Mất phản hồi và gửi lại

**Cho trước:** EV-01 đã được chấp nhận nhưng thiết bị chưa nhận phản hồi.

**Khi:** EV-01 được gửi lại với cùng nội dung.

**Thì:** hệ thống tham chiếu kết quả đã có, số kiện nhận không đổi, không phát sinh lần chuyển trách nhiệm mới và nhân viên biết không cần quét thêm.

### 11.3. Mã sự kiện khác nhưng cùng lượt nhận

**Cho trước:** A đã được nhận trong NH-07.

**Khi:** một thiết bị có quyền gửi EV-02 cho cùng kiện, cùng loại thao tác và cùng lượt công việc.

**Thì:** kết quả cho biết đã ghi nhận, truy được lượt nhận gốc, không tăng số kiện. Nhật ký vẫn giữ lần đọc mới để giải thích việc quét lại.

### 11.4. Hai yêu cầu đồng thời

**Cho trước:** A chưa được nhận trong NH-07.

**Khi:** hai thiết bị hợp lệ cùng yêu cầu nhận A trong NH-07 với nội dung nhất quán.

**Thì:** sau khi xử lý hoàn tất chỉ có một hiệu lực nhận và số kiện tăng đúng một; cả hai thiết bị đều có kết quả cuối cùng có thể đối chiếu. Không phụ thuộc việc người dùng tự làm mới màn hình để tránh đếm trùng.

### 11.5. Nhầm mã và nhầm công việc

**Cho trước:** màn hình đang nhận mã kiện của NH-07.

**Khi:** quét VĐ-341 hoặc một kiện không thuộc phạm vi được phép nhận.

**Thì:** không tạo hiệu lực nhận. Phản hồi phân biệt được “sai loại mã/chưa xác định kiện” với “kiện không thuộc công việc”; hướng dẫn bước xử lý đúng thay vì thông báo lỗi chung.

### 11.6. Dữ liệu đến sai thứ tự

**Cho trước:** chưa có hiệu lực nhận B, yêu cầu chia B trong CT-03 đã tới.

**Khi:** điều kiện nhận còn thiếu.

**Thì:** yêu cầu chia được giữ chờ theo quy tắc của tình huống, không làm tăng số kiện chia và không sinh sự kiện nhận giả. Khi EV-05 tới và đủ điều kiện, yêu cầu chờ được đánh giá lại, ghi hiệu lực tối đa một lần; nhật ký thể hiện lý do và kết quả đối chiếu.

### 11.7. Lưu ngoại tuyến rồi gặp thay đổi công việc

**Cho trước:** thiết bị đã lưu một yêu cầu nhưng chưa có xác nhận; công việc sau đó bị đóng hoặc thay đổi.

**Khi:** thiết bị kết nối lại và gửi dữ liệu.

**Thì:** hệ thống không chỉ dựa vào trạng thái cục bộ để báo thành công. Yêu cầu được đánh giá theo chính sách dữ liệu muộn đã chốt, có kết quả chấp nhận, chờ hoặc từ chối rõ ràng; báo cáo không cộng dữ liệu đang chờ như đã hoàn tất.

### 11.8. Giao một phần và khoản thu không tăng do quét lại

**Cho trước:** chỉ A đã có kết quả giao thành công trong LG-01; B chưa giao; hồ sơ khoản thu nếu có đã được liên kết đúng phạm vi.

**Khi:** xác nhận của A được gửi lại.

**Thì:** không xuất hiện kết quả giao thứ hai, B vẫn chưa giao, không tạo thêm khoản thu COD và không thay đổi trạng thái đối soát tiền chỉ vì nhận thêm bản gửi.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cộng một kiện sau mỗi tiếng bíp | Nhầm lần đọc với hiệu lực; quét lại khiến số nhận vượt bảng kê | Sai: ba lần đọc A là ba kiện. Đúng: đếm định danh kiện có hiệu lực nhận còn hiệu lực trong cùng công việc, giữ nhật ký các lần đọc riêng |
| Xem mọi lần quét cùng mã là trùng vĩnh viễn | Không xét chặng và vòng xử lý; loại nhầm lần nhận hoàn hoặc nhận tại kho sau | Gắn kiện với loại thao tác và lượt công việc hợp lệ; nhận NH-H08 được xét riêng với NH-08, vẫn kiểm tra trạng thái và chứng từ |
| Chỉ chống gửi lại theo mã sự kiện | Hai thiết bị có mã sự kiện khác nhau; cùng lượt nhận vẫn bị tính hai lần | Đối chiếu thêm đơn vị hiệu lực nghiệp vụ; yêu cầu sau tham chiếu lượt đã chấp nhận thay vì tăng số kiện |
| Nhận mã vận đơn rồi đánh dấu tất cả kiện đã nhận | Bỏ qua quan hệ một vận đơn nhiều kiện; báo đủ dù hàng còn thiếu | Kiểm tra loại mã và ánh xạ duy nhất; yêu cầu quét nhãn kiện hoặc chuyển sang quy trình nhận theo lô đã duyệt |
| Hiển thị “đã lưu ngoại tuyến” như “nhận thành công” | Chưa kiểm tra công việc đã đóng hay kết quả từ nguồn khác; kho dựa vào số liệu chưa xác nhận | Hiển thị “đã lưu, chờ xác nhận”; khi kết nối lại đối chiếu công việc, phiên bản và bằng chứng rồi mới cập nhật số hiệu lực |
| Tự sinh lần nhận còn thiếu để hợp lệ hóa dữ liệu chia đến trước | Dùng thứ tự dữ liệu thay cho bằng chứng vật lý; che mất sai lệch bàn giao | Giữ yêu cầu chia ở trạng thái chờ có lý do và người xử lý; chỉ đánh giá lại khi có bằng chứng nhận đúng chặng |
| Quét giao A rồi hoàn tất đơn, COD hoặc ghi đè kết quả tuyến cũ | Gộp phạm vi và chiều trạng thái; B bị báo giao nhầm, tiền lệch bị che hoặc mất lịch sử điều chỉnh | Ghi rõ phạm vi thực giao, lần giao và hồ sơ khoản thu riêng; thay tuyến dùng quy trình điều chỉnh có quyền, lý do và lịch sử |

## Bài thực hành

Sáu bài sau **độc lập**, không cộng dồn với nhau hay với sản phẩm mẫu. Trình bày kết quả theo cột: đơn vị thao tác, ngữ cảnh đã có/còn thiếu, kết quả xử lý và ảnh hưởng đến số kiện. Mọi mã dưới đây là dữ kiện giả định dành cho học tập.

1. **Nhận diện quét lại.** Việc nhận NH-08 đang mở, có một kiện K-801. K-801 đã được nhận hợp lệ. Nhân viên khác được phân công hợp lệ, dùng thiết bị khác quét nhận lại K-801 trong NH-08 bằng một mã sự kiện mới; nội dung nghiệp vụ không đổi. Xuất một dòng quyết định và thông báo ngắn cho người quét, kèm số kiện nhận sau xử lý.
2. **Phân biệt lượt mới.** Cùng K-801 được quét nhận trong việc nhận hoàn NH-H08 sau một lần giao không thành. NH-H08 hợp lệ, đúng kho, đúng người, đủ bằng chứng; chưa có hiệu lực nhận hoàn trong việc này. Chỉ rõ bộ ngữ cảnh phân biệt lượt này với lần nhận cũ, kết quả được tạo và lịch sử phải giữ.
3. **Mã không xác định duy nhất kiện.** Việc nhận NH-09 có hai kiện K-901 và K-902 cùng vận đơn VĐ-09. Chưa kiện nào được nhận. Nhân viên quét VĐ-09 ở màn hình chỉ chấp nhận mã kiện. Viết phản hồi, số kiện nhận và bước tiếp theo được phép; không giả định đã có quy trình nhận theo lô.
4. **Thiếu bằng chứng giao.** Một yêu cầu xác nhận giao đến máy chủ. Mã kiện tồn tại và người thao tác có tài khoản hợp lệ, nhưng yêu cầu không chỉ ra lần giao và chưa có bằng chứng giao hàng bắt buộc. Quy tắc của bài cho phép giữ chờ bổ sung khi thiếu các dữ liệu này. Lập danh sách cần bổ sung và một tiêu chí Cho trước–Khi–Thì, bảo đảm chưa tạo hiệu lực giao hay khoản thu.
5. **Gửi lại khi đang chờ.** K-1001 đang được giữ chờ đối chiếu trong một yêu cầu chia tuyến vì chưa có bằng chứng nhận hàng của đúng chặng. Cùng yêu cầu được gửi lại nguyên nội dung. Sau đó dữ liệu nhận đúng chặng tới, được chấp nhận, công việc chia vẫn mở và các điều kiện khác đều đủ. Viết kết quả tại hai thời điểm, số hiệu lực chia được phép tạo và dấu vết cần lưu.
6. **Thiết kế nghiệm thu tổng hợp.** Đơn ĐH-611 có hai kiện K-611-A, K-611-B thuộc VĐ-611. Trong lần giao LG-611, chỉ A thực giao và có đủ bằng chứng; B chưa giao. Chính sách của tình huống phân bổ COD phải thu cho phần A là 300.000 đồng, phần B là 200.000 đồng. Hồ sơ khoản thu TH-611 ghi thực thu 280.000 đồng cho A, chưa có chứng từ nộp quỹ. Xác nhận giao A được gửi lại nguyên nội dung hai lần. Quy tắc cho phép ghi nhận kết quả giao vật lý có đủ bằng chứng và mở đối chiếu chênh lệch tiền riêng. Lập bảng kết quả cuối cho A, B, LG-611 và TH-611; tính chênh lệch cho phần đã giao và viết ba tiêu chí nghiệm thu về gửi lại, giao một phần, đối chiếu COD.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Bài 1:** Đây là lần đọc mới nhưng cùng lượt nhận nghiệp vụ `(K-801, nhận vào kho, NH-08)`. Trả “đã ghi nhận” tham chiếu kết quả cũ; NH-08 vẫn có một kiện nhận hợp lệ, không cộng thêm. Thông báo có thể là “K-801 đã được nhận trong NH-08; không tăng số kiện”. Khác thiết bị và mã sự kiện không làm phát sinh lượt nhận mới vì ý định và phạm vi không đổi.
2. **Bài 2:** Đây là lượt mới vì khác công việc và vòng xử lý, đồng thời các điều kiện đã được đề bài xác nhận. Ngữ cảnh cần thể hiện K-801, nhận hoàn, NH-H08, chặng hoàn liên quan và kho nhận. Chấp nhận một hiệu lực nhận hoàn trong NH-H08; không sửa lịch sử nhận ban đầu hay lần giao không thành vì đó là các hoạt động đã xảy ra ở phạm vi khác.
3. **Bài 3:** Mã vận đơn chưa xác định được duy nhất kiện theo thao tác đang mở. Phản hồi “Đây là mã vận đơn gồm hai kiện; hãy quét nhãn kiện cần nhận”. Không tự nhận cả hai; NH-09 vẫn có 0/2 kiện nhận. Chỉ quét đúng nhãn kiện theo quy trình hiện hành, không tự mở rộng thành nhận theo lô khi đề chưa cho phép.
4. **Bài 4:** Cần bổ sung định danh lần giao, phạm vi thực giao, liên kết kiện với lần giao, phân công và quyền thực hiện, bằng chứng giao bắt buộc theo quy trình. **Cho trước** yêu cầu thiếu lần giao và bằng chứng; **Khi** yêu cầu được tiếp nhận; **Thì** giữ chờ bổ sung theo quy tắc bài, nêu rõ phần thiếu, không tạo hiệu lực giao và không suy ra có khoản thu. Tài khoản hợp lệ chỉ xác nhận danh tính, chưa chứng minh quyền trên lần giao hay việc hàng đã được nhận.
5. **Bài 5:** Khi gửi lại, trả trạng thái đang chờ kèm tham chiếu yêu cầu gốc; số hiệu lực chia mới bằng 0. Khi dữ liệu nhận đúng chặng đã được chấp nhận và các điều kiện khác đủ, đánh giá lại yêu cầu chờ và tạo đúng một hiệu lực chia. Lưu lý do chờ, các lần gửi lại, liên kết kết quả nhận và quyết định sau đối chiếu; không yêu cầu tạo thêm lượt chia vì ý định ban đầu vẫn đang được xử lý.
6. **Bài 6:** Bảng kết quả cuối có thể ghi như sau:

   | Đối tượng | Kết quả cuối trong phạm vi bài | Căn cứ |
   |---|---|---|
   | K-611-A | Một kết quả giao thành công trong LG-611 | Phạm vi thực giao và bằng chứng đủ; hai bản gửi lại không tạo giao mới |
   | K-611-B | Chưa giao; không tạo lần giao khác nếu chưa được mở theo quy trình | Không có bằng chứng đã bàn giao B cho người nhận |
   | LG-611 | Giao một phần, 1/2 kiện | Không hoàn tất toàn bộ đơn hay vận đơn từ kết quả riêng của A |
   | TH-611 | Thực thu 280.000 đồng, thiếu 20.000 đồng so với 300.000 đồng của A; chờ đối chiếu, chưa xác nhận nộp quỹ | 200.000 đồng của B là phần chưa giao, không cộng vào chênh lệch của A; chưa có chứng từ nộp quỹ |

   Ba tiêu chí nghiệm thu:
   - **Cho trước** A đã được ghi nhận giao và TH-611 đã tồn tại; **Khi** xác nhận A gửi lại hai lần; **Thì** vẫn một kết quả giao A và một hồ sơ khoản thu TH-611, không cộng thêm 280.000 đồng cho mỗi bản gửi.
   - **Cho trước** chỉ A có bằng chứng giao; **Khi** tổng hợp LG-611; **Thì** báo 1/2 kiện, B chưa giao và không đánh dấu toàn bộ ĐH-611 hoặc VĐ-611 giao thành công.
   - **Cho trước** phần A phải thu 300.000 đồng nhưng thực thu 280.000 đồng; **Khi** đối chiếu COD; **Thì** ghi thiếu 20.000 đồng, chuyển xử lý chênh lệch, giữ riêng kết quả giao vật lý và chưa ghi đã nộp quỹ. Cách tách này giữ được sự thật về cả hàng và tiền thay vì sửa một chiều để làm khớp chiều khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một chuỗi mã đọc được chưa đủ để xác nhận hàng đã được bàn giao?
2. Mã sự kiện và khóa lượt nghiệp vụ giải quyết hai loại lặp khác nhau như thế nào?
3. Vì sao quy tắc “cùng mã trong 30 giây là trùng” không thể là quy tắc nghiệp vụ duy nhất?
4. Nếu công việc có ba kiện và một kiện được quét năm lần, có thể báo đã nhận đủ không? Cần đếm trên dữ liệu nào?
5. Điều gì xảy ra nếu coi mọi dữ liệu đến muộn là mới nhất và cho ghi đè trạng thái hiện tại?
6. Khi hai yêu cầu có cùng mã sự kiện nhưng khác kiện, vì sao không được tự lấy bản đến sau?
7. Bằng chứng giao hàng, kết quả thu COD và chứng từ nộp quỹ có thể thay thế nhau không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Mã chỉ giúp nhận diện đối tượng; còn phải có đúng công việc, quyền, chặng, trạng thái và bằng chứng bàn giao bắt buộc. Một lần đọc có thể xảy ra trước kiểm đếm hoặc trước xác nhận của bên nhận nên chưa chứng minh đã chuyển trách nhiệm.
2. Mã sự kiện nhận diện một bản ghi phát sinh được gửi lại; khóa lượt nghiệp vụ nhận diện đơn vị hiệu lực, chẳng hạn cùng kiện và cùng lượt nhận. Hai mã sự kiện khác nhau vẫn có thể thuộc một lượt, nên cần cả hai lớp để không xử lý lặp bản tin và không đếm trùng công việc.
3. Bản gửi lại có thể tới rất muộn, trong khi nhận và chia tuyến có thể xảy ra sát nhau nhưng là hai thao tác khác nhau. Khoảng thời gian chỉ hỗ trợ giảm đọc lặp hoặc đối chiếu; ngữ cảnh và kết quả đã có mới quyết định hiệu lực.
4. Không. Nếu chỉ một kiện có hiệu lực nhận thì báo 1/3, dù có năm dòng quét. Cần đếm các định danh kiện khác nhau có hiệu lực nhận còn hiệu lực trong đúng công việc, không đếm số yêu cầu hay tiếng bíp.
5. Có thể kéo trạng thái của vòng giao mới về chặng cũ hoặc che một kết quả đã xác nhận. Phải xác định chặng, vòng xử lý, điều kiện trước và bằng chứng của sự kiện muộn; thời điểm máy chủ nhận không tự quyết định trạng thái nào đúng.
6. Đây là mâu thuẫn giữa định danh sự kiện và nội dung, không phải hai phiên bản tự do thay thế. Giữ kết quả đã có và lưu xung đột để người có quyền đối chiếu; ghi đè sẽ làm mất căn cứ biết kiện nào thực sự đã được xử lý.
7. Không. Chúng lần lượt chứng minh kết quả giao, việc thu tiền theo phạm vi và việc bàn giao tiền về quỹ. Mỗi chiều cần hồ sơ và đối chiếu riêng, vì hàng đã giao vẫn có thể thiếu tiền hoặc tiền thu chưa được nộp.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận loại mã được phép quét và kết quả khi mã vận đơn liên kết nhiều kiện, không tự chọn hoặc cộng nhận tất cả.
- [ ] Nêu rõ đơn vị hiệu lực, gồm kiện, loại thao tác, lượt công việc và chặng hoặc vòng khi cần.
- [ ] Kiểm tra quyền, phân công, điểm thao tác và trạng thái công việc trước khi tạo hiệu lực mới.
- [ ] Quy định bằng chứng và thời điểm chuyển trách nhiệm; không dùng tiếng bíp làm thay xác nhận bắt buộc.
- [ ] Thử cả gửi lại cùng mã sự kiện và quét lại bằng mã sự kiện khác; số hiệu lực không tăng nếu cùng lượt.
- [ ] Thử hai thiết bị thao tác đồng thời; cuối cùng chỉ một hiệu lực được tính và cả hai nhận kết quả đối chiếu được.
- [ ] Giữ dữ liệu chờ ngoài số kiện hoàn tất; gửi lại yêu cầu đang chờ không biến thành “đã ghi nhận thành công”.
- [ ] Thử mất kết nối, công việc bị đóng và dữ liệu đến sai thứ tự theo chính sách đã chốt; không tự sinh nghiệp vụ còn thiếu.
- [ ] Kiểm tra giao một phần và nhận hoàn: không lan trạng thái sang kiện còn lại, không loại nhầm lượt mới hợp lệ.
- [ ] Đối chiếu COD theo phần thực giao, không nhân khoản thu do gửi lại và không suy nộp quỹ từ bằng chứng giao hàng.
- [ ] Truy được kết quả gốc, lý do chờ hoặc từ chối, căn cứ đánh giá lại và lịch sử điều chỉnh; hồ sơ nhạy cảm chỉ được liên kết theo quyền cần thiết.

## Kết luận

Một lượt thao tác hợp lệ không được định nghĩa bằng “một lần quét một mã”. Nó được xác định bằng đúng đối tượng vật lý, đúng ý định, đúng lượt công việc, đủ điều kiện và bằng chứng, cùng một điểm tạo hiệu lực rõ ràng. Khóa sự kiện giúp nhận biết bản gửi lại; ngữ cảnh nghiệp vụ giúp nhận biết kết quả lặp và phân biệt nó với một công việc mới thực sự.

Khi các phân biệt này được đặc tả rõ, kho và đội giao nhận có thể quét lại khi cần mà không làm tăng số kiện, không chuyển trách nhiệm hai lần và không tạo thêm khoản thu. Ngược lại, những lần nhận, giao lại hoặc nhận hoàn có thật vẫn được ghi nhận đầy đủ thay vì bị loại nhầm vì “mã đã từng quét”.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của GS1. Liên kết dẫn tới cổng tiêu chuẩn chính thức để tra theo đúng tên tài liệu và phiên bản doanh nghiệp áp dụng; các mã việc và quy tắc chấp nhận trong bài là giả định học tập, không phải yêu cầu nguyên văn của GS1.

1. [GS1 EPCIS Standard](https://www.gs1.org/standards) — Tra cấu trúc sự kiện truy xuất về đối tượng, thời gian, địa điểm và bối cảnh nghiệp vụ để thiết kế nhật ký có thể đối chiếu; không xem chuẩn chia sẻ sự kiện là bằng chứng tự đủ để chấp nhận thao tác.
2. [GS1 Core Business Vocabulary Standard](https://www.gs1.org/standards) — Tra từ vựng bước nghiệp vụ, tình trạng đối tượng và ngữ cảnh liên quan; dùng để thống nhất ý nghĩa sự kiện giữa các điểm bàn giao trước khi ánh xạ vào trạng thái nội bộ.
3. [GS1 General Specifications](https://www.gs1.org/standards) — Tra quy tắc các khóa định danh GS1 và mã vạch, đặc biệt SSCC cho đơn vị logistics; dùng để phân biệt định danh trên nhãn với phạm vi công việc, không suy một loại mã bắt buộc áp dụng cho mọi kiện.
