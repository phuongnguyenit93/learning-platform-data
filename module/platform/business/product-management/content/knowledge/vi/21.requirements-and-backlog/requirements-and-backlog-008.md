# Mô tả luồng ngoại lệ, quyền truy cập và quy tắc nghiệp vụ

> **Trọng tâm bài học:** biến luồng ngoại lệ, quyền truy cập và quy tắc nghiệp vụ thành kết quả dữ liệu cùng tiêu chí chấp nhận có thể đối chiếu. **Nguyên tắc cốt lõi:** mỗi hành động chỉ được ghi nhận khi quyền và điều kiện hiện hành đều hợp lệ; khi bị chặn hoặc chưa rõ kết quả, phải chỉ rõ dữ liệu đang ở đâu và người dùng được làm gì tiếp theo.

## Mục tiêu học tập

- Phân biệt luồng thay thế hợp lệ, luồng ngoại lệ và sự cố kỹ thuật trong một yêu cầu sản phẩm.
- Thiết kế ma trận quyền gắn với hành động, đối tượng, phạm vi và trạng thái hiện hành.
- Viết quy tắc nghiệp vụ có mã, đơn vị, giá trị biên và kết quả xác định.
- Chuyển tình huống thu hồi quyền, thao tác đồng thời và gửi lặp thành tiêu chí chấp nhận kiểm chứng được.
- Rà soát một backlog item để phát hiện điều kiện chưa chốt, rủi ro lộ dữ liệu và nhánh khôi phục còn thiếu.

Một yêu cầu như “người quản lý có thể duyệt đề nghị chi phí” mới mô tả phần dễ nhìn thấy của sản phẩm. Đội phát triển vẫn chưa biết điều gì xảy ra khi người quản lý duyệt đề nghị của chính mình, quyền của họ vừa bị thu hồi, người gửi đồng thời hủy đề nghị hoặc mạng ngắt sau khi hệ thống đã ghi nhận quyết định.

Trong quản lý sản phẩm, các chi tiết này quyết định sản phẩm có vận hành đúng với vấn đề của người dùng hay không. Nếu bỏ trống, mỗi bên sẽ tự điền một cách: thiết kế ẩn nút, kỹ thuật từ chối thao tác, bộ phận vận hành xử lý thủ công, còn người dùng không biết hồ sơ của mình đang ở đâu. Bài học này trình bày cách đưa luồng ngoại lệ, quyền truy cập và quy tắc nghiệp vụ vào đặc tả và backlog sao cho cả người dùng, thiết kế, kỹ thuật và kiểm thử có thể cùng đối chiếu.

## 1. Ba lớp thông tin cần tách rõ

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Luồng và kết quả | Người dùng làm gì, có những nhánh nào, cuối cùng dữ liệu ở trạng thái nào? | Người gửi hủy khi đề nghị còn chờ duyệt; người duyệt được báo rằng hồ sơ đã thay đổi. |
| Quyền truy cập | Ai được làm hành động nào trên đối tượng nào, trong phạm vi và điều kiện nào? | Trưởng nhóm chỉ duyệt đề nghị của nhóm mình và không được tự duyệt. |
| Quy tắc nghiệp vụ | Điều kiện nào làm một hành động hoặc dữ liệu hợp lệ? | Đề nghị vượt 5 triệu đồng phải được chuyển đến tài chính. |

Ba lớp có liên hệ nhưng không nên trộn thành một đoạn văn dài. Một quy tắc định tuyến có thể được nhiều luồng sử dụng; một điều kiện về quyền phải được áp dụng ở nhiều màn hình; một ngoại lệ có thể xuất phát từ thay đổi trạng thái chứ không phải lỗi dữ liệu.

Cũng cần phân biệt:

- **Luồng chính:** con đường thường gặp để đạt mục tiêu khi các điều kiện cần đã có.
- **Luồng thay thế hợp lệ:** một con đường khác vẫn đúng với nghiệp vụ, chẳng hạn tài chính duyệt thay vì trưởng nhóm vì số tiền thuộc tuyến tài chính.
- **Luồng ngoại lệ:** tình huống làm gián đoạn hoặc thay đổi kết quả mong đợi, chẳng hạn chứng từ chưa hợp lệ hoặc hồ sơ không còn chờ duyệt.
- **Sự cố kỹ thuật:** nguyên nhân từ hệ thống hay kết nối. Đặc tả sản phẩm cần mô tả ảnh hưởng và cách khôi phục cho người dùng, không chỉ ghi “hiện lỗi”.

Không phải ngoại lệ nào cũng là lỗi hệ thống. Hệ thống từ chối người không có quyền có thể là hành vi hoàn toàn đúng.

## 2. Chốt bối cảnh trước khi liệt kê trường hợp

Đặc tả ngoại lệ rất dễ phình to nếu chưa biết đối tượng và trạng thái nào thuộc phạm vi. Trước hết, xác định mục tiêu người dùng, dữ liệu quan trọng, các vai trò và ranh giới của tính năng.

### Tình huống xuyên suốt: duyệt đề nghị chi phí

Các con số và chính sách dưới đây là **giả định học tập**, không phải quy định kế toán hay quy định pháp luật.

Một công ty dùng sản phẩm nội bộ để nhân viên gửi đề nghị chi phí. Mỗi đề nghị thuộc đúng một tổ chức và một nhóm. Một tài khoản có thể mang nhiều vai trò, nhưng vai trò chỉ có hiệu lực trong phạm vi được giao.

- **Nhân viên:** tạo, sửa bản nháp của mình, gửi và hủy theo trạng thái cho phép.
- **Trưởng nhóm:** duyệt đề nghị thuộc nhóm được giao nếu số tiền nằm trong tuyến trưởng nhóm.
- **Tài chính:** duyệt đề nghị thuộc tổ chức được giao nếu số tiền nằm trong tuyến tài chính.
- Người có nhiều vai trò vẫn không được duyệt đề nghị do chính mình tạo.

Phạm vi bài học kết thúc ở quyết định duyệt, từ chối hoặc hủy. Thanh toán, hoàn tiền, quản lý thuế và quy trình ủy quyền người duyệt không thuộc tính năng đang đặc tả.

### Vòng đời đối tượng

| Trạng thái | Ý nghĩa | Chuyển trạng thái được phép |
|---|---|---|
| `DRAFT` | Bản nháp chưa gửi | Người tạo gửi thành `SUBMITTED` hoặc hủy thành `CANCELED`. |
| `SUBMITTED` | Đã gửi, đang chờ quyết định | Người duyệt hợp lệ chuyển thành `APPROVED` hoặc `REJECTED`; người tạo có thể hủy thành `CANCELED`. |
| `APPROVED` | Đã được duyệt | Không đổi trong phạm vi tính năng này. |
| `REJECTED` | Đã bị từ chối | Không đổi trong phạm vi tính năng này. |
| `CANCELED` | Đã bị hủy | Không đổi trong phạm vi tính năng này. |

Bản nháp được sửa nhưng vẫn là `DRAFT`. Sau khi gửi, nội dung đề nghị được cố định để làm căn cứ duyệt. Nếu một đề nghị đã bị từ chối cần sửa và gửi lại, người dùng tạo đề nghị mới có liên kết đến đề nghị cũ; không biến quyết định cũ thành một bản nháp.

Việc chốt trạng thái như trên giúp giải quyết câu hỏi cụ thể: “Đã duyệt rồi có được sửa số tiền không?” Câu trả lời của phiên bản này là không. Nếu sản phẩm muốn hỗ trợ sửa sau duyệt, đó là một yêu cầu mới cần quy trình và dấu vết thay đổi riêng.

## 3. Viết luồng chính đủ rõ để có điểm gắn ngoại lệ

