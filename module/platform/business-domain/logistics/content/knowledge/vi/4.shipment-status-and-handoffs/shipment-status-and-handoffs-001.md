# Trạng thái riêng của đơn hàng, kiện hàng, vận đơn và lần giao

> “Đã giao” chỉ có nghĩa khi biết đã giao đối tượng nào, cho ai và dựa trên bằng chứng gì. Một kiện được người nhận chấp nhận không làm mọi kiện trong vận đơn hoàn tất; một lần giao đã kết thúc cũng không chứng minh đơn hàng đã được thực hiện đủ hoặc tiền thu hộ đã được đối soát.

## Mục tiêu học tập

- Phân biệt ý nghĩa và phạm vi của trạng thái đơn hàng, kiện hàng, vận đơn và lần giao.
- Dựng bảng kết quả nhiều cấp từ chi tiết giao từng kiện, POD và xác nhận nhận giữ.
- Kiểm chứng điều kiện đóng một lần giao hoặc vận đơn khi có giao một phần, giao lại và hoàn hàng.
- Xử lý bản tin trùng, dữ liệu đến muộn và sửa sai có thẩm quyền mà không xóa lịch sử hay tăng giả số lượt giao.
- Đối chiếu kết quả hàng với khoản COD thực thu, thực nộp và công việc còn mở tại một mốc chốt dữ liệu.

## Bối cảnh và phạm vi

Khi người vận hành hỏi “đơn này đang ở đâu?”, câu trả lời có thể cần bốn lớp: nhu cầu hàng nào chưa đáp ứng, kiện vật lý nào đang do ai giữ, phạm vi vận chuyển nào còn mở và lần giao nào vừa tạo ra kết quả. Dùng chung một danh sách trạng thái cho cả bốn lớp sẽ che mất giao một phần, giao lại, hoàn hàng và những chênh lệch phải xử lý.

Bài học xây dựng một mô hình nghiệp vụ minh họa cho mạng giao nhận nội địa. Các tên trạng thái, mã, số tiền, ngày và quy tắc dịch vụ dưới đây là giả định đã chốt cho tình huống, không phải bộ mã bắt buộc của mọi hãng hay ánh xạ trực tiếp của một chuẩn quốc tế. Trong bài, POD là bằng chứng giao hàng và COD là khoản tiền thu hộ. Phạm vi là kết quả logistics; trạng thái thanh toán thương mại, hoàn tiền và bồi thường có thể liên quan nhưng không được tự suy ra từ hành trình kiện.

## 1. Định danh đối tượng trước khi đặt tên trạng thái

Một mã xuất hiện trên màn hình chưa cho biết nó đang đại diện cho loại đối tượng nào. Phải xác định đúng đối tượng và quan hệ trước, sau đó mới giải thích được sự thay đổi trạng thái.

| Đối tượng | Câu hỏi nó trả lời | Quan hệ cần giữ | Ví dụ kết quả không được suy rộng |
| --- | --- | --- | --- |
| Đơn hàng | Phần nhu cầu của khách đã được đáp ứng đến đâu? | Dòng hàng, lượng cần giao, phân bổ thực hiện, các vận đơn liên quan | Một vận đơn xong không làm dòng hàng ở kho khác tự hoàn tất |
| Kiện hàng | Đơn vị vật lý này đang ở công đoạn nào và do ai nhận giữ? | Nội dung kiện, định danh bền, bàn giao, nhãn và lịch sử cấu trúc | Nhận đủ vỏ kiện chưa chứng minh đã kiểm đủ số món bên trong |
| Vận đơn | Phạm vi dịch vụ vận chuyển đã được tiếp nhận và thực hiện đến đâu? | Các kiện thuộc phạm vi có hiệu lực, bên vận chuyển và điều kiện dịch vụ | Một kiện giao thành công không làm tất cả kiện cùng vận đơn thành công |
| Lần giao | Một lượt thực hiện giao đã tạo kết quả gì cho phần hàng được giao việc? | Người thực hiện, địa điểm/điều kiện giao, các chi tiết kiện, bằng chứng kết quả | Đóng lần giao có thể gồm giao thành công, chưa giao hoặc từ chối, không chỉ một kết quả |

Trong mô hình của bài, **một lần giao** là một lượt thực hiện có định danh riêng tại một địa chỉ nhận, cho một tập kiện đã xác định. Lần giao có thể chứa nhiều chi tiết kiện; không đồng nhất với cả tuyến giao qua nhiều địa chỉ. Doanh nghiệp dùng đơn vị tổ chức khác vẫn phải ghi rõ phạm vi và cách đếm, không suy số lần từ số dòng quét.

Ví dụ: `DH-410` có các dòng X, Y và Z, mỗi dòng một món. X được đóng trong `K-A`, Y trong `K-B`, Z trong `K-C`. Vận đơn `VD-A` có A và B, còn `VD-B` có C. Lần giao `LG-A1` chỉ nhận nhiệm vụ cho A và B. Không có kết quả của C trong `LG-A1`, kể cả khi ba kiện cùng thuộc một đơn hàng.

Quan hệ cũng có phiên bản. Đổi nhãn của `K-A` không tạo kiện mới; thay vận đơn phải giữ liên kết lịch sử của cùng kiện. Khi tách/gộp thực sự làm thay đổi cấu trúc hàng, việc tổng hợp cần dựa trên lượng hàng và quan hệ nguồn–đích có hiệu lực, không cộng cả kiện nguồn đã ngừng dùng với kiện đầu ra.

## 2. Một đối tượng có nhiều chiều thông tin, không chỉ một ô trạng thái

Đối với cùng một kiện, những câu sau có thể đồng thời đúng:

- Kiện đã được người nhận chấp nhận trong lần giao thứ hai.
- Bằng chứng giao đã được kiểm tra hợp lệ.
- Nhân viên đã thu tiền nhưng chưa bàn giao đủ tiền vào quỹ.
- Bản quét xuất kho trước đó mới đến máy chủ sau khi bằng chứng giao đã đến.

Nếu tất cả bị ép vào một trường “đang xử lý/hoàn tất/lỗi”, người vận hành không biết còn vướng việc gì. Một cách tách phù hợp với bài toán là:

| Chiều nghiệp vụ | Dữ kiện cần diễn đạt | Không được thay thế bằng |
| --- | --- | --- |
| Tiến trình hàng | Đã nhận, đang vận chuyển, chờ giao lại, đã giao, đang hoàn, đã nhận hoàn | Tình trạng đã thu hoặc chưa thu tiền |
| Nhận giữ | Bên đang giữ được xác nhận, căn cứ nhận, địa điểm kiểm nhận cuối | Tên người được phân công nhưng chưa nhận kiện |
| Kết quả thực hiện | Thành công, chưa thành công, bỏ qua có lý do, chưa xác minh, theo đúng phạm vi lần giao | Nhãn trạng thái tổng của đơn |
| Tính đầy đủ của bằng chứng | Thiếu, đang xác minh, được chấp nhận, có yêu cầu sửa | Suy đoán rằng một bức ảnh bất kỳ là POD hợp lệ |
| Dòng tiền COD | Phải thu theo phần giao, thực thu, đã nộp, đã đối chiếu, chênh lệch | Trạng thái hành trình kiện |
| Chất lượng thông tin | Bản tin trùng, nguồn xung đột, thiếu liên kết, sự kiện đến muộn | Kết luận hàng đã mất, giao thất bại hoặc khách chưa trả tiền |

