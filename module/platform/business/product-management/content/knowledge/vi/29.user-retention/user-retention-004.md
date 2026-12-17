# Thiết kế trải nghiệm quay lại dựa trên nhu cầu có thật

> **Trọng tâm bài học:** Thiết kế lần quay lại từ công việc thực sự lặp lại, điểm tiếp tục và kết quả có giá trị, không bắt đầu từ mục tiêu tăng lượt mở. **Nguyên tắc cốt lõi:** Chỉ tạo tín hiệu khi có lý do hữu ích, giữ quyền bỏ qua của người dùng và kiểm chứng việc hoàn thành công việc thay vì coi mọi lần không quay lại là thất bại.

## Mục tiêu học tập

- Phân biệt ít nhất ba nguyên nhân không quay lại để chọn giải pháp đúng chỗ thay vì mặc định gửi thêm lời nhắc.
- Mô hình hóa vòng giá trị gồm nhu cầu lặp lại, tín hiệu, điểm tiếp tục, hành động, kết quả và trạng thái cho kỳ sau.
- Thiết kế bộ tiêu chí chấp nhận cho bản nháp kỳ mới, bao gồm dữ liệu cũ, bỏ qua kỳ và lỗi lưu.
- Tính tỷ lệ quay lại tạo giá trị, mức tăng tuyệt đối và tương đối trên các nhóm có cùng cửa sổ quan sát.
- Đề xuất phương án kiểm chứng có chỉ số chính, chỉ số chẩn đoán và điều kiện dừng để bảo vệ dữ liệu, quyền chủ động của người dùng.

Một người mở ứng dụng nhiều lần chưa chắc đã nhận được nhiều giá trị. Họ có thể đang tìm một nút khó thấy, kiểm tra vì dữ liệu chưa cập nhật, hoặc bấm vào thông báo rồi thoát. Trong quản lý sản phẩm, thiết kế trải nghiệm quay lại cần bắt đầu từ câu hỏi: **Khi nào công việc của người dùng thực sự xuất hiện lần nữa, và sản phẩm giúp họ hoàn thành công việc đó tốt hơn ra sao?**

Bài học này dùng sản phẩm giả định **Bếp Tuần**, một ứng dụng giúp hộ gia đình lên thực đơn và tạo danh sách mua nguyên liệu. Mọi lời người dùng, số liệu và ngưỡng thử nghiệm trong bài đều là dữ liệu minh họa, không phải kết quả nghiên cứu thị trường. Mục tiêu của tình huống là nối việc tìm hiểu nhu cầu với thiết kế, ưu tiên tính năng, ra mắt thử nghiệm và quyết định dựa trên số liệu.

## 1. Phân biệt nhu cầu quay lại với mong muốn tăng lượt mở

### 1.1. Sự kiện có giá trị phải nằm sau lượt truy cập

Người dùng không nhất thiết muốn “dùng ứng dụng lập thực đơn”. Họ có thể muốn chốt được bữa tối cho tuần tới mà không phải nghĩ lại từ đầu, trong giới hạn thời gian, ngân sách và khẩu vị của gia đình.

Một chuỗi quay lại có ý nghĩa có thể gồm:

```mermaid
flowchart TD
    A["Sắp đến lần mua thực phẩm tiếp theo"] --> B["Chủ động mở hoặc nhận lời nhắc đã đồng ý"]
    B --> C{"Có nhu cầu lập kế hoạch kỳ này?"}
    C -->|Có| D["Mở kế hoạch đã lưu hoặc bản nháp đúng kỳ"]
    C -->|Chưa| E["Bỏ qua kỳ hoặc đổi nhịp nhắc"]
    D --> F["Kiểm tra lịch ăn và nguyên liệu còn lại"]
    F --> G["Điều chỉnh và chốt danh sách kỳ mới"]
    G --> H{"Đã lưu thành công?"}
    H -->|Chưa| I["Giữ phần chỉnh sửa và báo trạng thái cần xử lý"]
    I --> G
    H -->|Rồi| J["Đi mua với ít việc phải nhớ hơn"]
    J --> K["Giữ lựa chọn đã xác nhận cho cơ hội tiếp theo"]
    E --> K
    K --> A
```

Nhánh bỏ qua bảo vệ người chưa có nhu cầu; nhánh lỗi lưu ngăn việc báo hoàn thành giả. Cả hai phải có trong đặc tả, không chỉ trong xử lý sự cố sau ra mắt.

Lượt mở là một bước trung gian. Việc chốt được danh sách phù hợp mới gần với giá trị sản phẩm hứa hẹn. Ngay cả sự kiện “chốt danh sách” cũng chỉ là chỉ báo: nhóm sản phẩm vẫn cần kiểm tra xem danh sách có hữu ích và được dùng ngoài đời hay không.

Nếu Bếp Tuần gửi nhiều lời nhắc khiến lượt mở tăng nhưng người dùng vẫn phải nhập lại mọi thứ, trải nghiệm quay lại chưa giải quyết được vấn đề chính.

### 1.2. Nhịp sử dụng nên đi theo nhịp công việc

Không có một tần suất quay lại phù hợp cho mọi sản phẩm hoặc mọi phân khúc.

| Dạng nhu cầu | Ví dụ công việc | Cơ hội quay lại | Hàm ý thiết kế |
|---|---|---|---|
| Lặp đều theo lịch | Lập thực đơn cho lần mua sắm hằng tuần | Trước lần mua kế tiếp | Cho đặt nhịp riêng; chuẩn bị phần việc kế tiếp |
| Xuất hiện khi có sự kiện | Theo dõi một yêu cầu bảo hành | Khi có thay đổi trạng thái hoặc cần bổ sung hồ sơ | Chỉ báo thay đổi thật; dẫn đúng hồ sơ |
| Phụ thuộc một điều kiện | Bổ sung vật tư khi gần hết | Khi lượng còn lại xuống thấp | Cho xác nhận hoặc điều chỉnh điều kiện; tránh suy đoán như sự thật |
| Theo mùa hoặc giai đoạn | Chuẩn bị hồ sơ cho một đợt tuyển sinh | Khi bước tiếp theo đến hạn | Hỗ trợ tiếp nối và kết thúc hành trình |
| Đã hoàn tất, ít lặp lại | Tạo một giấy tờ cho một sự kiện duy nhất | Có thể không còn nhu cầu tương tự | Lưu, xuất và tìm lại kết quả; không ép sử dụng hằng ngày |

Với hộ gia đình đi mua thực phẩm mỗi tuần, thiết kế một chu kỳ hằng tuần có thể hợp lý. Với người mua theo ca làm không cố định, lịch cứng vào tối Chủ nhật có thể gây phiền. Nhịp phù hợp là một giả thuyết cần kiểm chứng theo nhóm người dùng, không phải thuộc tính mặc định của cả sản phẩm.

### 1.3. Không quay lại có nhiều ý nghĩa khác nhau

Khi một người ngừng sử dụng, ít nhất cần phân biệt:

- **Không còn công việc:** họ đang đi công tác hoặc đã hoàn tất mục tiêu.
- **Có công việc nhưng chưa đến lúc:** lần mua tiếp theo còn xa.
- **Có công việc và quên:** sản phẩm không xuất hiện đúng lúc họ cần.
- **Có công việc nhưng quay lại quá tốn sức:** không tìm được kế hoạch cũ, phải nhập lại dữ liệu.
- **Có công việc nhưng giá trị chưa đủ:** gợi ý không hợp khẩu vị hoặc danh sách sai.
- **Có công việc nhưng chọn cách khác:** ghi chú giấy, bảng tính hoặc sản phẩm khác tiện hơn.

Chỉ nhóm “có nhu cầu nhưng quên” có thể được hỗ trợ trực tiếp bằng một lời nhắc đúng lúc. Các nhóm còn lại đòi hỏi giải pháp khác, thậm chí không nên bị nhắc.

## 2. Tìm bằng chứng về công việc sẽ lặp lại

### 2.1. Viết giả thuyết nhu cầu đủ cụ thể

Một mô tả như “người bận rộn cần cá nhân hóa” chưa chỉ ra phải thiết kế gì. Hãy diễn đạt nhu cầu theo bốn thành phần:

> Khi **[bối cảnh cụ thể]**, **[nhóm người dùng]** cần **[tiến triển muốn đạt được]**, nhưng đang gặp **[trở ngại]**. Công việc thường xuất hiện lại khi **[điều kiện hoặc nhịp]**.

Ví dụ giả thuyết ban đầu cho Bếp Tuần:

> Trước lần mua thực phẩm kế tiếp, người phụ trách bữa ăn trong gia đình cần điều chỉnh thực đơn dựa trên tuần trước và lịch tuần tới, nhưng đang phải sao chép nhiều nơi. Công việc thường lặp lại khoảng một tuần một lần, với thời điểm cụ thể khác nhau giữa các gia đình.

Phần “khoảng một tuần” vẫn là giả thuyết. Không biến nó thành sự thật chỉ vì nhóm sản phẩm muốn báo cáo chỉ số giữ chân hằng tuần.

### 2.2. Hỏi về lần gần nhất, quan sát cách làm hiện tại

Phỏng vấn nên đi từ một sự việc đã xảy ra:

- Lần gần nhất bạn quyết định mua thực phẩm cho những ngày tiếp theo là khi nào?
- Điều gì khiến bạn bắt đầu lên danh sách lúc đó?
- Bạn đã mở hoặc lấy những tài liệu nào? Có thể mô tả trình tự không?
- Thông tin nào từ lần trước còn dùng được? Thông tin nào đã sai?
- Bạn dừng ở bước nào? Sau đó đã giải quyết bằng cách gì?
- Nếu không mở sản phẩm trong lần kế tiếp, bạn vẫn có thể hoàn thành bằng cách nào?

Tránh dùng “Bạn có muốn được nhắc mỗi tuần không?” làm bằng chứng duy nhất. Câu trả lời đồng ý có thể phản ánh thiện chí chứ chưa chứng minh lời nhắc giúp hoàn thành công việc. Có thể mời người dùng xem lại một lịch sử gần đây hoặc thử tiếp tục từ một kế hoạch cũ, với sự đồng ý và chỉ những dữ liệu cần thiết.

### 2.3. Kết hợp lời kể với dấu vết hành vi

| Dấu hiệu quan sát | Có thể gợi ý điều gì | Chưa đủ để kết luận điều gì |
|---|---|---|
| Nhiều người mở lại kế hoạch cũ rồi thoát | Muốn tái sử dụng hoặc tìm kết quả cũ | Họ chắc chắn cần nút sao chép |
| Khoảng cách giữa hai danh sách thường gần một tuần | Có nhịp công việc theo tuần trong nhóm đang sử dụng | Mọi người dùng đều nên nhận lời nhắc hằng tuần |
| Người dùng nhập lại cùng nhiều món | Có phần dữ liệu có thể tái sử dụng | Sao chép nguyên tuần luôn phù hợp |
| Người dùng nói đã chốt ngoài ứng dụng | Sản phẩm có thể chỉ phục vụ một phần hành trình | Không quay lại đồng nghĩa với thất bại hoàn toàn |
| Người được nhắc quay lại nhiều hơn | Lời nhắc và việc quay lại có liên hệ | Lời nhắc gây ra toàn bộ mức tăng |

Nên tìm cả người đang sử dụng đều, người từng nhận giá trị rồi dừng và người đã chọn cách khác. Chỉ trò chuyện với nhóm sử dụng nhiều dễ khiến nhóm sản phẩm nhầm nhu cầu của người thành công với nhu cầu của toàn bộ phân khúc.

Kết quả nghiên cứu cần tách rõ ba lớp: **điều đã quan sát**, **cách giải thích hiện tại**, và **điều cần kiểm chứng tiếp**. Chẳng hạn, “năm người được phỏng vấn phải tìm lại ghi chú tuần trước” là quan sát trong mẫu đó; “tạo bản nháp kế tiếp sẽ cải thiện giữ chân” là giả thuyết thiết kế.

## 3. Mô hình hóa một vòng giá trị quay lại

Một vòng giá trị có thể được phân tích qua sáu thành phần. Mỗi thành phần phải trả lời được một câu hỏi thiết kế cụ thể.

| Thành phần | Câu hỏi | Ví dụ Bếp Tuần |
|---|---|---|
| Điều kiện nhu cầu xuất hiện | Khi nào công việc thật sự quay lại? | Chuẩn bị cho lần mua sắm tiếp theo |
| Tín hiệu nhận biết | Làm sao người dùng biết đã đến lúc? | Lịch họ tự đặt, sinh hoạt gia đình, lời nhắc đã đồng ý nhận |
| Điểm tiếp tục | Người quay lại cần thấy gì đầu tiên? | Kế hoạch gần nhất và bản nháp cho kỳ tiếp theo |
| Hành động ngắn nhất có ý nghĩa | Làm gì để tiến triển mà không bỏ qua bước quan trọng? | Đổi các bữa cần đổi và xác nhận số người ăn |
| Kết quả được xác nhận | Điều gì cho thấy công việc đã xong ở mức sản phẩm hỗ trợ? | Danh sách mua đã được người dùng chốt |
| Trạng thái cho lần sau | Điều gì được giữ lại để lần tới dễ hơn? | Món ưa thích, lựa chọn đã xác nhận, kỳ kế hoạch và lịch nhắc |

### 3.1. Giá trị tích lũy phải phục vụ quyền chủ động

Lịch sử, lựa chọn và tiến độ giúp sản phẩm hữu ích hơn ở lần dùng tiếp theo. Tuy nhiên, không nên giữ chân bằng cách làm cho dữ liệu khó lấy ra hoặc khó chuyển đi.

Ví dụ phù hợp:

- Lưu món gia đình đã chọn để lần sau không tìm lại.
- Giữ phần chỉnh sửa dở và nói rõ lần lưu gần nhất.
- Cho xuất danh sách, sửa sở thích và xóa dữ liệu không còn dùng.
- Hỏi lại khi một thông tin quan trọng có thể đã thay đổi.

Ví dụ phản tác dụng:

- Buộc tạo lại tài khoản hoặc hoàn tất một chuỗi màn hình không liên quan mới xem được kế hoạch cũ.
- Che tùy chọn tắt nhắc để bảo vệ tỷ lệ mở.
- Tự chuyển tất cả lựa chọn cũ thành kế hoạch mới mà không cho rà soát.
- Gây cảm giác mất mát bằng thông điệp đổ lỗi khi người dùng bỏ qua một tuần.

### 3.2. Lần đầu dùng phải tạo được điểm tựa cho lần sau

Nếu người dùng chưa từng chốt được một danh sách có ích, “quay lại để tiếp tục” thường là một lời hứa rỗng. Cần kiểm tra giá trị ban đầu trước khi tối ưu vòng quay lại.

Sau khi danh sách đầu tiên được chốt, Bếp Tuần có thể đề nghị:

> “Lần tới bạn muốn bắt đầu từ kế hoạch này hay tạo mới?”

Nếu người dùng chọn bắt đầu từ kế hoạch cũ, sản phẩm có cơ sở để chuẩn bị trạng thái cho lần sau. Việc chọn này không đồng nghĩa với đồng ý nhận thông báo. Cần tách lựa chọn về nội dung kế tiếp khỏi lựa chọn về kênh liên lạc.

## 4. Thiết kế điểm trở lại theo tình trạng thực tế

### 4.1. Đưa người dùng vào đúng công việc, không chỉ vào trang chủ

Một người quay lại cần định hướng nhanh:

1. Đây là kế hoạch cho kỳ nào?
2. Tôi đã làm đến đâu?
3. Thông tin nào còn hiệu lực hoặc cần kiểm tra?
4. Bước tiếp theo hữu ích nhất là gì?
5. Nếu tôi chưa muốn làm, có thể bỏ qua hoặc quay lại sau bằng cách nào?

Trang trở lại nên ưu tiên một hành động chính gắn với nhu cầu hiện tại. Banner tính năng mới, bán thêm hoặc khảo sát không nên che phần công việc đang tiếp tục.

Một thiết kế minh họa:

```text
Chuẩn bị cho lần mua sắm tiếp theo

Kế hoạch gần nhất: 5 bữa tối, đã chốt ngày 04/05
Bản nháp mới đang dùng lại 3 món bạn đã chọn.
Hãy kiểm tra lịch ăn và nguyên liệu còn lại trước khi chốt.

[Điều chỉnh bản nháp]    [Tạo kế hoạch mới]
Xem danh sách cũ · Để lần khác
```

Ngày và số lượng trên màn hình là dữ liệu ví dụ. Trong sản phẩm thật, chỉ hiển thị chúng nếu có dữ liệu tương ứng. Không tự gắn nhãn “phù hợp tuần này” khi hệ thống chưa biết lịch tuần này.

