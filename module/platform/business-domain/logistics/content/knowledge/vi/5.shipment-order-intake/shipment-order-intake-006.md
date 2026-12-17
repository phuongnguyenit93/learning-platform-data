# Phát hiện yêu cầu trùng khi khách hàng gửi lại đơn

> **Trọng tâm bài học:** Phân biệt gửi lại cùng ý định, sửa nghĩa vụ đã tiếp nhận và tạo yêu cầu mới cho phần hàng khác để không phát sinh lịch lấy, nhãn hoặc COD trùng. **Nguyên tắc cốt lõi:** Quyết định phải dựa trên danh tính hành động, phạm vi hàng và bằng chứng vận hành; dữ liệu giống nhau hay mất phản hồi không tự chứng minh cần tạo thêm một yêu cầu.

## Mục tiêu học tập

- Phân loại một lượt tiếp nhận thành gửi lại tương đương, mâu thuẫn dữ liệu, yêu cầu mới hoặc nghi trùng cần xác minh.
- Xác định phạm vi mã ý định theo chủ thể, nguồn, loại hành động và phần thực hiện, không dùng riêng điện thoại hoặc mã đơn thương mại làm căn cứ.
- Thiết kế kết quả phản hồi và tiêu chí nghiệm thu khi yêu cầu đang xử lý, đối tác chưa rõ kết quả hoặc công việc phía sau còn dở.
- Kiểm chứng số kiện, vận đơn, lần giao và khoản thu không tăng theo số bản gửi lại; tách tiền chưa thu khỏi tiền thiếu nộp.
- Lập phương án xử lý nạp lại tệp sau khi dữ liệu tra nhanh hết hạn, vẫn bảo toàn lịch sử và cho phép đợt hàng mới hợp lệ.

## Bối cảnh và phạm vi

Một cửa hàng bấm “gửi đơn” hai lần sau khi màn hình báo hết thời gian chờ. Hệ thống có thể đã tạo yêu cầu lấy hàng ở lần đầu, nhưng phản hồi chưa đến được cửa hàng. Nếu lần thứ hai tiếp tục sinh vận đơn và phân công lấy mới, cùng một phần hàng có thể bị đặt hai lịch lấy, in hai bộ nhãn hoặc ghi hai nghĩa vụ COD. Ngược lại, chặn mọi yêu cầu có cùng người nhận và số tiền sẽ làm mất những đơn hàng hợp lệ của khách mua nhiều lần.

Bài học tập trung vào **phân biệt gửi lại cùng một ý định nghiệp vụ với yêu cầu mới hoặc đề nghị sửa yêu cầu cũ**. Các mã, giờ, số tiền và quy tắc trong ví dụ là giả định của một dịch vụ học tập, không phải điều kiện bắt buộc của mọi hãng vận chuyển. “Chống trùng” không có nghĩa xóa lịch sử nhận bản tin: vẫn phải biết khách gửi gì, hệ thống đã xử lý đến đâu và bằng chứng nào cho phép tạo hoặc giữ nguyên công việc vận hành.

## 1. Trùng ở lớp nào thì kiểm soát ở lớp đó

Trong tiếp nhận logistics, từ “đơn” thường được dùng cho nhiều đối tượng. Cần làm rõ chúng trước khi quyết định một bản gửi lại có gây tác dụng lần thứ hai hay không.

| Đối tượng | Ý nghĩa trong bài | Quan hệ với việc gửi lại |
|---|---|---|
| Đơn hàng thương mại | Nhu cầu mua/bán hoặc thực hiện hàng của khách hàng | Có thể được giao qua nhiều đợt, nhiều kho và nhiều yêu cầu vận chuyển; không lấy một mã đơn làm khóa chặn mọi đợt sau |
| Yêu cầu vận chuyển | Phạm vi dịch vụ đã đề nghị cho một phần hàng, bên gửi/nhận và phương án thu tiền | Đây là đối tượng cần xác định khi nhận lại yêu cầu tạo; mỗi yêu cầu có danh tính bền qua các lần gửi |
| Lượt tiếp nhận bản tin | Một lần hệ thống nhận dữ liệu từ quầy, tệp hoặc kênh tích hợp | Hai lượt tiếp nhận có thể cùng trỏ tới một yêu cầu; số lượt không bằng số yêu cầu |
| Kiện hàng | Đơn vị vật lý được nhận giữ và vận chuyển | Hai nhãn không tự tạo ra hai kiện; việc tạo yêu cầu chưa chứng minh đã nhận hàng thực tế |
| Vận đơn | Hồ sơ phạm vi dịch vụ của đơn vị vận chuyển | Bản gửi lại không được tự tạo vận đơn thứ hai cho cùng phần hàng; một đơn thương mại vẫn có thể cần nhiều vận đơn hợp lệ |
| Lần giao | Một lượt thực hiện công việc giao có đối tượng và kết quả riêng | Lần giao lại sau thất bại là hoạt động mới có căn cứ, không phải “yêu cầu trùng” chỉ vì cùng kiện hoặc cùng địa chỉ |

Có ít nhất bốn dạng trùng khác nhau:

1. **Trùng lượt gửi:** cùng ý định tạo được truyền lại do người dùng bấm lại, tệp được nạp lại hoặc kết nối chập chờn.
2. **Trùng ý định ở nhiều kênh:** cửa hàng vừa gửi qua tích hợp vừa gọi bưu cục tạo tay cho cùng phần hàng. Mã lượt gửi có thể khác nhau nên chỉ so mã kỹ thuật sẽ không đủ.
3. **Trùng công việc vận hành:** đã có một yêu cầu nhưng thao tác phía sau sinh hai phân công lấy, hai nhãn đang dùng hoặc hai hồ sơ bàn giao cho cùng phạm vi.
4. **Trùng kết quả:** nhân viên gửi lại một quét nhận, POD hoặc giao dịch thu vì mất mạng. Đây là bài toán ở lớp sự kiện/kết quả, không được giải quyết bằng cách xóa yêu cầu gốc.

Một quy tắc chỉ chặn lượt gửi trùng có thể vẫn để công việc bị nhân đôi. Quy tắc chỉ nhìn công việc lại có thể chặn nhầm một đợt hàng bổ sung. Phân tích phải nối được cả chuỗi **ý định → lượt nhận → quyết định → đối tượng được tạo → phần hàng được thực hiện**.

## 2. Tách gửi lại, sửa đổi và tạo mới

Câu hỏi đầu tiên không phải “hai bộ dữ liệu có giống nhau không?” mà là “khách đang muốn thực hiện lại cùng hành động hay tạo thêm một nghĩa vụ khác?”. Nội dung giống nhau chỉ là một dấu hiệu.