Không nhất thiết mỗi chiều đều trở thành một máy trạng thái riêng. Điều quan trọng là yêu cầu nghiệp vụ và báo cáo không làm mất các khác biệt này. “Đã giao, COD còn chênh lệch” là một mô tả hợp lệ hơn việc hạ kiện về “chưa giao” để giữ hồ sơ mở.

Một hồ sơ cần lưu được cả **sự kiện đã xảy ra** và **trạng thái hiện tại đã suy ra**. Nhật ký có thể có nhiều lần thất bại; trạng thái hiện tại vẫn là đã giao nếu một lần sau đã thành công và chưa có bằng chứng sửa sai được phê duyệt. Lịch sử không biến mất khi trạng thái hiện tại thay đổi.

## 3. Trạng thái kiện bám vào hàng vật lý và bằng chứng nhận giữ

Kiện là cấp dễ gắn nhất với quét mã, kiểm đếm và bàn giao vật lý. Nhưng bản quét vẫn cần có loại nghiệp vụ và phạm vi xác nhận. Đọc được mã tại cửa kho không tự chứng minh bên kho đã chấp nhận nhận giữ; có thể đó chỉ là kiểm hướng, kiểm ra hoặc quét thử.

Bảng sau là các mốc minh họa, không phải chuỗi bắt buộc mọi kiện đều đi qua:

| Mốc của kiện | Điều kiện được phép ghi | Bằng chứng thường cần trong mô hình | Điều chưa được kết luận |
| --- | --- | --- | --- |
| Chờ bàn giao | Đã có hồ sơ/nhãn nhưng chưa xác nhận nhận hàng thực tế | Phân bổ, nhãn và yêu cầu dịch vụ | Hãng đã nhận giữ kiện |
| Đã tiếp nhận | Bên nhận chấp nhận đúng kiện theo quy tắc bàn giao | Xác nhận nhận, danh sách kiện, bên giao–nhận | Đã tới kho đích hoặc giao người nhận |
| Đang vận chuyển | Chặng đã nhận đúng phạm vi và kiện được xác nhận đi tiếp | Chuyến, bảng kê và sự kiện xuất/nhận chặng | Chỉ có kế hoạch chuyến là kiện đã thực xếp |
| Chờ giao tại điểm phát | Điểm phát nhận giữ, chưa có giao cuối hợp lệ | Xác nhận nhận tại điểm, phạm vi kiện | Đã có người nhận cuối |
| Đang thực hiện giao | Kiện được bàn giao cho lượt giao đang hiệu lực | Nhận nhiệm vụ và nhận kiện của người giao | Đã giao xong hoặc COD đã thu |
| Chờ xử lý sau lần giao | Có kết quả chưa giao và đã xác định nơi/bên tiếp tục giữ | Lý do, thời điểm, chi tiết lần giao và xác nhận nhận lại nếu có | Tự động đủ điều kiện hoàn |
| Đã giao | Đúng người/phạm vi được chấp nhận và POD đạt quy tắc dịch vụ | Chi tiết kiện, lần giao, người nhận và bằng chứng tương ứng | Mọi nghĩa vụ tiền đã xong |
| Đang xử lý hoàn | Đã có quyết định hoàn và công đoạn hoàn đã bắt đầu theo quy tắc | Phê duyệt, phạm vi, chặng hoặc bàn giao hoàn | Người gửi đã nhận lại |
| Đã nhận hoàn | Bên nhận hoàn xác nhận đúng phạm vi, có ngoại lệ nếu thiếu/hỏng | Bằng chứng nhận hoàn, tình trạng hàng, nơi nhận | Đơn hàng đã giao thành công cho khách |

“Yêu cầu hoàn đã duyệt” có thể là một mốc quyết định riêng trước khi kiện đi vào vận chuyển hoàn. Nếu chưa chuyển kiện, phải tiếp tục thể hiện ai giữ và công việc nào đang chờ; không dùng tên gọi để giả lập một chuyển động chưa xảy ra.

```mermaid
flowchart TD
    A["Hồ sơ kiện, chưa nhận thực tế"] --> B["Bên nhận xác nhận tiếp nhận"]
    B --> C["Vận chuyển và bàn giao các chặng"]
    C --> D["Điểm phát xác nhận nhận kiện"]
    D --> E["Thực hiện một lần giao"]
    E --> F{"Kết quả đúng phạm vi?"}
    F -->|Được chấp nhận| G["Đã giao, liên kết POD"]
    F -->|Chưa giao| H["Chờ quyết định, biết bên giữ"]
    H --> I["Chấp thuận giao lại"]
    I --> E
    H --> J["Chấp thuận và thực hiện hoàn"]
    J --> K["Bên nhận hoàn xác nhận"]
    F -->|Chưa đủ căn cứ| L["Chờ xác minh bằng chứng"]
    L --> F
```

Sơ đồ chỉ mô tả một luồng điển hình. Kiện có thể bị giữ vì sai lệch nhận, đi lại chặng hoặc cần sửa kết quả. Không nên xử lý mọi điều đó bằng một thứ tự số “trạng thái lớn hơn thắng”. Chờ giao lại sau thất bại là tiến trình hợp lệ; xuất hiện một bản tin cũ “đang vận chuyển” sau POD lại không phải lý do tự quay kiện về công đoạn trước.

Ngoại lệ cần chủ thể giải quyết. Nếu bảng kê ghi ba kiện nhưng kho chỉ xác nhận hai, hai kiện nhận được vẫn có thể đi tiếp theo chính sách. Kiện còn lại phải có hồ sơ sai lệch và bên nhận giữ cuối được xác nhận, không được mặc định kho mới đã nhận cả ba hoặc gắn trạng thái “mất” chỉ từ thiếu một lượt quét.

## 4. Trạng thái lần giao là trạng thái công việc, kết quả nằm ở từng chi tiết

Lần giao có vòng đời thực hiện riêng:

| Trạng thái công việc lần giao | Ý nghĩa | Ràng buộc |
| --- | --- | --- |
| Dự kiến | Đã lập kế hoạch, chưa xác nhận thực hiện | Không tính là lần đã tới giao |
| Đã giao nhiệm vụ | Có người nhận việc và phạm vi kiện | Phân công chưa thay cho xác nhận nhận hàng |
| Đang thực hiện | Lượt đã bắt đầu theo tiêu chí dịch vụ | Phải biết kiện nào thực sự tham gia |
| Đã đóng | Tất cả chi tiết trong phạm vi đã có kết quả được xử lý theo quy tắc đóng | Không đồng nghĩa tất cả chi tiết đều giao thành công |
| Đã hủy trước thực hiện | Nhiệm vụ bị rút trước khi tạo một lượt thực hiện hợp lệ | Giữ lý do và căn cứ; không tăng số lần giao thực tế |

Ở cấp chi tiết `lần giao × kiện`, cần lưu kết quả như “chấp nhận giao”, “chưa giao vì vắng”, “người nhận từ chối” hoặc “không thực hiện, loại khỏi phạm vi có lý do”. Cần phân biệt chi tiết chưa có kết quả với kết quả chưa giao: thiếu báo cáo không đủ để khẳng định nhân viên đã tới địa chỉ nhưng khách vắng.

Ví dụ `LG-A1` được giao A và B, người nhận chỉ nhận A. Khi mọi chi tiết đã được kiểm tra, lần giao có thể **đã đóng, kết quả hỗn hợp**: A thành công, B chưa thành công. Kiện A đã giao; B chờ giao lại. “Đã đóng” ở lần giao trả lời câu hỏi còn thao tác của lượt này không, không trả lời hàng còn phải giao hay không.