### 4.2. Giữ ngữ cảnh, nhưng không coi dữ liệu cũ là dữ liệu mới

Tái sử dụng tốt không phải sao chép vô điều kiện. Có thể chia thông tin thành ba nhóm:

| Nhóm thông tin | Cách xử lý khi quay lại |
|---|---|
| Tương đối ổn định, như món yêu thích | Dùng làm gợi ý, vẫn cho sửa |
| Thay đổi theo kỳ, như số bữa ăn ở nhà | Yêu cầu kiểm tra trong bản nháp mới |
| Nhạy với thời điểm, như nguyên liệu còn lại | Không mặc định là vẫn còn; cho xác nhận hoặc để trống |

Lựa chọn đúng còn phụ thuộc hậu quả khi dữ liệu sai. Một thông tin liên quan đến dị ứng chẳng hạn cần cơ chế quản lý và kiểm tra phù hợp; không nên suy luận từ vài món đã chọn rồi trình bày như sở thích đã được xác nhận.

### 4.3. Các trạng thái ngoại lệ là một phần của trải nghiệm chính

| Tình trạng quay lại | Phản hồi sản phẩm cần chuẩn bị |
|---|---|
| Có bản nháp còn phù hợp | Mở đúng bản nháp, giữ các chỉnh sửa trước đó |
| Đã chốt kế hoạch kỳ hiện tại | Cho xem kết quả; không ép tạo thêm một bản để tăng sự kiện |
| Bỏ qua vài kỳ | Nói rõ kế hoạch cũ thuộc kỳ nào; cho chọn dùng lại hoặc bắt đầu mới |
| Thời điểm nhắc không còn đúng | Cho đổi lịch, tạm dừng hoặc tắt dễ dàng |
| Chưa có nhu cầu trong kỳ này | Cho bỏ qua kỳ; không coi đó là lỗi của người dùng |
| Liên kết tới nội dung đã xóa hoặc mất quyền truy cập | Giải thích ngắn, không lộ nội dung; dẫn tới một lựa chọn hợp lệ |
| Chưa đăng nhập | Sau khi xác thực, cố gắng trở lại đúng công việc được yêu cầu |
| Mất kết nối hoặc lưu chưa thành công | Nói rõ trạng thái, tránh báo đã lưu khi chưa chắc chắn |

PM cần thống nhất các trạng thái này với thiết kế và kỹ thuật trước khi phát hành. Một luồng đẹp trong trường hợp thuận lợi chưa đủ nếu người dùng quay lại thường gặp dữ liệu cũ, liên kết hỏng hoặc bản nháp bị mất.

## 5. Chọn tín hiệu quay lại có lý do chính đáng

### 5.1. Ưu tiên tín hiệu tự nhiên và trạng thái có ích

Không phải vòng quay lại nào cũng cần thông báo. Có thể bắt đầu từ các cách ít gián đoạn hơn:

- Trang đầu có phần “Tiếp tục kế hoạch” khi người dùng chủ động mở ứng dụng.
- Đánh dấu một thay đổi thật trong tài liệu họ đang theo dõi.
- Cho lưu mốc tiếp theo vào lịch theo lựa chọn của họ.
- Chỉ đề nghị lời nhắc sau khi họ vừa hoàn thành công việc và hiểu lần tiếp theo là gì.

Một lời nhắc chỉ nên được đưa vào thiết kế khi trả lời được: **Vì sao thông tin này hữu ích lúc này, người dùng đã cho phép nhận bằng cách nào, và bấm vào thì làm được việc gì?**

### 5.2. Mô tả lời nhắc như một phần của hợp đồng trải nghiệm

Ví dụ cấu hình cho Bếp Tuần:

| Thành phần | Quyết định minh họa |
|---|---|
| Điều kiện | Người dùng chủ động bật nhắc và chọn ngày, giờ |
| Nội dung | Mời chuẩn bị lần mua kế tiếp; không khẳng định một bản nháp đã có nếu chưa có |
| Điểm đến | Bản nháp liên quan hoặc luồng tạo mới phù hợp |
| Giới hạn | Tối đa một lời nhắc đã lên lịch trong một kỳ; không tự gửi bù hàng loạt |
| Điều kiện không gửi | Đã hoàn tất kỳ đó, đang tạm dừng, đã tắt hoặc kênh không khả dụng |
| Quyền kiểm soát | Dời lịch, bỏ qua kỳ, tắt nhắc tại vị trí dễ tìm |
| Dữ liệu hiện trên màn hình khóa | Nội dung chung, tránh nêu thông tin riêng không cần thiết |

Giới hạn một lần trong bảng là lựa chọn giả định để thử nghiệm, không phải chuẩn cho mọi sản phẩm. Nếu người dùng chọn nhịp hai tuần, phải áp dụng nhịp đó thay vì kéo họ về lịch hằng tuần của doanh nghiệp.

### 5.3. Viết lời nhắc trung thực, rõ hành động

So sánh hai cách diễn đạt minh họa:

- Không phù hợp: “Bạn đang bỏ quên gia đình! Mở ngay để không mất chuỗi.”
- Phù hợp hơn: “Đến lịch bạn đã chọn để chuẩn bị thực đơn. Xem lại kế hoạch trước hoặc bắt đầu mới.”

Nếu chưa chứng minh được lợi ích tiết kiệm thời gian, không hứa “chỉ mất 30 giây”. Nếu không có thay đổi thật, không gắn nhãn “cập nhật quan trọng”. Một lần mở do hiểu nhầm có thể làm đẹp báo cáo ngắn hạn nhưng làm giảm niềm tin và tăng khả năng tắt kênh liên lạc.