| Tình huống | Cách phân loại đúng | Hành động nghiệp vụ cần thiết |
|---|---|---|
| Khách không nhận được kết quả và gửi lại đúng yêu cầu với cùng mã ý định | Gửi lại cùng ý định | Tra hoặc tiếp tục xử lý yêu cầu đã giữ chỗ; trả kết quả có liên kết tới cùng hồ sơ, không sinh nghĩa vụ thứ hai |
| Cùng mã ý định nhưng COD hoặc số kiện thay đổi | Mâu thuẫn dữ liệu hoặc đề nghị sửa dùng sai cách | Không coi là lượt gửi tương đương; chỉ ra trường khác, giữ kết quả đã có và yêu cầu luồng sửa có phiên bản |
| Cùng đơn thương mại nhưng gửi phần hàng còn lại từ kho khác | Yêu cầu mới có phạm vi riêng | Tạo mới nếu phần hàng chưa bị phân bổ trùng và có mã ý định/đợt thực hiện khác |
| Người nhận, địa chỉ, mặt hàng và số tiền giống hệt đơn hôm trước | Chưa đủ căn cứ kết luận trùng | Kiểm danh tính ý định và phạm vi hàng; hai lần mua thật không được gộp chỉ vì giống dữ liệu |
| Tạo lại bằng mã mới sau khi hệ thống cũ trả kết quả chậm | Nghi trùng ý định | Đối chiếu yêu cầu đã có và căn cứ khách xác nhận; không tự động phát lệnh lấy thứ hai trong lúc chưa rõ |
| Đã có yêu cầu nhưng kiện chưa thực nhận, khách muốn đổi thời gian lấy | Sửa yêu cầu hoặc lịch, không phải tạo lại toàn bộ | Kiểm thẩm quyền, trạng thái và phiên bản; ghi thay đổi lên đúng hồ sơ |
| Kiện đã giao thất bại, có chỉ dẫn giao lại được duyệt | Công việc giao mới trên kiện cũ | Tạo lần giao tiếp theo theo quy tắc dịch vụ; không tạo lại yêu cầu vận chuyển/COD gốc chỉ để có lượt giao mới |

Một ý định không nhất thiết đồng nhất với một cuộc gọi mạng. Khi người dùng đóng màn hình rồi mở lại, hệ thống vẫn cần giúp họ tìm kết quả của ý định trước. Ngược lại, một đơn hàng có thể phát sinh hai ý định vận chuyển có lý do rõ ràng: tách kho, gửi bổ sung hoặc gửi thay. Phần hàng và quan hệ với yêu cầu trước phải được ghi, không chỉ thêm ghi chú “đơn mới”.

Cũng cần phân biệt **sửa dữ liệu khai báo** với **thay đổi sự việc đã xảy ra**. Nếu yêu cầu ban đầu khai ba kiện nhưng nhân viên chỉ nhận hai, không sửa lịch sử thành “ban đầu luôn có hai kiện” để tiện chống trùng. Giữ số khai báo, số thực nhận và phần chưa nhận riêng; việc sửa kế hoạch cho phần còn lại phải có căn cứ.

## 3. Hợp đồng nhận diện: mã nào dùng để tìm cùng một ý định?

Một mã chống tạo lặp có ý nghĩa khi các bên thống nhất phạm vi của nó. Tên trường có chữ “reference”, “order” hoặc “request” chưa chứng minh mã đó là duy nhất và không được tái sử dụng.

### 3.1. Cấu phần nhận diện cần chốt

Bộ quy tắc của dịch vụ minh họa dùng:

- **Bên tạo yêu cầu:** khách hàng hợp đồng hoặc chủ thể được phép tạo thay; không suy ra từ tên cửa hàng tự nhập.
- **Không gian nguồn:** kênh, tài khoản nguồn và quy tắc cấp mã. Hai cửa hàng khác nhau đều có `DH-001` vẫn là hai phạm vi khác nhau.
- **Loại hành động:** tạo yêu cầu, sửa yêu cầu, hủy, đặt lại lịch hoặc in lại nhãn không dùng lẫn cùng một nghĩa.
- **Mã ý định tạo:** được giữ nguyên khi gửi lại cùng hành động; không đổi mỗi lần mất phản hồi.
- **Phần thực hiện:** mã đợt hoặc tập dòng/lượng hàng khi một đơn thương mại được chia nhiều yêu cầu.
- **Liên kết tới yêu cầu nội bộ:** sau khi phân giải, mọi lượt gửi lại phải trỏ về cùng danh tính yêu cầu đã chọn.

Không bắt buộc doanh nghiệp dùng đúng cách ghép trên. Điều bắt buộc là xác định rõ **mã có duy nhất trong đâu, ai cấp, dùng cho việc gì, khi nào được đổi và xử lý ra sao khi bị tái dùng**. Không đưa số điện thoại hay thông tin nhận dạng cá nhân vào khóa chỉ để làm nó “dễ nhớ”; người vận hành vẫn phải tra bằng tham chiếu được phép mà không lộ dữ liệu không cần thiết.

### 3.2. Mã yêu cầu khác với dấu vân tay nội dung

Dấu vân tay nội dung là kết quả biểu diễn gọn một tập trường đã được chuẩn hóa nhằm hỗ trợ so sánh. Nó có ích để phát hiện hai lần dùng cùng mã nhưng khác dữ liệu, không thay thế được danh tính ý định.

- Nếu dùng toàn bộ bản tin để so sánh, thay đổi thứ tự trường hoặc khoảng trắng có thể làm hai bản tương đương trông khác nhau.
- Nếu bỏ quá nhiều trường, COD 400.000 và 450.000 có thể bị coi là một yêu cầu.
- Nếu dùng giá trị chuẩn hóa sai, mã `000812` và `812` của đối tác có thể bị nhập làm một.
- Dù hai dấu vân tay bằng nhau, vẫn cần kiểm đúng phạm vi và dữ liệu có ý nghĩa, không coi một phép so sánh máy là chứng cứ khách chỉ có một lần gửi thật.

Bộ trường so sánh phải được công bố trong hợp đồng tiếp nhận. Có thể phân nhóm: **trường quyết định nghĩa vụ** như phần hàng, COD, dịch vụ, điểm giao; **trường mô tả hoặc trình bày** không làm đổi nghĩa vụ; **trường được sửa theo luồng riêng** như lịch lấy đã chấp thuận. Từng nhóm có quy tắc và phiên bản, tránh mỗi kênh tự quyết “khác một ít vẫn bỏ qua”.