Khi giao B lần nữa, tạo `LG-A2` với một chi tiết B. Không mở lại `LG-A1`, không sửa kết quả B của lượt cũ thành thành công. Hai lượt cùng giải thích được vì sao tổng số lần thực hiện đối với B là hai, còn A chỉ là một. Một POD gửi lại ba lần vẫn thuộc cùng kết quả của cùng chi tiết, không tạo ba lượt.

Cách đếm phải chốt rõ:

- Số lần giao của một kiện: đếm các lượt thực hiện hợp lệ có chi tiết của kiện đó, theo tiêu chí đã chấp thuận; loại nhiệm vụ bị hủy trước thực hiện.
- Số lần giao của vận đơn: có thể đếm các lượt phân biệt chạm vào phạm vi vận đơn, không cộng số lần theo từng kiện nếu một lượt chứa nhiều kiện.
- Số bản tin quét, số ảnh và số lần thiết bị gửi lại: là lượng dữ liệu, không phải lượng lần giao.

Nếu doanh nghiệp cho phép hoàn tất lượt dù có chi tiết đang tranh chấp, cần trạng thái đóng hành chính kèm hồ sơ xác minh mở và không công nhận kết quả kiện tương ứng. Không được gọi một lượt “giao thành công” chỉ để kết thúc công việc của nhân viên.

## 5. Vận đơn tổng hợp đúng phạm vi dịch vụ, không sao chép một kiện đại diện

Vận đơn biểu diễn phạm vi vận chuyển. Để tổng hợp, phải biết những kiện nào thuộc phạm vi đang có hiệu lực, kiện nào đã bị loại bằng quyết định hợp lệ và kiện nào chỉ đổi mã. Không dùng một kiện đầu danh sách, lần quét sau cùng hoặc vận đơn của một đối tác thay cho toàn bộ phạm vi.

Với dịch vụ cho phép giao theo kiện, báo cáo vận đơn có thể giữ hai phần:

1. **Tình trạng công việc:** chưa nhận, tiếp nhận một phần, đang thực hiện, còn ngoại lệ, đã đóng phạm vi.
2. **Cơ cấu kết quả:** bao nhiêu kiện đã giao, chưa giao, đang hoàn, đã nhận hoàn, đang chờ xác minh.

Cách thể hiện “đang thực hiện: 1 đã giao, 1 chờ giao lại” có ích hơn “đang giao” nếu người dùng cần quyết định phần việc tiếp theo.

| Tập kết quả của phạm vi vận đơn | Nhãn tổng hợp minh họa | Phần thông tin phải giữ |
| --- | --- | --- |
| Hai kiện chưa được xác nhận nhận thực tế | Chờ tiếp nhận | Không có căn cứ để báo đang vận chuyển |
| Một kiện đã nhận, một kiện chưa nhận | Tiếp nhận một phần | Nêu kiện nào chưa nhận và ngoại lệ bàn giao |
| Một kiện đã giao, một kiện còn chờ giao | Giao một phần, còn mở | Không công nhận hoàn tất tất cả |
| Mọi kiện bắt buộc đều có POD giao hợp lệ | Đã giao đủ phạm vi | Tiền và các tranh chấp độc lập vẫn theo dõi riêng |
| Một kiện đã giao, một kiện đang hoàn | Kết quả hỗn hợp, còn luồng hoàn | Nêu kiện và trách nhiệm trong luồng còn mở |
| Một kiện đã giao, một kiện đã được nhận hoàn | Đã đóng hàng, kết quả hỗn hợp | Không ghi “giao đủ”; lưu phần hoàn và phần giao |
| Tất cả kiện đã được nhận hoàn | Đã nhận hoàn đủ phạm vi | Không đồng nhất với việc khách đã nhận đơn |

“Đã đóng hàng” cần điều kiện cụ thể trong dịch vụ: không còn chặng hoặc lần giao đang mở, mọi phần hàng có kết quả đầu cuối đã được chấp nhận, ngoại lệ nào được chuyển sang quy trình khác phải có người nhận xử lý. Chỉ đóng phạm vi vận chuyển không được xóa hồ sơ lệch tiền hoặc quyền khiếu nại.

Trong mô hình này, một kiện có thể có cả lịch sử đã giao và sau đó mở dịch vụ thu hồi. Khi đó phải chỉ rõ đang báo cáo **luồng giao gốc** hay **luồng thu hồi mới**. Không ghi đè POD gốc như thể chưa từng giao; cũng không giấu công việc thu hồi bằng nhãn hoàn tất của luồng cũ.

## 6. Đơn hàng cần tổng hợp theo phần nhu cầu, không chỉ số vận đơn đã xong

Đơn hàng chứa nhu cầu hàng. Nếu một dòng gồm mười món được đóng vào hai kiện, đếm “một trong hai kiện đã giao” không đủ để nói đã giao 50% lượng hàng: mỗi kiện có thể chứa lượng khác nhau. Muốn trả lời tiến độ thực hiện đơn, phải nối POD của kiện tới dòng hàng và lượng tương ứng trong bản kê có căn cứ.

Một phiếu logistics của dòng đơn nên phân biệt:

| Đại lượng | Ví dụ ý nghĩa | Điểm kiểm tra |
| --- | --- | --- |
| Lượng cần thực hiện theo cam kết đang hiệu lực | Mười món X | Có điều chỉnh nhu cầu được chấp thuận không? |
| Lượng đã giao được chấp nhận | Sáu món X có phạm vi POD phù hợp | Có đang đếm cả kiện nguồn đã tách không? |
| Lượng chưa giao còn trong mạng | Hai món đang chờ giao, hai món đang hoàn | Phải có vị trí/bên giữ và việc tiếp theo |
| Lượng đã nhận hoàn | Hàng về đúng nơi nhận hoàn | Không tự chuyển thành lượng đã giao cho khách |
| Lượng hủy hoặc được giải quyết theo thỏa thuận | Phần nhu cầu không còn phải thực hiện | Phải có thẩm quyền, thời điểm và lịch sử thay đổi |

Không lấy một công thức duy nhất áp lên mọi dịch vụ. Với một lượng gốc được cố định trong tình huống, có thể kiểm bảo toàn bằng các nhóm loại trừ nhau như: đã giao cho người nhận, đang xử lý vật lý, đã nhận hoàn, chưa xuất hoặc được giải quyết bằng quyết định không phải giao. Phải định nghĩa rõ ranh giới các nhóm để cùng một món không bị tính hai lần.

**Khép lại công việc logistics hiện tại** và **đáp ứng đủ nhu cầu đơn** là hai nhận định khác nhau. Hai món giao và một món hoàn có thể khiến toàn bộ chặng hiện tại hết việc, nhưng đơn vẫn chưa được thực hiện đủ như ban đầu. Bộ phận thương mại có thể cần chốt hủy phần còn lại hoặc tạo phần thực hiện thay thế. Logistics không được tự xóa nhu cầu còn thiếu chỉ vì vận đơn hoàn đã đóng.

Một đơn có ba vận đơn đã đóng cũng chưa chắc giao đủ: một vận đơn đóng do chưa nhận hàng, một vận đơn là nhãn thay của phạm vi cũ, một vận đơn đã hoàn. Bằng chứng đóng hồ sơ không thay cho bằng chứng đáp ứng từng phần hàng.

## 7. Quy tắc nối sự kiện với bốn lớp trạng thái

Mỗi thay đổi cần một “hợp đồng ý nghĩa” đủ rõ để người vận hành và người kiểm thử dùng chung:

| Thành phần | Câu hỏi phải trả lời |
| --- | --- |
| Định danh và phạm vi | Tác động tới kiện nào, chi tiết lần giao nào, luồng dịch vụ nào? |
| Loại sự kiện | Là đọc mã, nhận giữ, phân công, kết quả giao, quyết định hoàn hay nhận tiền? |
| Thời điểm | Sự việc xảy ra lúc nào, máy chủ nhận khi nào, kết quả được xác minh khi nào? |
| Nguồn và thẩm quyền | Ai ghi, bên nào được xác nhận, người sửa có quyền gì? |
| Điều kiện trước | Đã có nhận giữ, đúng nhiệm vụ, đúng phạm vi nhận và đúng phiên bản chính sách chưa? |
| Bằng chứng | POD/bảng kê/chứng từ nào xác nhận điều gì? |
| Tác động | Đổi trực tiếp chiều nào, tổng hợp lại chiều nào, chiều nào không đổi? |
| Kết quả khi không đủ điều kiện | Chờ xác minh, từ chối áp hiệu lực hoặc mở ngoại lệ do ai xử lý? |

Ví dụ quy tắc nhận kết quả giao thành công:

- Đầu vào có mã kiện và chi tiết lần giao khớp nhau; nhiệm vụ chưa bị hủy trước thực hiện.
- Người thực hiện đã được xác định và bằng chứng gắn đúng người nhận/phạm vi theo dịch vụ.
- Nếu đạt: ghi kết quả chi tiết thành công, suy kết quả giao hiện tại của kiện và tổng hợp lại vận đơn, dòng đơn liên quan.
- Nếu không đạt: giữ báo cáo chờ xác minh và giao người xử lý; không tự tạo POD hoặc chuyển toàn đơn thành công.
- Nếu có khoản thu: ghi vào chuỗi COD với định danh khoản thu. Không mặc định giao thành công thì quỹ đã nhận tiền.

**Bản tin được tiếp nhận** không đồng nghĩa **sự kiện được áp hiệu lực**. Có thể lưu một bản tin để điều tra nhưng chưa cho tác động tới hàng hoặc tiền. Nhãn “đang xác minh dữ liệu” nên gắn đúng hồ sơ thông tin; người dùng vẫn cần nhìn thấy mốc hàng cuối được xác nhận, không biến cả kiện thành một trạng thái chung “lỗi”.

## 8. Sản phẩm mẫu: ba kiện, hai vận đơn và kết quả giao hỗn hợp

### 8.1. Dữ kiện và chính sách đã chốt

Đơn `DH-410` có ba dòng, mỗi dòng một món, đóng độc lập thành ba kiện:

| Dòng | Kiện | Vận đơn | COD được chấp thuận |
| --- | --- | --- | ---: |
| X | `K-A` | `VD-A` | 300.000 đồng |
| Y | `K-B` | `VD-A` | 200.000 đồng |
| Z | `K-C` | `VD-B` | 100.000 đồng |
| Tổng | Ba kiện | Hai vận đơn | 600.000 đồng |

Dịch vụ cho phép giao tách theo kiện; chỉ thu khoản COD của kiện được người nhận chấp nhận. Phí vận chuyển được thanh toán riêng, không trừ vào COD. Chưa có quyết định hủy lượng nhu cầu ban đầu. Đóng công việc vận chuyển không tự giải quyết phần đơn chưa giao cho khách.

Khi giao chưa thành công, kiện phải có bên giữ được xác định; việc đưa về điểm phát cần xác nhận nhận lại. Trong tình huống này, lượt có kiện chưa giao chỉ được đóng sau khi điểm phát đã xác nhận nhận lại các kiện đó và mọi chi tiết đã có kết quả. Hoàn cần người gửi chấp thuận và chỉ được công nhận nhận hoàn khi người gửi xác nhận đúng kiện. Không lấy yêu cầu hoàn làm kết quả nhận hoàn.

### 8.2. Nhật ký theo sự việc và thời điểm được biết

Các thời điểm thuộc múi giờ UTC+07. D1, D2, D3 là ba ngày liên tiếp trong tình huống, không phải lịch dịch vụ của hãng cụ thể.

| Sự kiện | Xảy ra | Máy chủ nhận | Phạm vi và bằng chứng | Tác động hợp lệ |
| --- | --- | --- | --- | --- |
| `E01` | D1 08:00 | D1 08:01 | Điểm nhận xác nhận A, B, C theo bảng kê `BG-01` | Ba kiện đã tiếp nhận; cả hai vận đơn nhận đủ phạm vi |
| `E02` | D1 12:00 | D1 12:01 | Điểm phát xác nhận nhận đủ ba kiện sau các chặng | Ba kiện ở điểm phát; chưa giao người nhận |
| `E03` | D1 13:00 | D1 13:01 | Nhân viên N1 nhận A/B, mở `LG-A1` | A/B đang thực hiện giao; C vẫn chờ tại điểm phát |
| `E04` | D1 14:30 | D1 14:45 | A được nhận, `POD-A1` hợp lệ; khoản thu `T-A1` 300.000 đồng | Chi tiết A thành công, A đã giao; chưa đóng cả VD-A |
| `E05` | D1 14:35 | D1 14:46 | B chưa giao vì người nhận chưa thể nhận B; kết quả được xác minh | Chi tiết B chưa thành công, B do N1 tiếp tục giữ theo nhiệm vụ |
| Gửi lại `E04` | D1 14:30 | D1 14:47 | Cùng định danh, cùng nội dung do thiết bị gửi lại | Không phát sinh POD, lần giao hoặc khoản thu thứ hai |
| Bản tin xuất giao của `E03` đến muộn | D1 13:00 | D1 14:50 | Đối tác gửi chậm, đã đối chiếu cùng lượt giao | Bổ sung lịch sử; không hạ A về đang giao |
| `E06` | D1 15:30 | D1 15:31 | Điểm phát nhận lại B, xác nhận `BG-LAI-B` | B chờ giao lại, bên giữ được xác nhận là điểm phát; LG-A1 đóng hỗn hợp |
| `E07` | D1 17:00 | D1 17:01 | Quỹ xác nhận N1 chỉ nộp 200.000 đồng cho `T-A1` | Chênh lệch 100.000 đồng so với thực thu; A vẫn đã giao |
| `E08` | D2 10:30 | D2 10:31 | Người giao nhận B và thực hiện `LG-A2`; POD-B2 đạt, khoản thu `T-B2` 200.000 đồng | B đã giao; LG-A2 đóng thành công; VD-A giao đủ |
| `E09` | D2 11:00 | D2 11:01 | Người giao nhận C, thực hiện `LG-C1`; người nhận từ chối, không thu tiền | Chi tiết C chưa thành công; người giao giữ C chờ nhận lại điểm phát |
| `E10` | D2 11:30 | D2 11:31 | Người gửi duyệt hoàn C; điểm phát xác nhận nhận lại C, đóng LG-C1 rồi bàn giao chặng hoàn | C đang hoàn; VD-B còn luồng hàng mở |
| `E11` | D3 16:00 | D3 16:01 | Người gửi xác nhận nhận C theo `BG-HOAN-C` | C đã nhận hoàn; VD-B đóng hàng với kết quả hoàn |
| `E12` | D3 17:00 | D3 17:01 | Quỹ xác nhận nộp đủ 200.000 đồng của `T-B2` | Phần B khớp nộp; chênh lệch 100.000 đồng của A vẫn mở |

Dòng `E03` đến muộn không phải lần giao mới; bản gửi lại `E04` không phải một lần khách trả tiền nữa. Một báo cáo khác dùng ID mới nhưng cùng khoản thu thực tế cũng cần được đối chiếu, không được coi cơ chế kiểm ID trùng là đủ để ngăn mọi thu trùng nghiệp vụ.