[Hướng dẫn Notifications của Apple](https://developer.apple.com/design/human-interface-guidelines/notifications) nhấn mạnh thông tin đúng lúc, có giá trị và sự đồng ý trước khi gửi. Khi áp dụng vào Bếp Tuần, việc cho đổi lịch, bỏ qua kỳ và không dùng lời thúc ép là các quyết định thiết kế của tình huống, không phải bằng chứng rằng thông báo tự nó làm tăng giữ chân.

## 6. Chuyển vấn đề thành giả thuyết và ưu tiên sản phẩm

### 6.1. Viết giả thuyết theo cơ chế tác động

Một giả thuyết kiểm chứng được nên nối thiết kế với trở ngại đã quan sát:

> Với người đã chốt danh sách đầu tiên và có nhịp mua hằng tuần, nếu lần trở lại mở được một bản nháp có thể chỉnh từ kế hoạch trước, họ sẽ mất ít công sức khởi động lại hơn và có khả năng chốt danh sách cho kỳ tiếp theo cao hơn. Giả thuyết sai nếu bản nháp không giảm trở ngại, tạo nhiều lỗi hơn hoặc không cải thiện kết quả có giá trị.

Giả thuyết này khác với “gửi thông báo sẽ tăng retention”. Nó nêu được nhóm áp dụng, trở ngại, cơ chế dự kiến, kết quả cần đo và khả năng bị bác bỏ.

### 6.2. Ưu tiên chỗ đứt của vòng giá trị

| Phương án | Khi nào đáng ưu tiên | Rủi ro cần xét |
|---|---|---|
| Giữ bản nháp và phục hồi đúng điểm | Đã có nhu cầu nhưng người dùng mất công làm lại | Phục hồi sai phiên bản hoặc kỳ kế hoạch |
| Tạo kế hoạch mới từ phần đã xác nhận | Có nhiều dữ liệu tái sử dụng | Mang theo lựa chọn đã lỗi thời |
| Cho chọn lịch nhắc | Công việc lặp lại nhưng người dùng thường quên đúng thời điểm | Làm phiền hoặc nhắc khi đã hoàn tất |
| Gợi ý nội dung mới | Người dùng quay lại nhưng thiếu phương án phù hợp | Thêm nội dung mà không giảm công sức quyết định |
| Điểm thưởng hoặc chuỗi ngày | Chỉ cân nhắc khi hành vi lặp thường xuyên thực sự hỗ trợ mục tiêu | Khuyến khích mở hình thức, tạo áp lực không cần thiết |

Không nên chấm điểm ưu tiên chỉ bằng số lượt mở dự báo. Có thể so sánh quy mô nhóm gặp vấn đề, mức cản trở công việc, bằng chứng hiện có, chi phí triển khai, rủi ro dữ liệu và khả năng học được điều gì từ thử nghiệm.

### 6.3. Lộ trình nên đi từ học nhu cầu đến kiểm chứng kết quả

Một trình tự triển khai phù hợp với tình huống minh họa:

1. **Xác nhận vấn đề:** kiểm tra các lần lập kế hoạch gần nhất; xác định dữ liệu nào cần giữ, dữ liệu nào cần hỏi lại.
2. **Thử luồng tiếp tục:** dùng bản mẫu để quan sát người dùng tìm kế hoạch cũ, chỉnh và chốt kỳ mới; chưa cần lời nhắc tự động.
3. **Phát hành có giới hạn:** triển khai cho nhóm đáp ứng điều kiện đã định; theo dõi lưu dữ liệu, mở đúng bản và hoàn thành công việc.
4. **Thử tín hiệu quay lại:** sau khi luồng tiếp tục hoạt động, kiểm chứng giá trị bổ sung của lời nhắc tự chọn.
5. **Mở rộng hoặc dừng:** dựa trên kết quả có giá trị, độ tin cậy của số đo và ảnh hưởng bất lợi; không chỉ dựa vào tỷ lệ bấm.

Nếu thử cả bản nháp mới và lời nhắc trong cùng một biến thể, kết quả chỉ cho biết tác động của gói thay đổi. Muốn biết riêng lời nhắc đóng góp bao nhiêu cần thiết kế so sánh khác hoặc thử theo giai đoạn. Tránh giải thích tác động của cả gói như bằng chứng cho một thành phần.

## 7. Đo giá trị quay lại thay vì chỉ đo việc mở ứng dụng

### 7.1. Định nghĩa trước đơn vị, sự kiện và cửa sổ thời gian

Trong ví dụ Bếp Tuần, nhóm có thể quy ước:

- **Đơn vị phân tích:** một tài khoản cá nhân. Nếu nhiều người cùng lập một kế hoạch gia đình, cần định nghĩa lại đơn vị trước khi đo, không trộn tài khoản với hộ gia đình.
- **Mốc ban đầu:** lần đầu tài khoản chốt thành công một danh sách mua hợp lệ.
- **Hành vi quay lại có giá trị:** chốt thành công danh sách cho kỳ kế hoạch tiếp theo, không phải mở hoặc sửa lại danh sách đầu tiên.
- **Cửa sổ tuần kế tiếp:** từ đủ 7 ngày đến trước đủ 14 ngày sau mốc ban đầu của từng tài khoản.
- **Cách đếm:** mỗi tài khoản tối đa một lần trong cửa sổ; chỉ tính thao tác lưu thành công, loại sự kiện gửi lặp theo cùng định danh.

Đây là định nghĩa thao tác phục vụ một nhóm có nhịp hằng tuần. Một người chốt danh sách mới sớm hơn ngày thứ 7 có thể tạo giá trị thật nhưng không nằm trong chỉ số cửa sổ này. Vì vậy cần kiểm tra thêm phân bố thời gian giữa các lần chốt và các kỳ kế hoạch, tránh đánh giá sai chỉ vì chọn cửa sổ không phù hợp.

Không đồng nhất mọi báo cáo “weekly retention”: công cụ có thể dùng cửa sổ trượt, tuần lịch, quay lại đúng khoảng hoặc quay lại từ mốc đó trở đi. Tra cách tính trong [Amplitude Retention Analysis](https://www.amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-calculation) và các chế độ trong [Mixpanel Retention](https://docs.mixpanel.com/docs/reports/retention), rồi đối chiếu cấu hình với định nghĩa của bài; không dùng mặc định của công cụ để thay cho quyết định đo lường.

### 7.2. Tách chỉ số chính, chẩn đoán và giới hạn an toàn

| Vai trò | Chỉ số minh họa | Dùng để quyết định gì? |
|---|---|---|
| Chính | Tỷ lệ tài khoản chốt danh sách kỳ tiếp theo trong cửa sổ đã định | Có tăng việc hoàn thành công việc lặp lại không? |
| Chẩn đoán | Tỷ lệ mở bản nháp, bắt đầu chỉnh, chốt thành công | Vòng giá trị đang đứt ở đâu? |
| Chẩn đoán | Thời gian từ bắt đầu chỉnh đến chốt; tỷ lệ phải làm lại | Có giảm công sức hay chỉ chuyển việc sang chỗ khác? |
| Chẩn đoán | Tỷ lệ xem và bấm lời nhắc, phân theo kênh | Tín hiệu có được nhận và hiểu không? |
| Giới hạn an toàn | Tỷ lệ lỗi lưu, mất bản nháp, nội dung không đúng kỳ | Có đánh đổi độ tin cậy lấy tăng trưởng không? |
| Giới hạn an toàn | Tỷ lệ tắt nhắc, phản hồi bị làm phiền, yêu cầu hỗ trợ liên quan | Có làm tổn hại quyền chủ động và niềm tin không? |

Thời gian ngắn hơn không luôn tốt hơn: người dùng có thể chốt vội một kế hoạch kém phù hợp. Kết hợp số đo hành vi với phản hồi hoặc quan sát sau sử dụng để đánh giá chất lượng kết quả.

### 7.3. Mẫu số phải được giữ nhất quán

Công thức đơn giản cho chỉ số chính:

```text
Tỷ lệ quay lại tạo giá trị ở tuần kế tiếp
= Số tài khoản trong nhóm ban đầu có hành vi hợp lệ trong cửa sổ
  / Tổng số tài khoản thuộc nhóm ban đầu đã được quan sát đủ cửa sổ
```

Chỉ đưa vào phân tích chính những nhóm đã đủ thời gian quan sát. Không so sánh một nhóm mới theo dõi 8 ngày với nhóm đã theo dõi đủ 14 ngày rồi gọi mức chênh lệch là hiệu quả thiết kế.

Nếu nhóm mục tiêu là người có nhịp mua hằng tuần, tiêu chí này nên được xác định trước khi phân nhóm thử nghiệm bằng thông tin có trước can thiệp. Không loại người không quay lại khỏi mẫu số bằng lý do “chắc họ không còn nhu cầu”. Việc loại như vậy có thể che mất thất bại của thiết kế.

Có thể báo cáo thêm kết quả theo cơ hội thực tế, chẳng hạn người đã xác nhận còn nhu cầu lập kế hoạch trong kỳ. Nhưng phải mô tả cách thu thập, tỷ lệ thiếu phản hồi và nguy cơ người trả lời khác người không trả lời. Chỉ số bổ sung này không được âm thầm thay thế mẫu số đã cam kết.

### 7.4. Ví dụ đọc một thử nghiệm

Giả sử các tài khoản đã có giá trị ban đầu và khai báo nhịp hằng tuần được chia ngẫu nhiên, một lần cho mỗi tài khoản, thành hai nhóm cùng thời gian:

| Nhóm | Tài khoản đã đủ cửa sổ | Chốt danh sách kỳ tiếp theo trong cửa sổ | Tỷ lệ |
|---|---:|---:|---:|
| Đối chứng: trải nghiệm hiện tại | 1.000 | 240 | 24% |
| Thử nghiệm: điểm tiếp tục mới với bản nháp có thể chỉnh | 1.000 | 290 | 29% |

Mức tăng tuyệt đối là **5 điểm phần trăm**. Mức tăng tương đối là **(29% − 24%) / 24% ≈ 20,8%**. Hai cách nói này khác nhau, cần ghi đúng khi báo cáo.

Chưa nên kết luận “giữ chân dài hạn đã tăng 20,8%”. Bảng mới thể hiện một cửa sổ và một nhóm mục tiêu. Trước quyết định mở rộng cần kiểm tra:

- Việc chia nhóm, ghi nhận sự kiện và thời gian quan sát có đúng không?
- Mức chênh lệch có đủ chắc chắn theo phương pháp và quy mô thử nghiệm đã định trước không?
- Chất lượng danh sách và các giới hạn an toàn có chấp nhận được không?
- Kết quả có tiếp tục ở các kỳ sau hay chỉ là hiệu ứng làm quen với thiết kế mới?
- Có nhóm nào bị hại, chẳng hạn người có lịch ăn thay đổi thường xuyên không?

Nếu chỉ so người tự bật nhắc với người không bật, khác biệt có thể đến từ động lực sẵn có. Khi đánh giá một thử nghiệm về lời mời bật nhắc, nên giữ phân tích theo nhóm được phân ngẫu nhiên ban đầu; phân tích riêng người thực sự bật chỉ là thông tin bổ sung với hạn chế rõ ràng.

### 7.5. Thu thập đủ dữ liệu nhưng không thu thừa

Một kế hoạch ghi nhận tối thiểu có thể cần các sự kiện: mở điểm tiếp tục, tạo bản nháp từ kế hoạch cũ, bắt đầu chỉnh, lưu thành công, chốt danh sách, bỏ qua kỳ và thay đổi lựa chọn nhắc. Các thuộc tính hữu ích gồm định danh kế hoạch, kỳ kế hoạch, phiên bản biến thể, nguồn vào và dấu thời gian.

Không cần đưa toàn bộ nội dung bữa ăn, ghi chú gia đình hoặc thông tin nhạy cảm vào hệ thống phân tích chỉ để tính tỷ lệ quay lại. Chỉ thu dữ liệu cần cho câu hỏi, phân quyền truy cập và thống nhất cách xử lý sự kiện trùng, dữ liệu đến muộn, thao tác ngoại tuyến. Trong nhóm dùng chung tài khoản hoặc nhiều thiết bị, cần tránh đếm hai lần cùng một kết quả.

## 8. Bản đặc tả ngắn cho một trải nghiệm quay lại

Trước khi triển khai, PM có thể cùng nhóm hoàn thiện một bản đặc tả như sau. Các mục dưới đây là đề xuất cho tình huống học tập, chưa phải quyết định đã được kiểm chứng.

| Mục | Nội dung minh họa |
|---|---|
| Vấn đề | Người đã nhận giá trị phải tìm và nhập lại nhiều thông tin khi lập kế hoạch kế tiếp |
| Nhóm mục tiêu ban đầu | Tài khoản đã chốt ít nhất một danh sách và khai báo nhịp mua hằng tuần |
| Nhu cầu lặp lại | Điều chỉnh bữa ăn trước lần mua tiếp theo |
| Giá trị hứa hẹn | Bắt đầu từ phần việc còn dùng được và rà soát phần đã thay đổi |
| Phạm vi tối thiểu | Mở kế hoạch gần nhất, tạo bản nháp kỳ mới, giữ chỉnh sửa, cho tạo mới thay vì dùng lại |
| Ngoài phạm vi | Tự mua hàng, tự suy đoán lịch gia đình, gửi chiến dịch nhắc hàng loạt |
| Tiêu chí chấp nhận | Không ghi đè bản cũ; phân biệt kỳ cũ và kỳ mới; lưu đúng trạng thái; có đường xử lý lỗi |
| Đo lường | Chốt kỳ tiếp theo trong cửa sổ đã định; các bước chẩn đoán; lỗi và phản hồi bất lợi |
| Phương án kiểm chứng | Thử bản mẫu, phát hành giới hạn, so sánh có đối chứng khi phù hợp |
| Điều kiện dừng | Có mất dữ liệu hoặc sai bản nghiêm trọng; dừng mở rộng để xử lý trước |
| Quyết định tiếp | Mở rộng, chỉnh một giả thuyết cụ thể hoặc dừng theo kết quả đã thống nhất |

Ngưỡng định lượng để mở rộng cần được nhóm chốt trước thử nghiệm theo lợi ích kỳ vọng, chi phí và mức rủi ro chấp nhận. Không tự chọn một ngưỡng sau khi xem kết quả để hợp thức hóa việc ra mắt.

Một bài kiểm tra chấp nhận quan trọng là: người dùng đã chỉnh bản nháp rồi đóng ứng dụng; khi quay lại họ còn thấy đúng phần chỉnh sửa đó, biết nó đã được lưu hay chưa và không nhầm nó với danh sách đã chốt. Kiểm tra cả trường hợp liên kết cũ, mất kết nối, bỏ qua kỳ và đổi lịch trước khi thông báo một trải nghiệm “tiếp tục liền mạch”.

## 9. Sản phẩm mẫu: đặc tả quay lại từ bản nháp đến danh sách đã chốt

### 9.1. Bối cảnh, đầu vào và hành trình hoàn chỉnh

Đây là một ca minh họa độc lập, dùng các quy tắc ở trên. Tại **T0**, tài khoản An đã chốt thành công kế hoạch **K01** gồm năm bữa tối cho bốn người. An chọn nhịp mua hằng tuần, muốn dùng lại phần phù hợp của kế hoạch trước và **bật riêng** lời nhắc lúc 19:00 trước lần mua kế tiếp. Chọn dùng lại kế hoạch không tự bật nhắc. Kỳ mới **K02** chỉ có bốn bữa tối cho ba người; lượng nguyên liệu còn lại chưa được xác nhận.

Hành trình dự kiến từ nhu cầu đến kết quả:

1. Tại **T0 + 7 ngày**, lời nhắc đã chọn mời An chuẩn bị lần mua tiếp theo, không đưa khẩu vị hoặc nội dung bữa ăn lên màn hình khóa.
2. An mở điểm tiếp tục. Màn hình ghi rõ K01 là kế hoạch cũ, K02 là bản nháp; đề xuất ba món từng chọn nhưng không tự coi chúng đã được xác nhận cho kỳ mới.
3. An sửa số bữa và số người, giữ hai món cũ và chọn thêm hai món. Phần nguyên liệu còn lại yêu cầu rà soát thay vì chép lượng tồn từ K01.
4. An đóng rồi mở lại trên cùng thiết bị; bản nháp giữ đúng phần chỉnh sửa và hiển thị trạng thái lưu. Sau khi kiểm tra, An chọn chốt K02.
5. Chỉ khi hệ thống xác nhận lưu thành công, K02 chuyển sang “Đã chốt”, có danh sách mua để xem hoặc xuất. K01 còn nguyên; lịch nhắc của kỳ K02 không tiếp tục thúc tạo thêm kế hoạch.
6. Sự kiện chốt có định danh riêng được ghi một lần về mặt kết quả phân tích. Với mốc T0 và cửa sổ ở mục 7, tài khoản này được tính một lần trong tử số; nhật ký chốt chỉ là chỉ báo, vẫn cần kiểm tra danh sách có dùng được khi mua sắm không.

### 9.2. Đầu ra bàn giao: tiêu chí chấp nhận có thể nghiệm thu

PM bàn giao bảng dưới cùng màn hình minh họa ở mục 4 và bản đặc tả ở mục 8. **Given** là điều kiện có trước; **When** là thao tác hoặc sự kiện; **Then** là kết quả phải quan sát được. Các quy tắc lưu cục bộ dưới đây là yêu cầu của sản phẩm mẫu này, không phải mô tả mọi ứng dụng hiện có.

| Mã | Given | When | Then |
|---|---|---|---|
| AC01: tạo kỳ mới | K01 đã chốt; K02 chưa có bản nháp | An chọn dùng lại K01 cho K02 | Tạo một bản nháp K02 mới có nguồn K01; hiện nhãn hai kỳ; không ghi đè K01; có lựa chọn tạo mới |
| AC02: phục hồi đúng bản | K02 đã có chỉnh sửa được lưu cục bộ trên thiết bị | An đóng rồi mở điểm tiếp tục trên cùng thiết bị | Mở K02 đã chỉnh, không tạo thêm bản sao; hiển thị trạng thái đồng bộ thực tế |
| AC03: kiểm tra dữ liệu thay đổi | K02 chưa xác nhận số bữa, số người và nguyên liệu còn lại | An yêu cầu chốt | Yêu cầu rà soát các trường này; chỉ cho xác nhận sau khi dữ liệu bắt buộc hợp lệ; không tự giả định lượng tồn |
| AC04: hoàn tất có xác nhận | Bản nháp hợp lệ và máy chủ xác nhận lưu | An chốt K02 | Hiển thị “Đã chốt”; cho xem hoặc xuất danh sách; giữ K01; không nhắc lại việc chuẩn bị K02 |
| AC05: lỗi kết nối | Bản nháp đã lưu cục bộ nhưng chưa đồng bộ | An chốt khi mất kết nối | Hiện “Chưa đồng bộ”; giữ bản nháp khi mở lại cùng thiết bị; cho thử lại khi có mạng; không báo đã chốt và không phát sự kiện chốt thành công |
| AC06: liên kết cũ | K02 đã chốt hoặc liên kết trỏ tới nội dung bị xóa | An mở liên kết nhắc cũ | Nếu đã chốt thì xem kết quả, không tạo bản mới; nếu bị xóa thì giải thích và cho tạo mới, không khôi phục hay lộ nội dung đã xóa |
| AC07: quyền bỏ qua | K02 chưa chốt, lịch nhắc đang bật | An bỏ qua K02 hoặc tắt nhắc | Xác nhận lựa chọn; hủy lời nhắc tương ứng còn chờ; không gửi bù hoặc gây áp lực; giữ quyền xem K01 |
| AC08: không đếm lặp | Chốt K02 thành công đã có định danh kết quả | Cùng thông điệp kết quả được gửi lại | Báo cáo nhận một kết quả K02 và một tài khoản trong cửa sổ; không biến thử lại thành tăng giữ chân |

Nếu một người khác không có quyền với kế hoạch mở liên kết, màn hình chỉ báo không thể truy cập, không hiện dữ liệu K01/K02. Không xử lý quyền truy cập bằng cách lấy bản cũ bất kỳ để lấp chỗ trống.

### 9.3. Vì sao chọn thiết kế này và xử lý biên ra sao?

- **Tạo bản nháp thay vì chép và chốt tự động:** giảm việc nhập lại nhưng giữ bước xác nhận thay đổi; nếu An bỏ qua ba kỳ, vẫn ghi kỳ gốc và cho tạo mới, không gọi kế hoạch cũ là kế hoạch tuần này.
- **Ưu tiên phục hồi trước khi thêm tín hiệu:** người đã có nhu cầu phải tiếp tục được công việc. Nếu lỗi lưu còn tồn tại, tăng lời nhắc chỉ đưa thêm người vào trải nghiệm mất công.
- **Tách trạng thái cục bộ và hoàn thành:** “đã giữ trên thiết bị” không có nghĩa là đã chốt trên hệ thống; ngoại lệ mất mạng không được làm tăng chỉ số chính hoặc khiến người dùng hiểu nhầm dữ liệu đã an toàn trên mọi thiết bị.
- **Tách nội dung, lịch và quyền nhận nhắc:** lịch cũ chỉ gợi ý một cơ hội, không chứng minh An còn nhu cầu. Bỏ qua kỳ không xóa kết quả cũ và không tự thay đổi mẫu số thử nghiệm.

Trước phát hành giới hạn, kiểm thử đủ AC01–AC08, bao gồm mở lại sau lỗi lưu và gửi lại cùng kết quả. Nếu có mất dữ liệu hoặc lộ nội dung sai quyền, dừng mở rộng và xử lý trước. Sau khi luồng an toàn, thử riêng điểm tiếp tục với phân nhóm và định nghĩa đo ở mục 7; chỉ thử đóng góp bổ sung của lời nhắc ở vòng sau. Quyết định mở rộng cần cả độ chắc chắn của kết quả lẫn giới hạn an toàn, không được suy ra từ một hành trình An thành công.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gửi nhắc hằng ngày cho cả người chưa đến kỳ hoặc đã xong việc | Nhầm nhịp báo cáo của doanh nghiệp với nhịp nhu cầu; làm phiền mà không tạo thêm giá trị | Sai: mọi tài khoản nhận cùng lịch. Đúng: xác định điều kiện nhu cầu, cho chọn nhịp, bỏ qua và chặn nhắc kỳ đã chốt |
| Mặc định người không quay lại là người quên | Không tìm nguyên nhân; lời nhắc không sửa được danh sách khó dùng hay thao tác nhập lại | Phỏng vấn lần gần nhất, tách nhóm chưa có nhu cầu, quên, tốn sức và thiếu giá trị; chọn cải tiến theo trở ngại đã có bằng chứng |
| Chép toàn bộ kế hoạch cũ rồi gọi là bản mới sẵn sàng | Thông tin theo kỳ đã đổi; có thể mua sai lượng hoặc chốt nhầm | Dùng bản nháp có nhãn kỳ, chỉ dùng lựa chọn cũ làm gợi ý, yêu cầu rà soát số bữa, số người và nguyên liệu |
| Đóng ứng dụng làm mất phần sửa, nhưng giao diện vẫn báo đã lưu | Trạng thái lưu không phản ánh kết quả thật; mất niềm tin và công sức | Tách “lưu cục bộ”, “chưa đồng bộ”, “đã chốt”; thử đóng/mở sau lỗi và chỉ báo hoàn thành khi có xác nhận |
| Báo tăng giữ chân vì lượt mở hoặc tỷ lệ bấm tăng | Dùng bước trung gian thay kết quả; người dùng có thể mở do hiểu nhầm rồi thoát | Đặt sự kiện chốt kỳ mới hợp lệ làm kết quả chính; dùng lượt mở để chẩn đoán và kiểm tra chất lượng danh sách ngoài đời |
| Loại người không quay lại hoặc so nhóm chưa đủ cửa sổ với nhóm đã đủ | Mẫu số thay đổi sau can thiệp và thời gian quan sát lệch; tạo mức tăng giả | Chốt tiêu chí trước phân nhóm, chỉ phân tích nhóm đủ cửa sổ, giữ phân tích theo nhóm ban đầu; báo nhu cầu như thông tin bổ sung |
| Đổi cả bản nháp và lời nhắc nhưng khẳng định riêng lời nhắc gây tăng | Không tách được cơ chế tác động, dễ đầu tư sai vòng tiếp theo | Gọi đúng là tác động của gói thay đổi; thiết kế so sánh hoặc thử theo giai đoạn nếu cần ước lượng từng phần |

## Bài thực hành

Các bài sau độc lập, mọi số liệu đều giả định. Không cộng mẫu giữa các bài; các quy ước ở bài nào chỉ áp dụng cho bài đó.

### Bài 1. Tính kết quả quay lại tạo giá trị

Hai nhóm phân ngẫu nhiên cùng thời gian có **500 tài khoản mỗi nhóm**, đều đã đủ cửa sổ từ đủ 7 đến trước đủ 14 ngày sau lần chốt đầu. Nhóm hiện tại có **120 tài khoản** chốt danh sách kỳ mới; nhóm có điểm tiếp tục mới có **150 tài khoản** chốt. Số liệu đã loại kết quả gửi lặp; mỗi tài khoản tính tối đa một lần.

**Đầu ra:** tính hai tỷ lệ, mức tăng tuyệt đối theo điểm phần trăm và tương đối; viết hai câu báo cáo nêu kết quả quan sát và điều chưa thể kết luận về giữ chân dài hạn.

### Bài 2. Chọn giải pháp theo nguyên nhân

**Đầu vào:**

Một khảo sát minh họa tiếp cận 60 người đã từng chốt danh sách nhưng không có lần chốt tiếp theo trong khoảng theo dõi. Cả 60 người đều trả lời, mỗi người được xếp vào đúng một lý do chính:

- 18 người chưa có nhu cầu vì đi xa hoặc đã đổi lịch mua sắm.
- 22 người vẫn cần lập thực đơn nhưng ngại tìm và nhập lại thông tin cũ.
- 12 người dùng giấy hoặc ghi chú khác vì danh sách của ứng dụng khó dùng khi mua sắm.
- 8 người vẫn muốn dùng, nhưng quên mở trước lần đi mua.

Nhóm sản phẩm có thể làm một cải tiến chính trong vòng đầu. Ba lựa chọn là: tăng số lời nhắc, bổ sung điểm tiếp tục có bản nháp, hoặc cải thiện danh sách dùng lúc mua sắm.

**Đầu ra:** một đề xuất ưu tiên trả lời đủ năm câu sau:

1. Cần tìm hiểu thêm điều gì trước khi ưu tiên?
2. Bạn chọn giả thuyết nào cho vòng đầu, và vì sao không chỉ chọn theo số người?
3. Điểm vào và trạng thái quay lại cần có những gì?
4. Định nghĩa một kết quả có giá trị, một chỉ số chẩn đoán và một giới hạn an toàn.
5. Cần xử lý thế nào với 18 người chưa có nhu cầu trong kỳ?

### Bài 3. Xử lý bản nháp cũ và mất kết nối

**Đầu vào:** tài khoản Bình mở liên kết tới K17 đã chốt ba kỳ trước. Kỳ hiện tại K20 có bản nháp đã chỉnh và lưu cục bộ trên cùng thiết bị nhưng chưa đồng bộ. Kết nối đang mất. Bình đã tắt nhắc trước đó nhưng một lời nhắc còn nằm trong hàng đợi gửi của hệ thống. Giả sử sản phẩm có thể giữ bản nháp cục bộ qua lần mở lại.

**Đầu ra:** viết bốn tiêu chí Given–When–Then tương ứng với mở liên kết K17, tiếp tục K20, bấm chốt khi ngoại tuyến và xử lý lời nhắc còn chờ. Nêu rõ thao tác nào chưa được tính là quay lại tạo giá trị. Không ghi đè bản nháp hiện tại để tạo cảm giác có nội dung mới.

### Bài 4. Thiết kế tổng hợp cho nhu cầu theo sự kiện

**Đầu vào:** sản phẩm Bảo Hành Rõ giúp người mua theo dõi một hồ sơ bảo hành. Khi hồ sơ được nhận, hệ thống chưa biết ngày chuyển trạng thái. Nghiên cứu tình huống với 30 người cho thấy: 12 người mở nhiều lần nhưng chưa có thay đổi; 10 người mất công tìm lại yêu cầu bổ sung giấy tờ; 8 người đã nhận kết quả và không còn việc cần làm. Người dùng có thể đồng ý hoặc từ chối nhận cập nhật. Không có bằng chứng về nhu cầu mở hằng ngày.

**Đầu ra:** một đặc tả ngắn gồm nhóm ưu tiên và nhu cầu thật; tín hiệu và điểm trở lại; ba tiêu chí chấp nhận cho trạng thái bình thường, hồ sơ đã kết thúc và mất quyền truy cập; một kết quả có giá trị kèm mẫu số; một chỉ số chẩn đoán, một giới hạn an toàn; kế hoạch kiểm chứng và điều kiện dừng. Phân biệt hoàn tất việc bảo hành với giữ chân dài hạn, không tạo chuỗi đăng nhập để lấp khoảng chờ.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở gợi ý đối chiếu cho Bài 1–4</summary>

### Bài 1

Nhóm hiện tại: **120/500 = 24%**. Nhóm mới: **150/500 = 30%**. Mức tăng tuyệt đối **30% − 24% = 6 điểm phần trăm**; tương đối **6/24 = 25%**. Phải giữ đủ 500 tài khoản ở mỗi mẫu số vì đây là nhóm ban đầu đã đủ thời gian quan sát, không chỉ những người mở bản nháp.

Hai câu báo cáo mẫu: “Trong nhóm và cửa sổ đã định, tỷ lệ chốt danh sách kỳ tiếp theo quan sát được tăng từ 24% lên 30%, tương đương 6 điểm phần trăm hay 25% tương đối. Chưa thể khẳng định cải thiện giữ chân dài hạn hoặc mở rộng ngay nếu chưa kiểm tra độ chắc chắn của chênh lệch, giới hạn an toàn và kết quả các kỳ sau.”

### Bài 2

Tổng số người là **18 + 22 + 12 + 8 = 60**. Có **42 người** báo còn công việc nhưng gặp trở ngại thuộc ba nhóm sau; không nên gọi cả 60 là người “quên dùng”. Trong mẫu, chỉ 8 người nêu quên là lý do chính. Tăng lời nhắc chưa giải quyết được trở ngại nhập lại của 22 người hoặc vấn đề danh sách của 12 người.

Một lựa chọn hợp lý là kiểm chứng điểm tiếp tục cho nhóm ngại làm lại, nhưng cần quan sát mức tốn công thực tế, tần suất nhu cầu, mức ảnh hưởng và chi phí triển khai. Nếu danh sách lúc mua sắm không dùng được thì sửa điểm tiếp tục có thể chỉ đưa người dùng nhanh hơn tới một kết quả kém hữu ích. Quy mô mẫu và cách tiếp cận cũng chưa đủ để suy rộng tỷ lệ này ra toàn bộ khách hàng.

Giả thuyết vòng đầu có thể là: “Bản nháp kỳ mới từ kế hoạch đã xác nhận sẽ giảm bước nhập lại, giúp người có nhu cầu chốt được danh sách tiếp theo.” Điểm vào cần nêu kỳ kế hoạch, giữ phần chỉnh dở, phân biệt dữ liệu cũ và phần phải kiểm tra, đồng thời cho phép tạo mới.

- Kết quả có giá trị: danh sách kỳ tiếp theo được chốt thành công theo định nghĩa và cửa sổ đã công bố.
- Chẩn đoán: tỷ lệ từ mở bản nháp đến chốt; kết hợp quan sát phần nào vẫn phải nhập lại.
- Giới hạn an toàn: tỷ lệ mất chỉnh sửa hoặc chốt nhầm kỳ không được tăng quá ngưỡng đã thống nhất; sự cố mất dữ liệu nghiêm trọng cần xử lý trước khi mở rộng.
- Với người chưa có nhu cầu: cho bỏ qua, đổi nhịp hoặc tạm dừng. Trong thử nghiệm, giữ mẫu số đã xác định trước; báo cáo riêng tình trạng nhu cầu như dữ liệu bổ sung, không xóa người dùng khỏi phân tích sau khi thấy họ không quay lại.

### Bài 3

1. **Given** liên kết trỏ tới K17 đã chốt; **When** Bình mở liên kết; **Then** hiển thị kết quả K17 có nhãn kỳ cũ, kèm lối tiếp tục K20, không tự tạo bản sao hoặc thay nội dung K20. Lý do: xem lịch sử là một nhu cầu hợp lệ nhưng không phải lập kế hoạch kỳ mới.
2. **Given** K20 đã lưu cục bộ trên thiết bị; **When** Bình chọn tiếp tục K20 hoặc mở lại ứng dụng; **Then** giữ đúng chỉnh sửa và hiện “Chưa đồng bộ”. Không tự báo dữ liệu đã có trên thiết bị khác vì chưa có xác nhận hệ thống.
3. **Given** đang mất kết nối; **When** Bình bấm chốt K20; **Then** giữ bản nháp, báo chưa chốt thành công và cho thử lại khi có mạng; chưa phát sự kiện chốt hợp lệ. Chỉ kết quả được xác nhận lưu thành công của kỳ mới mới có thể vào tử số trong cửa sổ đã định.
4. **Given** quyền nhắc đã tắt; **When** hệ thống xử lý lời nhắc còn chờ; **Then** kiểm tra lựa chọn hiện tại và hủy gửi thay vì dùng lựa chọn cũ lúc xếp hàng. Nếu kênh đã nhận một thông báo trước khi việc tắt có hiệu lực, không gửi tiếp hoặc gửi bù; liên kết cũ vẫn phải được xử lý theo trạng thái hồ sơ thực tế.

Xem K17, chỉnh K20, bấm chốt khi chưa được xác nhận và thử lại thất bại đều chưa đủ điều kiện “chốt thành công kỳ tiếp theo”. Việc giữ bản nháp tốt là chất lượng cần bảo đảm, không phải lý do thay đổi định nghĩa chỉ số chính.

### Bài 4

Một đặc tả hợp lý ưu tiên **người có yêu cầu bổ sung còn mở**: họ đã có công việc thật và đang tốn công tìm lại. Với nhóm đang chờ, sản phẩm cần làm rõ trạng thái và chỉ báo thay đổi thật; với nhóm đã xong, cần cho lấy kết quả thay vì tạo việc quay lại không cần thiết. Các tỷ lệ 12/30, 10/30, 8/30 chỉ mô tả mẫu nghiên cứu, chưa đại diện toàn bộ khách hàng.

- **Tín hiệu và điểm trở lại:** khi có yêu cầu bổ sung mới, chỉ gửi cập nhật qua kênh người dùng đã đồng ý, nội dung không chứa giấy tờ riêng. Mở cập nhật dẫn tới đúng hồ sơ và phần cần bổ sung; người từ chối vẫn tìm được hồ sơ khi chủ động vào sản phẩm.
- **AC bình thường:** Given hồ sơ thuộc quyền người dùng và có yêu cầu bổ sung đang mở; When mở cập nhật; Then thấy yêu cầu, hạn nếu đã có dữ kiện, trạng thái hiện tại và hành động nộp giấy tờ, không bắt tìm lại từ đầu.
- **AC hồ sơ đã kết thúc:** Given yêu cầu cũ đã hoàn tất; When mở liên kết cũ; Then thấy kết quả và cách tải lại nếu còn quyền, không hiện lời thúc nộp lại hoặc tự tạo yêu cầu mới.
- **AC mất quyền:** Given quyền truy cập đã bị thu hồi; When mở liên kết; Then chỉ thông báo không thể truy cập và đưa lối về danh sách được phép xem, không lộ nội dung hoặc tên giấy tờ của hồ sơ đó.
- **Kết quả có giá trị:** tỷ lệ hồ sơ hoàn tất yêu cầu bổ sung mới trong 7 ngày, trên toàn bộ hồ sơ có yêu cầu mới thuộc phạm vi thử nghiệm và đã đủ 7 ngày quan sát; chỉ tính mỗi hồ sơ một yêu cầu mới đầu tiên trong vòng thử. Giữ cả người không mở hoặc từ chối nhận nhắc trong nhóm đã phân. Không lấy cả hồ sơ không có yêu cầu bổ sung làm mẫu số vì họ không có cơ hội thực hiện hành vi này; điều kiện đưa vào phải chốt trước can thiệp.
- **Chẩn đoán:** tỷ lệ từ mở yêu cầu đến nộp giấy tờ thành công. **Giới hạn an toàn:** số trường hợp mất giấy tờ đã nộp hoặc lộ dữ liệu sai quyền; gặp một trường hợp nghiêm trọng đã xác nhận thì dừng mở rộng, khắc phục và kiểm tra lại trước khi tiếp tục.
- **Kiểm chứng:** quan sát người dùng tìm lại yêu cầu trên bản mẫu trước; sau đó so sánh có đối chứng điểm tiếp tục mới với điểm tiếp tục hiện tại, giữ cách gửi cập nhật như nhau. Phân nhóm theo người dùng, cố định biến thể qua các hồ sơ để giảm lẫn trải nghiệm; khi tổng hợp theo hồ sơ cần xét sự phụ thuộc của hồ sơ cùng người dùng, không giả định chúng hoàn toàn độc lập. Kiểm tra đủ cửa sổ, chất lượng sự kiện, độ chắc chắn và giới hạn an toàn trước mở rộng; nếu tiếp tục thử lời nhắc thì làm vòng riêng.

Đây là kết quả hoàn thành một bước công việc, không tự chứng minh giữ chân dài hạn. Người đã giải quyết xong bảo hành không cần quay lại hằng ngày; buộc họ mở tiếp vừa sai nhu cầu vừa làm méo chỉ số. Nếu muốn đo giữ chân khi nhu cầu mới phát sinh, phải định nghĩa thêm cơ hội bảo hành tiếp theo và thời gian quan sát phù hợp, không suy từ tỷ lệ bổ sung hồ sơ.

</details>

## Câu hỏi tự kiểm tra

1. Tín hiệu tự nhiên và tín hiệu do sản phẩm tạo khác nhau thế nào? Một lịch nhắc định kỳ có đủ chứng minh nhu cầu còn tồn tại không?
2. Vì sao cùng là dữ liệu của tuần trước nhưng món yêu thích có thể dùng làm gợi ý, còn lượng nguyên liệu tồn cần kiểm tra lại?
3. Người chọn “lần sau dùng lại kế hoạch này” đã đồng ý nhận thông báo chưa? Vì sao phải tách hai lựa chọn?
4. “Quay lại đúng cửa sổ” khác “quay lại từ mốc đó trở đi” như thế nào khi đọc tỷ lệ giữ chân?
5. Tại sao so người tự bật nhắc với người không bật không đủ chứng minh tác động của lời nhắc?
6. Nếu người dùng lấy được kết quả bảo hành rồi không quay lại, khi nào đó là thành công thay vì thất bại giữ chân?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. **Tín hiệu tự nhiên** đến từ đời sống hoặc công việc như sắp đi mua; **tín hiệu sản phẩm** là lời nhắc hay dấu báo thay đổi. Lịch nhắc chỉ phản ánh một lựa chọn trước đây, không xác nhận nhu cầu hiện tại, nên cần lối bỏ qua, đổi nhịp hoặc tắt.
2. Món yêu thích tương đối ổn định và có thể sửa; lượng tồn thay đổi theo sử dụng, mua thêm hoặc hết hạn. Chép lượng tồn thành sự thật mới có thể làm danh sách thiếu hoặc thừa; phải thể hiện sự chưa chắc chắn và cho xác nhận.
3. **Chưa.** Đồng ý tái sử dụng nội dung là quyết định về trạng thái công việc, không phải đồng ý bị liên lạc. Tách lựa chọn giúp người dùng nhận lợi ích của bản nháp mà vẫn từ chối kênh nhắc.
4. Cửa sổ cố định chỉ tính hành vi nằm trong khoảng đã định; cách “từ mốc đó trở đi” còn tính cả các lần về sau. Người chốt muộn có thể được tính theo cách thứ hai nhưng không theo cửa sổ của bài, nên hai tỷ lệ không thể so trực tiếp nếu chưa thống nhất định nghĩa.
5. Người tự bật nhắc có thể vốn có động lực hoặc nhu cầu mạnh hơn. Cần thiết kế so sánh phù hợp, như phân ngẫu nhiên lời mời bật nhắc và phân tích theo nhóm ban đầu, để tránh gán chênh lệch sẵn có cho can thiệp.
6. Đó có thể là thành công nếu công việc đã kết thúc và người dùng không còn bước cần làm. Phải phân biệt hoàn tất hành trình với rời bỏ khi còn nhu cầu; mục tiêu là giúp họ lấy lại kết quả khi cần hoặc giải quyết cơ hội mới, không kéo dài việc dùng vô ích.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ nhóm người dùng, nhu cầu lặp lại và bằng chứng từ lần gần nhất; tách quan sát khỏi giả thuyết thiết kế.
- [ ] Nhịp quay lại bám điều kiện công việc của nhóm mục tiêu; có cách xử lý người chưa đến kỳ hoặc đã hoàn tất mục tiêu.
- [ ] Điểm tiếp tục hiển thị đúng kỳ, trạng thái công việc và hành động tiếp theo; không bắt tìm lại hoặc nhập lại phần đã giữ.
- [ ] Bản nháp mới không ghi đè kết quả cũ; các thông tin dễ đổi được rà soát trước khi chốt.
- [ ] Kiểm thử đóng/mở sau lỗi lưu; trạng thái cục bộ, chưa đồng bộ và đã chốt phản ánh đúng xác nhận thực tế.
- [ ] Liên kết cũ, nội dung bị xóa và trường hợp mất quyền đều có đường xử lý, không làm lộ dữ liệu hoặc tự tạo kết quả giả.
- [ ] Đồng ý dùng lại nội dung tách biệt với bật nhắc; bỏ qua, đổi lịch, tạm dừng và tắt nhắc đều tìm được và có hiệu lực với lượt gửi còn chờ.
- [ ] Nội dung nhắc nêu lý do có thật, đúng điểm đến, không gây tội lỗi, không hứa thời gian hoặc lợi ích chưa có bằng chứng.
- [ ] Chốt đơn vị phân tích, mốc đầu, sự kiện giá trị, cửa sổ và mẫu số trước thử nghiệm; có quy tắc cho đủ cửa sổ, sự kiện trùng và đến muộn.
- [ ] Tách chỉ số chính khỏi chỉ số chẩn đoán; có kiểm tra chất lượng kết quả ngoài lượt mở, lượt bấm và số lần chốt.
- [ ] Kế hoạch so sánh xác định được tác động của từng thay đổi hoặc gọi đúng tác động của cả gói; không thay mẫu số sau khi xem kết quả.
- [ ] Thống nhất điều kiện dừng vì mất dữ liệu, sai quyền, sai kỳ hoặc làm phiền trước khi mở rộng; dữ liệu phân tích không chứa nội dung riêng không cần thiết.

## Tổng kết

Điều cần mang vào quyết định sản phẩm là mối nối giữa **nhu cầu lặp lại, trở ngại cụ thể, cách tiếp tục công việc và kết quả thực sự hữu ích**. Lời nhắc là một công cụ có điều kiện trong thiết kế đó. Sản phẩm giữ chân bền vững hơn khi lần quay lại giúp người dùng làm việc đáng làm, vào đúng lúc họ cần, với ít công sức và đủ quyền chủ động.

## Tài liệu tham khảo

- [Amplitude Docs: How the Retention Analysis chart calculates retention](https://www.amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-calculation) — Tra cách tính giữ chân và xử lý nhóm chưa đủ thời gian; dùng để đối chiếu số đếm với định nghĩa đã thống nhất.
- [Mixpanel Docs: Retention](https://docs.mixpanel.com/docs/reports/retention) — Tra sự kiện bắt đầu/quay lại, người dùng duy nhất, khoảng thời gian tùy chỉnh và sự khác nhau giữa các chế độ giữ chân.
- [Apple Human Interface Guidelines: Notifications](https://developer.apple.com/design/human-interface-guidelines/notifications) — Tra nguyên tắc thông báo đúng lúc, có giá trị và xin sự đồng ý; áp dụng có chọn lọc khi thiết kế tín hiệu quay lại, không coi là công thức tăng giữ chân.