Ví dụ: cùng mã ý định, cùng phần hàng và COD nhưng một lần viết địa chỉ có dấu, lần sau không dấu. Hệ thống chỉ coi tương đương nếu có quy tắc chuẩn hóa đã được duyệt và vẫn nhận diện đúng điểm giao. Nếu một số nhà thay đổi từ 12 sang 21, không được gom vì chuỗi gần giống.

## 4. Xử lý một lượt gửi lại theo trạng thái thực tế

Trả lời “đã tồn tại” là chưa đủ. Người gửi phải biết yêu cầu nào tồn tại, kết quả nào đã có và hành động tiếp theo là chờ, tra cứu, sửa hay gửi mới.

```mermaid
flowchart TD
    A["Nhận lượt gửi và nguồn xác thực"] --> B["Xác định ý định, hành động và phần hàng"]
    B --> C{"Đủ căn cứ nhận diện?"}
    C -->|Chưa| D["Yêu cầu bổ sung hoặc giữ chờ xác minh"]
    C -->|Đủ| E["Kiểm và giữ chỗ xử lý trong đúng phạm vi"]
    E --> F{"Có ý định tương ứng đã ghi?"}
    F -->|Chưa| G["Xác minh dữ liệu và tạo yêu cầu một lần"]
    F -->|Có| H["So phiên bản và nội dung quyết định nghĩa vụ"]
    H --> I{"Tương đương lượt trước?"}
    I -->|Không| J["Báo mâu thuẫn và chỉ dẫn luồng sửa"]
    I -->|Có| K["Đọc kết quả hoặc trạng thái xử lý đã có"]
    G --> L["Liên kết kết quả và công việc được tạo"]
    K --> L
    L --> M["Trả kết quả có tham chiếu, lưu dấu vết lượt gửi"]
```

### 4.1. Chưa xử lý xong không có nghĩa chưa tồn tại

Nếu lượt đầu đã được ghi nhưng đang đợi kiểm địa chỉ hoặc cấp vận đơn, lượt sau phải nối vào cùng hồ sơ. Có thể trả trạng thái “đang xử lý” cùng tham chiếu để khách theo dõi. Không trả lỗi chung rồi hướng dẫn khách đổi mã gửi lại, vì cách đó khuyến khích tạo ý định thứ hai mà người gửi không nhận ra.

Khi hai lượt đến đồng thời, cả hai có thể cùng nhìn thấy “chưa có” nếu việc kiểm và ghi không được bảo vệ. Yêu cầu nghiệm thu cần nêu kết quả quan sát được: **chỉ một yêu cầu được thiết lập cho cùng phạm vi, lượt còn lại nhận tham chiếu tới kết quả đó hoặc trạng thái chờ rõ ràng**. Cách khóa hoặc ràng buộc kỹ thuật là lựa chọn triển khai; nghiệp vụ không được bằng lòng với lời hứa “bình thường ít bị”.

### 4.2. Đã tạo yêu cầu nhưng tác vụ phía sau còn dở

Một sự cố có thể xảy ra sau khi đã lưu yêu cầu nhưng trước khi gửi phân công lấy hoặc nhận mã đối tác. Khi khôi phục, cần tiếp tục đúng phần chưa hoàn thành, không chạy lại mọi tác dụng phụ như một yêu cầu mới.

Hồ sơ xử lý cần cho biết ít nhất:

| Kết quả/phần việc | Căn cứ cần lưu | Cách xử lý khi gửi lại |
|---|---|---|
| Yêu cầu nội bộ đã được tạo | Mã nội bộ và liên kết ý định | Giữ mã cũ, không cấp yêu cầu mới |
| Đã đề nghị tạo vận đơn với đối tác nhưng chưa biết kết quả | Mã giao dịch gửi đối tác và nội dung đã gửi | Tra hoặc xác minh kết quả theo khả năng của đối tác trước khi tạo thêm |
| Vận đơn đối tác đã được xác nhận | Mã vận đơn và bằng chứng phản hồi | Trả hoặc dùng kết quả cũ; không cấp lại chỉ vì lượt gửi nội bộ mới |
| Đã lập phân công lấy | Mã công việc và phạm vi kiện/lịch | Không tạo công việc cạnh tranh cùng phạm vi |
| Đã in nhãn nhưng máy in báo lỗi | Mã nhãn, lần in và ý nghĩa của thao tác | In lại nhãn đã cấp nếu được phép; không mặc định tạo kiện/vận đơn mới |

“Chưa biết đối tác đã làm hay chưa” là một trạng thái thực sự, khác “đối tác chắc chắn chưa làm”. Trong lúc xác minh, cần có người chịu trách nhiệm và điều kiện kết thúc. Không để hồ sơ treo vô hạn cũng không đánh đổi bằng việc phát thêm lệnh lấy.

### 4.3. Lượt trước bị từ chối hoặc đã hủy

Phải chỉ rõ kết quả nào được lưu và khách được sửa bằng đường nào. Ví dụ dịch vụ minh họa lưu kết quả từ chối dữ liệu và yêu cầu khách dùng thao tác sửa có phiên bản, không dùng lại mã tạo với nội dung khác. Một dịch vụ khác có thể cho sửa trước khi chính thức tiếp nhận; khi đó ranh giới “đã tiếp nhận” phải rõ cho cả nguồn gửi và nhân viên hỗ trợ.

Với yêu cầu đã hủy, gửi lại mã tạo cũ không tự khôi phục. Muốn gửi hàng thật sau đó cần ý định mới liên kết lý do với yêu cầu hủy, đồng thời xác nhận rằng không còn phân công hoặc phần hàng đang được nhận giữ từ yêu cầu trước. Hủy trên màn hình không đủ chứng minh nhân viên ngoài hiện trường đã dừng lấy.

## 5. Phát hiện trùng khác mã và trùng giữa nhiều kênh

Bắt trùng chính xác và phát hiện nghi trùng cần hai mức quyết định khác nhau.

**Trùng chính xác** có căn cứ danh tính, hành động và phạm vi đã thống nhất. Hệ thống có thể nối kết quả trực tiếp nếu nội dung tương đương. **Nghi trùng** chỉ là một cảnh báo do có dấu hiệu giống nhau: cùng khách hợp đồng, tham chiếu bán hàng, phần hàng, người nhận hoặc khoảng lịch. Nó không đủ để tự xóa một yêu cầu, khóa khách hoặc gộp tiền.

Quy trình xử lý nghi trùng phải giúp nhân viên trả lời:

1. Hai hồ sơ có đang đòi cùng lượng hàng của cùng dòng đơn/đợt thực hiện không?
2. Có một yêu cầu hợp lệ đã được khách hoặc kênh xác nhận trước không?
3. Có kiện thực tế, nhãn, phân công lấy hoặc bàn giao nào gắn với một trong hai hồ sơ không?
4. Khách có chủ đích gửi bổ sung/gửi thay, hay chỉ chuyển kênh để tìm lại kết quả chưa nhận được?
5. Ai được xác nhận hồ sơ giữ lại và cách vô hiệu hóa phần việc dư mà không làm mất lịch sử?

Nếu kết luận là cùng ý định, lưu liên kết “hồ sơ tạo lặp do đổi kênh”, giữ hồ sơ vận hành có căn cứ và thu hồi phần việc dư theo quy trình. Nếu chưa có bằng chứng, giữ cờ nghi trùng, giới hạn các tác vụ rủi ro trong đúng phạm vi và giao người xác minh. Không chặn toàn bộ hoạt động của khách vì một cặp yêu cầu chưa rõ.

Đối với tệp nhiều dòng, bản nạp lại có thể chứa dòng đã thành công, dòng bị từ chối và dòng đang chờ. Chống nạp lại toàn tệp không thay thế chống trùng theo dòng/ý định. Phản hồi phải cho phép khách biết dòng nào đã có kết quả và dòng nào cần bổ sung, không bắt họ tạo mới toàn bộ danh sách.

## 6. Ví dụ hoàn chỉnh: mất phản hồi khi tạo yêu cầu hai kiện

### 6.1. Dữ kiện và chính sách đã được chấp thuận

Cửa hàng `CH-08`, tài khoản nguồn `API-08`, có đơn thương mại `DH-581`. Đợt thực hiện `DOT-1` gồm hai kiện dự kiến:

| Kiện | Phần hàng | COD được phê duyệt |
|---|---|---:|
| `K-A` | Một sản phẩm A | 350.000 đồng |
| `K-B` | Một sản phẩm B | 250.000 đồng |
| **Tổng** | Hai sản phẩm trong hai kiện | **600.000 đồng** |

Dịch vụ cho giao từng kiện, COD chỉ thu theo phần hàng được người nhận chấp nhận. Phí giao được cửa hàng trả riêng. Mã ý định tạo của đợt này là `TAO-581-1`. Mã giữ nguyên cho mọi lần gửi lại cùng ý định. Cùng mã nhưng đổi COD, phần hàng hoặc điểm giao được báo mâu thuẫn và không tự ghi đè. Các giờ dưới đây thuộc ngày D1 ở UTC+07:00, trừ khi ghi khác.

### 6.2. Nhật ký tiếp nhận và vận hành

| Mốc | Dữ kiện nhận được | Quyết định và hồ sơ cần giữ |
|---|---|---|
| 09:00:00 | `API-08` gửi lượt `TIN-01`, ý định `TAO-581-1`, COD 600.000 | Tạo yêu cầu `YC-901`, liên kết ý định và đợt hàng; chưa kết luận đã nhận hai kiện |
| 09:00:02 | Tạo vận đơn `VD-701` và công việc lấy `LH-501`; phản hồi về cửa hàng bị mất | Lưu các kết quả đã có; màn hình khách hết thời gian chờ không phủ nhận kết quả này |
| 09:00:08 | Cửa hàng gửi `TIN-02`, cùng ý định và cùng nội dung | Trả cùng `YC-901`, `VD-701`, lịch lấy hiện có; không tạo thêm vận đơn hoặc phân công |
| 09:01:00 | Khách đổi mã thành `TAO-581-X` và đề nghị lại cùng `DOT-1` | Phát hiện nghi trùng khác mã; chưa tạo phân công mới, chuyển xác minh có người nhận |
| 09:04:00 | Cửa hàng xác nhận chỉ có một đợt, đã đổi mã vì tưởng lần đầu thất bại | Liên kết hồ sơ nghi trùng vào ý định cũ; không tạo thêm nghĩa vụ hàng/COD |
| 09:05:00 | `TIN-03` dùng `TAO-581-1` nhưng COD 650.000 | Báo mâu thuẫn so với yêu cầu đã tiếp nhận; không sửa 600.000 thành 650.000 |
| 10:00 | Nhân viên lấy xác nhận nhận `K-A`, `K-B` theo `BG-11` | Hai kiện thực vào mạng theo yêu cầu cũ; quét gửi lại cùng sự kiện không làm tăng số kiện |
| 15:10 | Lần giao `LG-1` giao `K-A`, có `POD-A`, thu 350.000; `K-B` chưa giao do người nhận vắng | A đã giao, B còn mở; tổng thực thu được xác nhận 350.000, không phải hai lần vì có hai lượt tạo |
| 15:40 | Thiết bị mất mạng gửi lại cùng POD và khoản thu A | Lưu dấu vết gửi lại, giữ đúng một kết quả và một khoản thu |
| 15:45 | Máy chủ mới nhận bản phân công `LG-1` phát sinh trước POD | Bổ sung lịch sử, không hạ A về “đang giao” và không mở lần giao mới |
| D2, 10:20 | Có chỉ dẫn giao lại B, lần `LG-2` giao thành công và thu 250.000 | Đây là lần giao mới trên B theo yêu cầu cũ, không phải lượt tạo lại yêu cầu vận chuyển |
| D2, theo kỳ nộp | Quỹ xác nhận nhận 590.000 cho hai khoản thu tổng 600.000 | Chênh lệch chưa giải quyết 10.000; không dùng hồ sơ tạo trùng để tăng/giảm COD cho khớp |

### 6.3. Sản phẩm đầu ra: hồ sơ liên kết và quy tắc nghiệm thu

Sau khi đối chiếu, bảng ý định có thể được trình bày như sau:

| Lượt/đề nghị | Phân loại | Yêu cầu có hiệu lực | Tác dụng mới được phép |
|---|---|---|---|
| `TIN-01` | Tạo ban đầu | `YC-901` | Tạo một yêu cầu, một vận đơn và một phân công lấy cho phạm vi đã nêu |
| `TIN-02` | Gửi lại tương đương | `YC-901` | Trả kết quả, không tạo thêm công việc |
| `TAO-581-X` | Nghi trùng đã xác minh cùng ý định | Liên kết về `YC-901` | Lưu kết luận và căn cứ xác minh; không tạo thêm phạm vi hàng |
| `TIN-03` | Cùng mã khác nghĩa vụ tiền | `YC-901` vẫn COD 600.000 | Báo mâu thuẫn; muốn thay đổi phải có đề nghị sửa đúng luồng |
| Đề nghị giao lại B | Công việc tiếp theo đã duyệt | `YC-901`, B thuộc `VD-701` | Tạo `LG-2`, không tạo yêu cầu/COD gốc thứ hai |

Các tiêu chí nghiệp vụ có thể nghiệm thu:

- **Gửi lại sau mất phản hồi:** khi `YC-901` và `VD-701` đã được tạo, nhận lại đúng ý định và dữ liệu phải trả về cùng tham chiếu; tập công việc lấy có hiệu lực vẫn chỉ có `LH-501`.
- **Gửi đồng thời:** dù hai lượt tạo cùng ý định đến trước khi kết quả cuối được phản hồi, chỉ có một yêu cầu được thiết lập; lượt còn lại có trạng thái chờ hoặc kết quả liên kết, không cùng sinh hai công việc.
- **Mâu thuẫn COD:** nhận 650.000 với mã đã gắn 600.000 không thay đổi nghĩa vụ đã tiếp nhận, không tạo vận đơn thứ hai và phản hồi rõ đây là dữ liệu khác, không phải “đã thành công như trước”.
- **Quét thực nhận bị gửi lại:** tập kiện nhận giữ là `{K-A, K-B}`, không tăng thành bốn kiện theo số bản tin; số dự kiến và số thực nhận vẫn có bằng chứng riêng.
- **POD đến muộn:** cập nhật theo phạm vi, quan hệ và bằng chứng đã được chấp nhận; bản phân công nhận sau không ghi đè kết quả giao A.
- **Đếm đúng công việc và tiền:** `LG-1` và `LG-2` là hai lần thực hiện khác nhau; bản gửi lại POD-A không tạo lần thứ ba hay khoản thu A thứ hai.
- **Đối soát:** thực thu A 350.000 + B 250.000 = 600.000; quỹ nhận 590.000 tạo chênh 10.000 có đầu mối. Kết quả chống trùng ở tạo yêu cầu không tự đóng chênh lệch tài chính.

Bốn lựa chọn thiết kế quan trọng trong ví dụ:

1. **Giữ danh tính ý định qua lỗi kết nối:** khách tìm lại kết quả thay vì bị đẩy sang tạo mới. Giảm nguy cơ hai nhân viên cùng đi lấy một phạm vi hàng.
2. **Không lấy mã thương mại làm khóa duy nhất:** `DH-581` vẫn có thể có `DOT-2` hợp lệ nếu còn phần hàng thật chưa phân bổ, nhưng phải xác định phần thực hiện khác.
3. **Tách mâu thuẫn khỏi gửi lại tương đương:** thay đổi COD cần được xem xét như thay đổi nghĩa vụ, không bị che dưới một câu trả lời “đã có”.
4. **Chặn tác dụng lặp ở nhiều cổng:** chống tạo lặp không thay thế nhận diện bản quét, POD hay khoản thu. Mỗi lớp có đối tượng, bằng chứng và đầu ra riêng.

Nếu B bị từ chối nhận ở D2 và được duyệt hoàn, tình huống phải chuyển sang luồng hoàn B, không tạo một yêu cầu giao mới để “đóng” yêu cầu cũ. Đây là nhánh thay thế cho việc B giao thành công, không cộng thêm vào cùng kết quả. Khi B chưa giao và chưa thu, 250.000 của B là khoản chưa thu theo tình huống, không phải tiền nhân viên đã thu rồi làm mất.

## 7. Lưu vết, khôi phục và kiểm soát ngoại lệ

### 7.1. Một hồ sơ cần giải thích được cả kết quả lẫn điều chưa biết

Nhân viên hỗ trợ không nên chỉ thấy hai số đếm “bị trùng” và “thành công”. Hồ sơ cần các mối nối sau: lượt nhận nguồn; thời điểm nguồn nói đã gửi và thời điểm hệ thống tiếp nhận; mã ý định; phiên bản dữ liệu có ý nghĩa; yêu cầu nội bộ; công việc/nhãn/đối tác đã tạo; quyết định tương đương hoặc mâu thuẫn; người xử lý ngoại lệ và kết quả thông báo.

Giữ bản khai ban đầu và quyết định chuẩn hóa để giải thích vì sao hai lượt được coi là tương đương. Nhật ký vận hành nên thể hiện phần khác cần xử lý, nhưng tránh phát tán số liên hệ, địa chỉ đầy đủ hoặc dữ liệu khách không cần thiết sang mọi màn hình hỗ trợ. Quyền tra và thời hạn giữ dữ liệu phải theo chính sách được duyệt.

### 7.2. Hết thời hạn giữ mã không tự làm ý định cũ thành mới

Cơ chế nhận diện gửi lại có thể chỉ giữ dữ liệu tạm trong một khoảng thời gian. Không suy từ việc hết bộ nhớ tạm rằng khách chắc chắn có ý định mới. Cần phân biệt thời hạn giữ kết quả của lượt xử lý với lịch sử yêu cầu, phạm vi hàng và các nghĩa vụ đang mở.

Ví dụ một đối tác nạp lại tệp từ tuần trước sau khi thời hạn tra nhanh đã hết. Nếu yêu cầu đã nhận hàng và đang chuyển hoàn, tạo lại toàn bộ chỉ vì không thấy mã trong bộ nhớ chống lặp sẽ sinh hai hồ sơ cạnh tranh. Luồng tiếp nhận cần tra được căn cứ bền hoặc giữ chờ xác minh; chính sách phải hướng dẫn nguồn dùng mã mới khi thực sự tạo đợt mới, không khuyến khích tái dùng tùy ý.

### 7.3. Khi đã lỡ tạo hai hồ sơ

Không xóa ngay một hồ sơ để số liệu nhìn “đẹp”. Trước hết xác định phạm vi hàng, nhãn nào đang gắn trên kiện, người đang giữ, công việc ngoài hiện trường, giao dịch đối tác và tiền đã ghi. Sau đó phê duyệt hồ sơ giữ lại, vô hiệu hóa phần việc dư có kiểm soát, liên kết các mã và thông báo cho các bên liên quan theo quyền hạn.