### 8.3. Phiếu kết quả tại hai mốc chốt

Tại **D1 15:00**, máy chủ đã biết E01–E05 và bản tin muộn, chưa có xác nhận nhận lại B hoặc thu quỹ:

| Cấp | Kết quả đúng | Phần việc còn mở |
| --- | --- | --- |
| A | Đã giao, POD-A1 hợp lệ; thực thu 300.000 đồng | Chưa có xác nhận nộp quỹ |
| B | Lượt đầu chưa giao, hiện N1 đang giữ theo bằng chứng gần nhất | Nhận lại điểm phát và quyết định lượt tiếp |
| C | Chờ giao tại điểm phát | Chưa tạo hoặc thực hiện lượt giao cho C |
| LG-A1 | Chi tiết A thành công, B chưa thành công; chưa đóng theo quy tắc nhận lại đã chốt | Chờ xác nhận phần B về điểm phát |
| VD-A | Giao một phần, một kiện còn mở | B chưa giao |
| VD-B | Đã tiếp nhận, chờ thực hiện giao | C chưa giao |
| DH-410 | Đã giao X; Y và Z còn chưa đáp ứng | Không được ghi giao đủ ba món |

Tại **D3 17:05**, đã có toàn bộ sự kiện trong bảng:

| Cấp | Kết quả đúng | Điều không được nói |
| --- | --- | --- |
| A | Đã giao; thực thu 300.000, nộp 200.000, chênh lệch 100.000 | “Chưa giao vì chưa đủ tiền nộp” |
| B | Đã giao ở LG-A2; thực thu/nộp 200.000 | “LG-A1 được sửa thành B giao thành công” |
| C | Đã nhận hoàn; thực thu 0 | “C giao thành công vì vận đơn đã đóng” |
| LG-A1 | Đã đóng, kết quả hỗn hợp | “Mọi chi tiết của lần giao đều thành công” |
| LG-A2 | Đã đóng thành công cho B | “Có thêm một lượt giao A” |
| LG-C1 | Đã đóng, C bị từ chối | “Đã hoàn ở ngay thời điểm từ chối” |
| VD-A | Giao đủ hai kiện A/B | “COD toàn phạm vi đã đối soát xong” |
| VD-B | Đã nhận hoàn đủ phạm vi C | “Đã giao đủ hàng cho người nhận” |
| DH-410 | Hai món đã giao, một món đã nhận hoàn; không còn hàng đang trên mạng | “Đơn đã đáp ứng đủ ba món” |

Số lượt thực hiện phân biệt là ba: LG-A1, LG-A2 và LG-C1. Số lượt tính theo kiện là A: một, B: hai, C: một; cộng các số đó được bốn chi tiết kiện-lượt, không phải bốn lượt phân biệt. Hệ thống báo cáo phải đặt tên chỉ số để người dùng không nhầm.

COD dự kiến ban đầu là 600.000 đồng; thực thu được xác nhận là 500.000 đồng; quỹ thực nhận là 400.000 đồng. Vì C chưa bao giờ giao và chưa thu, 100.000 đồng COD kế hoạch của C **không phải tiền thu bị thiếu nộp**. Khoản thiếu nộp đang có bằng chứng là 100.000 đồng của A. Bài không giả định số tiền đã chuyển cho chủ hàng.

### 8.4. Vì sao lựa chọn cấu trúc này?

1. **Tách công việc và kết quả:** LG-A1 được đóng mà không xóa việc B cần giao lại; LG-A2 giải thích kết quả thành công sau đó.
2. **Tổng hợp từ phạm vi xác nhận:** A không kéo B/C thành đã giao; phần C hoàn giữ nguyên dấu vết nhu cầu chưa đáp ứng.
3. **Giữ hai chiều thời gian:** có thể trình bày trạng thái theo sự việc và cũng tái dựng hệ thống đã biết gì tại D1 15:00. Không lấy thời điểm tải lên làm thời điểm giao thực tế.
4. **Tách hàng và tiền:** có thể giải quyết chênh lệch của N1 mà không làm sai kết quả giao A hoặc ép thu COD của C.

Nhánh ngoại lệ độc lập: nếu sau D3 phát hiện `POD-A1` gắn nhầm kiện, không xóa E04 rồi đẩy A về “đang giao” bằng một sửa tay không căn cứ. Mở hồ sơ sửa kết quả, lưu người đề nghị/phê duyệt, liên kết bằng chứng thay thế và đánh giá lại các cấp bị ảnh hưởng. Khoản khách thực sự trả cũng phải xác minh riêng; sửa POD không tự động chứng minh khoản tiền chưa hề được thu.

## 9. Bản tin trùng, sai thứ tự và mất kết nối không được tạo trạng thái giả

Ba vấn đề này liên quan nhưng không giống nhau:

| Tình huống | Cách xử lý sai | Quy tắc cần thiết |
| --- | --- | --- |
| Cùng E04 được gửi lại | Mỗi bản tin tăng số lần giao và thực thu | Nhận diện sự kiện trùng trong đúng nguồn/phạm vi; cùng nội dung không áp hiệu lực lần hai |
| Cùng ID nhưng nội dung khác | Chọn bản nhận sau mà không báo | Mở xung đột nội dung, giữ dấu vết và giao người xác minh |
| ID khác nhưng nói về cùng POD/khoản thu | Chỉ kiểm ID nên ghi hai kết quả | Đối chiếu định danh nghiệp vụ, nguồn và quan hệ bằng chứng; không tự gộp hai lần giao thực sự khác nhau |
| Xuất giao nhận sau POD | Luôn lấy bản nhận cuối làm trạng thái | Đối chiếu thời điểm, quan hệ lượt và điều kiện chuyển; lịch sử cũ không đảo kết quả mới đã xác nhận |
| Thiết bị mất mạng | Máy chủ khẳng định chưa giao vì chưa có dữ liệu | Báo mốc cuối được biết và độ trễ; không giả định sự việc ngoài hiện trường chưa xảy ra |
| Báo giao thành công nhưng chưa đủ bằng chứng | Tự hoàn tất để hết cảnh báo | Giữ báo cáo chờ xác minh và mốc hàng cuối có căn cứ, không công nhận mọi cấp thành công |

Thời điểm phát sinh, thời điểm nhận và thời điểm xác minh nên được phân biệt khi chúng ảnh hưởng quyết định. Một mốc giờ do thiết bị khai không tự đủ đáng tin: đồng hồ có thể sai hoặc dữ liệu thiếu liên kết. Quy tắc xử lý phải nêu nguồn xác nhận, thay vì chỉ sắp tất cả bản tin theo một cột giờ rồi coi đó là chân lý.

Không phải mọi thứ tự đến ngược đều an toàn để áp lại ngay. Nếu có POD nhưng chưa thấy nhận giữ do đường truyền trễ, có thể lưu và đối chiếu bằng chứng liên quan; nếu nguồn không nhất quán hoặc kiện không thuộc lượt, cần xác minh. Việc bỏ qua điều kiện trước để “cho trôi luồng” có thể công nhận giao nhầm.

Khi dữ liệu đến đủ, báo cáo tổng hợp có thể thay đổi theo các sự việc đã được chấp nhận. Cần giữ mốc chốt và căn cứ tính: “kết quả theo dữ liệu biết tại D1 15:00” khác “kết quả D1 sau khi nhận đủ bằng chứng ngày D2”. Không sửa âm thầm báo cáo đã dùng đối soát mà không lưu lần hiệu chỉnh.