Một luồng chính tốt cho biết đầu vào, điểm ra quyết định và kết quả sau cùng. Không cần mô tả từng thao tác rê chuột, nhưng phải có chỗ để gắn điều kiện quan trọng.

**Mã luồng:** `FLOW-APPROVE`  
**Mục tiêu:** người duyệt có thẩm quyền ghi nhận quyết định trên một đề nghị đang chờ.  
**Điều kiện đầu vào:** người dùng đã đăng nhập, có tư cách thành viên còn hiệu lực; đề nghị tồn tại và người dùng được xem trong phạm vi của mình.  
**Đầu vào quyết định:** mã đề nghị, phiên bản hồ sơ mà người dùng đã xem và quyết định muốn thực hiện.

1. Người duyệt mở đề nghị được phép xem.
2. Hệ thống hiển thị nội dung đã gửi, số tiền, nhóm, người tạo, trạng thái và tuyến duyệt tương ứng.
3. Người duyệt chọn duyệt hoặc từ chối. Nếu từ chối, họ nhập lý do theo quy tắc đã chốt.
4. Tại thời điểm ghi nhận, hệ thống kiểm tra lại quyền hiện hành, trạng thái, phiên bản và điều kiện nghiệp vụ.
5. Nếu hợp lệ, hệ thống ghi nhận một quyết định cùng người thực hiện, thời điểm và kết quả chuyển trạng thái.
6. Người dùng nhận được kết quả đã xác nhận; khi mở lại, trạng thái khớp với quyết định đã ghi nhận.

**Kết quả thành công:** đúng một chuyển trạng thái hợp lệ, có lịch sử quyết định tương ứng.  
**Bất biến cần giữ:** không tự duyệt; không vượt phạm vi tổ chức; không vừa duyệt vừa hủy cùng một lần xử lý; không ghi nhận hai quyết định khác nhau trên một đề nghị đã kết thúc.

“Kiểm tra lại ở bước 4” là yêu cầu về hành vi. Nó không buộc đội kỹ thuật chọn một cơ sở dữ liệu, ngôn ngữ hay cơ chế khóa cụ thể. Đặc tả nêu điều phải đúng; thiết kế kỹ thuật lựa chọn cách bảo đảm điều đó.

### Sơ đồ đối chiếu luồng và ngoại lệ

```mermaid
flowchart TD
    A["Người duyệt gửi quyết định"] --> B{"Còn quyền xem hồ sơ?"}
    B -->|Không| C["Không ghi quyết định; phản hồi không vượt quyền"]
    B -->|Có| D{"Trạng thái, phiên bản và thao tác lặp?"}
    D -->|Cùng thao tác đã ghi nhận| E["Trả kết quả hiện hành trong quyền xem"]
    D -->|Đã thay đổi hoặc kết thúc bởi thao tác khác| F["Không ghi đè; yêu cầu xem lại trạng thái"]
    D -->|Còn hợp lệ để quyết định| G{"Còn quyền quyết định và đủ điều kiện nghiệp vụ?"}
    G -->|Không| H["Không ghi quyết định; phản hồi trong quyền xem"]
    G -->|Có| I["Ghi quyết định và dấu vết đúng một lần"]
    I --> J{"Thiết bị nhận xác nhận?"}
    J -->|Có| K["Hiển thị kết quả đã xác nhận"]
    J -->|Chưa| L["Hiển thị chưa xác nhận; cho kiểm tra lại có kiểm soát"]
    L -->|Khi người dùng chọn thử lại| A
```

Sơ đồ là hợp đồng hành vi, không phải thứ tự gọi dịch vụ bắt buộc. Quyền và trạng thái vẫn phải đúng tại lúc ghi nhận; việc đã đi qua một ô kiểm tra không cho phép bỏ qua thay đổi xảy ra sau đó. Trả kết quả của cùng thao tác đã ghi chỉ cần quyền xem hiện tại, nhưng ghi quyết định mới cần cả quyền quyết định. Nhánh “chưa xác nhận” mô tả điều thiết bị biết, không tự tạo thêm trạng thái nghiệp vụ cho đề nghị.

## 4. Đặc tả ngoại lệ bằng kết quả và đường khôi phục

Ghi “nếu lỗi thì báo lỗi” không giúp triển khai hay kiểm thử. Mỗi ngoại lệ nên có ít nhất:

1. **Điểm phát sinh:** ở bước nào của luồng.
2. **Điều kiện kích hoạt:** sự kiện quan sát hoặc kiểm tra được.
3. **Phản ứng của sản phẩm:** chặn, yêu cầu sửa, chờ hay cho thử lại.
4. **Trạng thái dữ liệu sau xử lý:** điều gì đã được ghi, điều gì chưa.
5. **Thông tin và hành động tiếp theo cho người dùng.**

### Danh mục ngoại lệ cho tình huống mẫu

| Mã | Điều kiện | Hành vi và trạng thái cần bảo đảm | Phản hồi, cách tiếp tục |
|---|---|---|---|
| `EX-01` | Khi gửi, số tiền ngoài khoảng cho phép hoặc thiếu chứng từ | Không chuyển khỏi `DRAFT`; giữ các trường đã nhập còn sử dụng được. | Đánh dấu trường cần sửa, nêu điều kiện hợp lệ. |
| `EX-02` | Khi mở hoặc thao tác, người dùng không có quyền hiện hành | Không trả nội dung hay ghi nhận quyết định vượt quyền. | Thông báo trung tính và đưa về danh sách được phép xem. |
| `EX-03` | Người dùng từng có quyền duyệt nhưng bị thu hồi quyền trước bước ghi nhận | Không ghi quyết định theo quyền cũ. | Báo không thể thực hiện với quyền hiện tại; không hiển thị tiếp dữ liệu không còn được phép xem. |
| `EX-04` | Đề nghị đã bị người tạo hủy hoặc đã có quyết định khác | Không tạo thêm chuyển trạng thái. | Cập nhật trạng thái mới nếu người dùng vẫn có quyền xem; yêu cầu xem lại thay vì tự gửi lại quyết định. |
| `EX-05` | Mạng ngắt, phía người dùng chưa biết thao tác đã được ghi nhận hay chưa | Không khẳng định thất bại hoặc thành công khi chưa xác nhận; thao tác lặp tương đương không tạo quyết định thứ hai. | Hiện “Chưa xác nhận được kết quả”; cho kiểm tra lại trạng thái hoặc thử lại có kiểm soát. |
| `EX-06` | Hồ sơ còn chờ nhưng chưa có người duyệt hợp lệ theo tuyến | Giữ `SUBMITTED`; không tự mở rộng quyền cho một vai trò khác. | Báo đang chờ bố trí người duyệt; hướng người dùng đến kênh hỗ trợ đã được tổ chức phê duyệt. |
| `EX-07` | Lý do từ chối chỉ có khoảng trắng | Không đổi trạng thái; giữ nội dung biểu mẫu quyết định. | Yêu cầu nhập lý do có nội dung. |
| `EX-08` | Không thể ghi nhận quyết định một cách đầy đủ | Không xác nhận duyệt nếu chưa có quyết định bền vững và dấu vết quyết định tương ứng. | Báo chưa thể hoàn tất; cho kiểm tra lại hoặc thử lại theo thiết kế của `EX-05`. |

Một vài điểm cần chú ý:

- **Thất bại xác định khác kết quả chưa rõ.** Nếu hệ thống xác nhận dữ liệu không hợp lệ thì người dùng cần sửa. Nếu mất kết nối sau khi gửi thì thao tác có thể đã thành công; hướng dẫn nhấn liên tục có thể làm tình hình khó hiểu hơn.
- **Giữ dữ liệu có chọn lọc.** Giữ biểu mẫu hợp lệ để tránh nhập lại, nhưng không tiếp tục lưu hay hiển thị dữ liệu nhạy cảm khi quyền đã mất. Cách lưu tạm và thời hạn lưu phải được đội sản phẩm, kỹ thuật và bảo mật chốt theo loại dữ liệu.
- **Không đánh đổi an toàn để tránh chặn.** Khi không thể xác nhận quyền cho một quyết định quan trọng, sản phẩm không nên mặc định cho phép.
- **Phản hồi phải đi kèm hành động.** “Hồ sơ đã được cập nhật, hãy tải trạng thái mới” hữu ích hơn một mã lỗi không giải thích được bước tiếp theo.

Không nhất thiết đưa mọi ngoại lệ vào cùng một màn hình. Đặc tả cần thống nhất ý nghĩa và kết quả; bản thiết kế sẽ quyết định cách trình bày phù hợp cho từng nơi.

## 5. Quyền truy cập: từ tên vai trò đến điều kiện cho phép

“Chỉ quản lý được duyệt” còn thiếu nhiều thông tin. Một quyền đầy đủ cần xem xét:

> Chủ thể + hành động + đối tượng + phạm vi dữ liệu + điều kiện hiện hành.

Ví dụ: trưởng nhóm A được duyệt **đề nghị đang chờ**, thuộc **nhóm A trong tổ chức đang hoạt động**, có **số tiền không quá 5 triệu đồng**, và **không do chính người đó tạo**.

### Tách đăng nhập, xem và thay đổi

Đăng nhập xác định phiên làm việc của người dùng. Nó không tự cấp quyền đọc mọi dữ liệu hay thực hiện mọi hành động. Quyền xem một hồ sơ cũng không đồng nghĩa với quyền duyệt hồ sơ đó.

Mỗi yêu cầu cần chỉ rõ quyền đọc, tạo, sửa, gửi, hủy và ra quyết định. Nếu cần tải chứng từ, xuất danh sách hoặc xem lịch sử có thông tin nhạy cảm, hãy đặc tả chúng thành hành động riêng thay vì ngầm gộp vào “xem”.

### Ma trận quyền cho ví dụ

Tất cả ô được phép dưới đây vẫn cần thỏa mãn tư cách thành viên hiện hành và đúng phạm vi tổ chức. “Của mình” là người tạo đề nghị; “nhóm mình” là nhóm được giao quyền, không phải mọi nhóm có cùng tên.

| Hành động | Nhân viên | Trưởng nhóm | Tài chính | Điều kiện bổ sung |
|---|---|---|---|---|
| Tạo đề nghị | Có, cho chính mình | Chỉ khi đồng thời có vai trò nhân viên | Chỉ khi đồng thời có vai trò nhân viên | Tạo trong nhóm mà người dùng được phép gửi đề nghị. |
| Xem đề nghị của mình | Có | Theo quyền nhân viên nếu có | Theo quyền nhân viên nếu có | Bao gồm các trạng thái trong vòng đời đã nêu. |
| Sửa nội dung | Bản nháp của mình | Không tự có thêm quyền sửa | Không tự có thêm quyền sửa | Chỉ `DRAFT`. |
| Gửi hoặc hủy | Đề nghị của mình | Theo quyền nhân viên nếu có | Theo quyền nhân viên nếu có | Gửi từ `DRAFT`; hủy từ `DRAFT` hoặc `SUBMITTED`. |
| Xem để xét duyệt | Không | Đề nghị đã gửi, không phải của mình, thuộc tuyến trưởng nhóm trong nhóm được giao | Đề nghị đã gửi, không phải của mình, thuộc tuyến tài chính trong tổ chức được giao | Bao gồm xem lại quyết định trong phạm vi tuyến đó khi quyền còn hiệu lực; không bao gồm bản nháp của người khác. |
| Duyệt hoặc từ chối | Không | Theo tuyến trưởng nhóm | Theo tuyến tài chính | Chỉ `SUBMITTED`; cấm tự duyệt kể cả khi có nhiều vai trò. |

Trong phiên bản này, tài chính không được mặc nhiên duyệt đề nghị thuộc tuyến trưởng nhóm. Nếu tổ chức muốn cơ chế thay thế, cần một quy tắc ủy quyền rõ ràng: ai được ủy quyền, hiệu lực khi nào, phạm vi nào và lịch sử được lưu ra sao. Không suy ra quyền thay thế từ chức danh “cao hơn”.

### Nguyên tắc phòng vệ cần ghi vào yêu cầu

- Mặc định không cho phép nếu chưa có quy tắc cấp quyền phù hợp.
- Giới hạn quyền theo nhiệm vụ và dữ liệu thực sự cần dùng.
- Kiểm tra quyền ở nơi xử lý yêu cầu, không chỉ dựa vào việc ẩn nút trên giao diện.
- Áp dụng cùng chính sách cho các điểm truy cập có trong phạm vi sản phẩm, như màn hình chi tiết, danh sách và thao tác hàng loạt. Một nút bị ẩn không phải là bằng chứng dữ liệu đã được bảo vệ.
- Kiểm tra lại quyền khi ghi thay đổi. Quyền tại lúc mở màn hình có thể đã hết hiệu lực.
- Không trả dữ liệu của tổ chức khác; phản hồi từ chối không nên xác nhận sự tồn tại hay nội dung của đối tượng mà người dùng không được biết.
- Chỉ ghi thông tin cần thiết vào lịch sử và nhật ký; quyền đọc các bản ghi này cũng cần được giới hạn.

Việc xác minh các điều kiện trên phải dùng tài khoản và dữ liệu kiểm thử được cấp phép. Mục tiêu là chứng minh chính sách phòng vệ được thực thi, không phải thử vượt qua hệ thống thực tế.

## 6. Chuyển quy tắc nghiệp vụ thành điều kiện kiểm chứng được

Một quy tắc tốt có mã ổn định, điều kiện áp dụng, kết quả, ngoại lệ được phê duyệt và người chịu trách nhiệm nghiệp vụ. Tách **chính sách đã chốt** khỏi **giả định đang cần xác nhận**; không để câu hỏi mở xuất hiện như một yêu cầu sẵn sàng triển khai.

### Danh mục quy tắc của ví dụ

| Mã | Quy tắc |
|---|---|
| `BR-01` | Số tiền là số nguyên VND, từ 1 đến 20.000.000, tính cả hai đầu mút. Không quy đổi ngoại tệ trong phiên bản này. |
| `BR-02` | Chỉ được gửi đề nghị khi có chứng từ đáp ứng yêu cầu đính kèm đã chốt cho tính năng; nếu chưa chốt định dạng, dung lượng và điều kiện hợp lệ thì phần đính kèm chưa sẵn sàng triển khai. |
| `BR-03` | Số tiền từ 1 đến 5.000.000 thuộc tuyến trưởng nhóm; từ 5.000.001 đến 20.000.000 thuộc tuyến tài chính. |
| `BR-04` | Không ai được duyệt hoặc từ chối đề nghị do chính mình tạo, kể cả khi có nhiều vai trò. |
| `BR-05` | Chỉ đề nghị ở `SUBMITTED` mới được duyệt hoặc từ chối. Nội dung, nhóm và số tiền dùng để duyệt lấy từ bản đã gửi. |
| `BR-06` | Từ chối phải có lý do không rỗng sau khi loại khoảng trắng đầu và cuối. Giới hạn độ dài cần được chốt cùng thiết kế biểu mẫu. |
| `BR-07` | Mỗi đề nghị chỉ có một chuyển trạng thái kết thúc từ `SUBMITTED`: duyệt, từ chối hoặc hủy. Yêu cầu đến sau không được thay quyết định đã hoàn tất. |
| `BR-08` | Gửi lại cùng một thao tác quyết định tương đương không tạo bản ghi quyết định hay tác động nghiệp vụ lần hai. Chỉ trả lại kết quả chi tiết nếu người dùng vẫn được phép xem. |
| `BR-09` | Các trạng thái `APPROVED`, `REJECTED`, `CANCELED` là kết thúc trong phạm vi này. Sửa nội dung sau đó cần một đề nghị mới có liên kết đến đề nghị gốc. |