Nếu cả hai hồ sơ đã có kiện thực nhận khác nhau thì có thể đây không còn là một bản sao đơn giản. Cần kiểm có hai đợt gửi thật hay đã gán nhầm bằng chứng. Không gộp hai kiện vật lý thành một bằng thao tác dữ liệu. Nếu có khoản thu thực tế ở hồ sơ dư, việc sửa liên kết không đồng nghĩa tiền chưa từng được thu; phải giữ chứng từ và luồng điều chỉnh được phê duyệt.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong kho và giao nhận | Cách sửa cụ thể |
|---|---|---|
| Mỗi lần bấm gửi tạo mã ý định mới | Hệ thống không nhận ra bản gửi lại, phát sinh nhiều lịch lấy | Giữ mã cho cùng hành động, cung cấp tra cứu kết quả và trạng thái chờ rõ ràng |
| Dùng riêng mã đơn thương mại để chặn trùng | Mất đợt gửi bổ sung hoặc đợt từ kho khác | Gắn ý định với phần thực hiện; đối chiếu dòng/lượng đã phân bổ |
| Cùng điện thoại, địa chỉ và COD thì tự gộp | Chặn hai lần mua thật hoặc trộn hàng của hai khách | Chỉ dùng làm tín hiệu nghi trùng, cần căn cứ ý định/phạm vi trước quyết định |
| Cùng mã nhưng COD khác vẫn trả “thành công” | Cửa hàng tưởng đã đổi tiền trong khi nhân viên giữ dữ liệu cũ | Báo khác biệt và đưa sang luồng sửa có phiên bản, không ghi đè ngầm |
| Hết thời gian chờ được coi là tạo thất bại | Lần gửi sau tạo thêm vận đơn dù đối tác đã cấp mã | Tra kết quả hoặc giữ trạng thái chưa rõ; phục hồi đúng phần việc còn dở |
| Chặn ở cổng tạo nhưng không bảo vệ phân công, in nhãn và quét | Một yêu cầu vẫn sinh hai công việc hoặc đếm hai lần thực nhận | Đặt tiêu chí duy nhất và liên kết đầu ra ở từng cổng nghiệp vụ |
| Gửi lại POD được tính là lần giao hoặc khoản thu mới | Báo cáo năng suất và bảng kê COD bị tăng giả | Nhận diện kết quả theo kiện/lần giao/giao dịch, lưu lượt gửi mà không tạo lại hiệu lực |
| Xóa hồ sơ bị nghi trùng trước khi kiểm bằng chứng | Mất dấu kiện, nhãn và tiền đã thực phát sinh | Giữ lịch sử, xác minh phạm vi rồi vô hiệu hóa tác dụng dư có thẩm quyền |

## Bài thực hành

### Bài 1 — Hai lần gửi, một phản hồi bị mất

Khách `C-11` gửi ý định `TAO-11`, đợt `DOT-A`, dự kiến hai kiện và COD 480.000. Hệ thống lưu `YC-11`, cấp `VD-11` và phân công `LH-11`. Phản hồi bị mất. Sau đó nhận hai lượt: lượt A giữ nguyên ý định/nội dung; lượt B dùng ý định cũ nhưng COD 500.000. Chưa nhận hàng thực tế.

Hãy lập bảng phân loại hai lượt, tham chiếu cần trả và các tác dụng không được phép tạo. Nêu kết quả phải quan sát được nếu lượt A đến khi phản hồi cấp vận đơn đang chậm, thay vì sau khi đã có mã.

### Bài 2 — Giống địa chỉ nhưng không cùng phần hàng

Đơn thương mại `DH-22` có dòng A gồm bốn món. Đợt `DOT-1` đã phân bổ hai món vào kiện `K-1` từ kho W1. Khách tạo `DOT-2` gồm hai món còn lại từ kho W2, cùng địa chỉ và COD 200.000 như đợt đầu, có mã ý định mới. Đồng thời bưu cục nhận một cuộc gọi yêu cầu tạo lại `DOT-1` vì cửa hàng không tìm được nhãn. Chưa có bằng chứng nhận kiện nào vào mạng.

Hãy xác định phần nào đủ căn cứ xem là yêu cầu mới và phần nào cần nghi trùng. Lập các câu hỏi phải xác minh trước khi tạo công việc lấy thứ hai cho `DOT-1`. Đề xuất tiêu chí nghiệm thu bảo toàn tổng bốn món mà không chặn nhầm `DOT-2`.

### Bài 3 — Đã chống tạo trùng nhưng tiền vẫn bị ghi hai lần

Một yêu cầu có A và B, cho phép giao từng kiện; COD A 300.000, B 200.000. A được giao trong `LG-A-1` và thu 300.000; B chưa giao, chưa thu. Do mất mạng, cùng sự kiện `EV-A` và giao dịch thu `THU-A` được tải hai lần. Quỹ sau đó xác nhận nhận 290.000 cho khoản thu A. Một báo cáo cộng thành 600.000 vì đếm hai bản tải, rồi tính thiếu tiền 310.000.

Hãy sửa bảng kết quả hàng, thực thu, tiền chưa thu và tiền thiếu nộp. Nêu bằng chứng cần giữ và cách chứng minh cơ chế nhận lại yêu cầu tạo không đủ để ngăn lỗi ở lớp POD/COD.

### Bài 4 — Nạp lại tệp cũ sau khi hết thời hạn tra nhanh

Đơn thương mại `DH-44` gồm một món A trị giá thu hộ 500.000 đồng và một món B trị giá thu hộ 300.000 đồng; phí giao trả riêng. Dịch vụ cho phép tách đợt theo từng món. Đợt `DOT-1`, ý định `TAO-44-1` chỉ gồm A, đã tạo `YC-44-1`, vận đơn `VD-44-1` và kiện `K-44-A`. A đã được nhận giữ, giao thành công với `POD-44-A`, thực thu 500.000 và quỹ đã xác nhận nhận đủ 500.000. B chưa được phân bổ, chưa có kiện hoặc công việc lấy.

Tuần sau, dữ liệu phản hồi tra nhanh của mã ý định đã hết thời hạn giữ theo chính sách giả định, nhưng lịch sử yêu cầu và bằng chứng còn truy được. Khách nạp tệp gồm hai dòng: R1 gửi lại đúng `TAO-44-1` và toàn bộ dữ liệu A; R2 dùng `TAO-44-2` cho `DOT-2`, chỉ gồm B, cùng người nhận, địa chỉ và khách hợp đồng. R2 đã qua kiểm điều kiện dịch vụ, được duyệt phân bổ B, tạo `YC-44-2` và lịch lấy `LH-44-2`; chưa có bằng chứng nhận B. R1 chưa được phép tạo thêm tác dụng trước khi đối chiếu lịch sử. Hai dòng không phải hai bản của cả đơn 800.000 đồng.