## 10. Bàn giao và COD cần nhìn đúng chiều, đúng cấp

Một sự kiện bàn giao có thể ảnh hưởng kiện, vận đơn và công việc chặng nhưng không tác động trực tiếp tới việc khách đã nhận đơn. Trước khi cập nhật cần trả lời: bên giao đã xuất trình kiện nào, bên nhận chấp nhận kiện nào, có ghi thiếu/hỏng hay chỉ nhận nguyên bao niêm phong?

Ví dụ bảng kê dự kiến A/B nhưng điểm phát chỉ nhận A. Sự kiện “chuyến tới điểm phát” không cho phép cập nhật B đã nhập. Mốc cuối xác nhận của B vẫn ở chặng trước, kèm hồ sơ thiếu nhận. Không kết luận mất hàng hay trách nhiệm bồi thường chỉ bằng trạng thái thiếu xác nhận.

Tương tự, một khoản COD cần gắn với phần hàng và lần giao thực tế:

- **Phải thu theo điều kiện giao:** dựa trên chính sách và phần khách được chấp nhận nhận.
- **Thực thu:** có chứng cứ đã nhận tiền; tránh ghi trùng khi gửi lại.
- **Đã nộp:** bên nhận tiền xác nhận khoản thực nhận theo bảng kê.
- **Đã đối chiếu:** các bên hoàn tất bước đối chiếu cụ thể; nếu còn bước chuyển chủ hàng thì không gọi chung đã xong mọi nghĩa vụ.

“Kiện đã giao nhưng thiếu nộp” và “kiện chưa giao nên chưa có thực thu” phải tạo công việc khác nhau. Một bên cần truy bảng kê và khoản tiền; bên kia cần quyết định giao/hoàn và người giữ hàng. Gộp cả hai vào “COD chưa hoàn tất” mà không chỉ ra nguyên nhân sẽ khiến người dùng xử lý sai.

## 11. Bộ quy tắc nghiệm thu cho bốn lớp trạng thái

Các quy tắc sau có thể đưa vào tiêu chí nghiệm thu của dịch vụ minh họa:

| Mã | Dữ kiện thử | Kết quả phải quan sát được |
| --- | --- | --- |
| ST-01 | Chỉ tạo nhãn cho một kiện | Kiện chờ bàn giao; chưa ghi nhận hãng nhận giữ |
| ST-02 | Vận đơn hai kiện, bên nhận chỉ xác nhận một | Tiếp nhận một phần, có danh sách kiện chưa nhận; không cập nhật đồng loạt |
| ST-03 | Một lượt hai kiện có một POD thành công | Chỉ chi tiết có POD được chấp nhận thành công; vận đơn giao một phần |
| ST-04 | Lượt có thành công/thất bại và đã đủ căn cứ đóng | Lượt đóng hỗn hợp, kiện thất bại còn việc tiếp theo |
| ST-05 | Giao lại kiện thất bại | Tạo lượt mới đúng phạm vi; giữ kết quả lịch sử của lượt cũ |
| ST-06 | Gửi lại cùng sự kiện và khoản thu | Không tăng lượt, POD, số kiện giao hoặc tiền thực thu |
| ST-07 | Cùng ID, nội dung mâu thuẫn | Có hồ sơ xung đột; không tự chọn bản cuối làm kết quả |
| ST-08 | Bản tin xuất giao cũ đến sau POD hợp lệ | Không hạ kiện đã giao; vẫn tra được lịch sử |
| ST-09 | Có yêu cầu hoàn nhưng chưa nhận hoàn | Không ghi đã nhận hoàn; nhìn thấy bên giữ và chặng còn mở |
| ST-10 | Hai dòng giao, một dòng hoàn, nhu cầu chưa điều chỉnh | Đơn không hiển thị giao đủ; tách hết việc vận chuyển khỏi đáp ứng đủ nhu cầu |
| ST-11 | Khách đã trả 300.000, quỹ nhận 200.000 | Kiện vẫn đã giao, mở chênh lệch 100.000 đúng khoản; không ghi thiếu từ COD chưa thu |
| ST-12 | POD bị sửa sau khi đã tổng hợp | Lưu hồ sơ sửa và căn cứ; xác định, tính lại các phạm vi liên quan, không xóa lịch sử |

Tiêu chí không chỉ kiểm màn hình có đổi chữ hay không. Cần kiểm đồng thời chi tiết kiện, lượt, cơ cấu vận đơn, lượng dòng đơn, lịch sử và công việc ngoại lệ. Nếu mỗi màn hình tự hiểu “hoàn tất” một cách khác, cùng dữ kiện sẽ cho bốn kết luận không khớp nhau.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng chung danh sách trạng thái cho cả bốn đối tượng | Đơn có “đang ở kho”, lượt giao có “đã hoàn tiền”, không còn rõ ý nghĩa | Định nghĩa ý nghĩa và nguồn chuyển của từng loại, chỉ tổng hợp qua quan hệ có căn cứ |
| Chọn một kiện đại diện cho vận đơn | Kiện giao thành công che mất kiện đang hoàn hoặc chưa nhận | Giữ cơ cấu kết quả và điều kiện tổng hợp của toàn phạm vi hiệu lực |
| Đóng lượt đồng nghĩa giao thành công | Người nhận chưa nhận B nhưng B biến mất khỏi danh sách cần giao | Tách trạng thái công việc với kết quả chi tiết, đóng hỗn hợp có quy tắc |
| Cộng số lượt theo kiện để báo tổng lượt | Một lượt hai kiện bị đếm thành hai | Công bố đơn vị đếm; dùng định danh lượt phân biệt hoặc chi tiết kiện-lượt đúng mục đích |
| Nhận bản tin sau cùng là ghi đè trạng thái | Mất mạng làm hàng đã giao quay về đang xuất | Kiểm quan hệ sự kiện, nguồn, thời điểm và điều kiện chuyển trước khi áp hiệu lực |
| Đóng toàn đơn khi các vận đơn đều đóng | Hàng đã hoàn bị coi là đã đáp ứng nhu cầu khách | Tổng hợp lượng dòng đơn; phân biệt công việc logistics khép lại với lượng đã giao |
| Đưa trạng thái giao về thất bại khi tiền thiếu nộp | Lịch sử POD sai, có nguy cơ yêu cầu giao hoặc thu lại | Giữ kết quả hàng và mở ngoại lệ COD đúng khoản, đúng bên phải nộp |
| Sửa tay một cấp mà không kiểm cấp liên quan | Kiện đúng nhưng đơn/vận đơn vẫn giữ kết quả sai | Sửa có thẩm quyền, ghi nguồn/căn cứ và kiểm lại phạm vi chịu ảnh hưởng |

## Bài thực hành

Mỗi bài dưới đây là một tình huống độc lập, không cộng dồn với case DH-410. Hãy tự dựng kết quả trước khi đọc phần gợi ý.

### Bài 1. Đóng lượt có hai kết quả

Đơn `DH-01` có hai món riêng, đóng thành A và B trong cùng vận đơn. Dịch vụ cho phép giao từng kiện. Lượt `L1` có hai chi tiết: A được người nhận chấp nhận, POD-A đạt; B người nhận hẹn lại, chưa thu tiền B. Điểm phát đã xác nhận nhận lại B và chính sách cho phép đóng lượt khi mọi chi tiết có kết quả, phần chưa giao đã có bên tiếp nhận.

Yêu cầu: lập bảng trạng thái của hai kiện, lượt, vận đơn và đơn; nêu phạm vi của lượt tiếp theo. Giải thích vì sao không sửa chi tiết B của L1 khi lượt tiếp theo thành công.