`BR-02` và `BR-06` minh họa cách ghi rõ khoảng trống. Một backlog item phụ thuộc vào định dạng chứng từ hoặc giới hạn biểu mẫu chưa chốt cần được làm rõ trước khi được coi là sẵn sàng. Không dùng câu “theo quy định” nếu không có nơi xác định quy định nào đang áp dụng.

### Ranh giới số học và đơn vị

So sánh hai câu sau:

- “Chi phí lớn cần tài chính duyệt.”
- “Đề nghị có tổng số tiền nguyên VND lớn hơn 5.000.000 và không vượt 20.000.000 thuộc tuyến tài chính.”

Câu thứ hai làm rõ đại lượng, đơn vị, phép so sánh và giới hạn. Các giá trị 5.000.000 và 5.000.001 thuộc hai tuyến khác nhau; người học không phải đoán “từ 5 triệu” có bao gồm đúng 5 triệu hay không.

Với sản phẩm thực tế, còn cần xác định tổng tiền tính trước hay sau thuế, cách làm tròn, thời điểm áp dụng chính sách và cách xử lý hồ sơ đang chờ khi ngưỡng thay đổi. Đây là quyết định nghiệp vụ, không nên để kỹ thuật tự chọn trong quá trình viết mã.

### Thứ tự giải quyết điều kiện

Khi nhiều điều kiện cùng xảy ra, một thứ tự xử lý thống nhất giúp tránh kết quả và thông báo mâu thuẫn. Với ví dụ này:

1. Xác định người dùng còn được truy cập phạm vi và hành động hay không. Nếu không, không tiết lộ thêm dữ liệu hồ sơ.
2. Nếu được truy cập, kiểm tra hồ sơ còn ở trạng thái và phiên bản phù hợp hay không.
3. Kiểm tra điều kiện riêng của quyết định, như lý do từ chối.
4. Ghi nhận kết quả một lần và trả trạng thái đã xác nhận.

Quy tắc cấm tự duyệt và giới hạn phạm vi luôn có hiệu lực. Việc một tài khoản có nhiều vai trò không làm mất các điều kiện cấm này.

## 7. Dùng bảng quyết định khi điều kiện bắt đầu giao nhau

Một đoạn văn dài khó cho thấy đã bỏ sót tổ hợp nào. Bảng quyết định giúp đội sản phẩm cùng rà soát những tổ hợp có ý nghĩa, không buộc liệt kê mọi tổ hợp toán học vô ích.

Giả sử đề nghị đang `SUBMITTED`, dữ liệu hợp lệ, người dùng và đề nghị cùng tổ chức, quyền chưa thay đổi:

| Tình huống | Số tiền | Vai trò và phạm vi người thao tác | Là người tạo? | Kết quả |
|---|---:|---|---|---|
| A | 5.000.000 VND | Trưởng nhóm đúng nhóm | Không | Được quyết định. |
| B | 5.000.001 VND | Trưởng nhóm đúng nhóm | Không | Không được quyết định; thuộc tuyến tài chính. |
| C | 5.000.001 VND | Tài chính đúng tổ chức | Không | Được quyết định. |
| D | 5.000.000 VND | Chỉ có vai trò tài chính đúng tổ chức | Không | Không được quyết định; không có quyền thay tuyến trưởng nhóm. |
| E | 5.000.000 VND | Trưởng nhóm của nhóm khác | Không | Không được quyết định. |
| F | 5.000.001 VND | Tài chính đúng tổ chức | Có | Không được quyết định; cấm tự duyệt. |
| G | 5.000.000 VND | Đồng thời là trưởng nhóm đúng nhóm và tài chính | Không | Được quyết định theo tuyến trưởng nhóm. |

Bảng này không thay ma trận quyền. Ma trận liệt kê quyền tổng quát; bảng quyết định làm rõ cách kết hợp điều kiện cho một hành động cụ thể.

Đừng dùng các cột mơ hồ như “hợp lệ: có/không” rồi giấu toàn bộ nghiệp vụ trong đó. Nếu một điều kiện có thể làm thay đổi kết quả và thường gây nhầm lẫn, nên đặt nó thành cột hoặc quy tắc có mã để truy vết.

## 8. Nối đặc tả với backlog và tiêu chí chấp nhận

Không nhất thiết tạo một user story cho từng thông báo lỗi. Có thể giữ một story theo mục tiêu người dùng rồi gắn các nhánh cần thiết thành tiêu chí chấp nhận, nhiệm vụ thiết kế, nhiệm vụ kỹ thuật và ca kiểm thử.

### Backlog item mẫu

**Tiêu đề:** Ghi nhận quyết định duyệt đề nghị chi phí đúng thẩm quyền.

**Nhu cầu:** Là người duyệt được giao quyền, tôi muốn ra quyết định trên đề nghị thuộc trách nhiệm của mình để người gửi biết đề nghị đã được chấp nhận hay cần xử lý theo kết quả từ chối.

**Phạm vi:** duyệt và từ chối một đề nghị; hiển thị kết quả; xử lý quyền hiện hành, thay đổi trạng thái, gửi lặp và kết nối không chắc chắn. Không bao gồm thanh toán hoặc ủy quyền.

**Tham chiếu:** `FLOW-APPROVE`, ma trận quyền, `BR-03` đến `BR-09`, `EX-02` đến `EX-08`.

### Tiêu chí chấp nhận theo bối cảnh, hành động, kết quả

**AC-01: Duyệt tại ranh giới tuyến trưởng nhóm**

- Cho một đề nghị `SUBMITTED` trị giá 5.000.000 VND, người duyệt là trưởng nhóm đúng nhóm, không phải người tạo và quyền còn hiệu lực.
- Khi người đó xác nhận duyệt trên phiên bản hiện hành.
- Thì đề nghị trở thành `APPROVED`, có đúng một quyết định được ghi nhận và trạng thái khi mở lại khớp với kết quả thành công.

**AC-02: Không tự duyệt dù có nhiều vai trò**

- Cho một đề nghị của người dùng đồng thời có vai trò nhân viên và tài chính, trị giá 5.000.001 VND.
- Khi người đó yêu cầu duyệt đề nghị của chính mình.
- Thì hệ thống không ghi nhận quyết định và đề nghị vẫn `SUBMITTED`.

**AC-03: Quyền thay đổi sau khi mở hồ sơ**

- Cho người dùng đã mở được hồ sơ nhưng quyền duyệt bị thu hồi trước khi xác nhận.
- Khi họ gửi quyết định.
- Thì không có chuyển trạng thái; sản phẩm phản hồi theo quyền hiện tại và không cung cấp thêm dữ liệu ngoài quyền.

**AC-04: Hủy và duyệt đồng thời**

- Cho đề nghị đang `SUBMITTED`, người tạo được phép hủy và người duyệt được phép duyệt.
- Khi hai yêu cầu được xử lý gần nhau.
- Thì chỉ một chuyển trạng thái hợp lệ được ghi nhận trước; yêu cầu còn lại không ghi đè kết quả và được thông báo trạng thái đã thay đổi nếu còn quyền xem. Không giả định thao tác bấm trước trên thiết bị nào chắc chắn thắng.

**AC-05: Kết nối ngắt sau khi gửi quyết định**