Lập bảng xử lý R1/R2 gồm căn cứ, tham chiếu trả về và tác dụng được phép/bị chặn. Lập bảng lượng và tiền tại mốc sau xử lý cả hai dòng, tách phần đã giao, chưa nhận vào mạng, thực thu, chưa thu và chênh nộp. Nêu ba tiêu chí nghiệm thu, trong đó có gửi đồng thời R1 và R2, và cách xử lý nếu lịch sử A tạm không truy được thay vì được phép đoán tạo mới.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Không tạo nghĩa vụ lần hai:** bảng xử lý cần phân biệt hai loại phản hồi, không chỉ trả cùng thông báo “đã có”.

   | Lượt | Phân loại | Tham chiếu và kết quả trả | Tác dụng phải chặn |
   |---|---|---|---|
   | A giữ nguyên ý định và dữ liệu | Gửi lại tương đương | `YC-11`, `VD-11`, công việc `LH-11` đã có | Không tạo yêu cầu, nhãn có danh tính mới hoặc phân công cạnh tranh cùng phạm vi |
   | B dùng cùng ý định, đổi COD thành 500.000 | Mâu thuẫn dữ liệu | Báo COD khác dữ liệu đã tiếp nhận 480.000; chỉ rõ luồng đề nghị sửa | Không tự ghi đè COD, không coi 500.000 đã được chấp nhận, không tạo vận đơn thứ hai |

   Nếu lượt A đến khi kết quả cấp vận đơn chưa rõ, trả tham chiếu `YC-11` và trạng thái đang xử lý; tra kết quả đối tác hoặc tiếp tục phần việc còn dở. Không phát lệnh cấp mới vô điều kiện vì phản hồi chậm. Khi kết quả được xác minh, mọi lượt tương đương cùng trỏ đến một vận đơn và một phạm vi lịch lấy. Số kiện thực nhận vẫn bằng không vì chưa có bàn giao; hai lượt gửi không thay thế chứng từ nhận hàng.

2. **Bài 2 — Cùng địa chỉ không phải cùng phần hàng:** `DOT-2` có hai món còn lại từ W2, ý định mới và phạm vi không chồng lên hai món của `DOT-1`; đây là yêu cầu mới có căn cứ, vẫn cần qua kiểm dịch vụ thông thường. Cuộc gọi tạo lại `DOT-1` là nghi trùng cần xác minh, không phải lệnh tạo lịch lấy thứ hai.

   Trước quyết định cần hỏi: khách chỉ muốn tìm/in lại nhãn hay muốn gửi thêm hàng; nhãn cũ có còn hiệu lực; công việc lấy nào đang chạy; có bằng chứng nhận giữ hoặc một đợt vật lý khác không; ai xác nhận hồ sơ giữ lại và việc thu hồi phần dư. Đầu ra là liên kết cuộc gọi với kết quả xác minh và hồ sơ cũ, không xóa dấu vết cuộc gọi. Nghiệm thu được khi tổng lượng phân bổ hợp lệ của hai đợt bằng bốn món, không chồng cùng lượng; tra/in lại nhãn `DOT-1` không sinh thêm hai món hoặc lịch lấy cạnh tranh; `DOT-2` không bị từ chối chỉ vì giống địa chỉ/COD. Chưa kiện nào được coi đã vào mạng tại mốc đề bài.

3. **Bài 3 — Đối chiếu kết quả, không đếm lượt tải:** bảng đúng tại mốc quỹ xác nhận là:

   | Chỉ tiêu | Kết quả | Căn cứ |
   |---|---:|---|
   | Kết quả hàng | A đã giao; B còn mở, chưa giao | POD của A gắn `LG-A-1`; không có bằng chứng giao B |
   | Thực thu được xác nhận | 300.000 đồng | Một giao dịch `THU-A`, dù được tải hai lần |
   | COD chưa thu của B | 200.000 đồng | B chưa giao, không có khoản thu thực tế |
   | Quỹ thực nhận cho A | 290.000 đồng | Chứng từ quỹ của khoản thu A |
   | Chênh nộp cần xử lý | 10.000 đồng | 300.000 trừ 290.000, không phải 600.000 trừ 290.000 |

   Giữ hai lượt tải nguồn, liên kết chúng đến một sự kiện `EV-A`, một POD và một giao dịch; giữ bằng chứng quỹ cùng chủ công việc xử lý thiếu nộp. Không xóa POD hợp lệ hoặc sửa tiền khách đã trả thành 290.000 để khớp sổ. Thử gửi lại cùng yêu cầu tạo cho thấy vẫn chỉ một yêu cầu, nhưng gửi lại `EV-A`/`THU-A` phải được kiểm riêng ở lớp kết quả: số lần giao và tổng thực thu không tăng. Điều đó chứng minh bảo vệ cổng tạo chưa đủ bảo vệ bảng kê COD.

4. **Bài 4 — Hết tra nhanh không làm hàng đã giao trở thành mới:** R1 được đối chiếu lịch sử bền để nối về `YC-44-1`; R2 tiếp tục đợt B đã được duyệt, không bị chặn theo mã đơn chung.

   | Dòng | Căn cứ | Tham chiếu trả về | Tác dụng được phép / bị chặn |
   |---|---|---|---|
   | R1 | Cùng ý định, đúng phần A; lịch sử có nhận giữ, POD và thu/nộp | `YC-44-1`, `VD-44-1`, kết quả A đã giao | Ghi lượt nạp lại và trả kết quả; chặn tạo thêm kiện, vận đơn, lịch lấy hoặc nghĩa vụ 500.000 |
   | R2 | B còn chưa phân bổ trước dòng này; ý định/đợt mới và đã được duyệt | `YC-44-2`, lịch `LH-44-2` đang có | Giữ phân bổ B và lịch lấy duy nhất; chưa được ghi B đã nhận/giao/thu chỉ vì dòng thành công |

   | Phần/chỉ tiêu sau xử lý | Kết quả đúng |
   |---|---|
   | A | Một món đã giao trong `DOT-1`; không có phần A thứ hai |
   | B | Một món đã phân bổ cho `DOT-2`, chưa nhận vào mạng và chưa giao |
   | Tổng lượng có nghĩa vụ | Hai món, không phải ba món do R1 lặp |
   | Thực thu / quỹ nhận | 500.000 / 500.000 đồng từ A, không cộng lại khi xử lý R1 |
   | Chưa thu | 300.000 đồng của B, không phải chênh nộp |
   | Chênh nộp của khoản A | 0 đồng; không suy có giao dịch thu của B |

   Ba tiêu chí: (a) nạp lại R1 sau hết tra nhanh vẫn trả cùng yêu cầu từ lịch sử, số kiện A và tổng thực thu không tăng; (b) gửi đồng thời R1/R2 không khóa cả đơn `DH-44` và không phân bổ lại A, chỉ còn một lịch lấy có hiệu lực cho B; (c) gửi lại cả tệp trả kết quả theo từng dòng, không tạo lại `LH-44-2` hay khoản phải thu thứ hai. Nếu lịch sử A chưa truy được, giữ R1 chờ xác minh có đầu mối và hạn xử lý, chưa tạo tác dụng mới. Sự thiếu dữ liệu tra cứu là điều chưa biết, không phải bằng chứng chưa từng vận chuyển A; quyết định với R2 vẫn theo phạm vi B và các điều kiện đã có, không tự phủ nhận dữ kiện riêng của nó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã đơn thương mại không đủ làm khóa chống tạo lặp cho toàn bộ vòng đời đơn?