### Bài 2. Trùng và đến muộn

Kiện C thuộc lượt L2. Sự kiện `EV-G` giao thành công xảy ra 10:00, được xác minh POD và máy chủ nhận 10:05. Cùng EV-G cùng nội dung gửi lại 10:06. Bản tin xuất giao xảy ra 09:00 nhưng đến 10:10. Tại 10:15 lại có EV-G cùng ID nhưng nội dung đổi người nhận; chưa có người có thẩm quyền xác minh sửa sai.

Yêu cầu: xác định trạng thái hàng cuối có căn cứ, số lần áp kết quả giao, những dữ liệu cần giữ và công việc ngoại lệ cần tạo. Không tự suy ai thật sự nhận khi hai nội dung mâu thuẫn.

### Bài 3. Hết hàng trên mạng nhưng đơn và tiền chưa xong

Đơn `DH-03` có ba dòng, mỗi dòng một món trong A/B/C; A/B thuộc V1, C thuộc V2. A/B có POD hợp lệ và đã giao; C đã nhận hoàn đúng quy trình. Chưa có quyết định hủy hoặc giao thay phần C. COD của A là 250.000, B là 350.000, C kế hoạch 400.000 đồng. Khách chỉ trả cho A/B đúng 600.000 đồng; quỹ xác nhận nhận 580.000 đồng. Chưa có bằng chứng chuyển trả chủ hàng.

Yêu cầu: lập phiếu kết quả cho V1, V2, đơn và COD; tính phần tiền thiếu nộp có căn cứ. Nêu ít nhất ba kết luận không được đưa ra và đầu việc cần bàn giao để tiếp tục xử lý.

### Bài 4. Sửa liên kết POD và tính lại đúng phạm vi

Đơn `DH-04` có hai dòng: một món M trong kiện P và một món N trong kiện Q, cùng thuộc vận đơn V4. Dịch vụ cho phép giao từng kiện và không thu COD. Lần giao L4 thực sự chỉ nhận P; Q đang được điểm phát xác nhận giữ, chưa giao người nhận. L4 có một chi tiết P đã được người nhận chấp nhận lúc 14:00; điểm phát cho phép đóng lượt khi tất cả chi tiết đã có kết quả hợp lệ.

Do gắn nhầm liên kết trong ứng dụng, POD-P lúc đầu được nhập thành kết quả của Q, kéo trạng thái Q thành đã giao và đơn thành giao một phần. Lúc 16:00 người có thẩm quyền chấp nhận hồ sơ sửa `SR-04`: bằng chứng xác minh POD chỉ thuộc P/L4, kết quả gắn Q bị hủy hiệu lực vì sai liên kết. Kiện P không đổi danh tính; sự việc giao thực tế không được thực hiện lại. Không có căn cứ cho một lần giao Q hoặc một món thứ ba.

Yêu cầu: lập bảng trước/sau sửa cho P, Q, L4, V4 và DH-04; nêu các căn cứ phải giữ trong lịch sử và ít nhất ba tiêu chí nghiệm thu. Giải thích vì sao nhãn “giao một phần” ở đầu đơn có thể không đổi dù đối tượng đã giao được sửa.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

1. **Bài 1.** Bảng kết quả tại mốc đã nhận lại B:

   | Phạm vi | Kết quả có căn cứ | Việc tiếp theo |
   | --- | --- | --- |
   | Kiện A | Đã giao, POD-A được chấp nhận | Theo dõi nghĩa vụ khác nếu có, không giao lại A |
   | Kiện B | Chưa giao; điểm phát đã nhận giữ | Chốt lịch và phân công một lượt mới chỉ cho B |
   | Lượt L1 | Đã đóng, một chi tiết thành công và một chi tiết chưa thành công | Giữ kết quả B ở lần đầu, không sửa thành thành công sau này |
   | Vận đơn | Giao một phần, còn mở phần B | Tổng hợp lại khi có kết quả mới của B |
   | DH-01 | Một món đã giao, một món chưa được đáp ứng | Chưa được ghi giao đủ |

   Lượt mới chỉ có B. L1 phải giữ sự thật lần đầu B chưa được giao, còn thành công thuộc lượt sau; ghi đè sẽ sai cách đếm và mất lý do giao lại. Điều kiện đóng L1 đạt vì mọi chi tiết đã có kết quả và phần chưa giao đã được điểm phát nhận lại theo chính sách của đề.

2. **Bài 2.** Chỉ áp kết quả giao **một lần**. Bản gửi lại EV-G cùng nội dung không sinh thêm POD hoặc lượt; bản xuất giao đến muộn chỉ bổ sung lịch sử, không hạ C về đang giao. Bản EV-G cùng ID nhưng đổi người nhận là xung đột: giữ cả nội dung nhận ban đầu, bản mâu thuẫn, thời điểm tiếp nhận, nguồn và bằng chứng POD; mở hồ sơ cho bên có thẩm quyền xác minh. Trong khi xử lý, thể hiện mốc giao đã được chấp nhận trước đó kèm cờ tranh chấp/chờ sửa theo quy tắc, không công nhận người nhận mới và không khẳng định dữ kiện nào đúng chỉ từ thứ tự tải lên. Sự kiện 09:00 vẫn cần liên kết đúng L2; đến sau không tự tạo thêm một lần thực hiện.

3. **Bài 3.** Phiếu kết quả:

   | Phạm vi | Kết quả | Công việc còn mở |
   | --- | --- | --- |
   | V1 | A/B đã giao đủ phạm vi, POD hợp lệ | Đối soát khoản tiền liên quan, không suy tất cả nghĩa vụ đã xong |
   | V2 | C đã nhận hoàn, không phải giao thành công | Bàn giao căn cứ hoàn cho người quyết định phần nhu cầu C |
   | DH-03 | Hai món giao, một món hoàn; chưa đáp ứng đủ nhu cầu ban đầu | Người có quyền chốt giao thay hoặc hủy phần C |
   | COD | Thực thu 600.000, quỹ nhận 580.000, thiếu nộp 20.000 đồng | Bên đối soát xác minh chênh lệch và theo dõi bước chuyển chủ hàng |

   Thiếu nộp là 600.000 − 580.000 = **20.000 đồng**, không phải 420.000 đồng; COD kế hoạch 400.000 đồng của C chưa từng thu. Không được khẳng định đã giao đủ đơn, C bị thất thoát tiền thu, hoặc chủ hàng đã nhận đủ tiền. Hết hàng trên mạng chỉ mô tả luồng vật lý đã khép lại; nó không tự xóa nhu cầu C hay chứng minh chuyển trả tiền.