- Cho hệ thống đã ghi nhận quyết định nhưng thiết bị chưa nhận được phản hồi xác nhận.
- Khi người dùng kiểm tra lại hoặc gửi lại cùng thao tác tương đương.
- Thì người dùng nhận được kết quả hiện hành khi còn quyền xem; không có quyết định hay tác động nghiệp vụ lần hai.

**AC-06: Từ chối thiếu lý do**

- Cho người dùng có quyền từ chối đề nghị hiện hành.
- Khi họ gửi lý do chỉ gồm khoảng trắng.
- Thì đề nghị không chuyển trạng thái; biểu mẫu yêu cầu nhập lý do có nội dung và giữ các trường còn hợp lệ.

**AC-07: Không xem được ngoài phạm vi**

- Cho một tài khoản không được xem hồ sơ thuộc tổ chức khác trong bộ dữ liệu kiểm thử được cấp phép.
- Khi sản phẩm xử lý yêu cầu xem hoặc quyết định trên hồ sơ đó.
- Thì không trả nội dung hồ sơ, không ghi nhận quyết định và không xác nhận chi tiết về đối tượng ngoài phạm vi.

Một tiêu chí như “xử lý đầy đủ các trường hợp quyền” không thể thay các trường hợp cụ thể này. Ngược lại, không cần sao chép toàn bộ ma trận vào mọi story. Gắn mã và duy trì một nguồn quy tắc thống nhất giúp giảm nguy cơ các bản sao lệch nhau.

### Chia nhỏ nhưng không bỏ phần bảo vệ cốt lõi

Nếu story quá lớn, có thể tách theo tuyến người dùng hoặc loại quyết định. Mỗi phần được phát hành vẫn phải đi kèm kiểm soát quyền và trạng thái của chính phần đó. Không phát hành “duyệt trước, chặn tự duyệt sau” như hai bước độc lập.

Một ngoại lệ ít xuất hiện nhưng có thể làm lộ dữ liệu hoặc ghi nhận quyết định sai có thể quan trọng hơn một nhánh giao diện thường gặp. Ưu tiên cần xét cả tần suất, ảnh hưởng, khả năng khôi phục và hậu quả khi bỏ sót, không chỉ số người sẽ bấm vào nút.

## 9. Hợp tác để biến quy tắc thành quyết định sản phẩm

Product manager không nên tự suy đoán mọi chính sách. Vai trò của họ là làm rõ câu hỏi, tìm người quyết định, ghi lại kết luận và giữ các bên sử dụng cùng một nghĩa.

| Bên tham gia | Điều cần làm rõ trong ví dụ |
|---|---|
| Người sở hữu quy trình chi phí | Ngưỡng duyệt, cấm tự duyệt, điều kiện chứng từ, ý nghĩa của từ chối và hủy. |
| Thiết kế | Người dùng nhận biết đang chờ, bị từ chối, mất quyền và kết quả chưa rõ như thế nào; có thể tiếp tục ở đâu. |
| Kỹ thuật | Cách bảo đảm chuyển trạng thái hợp lệ, kiểm tra quyền hiện hành và tránh tác động lặp; giới hạn cần phản ánh trong trải nghiệm. |
| Kiểm thử | Dữ liệu tại biên, tổ hợp vai trò, trạng thái cũ, thay đổi quyền, thao tác đồng thời và kết nối gián đoạn. |
| Bảo mật và quản trị dữ liệu | Phạm vi truy cập, nội dung được phép trả về, dữ liệu trong nhật ký và quyền xem dấu vết quyết định. |
| Vận hành, hỗ trợ | Cách xử lý khi thiếu người duyệt mà không tự mở rộng quyền hoặc sửa quyết định ngoài quy trình. |

Khi một câu hỏi chưa có đáp án, ghi rõ: câu hỏi, giả định tạm thời, người cần quyết định, backlog item bị ảnh hưởng và thời điểm cần kết luận. Ví dụ: “Chưa chốt có cho phép hủy sau khi duyệt không; phiên bản hiện tại không hỗ trợ; chủ quy trình cần quyết định trước khi mở rộng vòng đời.”

Nếu thay đổi quy tắc, hãy kiểm tra các nơi chịu ảnh hưởng: luồng, bảng quyền, bảng quyết định, tiêu chí chấp nhận, dữ liệu đang chờ và nội dung trợ giúp. Thay một ngưỡng trong mô tả nhưng không đổi ca kiểm thử ranh giới sẽ tạo ra hai định nghĩa khác nhau của cùng tính năng.

Sau khi phát hành, có thể theo dõi số thao tác bị chặn do trạng thái cũ, tỷ lệ kết quả chưa xác nhận và số liên hệ hỗ trợ vì không rõ tuyến duyệt. Cần xác định rõ mẫu số và loại sự kiện; chẳng hạn tỷ lệ kết quả chưa xác nhận là số lần gửi quyết định rơi vào trạng thái chưa xác nhận chia cho tổng số lần gửi quyết định trong cùng kỳ. Không coi mọi lần chặn quyền là lỗi sản phẩm, vì đó có thể là chặn đúng. Không đưa chứng từ hay lý do nhạy cảm vào sự kiện phân tích chỉ để đo tỷ lệ.

## 10. Sản phẩm mẫu: gói đặc tả đầu-cuối cho quyết định duyệt

### Bối cảnh và đầu vào

Nhóm sản phẩm nhận phản ánh “không biết đề nghị đã được duyệt chưa nên bấm lại”. Gói dưới đây đặc tả trọn vẹn **phần duyệt một hồ sơ đã gửi hợp lệ**, từ mở hồ sơ tới xác nhận và xem lại. Không coi đó là đặc tả hoàn chỉnh cho thanh toán hoặc mọi thao tác gửi, từ chối.

Trong bộ dữ liệu giả định, đề nghị `CP-101` thuộc tổ chức `ORG-A`, nhóm `NHOM-BAC`, do Lan tạo, số tiền 5.000.000 VND, trạng thái `SUBMITTED`, phiên bản người dùng đã xem là `v3`. Chứng từ của hồ sơ đã được xác nhận hợp lệ. Minh là trưởng nhóm được giao `NHOM-BAC`, không phải Lan, còn quyền xem và duyệt tại lúc ghi nhận. Hồ sơ chưa có quyết định; không có yêu cầu hủy đồng thời ở nhánh chính.

### Sản phẩm đầu ra: backlog item có thể bàn giao

| Thành phần | Nội dung đã chốt cho phần duyệt |
|---|---|
| Mã và nhu cầu | `PBI-DUYET-01`: người duyệt đúng thẩm quyền muốn quyết định một lần và biết kết quả để không phải gửi lại vì thiếu xác nhận. |
| Phạm vi | Duyệt hồ sơ `SUBMITTED`; xử lý mất quyền, trạng thái thay đổi và gửi lặp. Không mở rộng quyền hoặc thay đổi nội dung đã gửi. |
| Dữ liệu yêu cầu | Mã hồ sơ, phiên bản đã xem, hành động duyệt và thông tin giúp nhận diện cùng thao tác khi gửi lại; danh tính và quyền phải được hệ thống xác minh, không coi lời khai trên biểu mẫu là căn cứ cấp quyền. |
| Quy tắc áp dụng | `BR-03`, `BR-04`, `BR-05`, `BR-07`, `BR-08`; danh mục ngoại lệ `EX-02` đến `EX-05`, `EX-08`. |
| Kết quả nhánh chính | `CP-101` thành `APPROVED`; đúng một quyết định có người duyệt Minh, thời điểm ghi nhận và trạng thái kết quả; không phát sinh tác động thanh toán. |
| Kết quả trên giao diện | Hiện “Đề nghị đã được duyệt” khi đã có xác nhận. Khi mở lại trong quyền xem, trạng thái là `APPROVED`; không còn hành động quyết định mới cho hồ sơ đã kết thúc. |
| Điều kiện chưa bao phủ | Các khoảng trống về yêu cầu chứng từ ở `BR-02` và giới hạn lý do ở `BR-06` vẫn phải được chốt trước khi bàn giao phần gửi hoặc từ chối có liên quan. Ca duyệt này không tự giải quyết chúng. |