2. Cùng mã ý định nhưng COD thay đổi nên được phản hồi khác gửi lại tương đương như thế nào?
3. “Đối tác chưa rõ đã cấp mã hay chưa” khác gì với “đối tác đã xác nhận chưa thực hiện” đối với bước tiếp theo?
4. Vì sao phải giữ cả lượt nhận bản tin và danh tính yêu cầu nội bộ, dù nhiều lượt trỏ cùng hồ sơ?
5. Có một yêu cầu vận chuyển duy nhất đã chứng minh không thể ghi trùng khoản thu COD chưa? Vì sao?
6. Khi hai hồ sơ nghi trùng đều có bằng chứng nhận hai kiện vật lý khác nhau, có thể xóa/gộp một hồ sơ ngay không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Không đủ:** một đơn có thể tách kho, nhiều đợt hoặc phần gửi bổ sung. Phải xét ý định hành động và lượng/dòng thực hiện để không chặn đợt hợp lệ hoặc phân bổ lại cùng phần hàng.
2. **Báo mâu thuẫn thay vì giả vờ thành công như cũ:** giữ nghĩa vụ đã tiếp nhận, nêu trường COD khác và chỉ dẫn luồng sửa theo phiên bản/thẩm quyền. Cùng mã không cho quyền ghi đè số tiền đã dùng để điều phối.
3. **Chưa rõ cần tra/xác minh trước khi tạo thêm:** lời gọi trước có thể đã thành công ngoài hệ thống đang nhìn thấy. Xác nhận chưa thực hiện là một căn cứ khác, vẫn phải kiểm phạm vi và cơ chế khôi phục được thỏa thuận, không tự mặc định mọi lỗi kết nối đều được tạo mới.
4. **Hai lớp trả lời khác nhau:** lượt nhận giải thích nguồn đã gửi gì và lúc nào; yêu cầu bền cho biết ý định nào được xử lý và công việc nào có hiệu lực. Giữ cả hai giúp kiểm trùng, mâu thuẫn và lỗi phản hồi mà không biến số bản tin thành số yêu cầu.
5. **Chưa:** một yêu cầu vẫn có nhiều sự kiện quét, lần giao và giao dịch tiền. Phải nhận diện POD/khoản thu theo phạm vi riêng và giữ dấu gửi lại; nếu chỉ chặn ở cổng tạo, báo cáo vẫn có thể cộng một khoản hai lần.
6. **Không:** có thể có hai đợt gửi thật hoặc gán nhầm bằng chứng. Phải xác minh kiện, nhãn, nhận giữ và tiền của từng hồ sơ rồi phê duyệt điều chỉnh đúng phạm vi; gộp dữ liệu không được làm biến mất một kiện hay một khoản thu thực tế.

</details>

## Checklist nghiệm thu

- [ ] Mã ý định có phạm vi chủ thể/nguồn/hành động rõ ràng và liên kết được tới yêu cầu nội bộ.
- [ ] Tập trường so sánh nêu rõ phần hàng, dịch vụ, COD và quy tắc chuẩn hóa; khác nghĩa vụ không bị coi là tương đương.
- [ ] Gửi lại sau mất phản hồi trả cùng tham chiếu hoặc trạng thái chờ, không sinh lịch lấy cạnh tranh.
- [ ] Hai lượt cùng ý định đến đồng thời chỉ tạo một yêu cầu và một tập công việc có hiệu lực cho cùng phạm vi.
- [ ] Đợt mới từ phần hàng chưa phân bổ được kiểm riêng, không bị chặn chỉ vì trùng mã đơn/địa chỉ.
- [ ] Kết quả đối tác chưa rõ có đầu mối, căn cứ tra cứu và điều kiện kết thúc; không được đánh đồng với chưa thực hiện.
- [ ] In lại nhãn, nạp lại tệp và khôi phục tác vụ dở giữ đúng danh tính và phản hồi được từng dòng.
- [ ] Quét/POD/khoản thu gửi lại không tăng số kiện nhận, lần giao hoặc thực thu; tiền chưa thu tách khỏi thiếu nộp.
- [ ] Hết thời hạn tra nhanh vẫn có cách đối chiếu lịch sử hoặc giữ chờ xác minh, không tự tạo nghĩa vụ cũ lần hai.
- [ ] Hồ sơ nghi trùng đã có nhận giữ/tiền được sửa theo thẩm quyền và giữ được lịch sử, không bị xóa để làm đẹp số liệu.

## 8. Ghi nhớ khi chốt yêu cầu chống trùng

Hệ thống tiếp nhận tốt cho phép khách **gửi lại mà không nhân đôi nghĩa vụ**, nhưng vẫn cho phép **gửi mới khi có phần hàng mới được xác định**. Mã ý định, phiên bản dữ liệu, phạm vi hàng và kết quả xử lý phải nối được với nhau; không dùng sự giống nhau của địa chỉ hay số tiền thay cho căn cứ nghiệp vụ.

Khi có lỗi kết nối, trước hết làm rõ điều đã xảy ra, điều đã được xác nhận và điều còn chưa biết. Giữ lịch sử lượt nhận, bảo vệ công việc phía sau, xác minh phần hàng thực nhận và đối chiếu COD riêng. Chống tạo trùng không phải quyền xóa một kiện, bỏ qua một khoản tiền hoặc kết thúc một công việc còn mở.

## Tài liệu tham khảo

- [DHL eCommerce API — Labels and Shipments](https://api-gw.dhlparcel.eu/docs/guide/chapters/04-labels.html): đối chiếu cách một API logistics cụ thể dùng định danh cho tạo shipment và phân biệt với tham chiếu đơn của khách. Đây là ví dụ triển khai của dịch vụ đó, không phải hợp đồng mã áp dụng cho mọi nhà vận chuyển.
- [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): tham khảo cơ chế nhận lại cùng hành động, so tham số và giới hạn lưu kết quả của một API cụ thể. Bài học chỉ dùng làm phép đối chiếu khái niệm; không lấy thời hạn hoặc quy tắc của Stripe làm chính sách logistics.
- [GS1 — EPCIS Standard 2.0](https://ref.gs1.org/standards/epcis/2.0.0/): tra cứu sự kiện, định danh và mốc thời gian khi phân biệt bản gửi lại với sự việc vận hành. EPCIS không thay quy tắc tiếp nhận đơn, giao từng kiện hay đối soát COD giả định trong bài.