4. **Bài 4.** Cột trước sửa là dữ liệu hệ thống đã lưu sai, không phải sự việc ngoài hiện trường:

   | Phạm vi | Trước khi SR-04 có hiệu lực | Sau khi SR-04 được chấp nhận |
   | --- | --- | --- |
   | P | Thiếu kết quả đúng P trên hệ thống | Đã giao lúc 14:00, bằng chứng thuộc P/L4 |
   | Q | Bị báo đã giao do POD gắn nhầm | Chưa giao, điểm phát vẫn giữ theo xác nhận hiện có |
   | L4 | Chi tiết P chưa có kết quả hợp lệ; chưa đủ căn cứ đóng đúng | Chi tiết P thành công; được đóng theo chính sách, không thêm lượt |
   | V4 | Giao một phần nhưng sai danh sách kiện | Giao một phần: P đã giao, Q còn mở |
   | DH-04 | Một món bị tính đã giao nhưng sai dòng N | Dòng M đã đáp ứng, dòng N chưa đáp ứng |

   Phải giữ bản nhập sai, POD-P gốc, xác nhận nhận giữ Q, phạm vi L4, SR-04, người đề nghị/phê duyệt, mốc sửa hiệu lực và lần tính lại các báo cáo bị ảnh hưởng. Không xóa bằng chứng cũ hoặc ghi như thể hệ thống đã biết đúng từ đầu. Nhãn tổng vẫn có thể là “giao một phần” vì số phần giao là một trong hai, nhưng danh tính phần đã đáp ứng đã đổi từ sai sang đúng; chỉ kiểm chữ ở đầu đơn sẽ bỏ sót lỗi.

   Tiêu chí nghiệm thu: (a) SR-04 chỉ cho POD-P tác động P/L4 và vô hiệu kết quả gắn nhầm Q, không tạo POD thứ hai; (b) Q không có lần giao mới, vẫn ở điểm phát theo bằng chứng; (c) số lượt thực hiện vẫn là một L4, chi tiết chỉ có P; (d) bảng kết quả V4 và lượng dòng DH-04 tính lại đúng, lưu được ảnh chụp báo cáo trước/sau cùng căn cứ sửa. Các tiêu chí này kiểm cả lớp chi tiết và tổng hợp, không chỉ kiểm nhãn chung.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “lần giao đã đóng” và “kiện chờ giao lại” có thể cùng đúng?
2. Một vận đơn hai kiện có một POD hợp lệ: cần thêm dữ kiện gì trước khi ghi vận đơn giao đủ?
3. Một lượt thực hiện chứa hai kiện thì chỉ số “số lượt phân biệt” và “số chi tiết kiện-lượt” khác nhau thế nào?
4. Vì sao sự kiện xuất giao đến sau POD không tự làm kiện quay lại trạng thái đang giao?
5. Khi mọi kiện đã giao hoặc nhận hoàn, vì sao đơn vẫn có thể chưa đáp ứng đủ nhu cầu?
6. Sửa POD có tự động chứng minh tiền khách đã trả chưa từng được thu không? Cần kiểm gì riêng?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Đóng lượt nghĩa là đã hoàn thành xử lý các chi tiết và bàn giao phần chưa giao theo điều kiện đóng của dịch vụ. Kiện thất bại vẫn có việc ở lượt sau; vòng đời công việc của lượt và kết quả hiện tại của hàng là hai phạm vi khác nhau.
2. Cần biết toàn bộ tập kiện có hiệu lực và kết quả được xác minh của kiện còn lại, phạm vi POD và điều kiện giao tách/giao đủ. POD của một kiện chỉ chứng minh phần kiện đó; không được tự mở rộng sang kiện chưa có bằng chứng.
3. Có một lượt phân biệt nhưng hai chi tiết kiện-lượt nếu cả hai kiện thực sự thuộc lượt. Phải công bố đơn vị đếm, vì cộng số lượt theo từng kiện sẽ đếm lặp một lượt chung trong báo cáo tổng.
4. Thứ tự tiếp nhận chỉ cho biết hệ thống biết dữ liệu khi nào. Cần kiểm thời điểm sự việc, quan hệ cùng lượt và bằng chứng; một bản tin cũ đến muộn bổ sung lịch sử chứ không tự phủ nhận kết quả giao đã xác minh.
5. Nhận hoàn khép lại một luồng vận chuyển nhưng không thực hiện nhu cầu khách nhận hàng. Phải đối chiếu lượng từng dòng và quyết định hủy/giao thay được chấp thuận; không suy mức đáp ứng từ số vận đơn đã đóng.
6. Không. Cần kiểm khoản thu, người thực thu, phạm vi hàng/lần giao, chứng từ nộp và xác nhận bên nhận tiền; sửa liên kết hay tính hợp lệ của POD không tự xóa một sự việc nhận tiền thực tế. Mọi sửa liên quan tiền cũng phải có căn cứ và giữ lịch sử riêng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi tên trạng thái có định nghĩa riêng cho đơn, kiện, vận đơn hoặc lần giao; không dùng chung mà mất ý nghĩa.
- [ ] Phạm vi kiện và lượng dòng đơn có hiệu lực được truy ngược qua thay nhãn, thay vận đơn hoặc tách/gộp.
- [ ] Xác nhận nhận giữ ghi đúng bên nhận và phạm vi thực nhận; kiện thiếu có ngoại lệ riêng.
- [ ] Kết quả giao và POD nối đúng kiện, chi tiết lần giao, người nhận và điều kiện dịch vụ.
- [ ] Quy tắc đóng lần giao kiểm kết quả từng chi tiết và việc nhận lại phần chưa giao khi dịch vụ yêu cầu.
- [ ] Nhãn vận đơn giữ được cơ cấu giao, chưa giao và hoàn; một kiện không đại diện toàn phạm vi.
- [ ] Tiến độ đơn đối chiếu lượng từng dòng; nhận hoàn không bị cộng thành lượng đã giao cho khách.
- [ ] Số lượt phân biệt không bị tăng bởi lượt quét, bản gửi lại hoặc việc cộng trùng chi tiết kiện-lượt.
- [ ] Sửa sai, bản tin xung đột và sự kiện đến muộn có căn cứ, người xử lý, mốc chốt và lịch sử tính lại.
- [ ] COD thực thu, thực nộp và chuyển trả được đối chiếu riêng; chênh tiền không đảo kết quả giao có bằng chứng.

## Ghi nhớ khi đọc một trạng thái

Một trạng thái đáng tin cần trả lời được **đối tượng nào, phần hàng nào, sự việc nào, bằng chứng nào và còn việc của ai**. Kiện bám vào hàng và nhận giữ; lần giao bám vào lượt thực hiện cùng kết quả chi tiết; vận đơn tổng hợp đúng phạm vi dịch vụ; đơn tổng hợp mức đáp ứng các dòng hàng. COD và chất lượng dữ liệu phải được đối chiếu nhưng không được tráo thành kết quả hàng.

Khi gặp hai màn hình có vẻ mâu thuẫn, hãy kiểm phạm vi và mốc chốt trước khi kết luận dữ liệu sai. “Lượt đã đóng”, “kiện chờ giao lại”, “vận đơn giao một phần” và “đơn chưa đủ” có thể cùng đúng. Chỉ khi đã hiểu các lớp này, việc tìm sai lệch, giao người xử lý và viết tiêu chí nghiệm thu mới không dựa vào một chữ “hoàn tất” quá rộng.

## Tài liệu tham khảo

- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra cứu cách mô tả đối tượng, bối cảnh nghiệp vụ, thời điểm xảy ra và thời điểm ghi nhận sự kiện. Bộ trạng thái đơn/lượt và chính sách COD trong bài là thiết kế minh họa, không phải schema do trang này quy định.
- [GS1 — What is a Logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-): đối chiếu vai trò định danh đơn vị vật lý khi liên kết hàng với dữ liệu; đọc mã để xác định đối tượng không tự thay cho điều kiện nghiệm thu bàn giao.
- [UNECE — Business Requirements Specifications: Integrated Track and Trace for Multi-Modal Transportation](https://unece.org/trade/documents/2022/09/business-requirements-specifications-brs-integrated-track-and-trace-multi): tham khảo bài toán nối các đối tượng và phạm vi theo dõi xuyên chuỗi vận tải. Không suy rằng thuật ngữ đơn, vận đơn hay lần giao của mọi doanh nghiệp đều ánh xạ một-một với các thuật ngữ trong chuẩn.