**Bộ tiêu chí chấp nhận của gói bàn giao:**

| Mã | Cho / Given | Khi / When | Thì / Then |
|---|---|---|---|
| `CS-01` | `CP-101` và Minh thỏa toàn bộ đầu vào trên | Minh xác nhận duyệt phiên bản `v3` | Ghi đúng một quyết định, chuyển `SUBMITTED` thành `APPROVED`, trả kết quả thành công; khi mở lại vẫn có kết quả đó. |
| `CS-02` | Hồ sơ đã được duyệt theo `CS-01` nhưng thiết bị chưa nhận phản hồi; quyền xem của Minh còn hiệu lực | Thiết bị kiểm tra hoặc gửi lại cùng thao tác | Trả kết quả `APPROVED`, tổng số quyết định vẫn là một, không tạo tác động nghiệp vụ lần hai. |
| `CS-03` | Bản sao kiểm thử độc lập có cùng dữ kiện nhưng Minh mất quyền duyệt trước lúc ghi nhận, hồ sơ vẫn chờ | Minh xác nhận trên màn hình đã mở | Không ghi quyết định, giữ `SUBMITTED`, phản hồi theo quyền hiện tại; nếu quyền xem cũng đã mất thì không trả lại chi tiết hồ sơ. |
| `CS-04` | Bản sao kiểm thử độc lập đã được Lan hủy hợp lệ trước khi quyết định của Minh được ghi nhận | Quyết định duyệt được xử lý | Giữ `CANCELED`, không ghi quyết định duyệt; thông báo trạng thái mới chỉ khi Minh còn quyền xem. |

Một lượt đi đầu-cuối cho `CS-01` là: Minh mở hồ sơ được phép xem → kiểm tra số tiền và nội dung đã gửi → xác nhận duyệt → hệ thống đối chiếu quyền, trạng thái, phiên bản và quy tắc tại lúc ghi nhận → ghi một quyết định → Minh nhận xác nhận và mở lại thấy cùng kết quả. Nhánh `CS-02` nối tiếp đúng hồ sơ này; `CS-03` và `CS-04` là các ca độc lập, không cộng dồn kết quả vào `CS-01`.

### Vì sao thiết kế như vậy?

1. **Dùng đúng giá trị 5.000.000 VND:** chứng minh tuyến trưởng nhóm bao gồm dấu bằng; không để người triển khai tự diễn giải “từ 5 triệu”. Giá trị 5.000.001 thuộc tuyến tài chính như bảng quyết định ở mục 7.
2. **Tách kết quả lưu trữ khỏi điều thiết bị biết:** mất phản hồi không xóa quyết định đã ghi. Vì vậy `CS-02` yêu cầu giữ một quyết định thay vì tạo lại cho “chắc”.
3. **Gắn quyền với lúc ghi nhận:** quyền khi mở màn hình chỉ là bối cảnh quá khứ. `CS-03` chặn quyết định theo quyền cũ mà không vô tình trả thêm nội dung ngoài quyền xem.
4. **Mô tả bất biến thay cho lựa chọn công nghệ:** `CS-04` yêu cầu không ghi đè trạng thái kết thúc, còn cách bảo đảm nhất quán do kỹ thuật thiết kế và kiểm thử chứng minh trên môi trường được cấp phép.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể, đối chiếu sai → đúng |
|---|---|---|
| Chỉ có luồng thành công; nhánh khác ghi “hiện lỗi” mà không nêu dữ liệu | Không ai biết thao tác đã ghi hay chưa, nên thiết kế và kiểm thử chọn kết quả khác nhau. | “Báo lỗi khi hủy trước” → không ghi duyệt, giữ `CANCELED`, cập nhật trạng thái nếu còn quyền xem theo `EX-04`. |
| Dùng chức danh thay cho phạm vi: “quản lý được duyệt mọi hồ sơ” | Bỏ sót tổ chức, nhóm và người tạo có thể làm lộ dữ liệu hoặc cho phép tự duyệt. | Ghi đủ chủ thể, hành động, đối tượng, phạm vi, trạng thái; thêm điều kiện không phải người tạo, kể cả tài khoản có nhiều vai trò. |
| Coi ẩn nút là kiểm soát quyền hoàn chỉnh | Màn hình đã mở có thể giữ quyền cũ; hành động xử lý không được bảo vệ nhất quán. | “Ẩn nút sau khi mất quyền” → còn phải kiểm tra quyền tại nơi xử lý, không ghi quyết định theo quyền cũ; xác minh bằng tài khoản và dữ liệu kiểm thử được cấp phép. |
| Viết “trên khoảng 5 triệu” hoặc bỏ đơn vị | Giá trị đúng 5 triệu có thể thuộc hai tuyến hoặc không tuyến nào. | Ghi số nguyên VND: 1–5.000.000 và 5.000.001–20.000.000, kèm ca ở hai phía ranh giới. |
| Sao chép chính sách thành nhiều phiên bản trong story, thiết kế và kiểm thử | Thay một ngưỡng không cập nhật hết sẽ tạo yêu cầu mâu thuẫn. | Duy trì một danh mục `BR` có mã; các tài liệu dẫn chiếu, thay chính sách thì rà luồng, bảng quyền, bảng quyết định, AC và dữ liệu đang chờ. |
| Coi mất mạng là thất bại chắc chắn và yêu cầu bấm lại liên tục | Thao tác có thể đã thành công, dẫn đến quyết định hoặc tác động nghiệp vụ lặp. | “Thất bại, gửi mới” → “Chưa xác nhận được kết quả”; cho kiểm tra lại hoặc gửi lại cùng thao tác, giữ đúng một tác động theo `BR-08`. |
| Tự cấp quyền cho tài chính khi thiếu trưởng nhóm hoặc ngược lại | Lẫn xử lý vận hành với chính sách ủy quyền, vượt thẩm quyền đã chốt. | Giữ `SUBMITTED`, báo thiếu người duyệt theo `EX-06`; đặc tả cơ chế thay thế riêng sau khi chủ quy trình quyết định. |
| Ghi toàn bộ chứng từ và lý do nhạy cảm vào sự kiện phân tích | Thu thập thừa dữ liệu và mở rộng người có thể xem nội dung không cần thiết. | Ghi loại sự kiện, kết quả và dữ liệu tối thiểu được duyệt cho mục đích đo; giới hạn quyền đọc lịch sử và nhật ký, không sao chép nội dung chứng từ để đếm lỗi. |

## Bài thực hành

Sử dụng đúng chính sách giả định trong bài. Các hồ sơ và các bài độc lập; số tiền tính bằng VND. Mọi dữ liệu đầu vào đều hợp lệ, các thành viên đang hoạt động và cùng tổ chức, trừ điều kiện được nêu riêng. Chỉ lập đặc tả và xác minh trên môi trường, tài khoản, dữ liệu kiểm thử được cấp phép.

### Bài 1 — Đối chiếu tuyến duyệt và kết quả

| Hồ sơ | Dữ kiện |
|---|---|
| H1 | 5.000.000; `SUBMITTED`; trưởng nhóm đúng nhóm, không phải người tạo, chọn duyệt. |
| H2 | 5.000.001; `SUBMITTED`; trưởng nhóm đúng nhóm nhưng không có vai trò tài chính, chọn duyệt. |
| H3 | 7.000.000; `SUBMITTED`; người tạo đồng thời có vai trò tài chính, chọn duyệt. |
| H4 | 4.000.000; trưởng nhóm đã mở hồ sơ khi còn `SUBMITTED`; trước lúc ghi nhận duyệt, người tạo hủy thành công. |
| H5 | 6.000.000; tài chính hợp lệ đã duyệt thành công nhưng thiết bị mất kết nối trước khi nhận phản hồi; sau đó gửi lại cùng thao tác. |

**Đầu ra:** bảng năm dòng, mỗi dòng có: có ghi quyết định mới ở lần xử lý đang xét không; trạng thái sau xử lý; mã quy tắc hoặc ngoại lệ; thông tin và bước tiếp theo cho người dùng. Không suy diễn quyền xem của vai trò không có thẩm quyền quyết định.

### Bài 2 — Quyền đổi giữa lúc mở và xác nhận

Đề nghị H6 trị giá 3.000.000, đang `SUBMITTED`. Trưởng nhóm đúng nhóm không phải người tạo đã mở phiên bản hiện hành. Trước khi xác nhận, quyền duyệt bị thu hồi nhưng quyền xem còn hiệu lực. Không có người khác thay đổi hồ sơ. Trong biến thể H6b độc lập, cả quyền xem và duyệt đều bị thu hồi trước khi xác nhận.

**Đầu ra:** hai tiêu chí Cho–Khi–Thì, nêu số quyết định mới, trạng thái dữ liệu, nội dung được phản hồi và cách tiếp tục. Tiêu chí phải nêu rõ kết quả dữ liệu, không chỉ yêu cầu “hiện thông báo”.

### Bài 3 — Không chắc kết quả rồi mất quyền xem

Đề nghị H7 trị giá 9.000.000 được người tài chính hợp lệ duyệt thành công. Thiết bị mất kết nối trước khi nhận phản hồi; trước lúc người dùng kiểm tra lại, cả quyền xem và duyệt của họ đã bị thu hồi. Dữ liệu xác nhận ban đầu vẫn tồn tại, không có thao tác nghiệp vụ khác.

**Đầu ra:** bảng ba thời điểm: sau khi ghi nhận, khi thiết bị chưa biết kết quả, khi kiểm tra lại sau thu hồi quyền. Mỗi dòng ghi trạng thái hồ sơ, tổng số quyết định đã lưu, thông tin thiết bị được phép hiển thị. Viết một câu phản hồi an toàn cho thời điểm cuối, không tiết lộ kết quả của hồ sơ ngoài quyền hiện tại.

### Bài 4 — Thiết kế gói backlog cho từ chối

Đề nghị H8 trị giá 8.000.000, `SUBMITTED`, thuộc tổ chức A; người tài chính của A không phải người tạo, có quyền hiện hành. Bốn ca độc lập: K1 nhập lý do “Sai mã dự án”, đã được xác nhận nằm trong giới hạn biểu mẫu; K2 nhập toàn khoảng trắng; K3 người của tổ chức B không có quyền xem hay quyết định trên H8; K4 chưa có người duyệt hợp lệ được phân công, không ai đã gửi quyết định. Giới hạn độ dài lý do là quyết định còn mở đối với việc phát hành toàn bộ biểu mẫu.

**Đầu ra:** một backlog item ngắn có nhu cầu, phạm vi, tham chiếu quy tắc; bốn AC tương ứng K1–K4, mỗi AC nêu dữ liệu, phản hồi, bước tiếp theo; một dòng ghi người cần chốt giới hạn biểu mẫu và phần phát hành đang bị chặn. Không tự đặt số ký tự hoặc cấp quyền thay thế.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1**

| Hồ sơ | Quyết định mới, trạng thái và căn cứ | Phản hồi và bước tiếp theo |
|---|---|---|
| H1 | Ghi một quyết định, chuyển `APPROVED`; đúng ranh giới tuyến trưởng nhóm theo `BR-03`, thỏa điều kiện trạng thái và phạm vi. | Xác nhận đã duyệt; khi mở lại thấy cùng kết quả vì quyền xem còn hiệu lực. |
| H2 | Không ghi quyết định, giữ `SUBMITTED`; 5.000.001 thuộc tuyến tài chính. Trưởng nhóm không được mở rộng thẩm quyền chỉ vì đúng nhóm. | Báo không thể thực hiện với quyền hiện tại, trở về danh sách được phép xem; không mặc nhiên trả chi tiết hồ sơ thuộc tuyến khác. |
| H3 | Không ghi quyết định, giữ `SUBMITTED`; `BR-04` cấm tự duyệt dù vai trò tài chính phù hợp số tiền. | Trong quyền nhân viên xem hồ sơ của mình, báo không thể tự duyệt và hồ sơ tiếp tục chờ người có thẩm quyền. |
| H4 | Không ghi quyết định duyệt, giữ `CANCELED`; `BR-07` và `EX-04` bảo vệ trạng thái kết thúc đã ghi trước. | Nếu còn quyền xem, cho biết hồ sơ đã bị hủy và cập nhật trạng thái, không khuyến khích gửi lại quyết định. |
| H5 | Không tạo quyết định thứ hai, giữ `APPROVED`; `BR-08` và `EX-05` ngăn tác động lặp. | Trả kết quả đã ghi nhận nếu quyền xem còn hiệu lực để người dùng không phải duyệt lại. |

**Bài 2**

- **H6:** Cho hồ sơ và quyền đã đổi như đề bài; khi người dùng xác nhận duyệt từ màn hình đã mở; thì không có quyết định mới, hồ sơ vẫn `SUBMITTED`, báo không thể duyệt với quyền hiện tại và cho xem trạng thái trong quyền xem còn lại. Quyền xem không thay thế quyền quyết định.
- **H6b:** Cho cả quyền xem và duyệt đã mất trước lúc ghi nhận; khi người dùng xác nhận; thì không có quyết định mới, hồ sơ vẫn `SUBMITTED`, không trả chi tiết hồ sơ, đưa về danh sách được phép xem. Chỉ ẩn nút sau khi tải lại chưa chứng minh kiểm soát ở nơi xử lý.

**Bài 3**

| Thời điểm | Trạng thái hồ sơ | Tổng quyết định | Thông tin thiết bị được phép hiển thị |
|---|---|---:|---|
| Sau khi ghi nhận | `APPROVED` | 1 | Quyền lúc này còn hiệu lực, nhưng thiết bị chưa nhận được xác nhận nên chưa thể khẳng định kết quả chỉ từ thao tác bấm. |
| Thiết bị chưa biết kết quả | `APPROVED` | 1 | “Chưa xác nhận được kết quả”; cho kiểm tra lại có kiểm soát, không coi mất phản hồi là thất bại đã được chứng minh. |
| Kiểm tra sau khi mất quyền | `APPROVED` | 1 | Không trả lại nội dung hoặc quyết định ngoài quyền; phản hồi trung tính, về danh sách được phép xem và không tiếp tục hiển thị chi tiết ngoài quyền hiện tại. |

Câu phản hồi phù hợp: “Không thể kiểm tra hồ sơ với quyền hiện tại. Bạn có thể quay về danh sách được phép xem hoặc liên hệ kênh hỗ trợ của tổ chức.” Quyết định cũ không bị xóa hay tạo lại vì quyền hiện tại thay đổi; trả lại chi tiết kết quả cũ vẫn cần quyền xem.

**Bài 4**

Backlog item mẫu: “Là người tài chính đúng thẩm quyền, tôi muốn từ chối đề nghị với lý do hợp lệ để người gửi biết cần điều chỉnh điều gì.” Phạm vi là từ chối hồ sơ `SUBMITTED` và phản hồi các nhánh chặn; không gồm sửa hồ sơ, thanh toán hay ủy quyền. Tham chiếu `BR-04` đến `BR-08`, `EX-02`, `EX-06`, `EX-07`.

| AC | Cho / Khi | Thì: dữ liệu, phản hồi và cách tiếp tục |
|---|---|---|
| K1 | Cho người tài chính hợp lệ và lý do đã hợp lệ; khi xác nhận từ chối | H8 thành `REJECTED`, đúng một quyết định và lý do được ghi trong phạm vi được phép; xác nhận từ chối. Nếu người tạo muốn sửa và gửi lại thì tạo đề nghị mới liên kết bản cũ, không mở lại quyết định đã kết thúc. |
| K2 | Cho cùng dữ kiện ở ca độc lập nhưng lý do toàn khoảng trắng; khi xác nhận | Không ghi quyết định, giữ `SUBMITTED`, giữ các trường còn hợp lệ; yêu cầu nhập lý do có nội dung theo `BR-06`. |
| K3 | Cho người của tổ chức B không có quyền; khi sản phẩm xử lý yêu cầu xem hoặc quyết định trong bộ kiểm thử được cấp phép | Không trả dữ liệu, không xác nhận chi tiết về hồ sơ ngoài phạm vi, không ghi quyết định; giữ `SUBMITTED`, phản hồi trung tính và về danh sách được phép xem. |
| K4 | Cho hồ sơ chưa có người duyệt hợp lệ; khi sản phẩm hiển thị trạng thái chờ cho người tạo có quyền xem | Giữ `SUBMITTED`, chưa có quyết định; báo chờ bố trí người duyệt và chỉ kênh hỗ trợ đã phê duyệt, không cấp quyền ngầm cho vai trò khác. |

Ghi quyết định mở: “Chủ quy trình chi phí phối hợp thiết kế chốt giới hạn độ dài lý do trước khi coi biểu mẫu từ chối sẵn sàng phát hành; K1 chỉ minh họa ca đã xác nhận hợp lệ, không thay thế quyết định này.” Như vậy nhóm có thể rà soát logic mà không biến một giả định chưa chốt thành yêu cầu đã duyệt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đăng nhập thành công không đồng nghĩa được xem hoặc duyệt một đề nghị bất kỳ?
2. Tuyến tài chính cho số tiền lớn là luồng thay thế hay ngoại lệ? Điều gì quyết định cách phân loại?
3. Ma trận quyền và bảng quyết định khác nhau ở mục đích sử dụng nào?
4. Vì sao “chưa xác nhận được kết quả” không nên là một trạng thái nghiệp vụ kết thúc thay thế `APPROVED`?
5. Nếu hai người dùng cùng bấm trước khi màn hình cập nhật, có thể lấy thứ tự bấm làm tiêu chí quyết định người thắng không? Vì sao?
6. Một chính sách “theo quy định hiện hành” thiếu gì để backlog item sẵn sàng triển khai?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Đăng nhập xác định danh tính hoặc phiên; quyền còn phụ thuộc hành động, đối tượng, tổ chức, nhóm và điều kiện hiện hành. Có quyền xem cũng không tự có quyền duyệt, vì hai hành động mang tác động khác nhau.
2. Đó là luồng thay thế hợp lệ nếu hồ sơ thuộc đúng tuyến, có người tài chính hợp lệ và vẫn đạt mục tiêu quyết định. Thiếu người duyệt hoặc hành động sai tuyến mới làm gián đoạn hành trình và cần nhánh ngoại lệ.
3. Ma trận cho biết quyền tổng quát theo vai trò và phạm vi; bảng quyết định chỉ rõ kết quả khi các điều kiện giao nhau trong một hành động. Cần cả hai khi một vai trò có quyền nhưng điều kiện như người tạo hoặc ngưỡng tiền vẫn có thể chặn.
4. Đó là mức độ biết của thiết bị, không phải kết quả lưu trữ của hồ sơ. Quyết định có thể đã thành công; thêm một trạng thái kết thúc vì mất phản hồi sẽ che mất kết quả thật và làm sai cách thử lại.
5. Không. Đồng hồ thiết bị, thời gian truyền và lúc ghi nhận có thể khác nhau; yêu cầu sản phẩm là chỉ một chuyển trạng thái hợp lệ được hoàn tất, yêu cầu còn lại không ghi đè và được cập nhật trong quyền xem.
6. Thiếu nguồn chính sách cụ thể, phiên bản hoặc thời điểm áp dụng, điều kiện và kết quả đo được, ngoại lệ, người quyết định. Những chỗ chưa chốt phải được ghi là quyết định mở và xác định phần bị chặn, tránh để các đội tự chọn nghĩa.

</details>

## Checklist nghiệm thu

- [ ] Mỗi hành động trong phạm vi có mục tiêu, tiền điều kiện và trạng thái dữ liệu sau xử lý được ghi rõ.
- [ ] Danh mục ngoại lệ nêu đủ điểm phát sinh, điều kiện, phản ứng, dữ liệu sau xử lý và bước tiếp theo cho người dùng.
- [ ] Ma trận phân biệt đăng nhập, xem và quyết định; mỗi quyền gắn với tổ chức, nhóm, đối tượng và trạng thái phù hợp.
- [ ] Quy tắc cấm tự duyệt vẫn áp dụng cho tài khoản có nhiều vai trò; không có đường ủy quyền ngầm khi thiếu người duyệt.
- [ ] Có AC cho thu hồi quyền giữa lúc mở và ghi nhận; kiểm tra quyền tại nơi xử lý, không chỉ quan sát nút trên giao diện.
- [ ] Ngưỡng số tiền có đơn vị, miền hợp lệ và ca đối chiếu ở 5.000.000 và 5.000.001 VND, không bỏ sót dấu bằng.
- [ ] Ca hủy và duyệt đồng thời chứng minh chỉ một chuyển trạng thái kết thúc, không ghi đè quyết định đã hoàn tất.
- [ ] Ca mất phản hồi và gửi lại cùng thao tác chứng minh chỉ một quyết định, phân biệt dữ liệu thật với điều thiết bị biết.
- [ ] Phản hồi ngoài phạm vi không trả nội dung hoặc xác nhận chi tiết hồ sơ; trả lại kết quả cũ cũng kiểm tra quyền xem hiện tại.
- [ ] Luồng, bảng quyền, bảng quyết định và AC dẫn cùng mã quy tắc; các quyết định còn mở có người chịu trách nhiệm và phần bị chặn.
- [ ] Lịch sử và sự kiện phân tích chỉ có dữ liệu cần thiết được phép, có giới hạn quyền đọc; mọi ca xác minh dùng môi trường và dữ liệu được cấp phép.

## Ghi nhớ

Một đặc tả có thể bàn giao khi người đọc trả lời thống nhất được: ai được hành động, trên hồ sơ nào, với điều kiện gì, điều gì xảy ra khi điều kiện đổi, dữ liệu kết thúc ở đâu và người dùng làm gì tiếp theo. Đó là nền tảng để backlog thể hiện đúng giá trị sản phẩm, thay vì chỉ là danh sách nút và màn hình.

## Tài liệu tham khảo

- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): tra nguyên tắc quyền tối thiểu, mặc định từ chối và xác minh quyền tại nơi xử lý để rà yêu cầu phòng vệ.
- [OMG — Decision Model and Notation](https://www.omg.org/spec/DMN/): tra đặc tả chuẩn cho mô hình quyết định và bảng quyết định; dùng khi cần chuẩn hóa điều kiện, kết quả và quy tắc kết hợp. Các bảng trong bài là bảng nghiệp vụ minh họa, không tuyên bố là mô hình DMN thực thi được.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/): tra cấu trúc `Given`–`When`–`Then` để mô tả bối cảnh, sự kiện và kết quả quan sát được; tiêu chí chấp nhận trong bài có thể dùng để thống nhất trước khi tự động hóa kiểm thử.
