# Bàn giao giữa nhân viên lấy hàng và bộ phận tiếp nhận tại kho

> **Trọng tâm bài học:** Chốt đúng tập kiện mà kho thực sự chấp nhận, mốc chuyển nhận giữ và bảo lưu còn mở trong từng lần bàn giao từ nhân viên lấy hàng. **Nguyên tắc cốt lõi:** Xe tới, lượt quét và danh sách dự kiến không thay thế bằng chứng đúng phạm vi; nhận bổ sung hay sửa sai phải giữ lịch sử, không tự đóng POD hoặc đối soát COD.

## Mục tiêu học tập

- Phân biệt xe tới, xuất trình, kiểm, chấp nhận nhận giữ và lưu kho bằng căn cứ của từng mốc.
- Lập bảng đối chiếu tập hàng tại nguồn, nhân viên đã lấy, kho chờ và kho đã nhận để khoanh đúng phần chưa khớp.
- Thiết kế hồ sơ xác nhận theo mã kiện, phiên bản, mức kiểm, thẩm quyền và bảo lưu có người xử lý.
- Xử lý nhận tách, nhận theo bao, bản tin trùng/muộn và hiệu chỉnh mà không đếm kép hoặc viết lại sự việc.
- Tính kết quả bàn giao và tiền thực thu/thực nộp độc lập, chỉ rõ điều kiện đóng từng hồ sơ.

## Bối cảnh và phạm vi

Xe đã qua cổng kho không đồng nghĩa kho đã nhận đủ các kiện trên xe. Một bản quét tại cửa nhận cũng chưa trả lời ai đã chấp nhận nhận giữ, kiện nào còn chưa đối chiếu và bất thường nào được ghi nhận ngay lúc chuyển giao. Nếu đóng chuyến lấy theo một chữ ký chung, doanh nghiệp có thể mất dấu kiện còn trên xe hoặc đẩy phần hàng chưa từng lấy từ người gửi thành một vụ thiếu tại kho.

Bài học tập trung vào ranh giới vận hành giữa **nhân viên đang giữ hàng sau lần lấy** và **bộ phận có quyền tiếp nhận tại kho**. Các mã, giờ, khối lượng, số tiền và chính sách trong tình huống đều là dữ liệu giả định phục vụ học tập. Nhận giữ vận hành, quyền sở hữu hàng, trách nhiệm bồi thường và việc hoàn tất hợp đồng là những vấn đề khác nhau; không suy kết luận pháp lý chỉ từ một trạng thái trên màn hình.

## 1. Xác định đúng điểm kết thúc của lần lấy và điểm bắt đầu của kho

Một hành trình từ người gửi về kho thường có các mốc sau:

| Mốc | Điều có thể xác nhận | Điều chưa được tự kết luận |
|---|---|---|
| Nhân viên đã nhận hàng tại điểm gửi | Đúng các kiện nằm trong phạm vi bằng chứng nhận tại người gửi | Mọi kiện dự kiến của đơn đều đã được nhận |
| Xe đến cổng kho | Phương tiện có mặt tại một điểm và thời gian được ghi nhận | Hàng đã được dỡ, kiểm hoặc chấp nhận |
| Hàng được đưa xuống khu nhận | Những đơn vị vật lý đã được xuất trình tại khu vực đó | Nhân viên kho đã chấp nhận nhận giữ từng kiện |
| Kho kiểm và đối chiếu | Kết quả kiểm theo đúng mã, mức kiểm và phạm vi chứng từ | Những phần không được kiểm cũng đạt |
| Người có quyền xác nhận tiếp nhận | Kho nhận giữ đúng các kiện được chấp nhận theo quy tắc đã chốt | Mọi ngoại lệ, tiền hoặc công việc của cả chuyến đều đã đóng |
| Hàng được đưa vào vị trí lưu/chia chọn | Công việc di chuyển nội bộ đã thực hiện cho phạm vi xác định | Việc nhận giữ trước đó chỉ có hiệu lực từ lúc xếp kệ |

Doanh nghiệp phải chọn và mô tả rõ mốc nào làm chuyển nhận giữ. Trong tình huống của bài, đó là **khi người tiếp nhận có quyền xác nhận danh sách kiện đã kiểm cùng các bảo lưu**, không phải khi tài xế gửi danh sách hoặc khi xe được bảo vệ cho vào sân. Một mô hình khác có thể dùng cách xác nhận khác, nhưng không được để mốc hiệu lực thay đổi tùy người giải thích sau sự cố.

Có thể cho nhân viên rời khu nhận trước khi mọi sai lệch được giải quyết, nếu quy trình đã có cơ chế bàn giao phần đã đạt và giao chủ xử lý phần còn mở. Điều không được làm là coi việc người giao đã rời đi như bằng chứng kho nhận đủ. Khi một kiện đã thực sự được kho nhận giữ, việc còn chờ kiểm sâu cũng không làm biến mất nghĩa vụ giữ hàng của kho.

## 2. Những đối tượng phải được giữ riêng trong hồ sơ bàn giao

| Đối tượng | Vai trò tại ranh giới bàn giao | Ví dụ |
|---|---|---|
| Đơn hàng | Nhu cầu thương mại; có thể gồm phần chưa được lấy | `DH-790` gồm sáu kiện dự kiến |
| Kiện hàng | Đơn vị vật lý cần nhận diện, kiểm và xác nhận | `K-A` khác `K-B`, dù cùng vận đơn |
| Vận đơn | Phạm vi dịch vụ vận chuyển, không phải một vật thể | `VD-79A` tham chiếu A, B, C |
| Yêu cầu/lần đến lấy | Công việc lấy tại người gửi, có thể chỉ nhận một phần | `LL-79` thực nhận A đến E |
| Chuyến về kho | Hành trình phương tiện; có thể chứa nhiều yêu cầu | `CX-79` chở hàng từ nhiều điểm |
| Hồ sơ bàn giao kho | Giao dịch giữa bên giao và bên nhận cho một tập hàng | `BG-79-01`, bổ sung bằng `BG-79-02` |
| Lần giao cho người nhận | Công việc phát hàng về sau, không phải lần giao vào kho | `LG-E-02` là lần phát lại kiện E |
| Chứng từ và khoản tiền | Căn cứ có phạm vi riêng; không tự đi theo trạng thái hàng | POD, khoản thu, bảng kê nộp tiền |

Câu “nhận vận đơn VD-79B” là chưa đủ nếu vận đơn đó có ba kiện mà người giao chỉ xuất trình hai kiện. Hồ sơ phải chỉ ra nhận kiện nào, số kiện còn lại nằm ở nhánh nào và kết quả tổng được suy từ tập con đó ra sao.

Một chuyến có hai nhân viên cùng đi cũng không có nghĩa cả hai đều được xác nhận mọi vai trò. Cần phân biệt người thực giao, người ký theo ủy quyền, người kiểm đếm, người chấp nhận nhận giữ và người xử lý sai lệch. Nếu một người kiêm nhiều vai trò, vẫn ghi rõ người đó đang xác nhận điều gì.

## 3. Chuẩn bị danh sách từ hàng thực nhận, không chép nguyên kế hoạch người gửi

Trước khi xe về, bộ phận nhận cần một **ảnh chụp danh sách dự kiến bàn giao kho** có mã và phiên bản. Danh sách này nên được đối chiếu với các bằng chứng lấy hàng đã có, không mặc định bằng toàn bộ yêu cầu người gửi.

Các đầu vào cần kiểm gồm:

- Phạm vi từng lần lấy đã hoàn tất hoặc nhận một phần, cùng mã kiện thực nhận.
- Vận đơn và liên kết mã hiện hành, kể cả trường hợp nhãn đã được thay đúng quy trình.
- Kiện đã bàn giao sang xe hoặc người khác giữa hành trình; phải có bằng chứng chuyển nhận giữ riêng.
- Tình trạng ghi nhận tại nguồn: móp, băng dán bất thường, chờ kiểm hoặc bảo lưu đã được chấp nhận.
- Bao/túi/lồng được dùng, phiên đóng, danh sách thành phần và mức kiểm được thỏa thuận.
- Bộ chứng từ đi cùng, không chỉ trạng thái “có hồ sơ”; chỉ rõ chứng từ áp dụng cho kiện hay nhóm nào.
- Nhân viên, phương tiện, kho đích, khu nhận và chỉ dẫn đang có hiệu lực.

Danh sách cần phân biệt **dự kiến theo dữ liệu đang biết** với **số nhân viên tự khai đang giữ**. Nếu thiết bị chưa đồng bộ, kho có thể chưa thấy một kết quả lấy đã xảy ra. Phải mở nhánh đối chiếu nguồn và ghi mức tin cậy, không xóa kiện khỏi nhiệm vụ tìm kiếm hoặc tự nhận giữ theo phỏng đoán.

Ví dụ, người gửi dự kiến sáu kiện nhưng có bằng chứng chỉ bàn giao năm. Kho chờ năm kiện từ nhân viên; kiện thứ sáu vẫn là phần chưa lấy tại nguồn. Nếu thấy sáu dòng trong đơn và chỉ năm kiện tại kho rồi báo “kho thiếu một kiện”, mô hình đã gán sai ranh giới trách nhiệm ngay từ mẫu số.

Một thay đổi danh sách sau khi hai bên đã ký phải được thể hiện bằng phiên bản điều chỉnh hoặc hồ sơ bổ sung có căn cứ. Không sửa danh sách cũ để khiến chữ ký trước đó có vẻ bao trùm kiện mới xuất hiện.

## 4. Luồng tiếp nhận và các điểm cần dừng

```mermaid
flowchart TD
    A["Nhận danh sách dự kiến và bằng chứng lấy"] --> B["Xác nhận người giao, kho và phiên bản"]
    B --> C["Ghi xe đến và khu vực xuất trình"]
    C --> D["Đối chiếu mã kiện hoặc đơn vị gom"]
    D --> E["Kiểm số lượng và ngoại quan trong phạm vi"]
    E --> F{"Có sai lệch cần xử lý?"}
    F -->|Có| G["Khoanh từng kiện và lập hồ sơ sai lệch"]
    G --> H["Chốt bên giữ, quyền đi tiếp và chủ xử lý"]
    F -->|Không| I["Lập kết quả chấp nhận từng kiện"]
    H --> I
    I --> J["Hai bên xác nhận đúng tập hàng và bảo lưu"]
    J --> K["Kho nhận giữ phần đã chấp nhận"]
    K --> L["Bàn giao nội bộ vào vị trí hoặc khu chờ"]
    J --> M["Theo dõi phần chưa bàn giao và hồ sơ bổ sung"]
```

Sơ đồ cho phép tiếp nhận phần đã kiểm được trong khi phần thiếu còn mở. Điều kiện cho phép tách phải do dịch vụ hoặc quy trình kho quy định; không phải mọi lô đều được tách tự động. Nếu công việc yêu cầu giữ nguyên cả đơn vị gom hoặc có tranh chấp về danh tính, phạm vi được cho đi tiếp có thể hẹp hơn số hàng đang nhìn thấy.

Bước “chốt bên giữ” không phải luôn luôn chuyển cho kho. Nó có thể là kho đã nhận giữ tại khu chờ theo quyết định có thẩm quyền, hoặc người giao vẫn giữ trên xe, hoặc đang chưa xác minh được vị trí trong khi bên giữ được xác nhận gần nhất vẫn phải tham gia truy tìm. Phải ghi đúng tình trạng, không đổi thành “hàng tại kho” chỉ để thuận tiện giao việc.

Bất thường không rõ hoặc không an toàn phải chuyển người chuyên trách theo quy trình của cơ sở. Bài học không hướng dẫn tự mở, thử hoặc xử lý hàng có dấu hiệu nguy hiểm. Nội dung kiểm nhận dưới đây dùng hàng thông thường như sách và đồ gia dụng bằng nhựa.

## 5. Định nghĩa kết quả theo tập kiện và mức kiểm

Gọi:

- `S`: tập kiện người gửi dự kiến bàn giao.
- `C`: tập kiện có bằng chứng nhân viên đã thực nhận từ người gửi.
- `E`: tập kiện dự kiến chuyển vào kho trong hồ sơ đang xét, đã loại các chuyển giao hợp lệ trước đó.
- `P`: tập kiện được nhận diện và xuất trình để kho kiểm.
- `A`: tập kiện kho đã chấp nhận nhận giữ trong lần bàn giao hiện tại.

Các tập này không nhất thiết bằng nhau. Trong trường hợp không có chuyển xe, `E` có thể bằng `C`; nhưng `S` vẫn có phần chưa lấy. Kết quả cần chỉ rõ:

| Phạm vi | Ý nghĩa | Cách xử lý |
|---|---|---|
| `E` có nhưng `P` chưa thấy | Dự kiến vào kho nhưng chưa xuất trình | Mở đối chiếu vị trí, nguồn và người giữ; chưa kết luận mất |
| `P` có nhưng `E` không có | Hàng ngoài danh sách của hồ sơ này | Giữ riêng kết quả quan sát, xác minh nguồn và thẩm quyền nhận |
| `P` đã kiểm nhưng chưa thuộc `A` | Chưa đủ điều kiện chấp nhận hoặc hai bên chưa thống nhất | Chốt người giữ thực tế và điều kiện xử lý tiếp |
| Thuộc `A` và không có bảo lưu | Nhận theo phạm vi kiểm đã ghi | Cho đi tiếp khi các điều kiện công đoạn khác cũng đạt |
| Thuộc `A` và có bảo lưu | Kho nhận giữ nhưng còn bất thường hoặc hạn chế | Lưu rõ bất thường, khu vực, chủ xử lý và quyền đi tiếp |

Không cộng trực tiếp số lượt quét để tính `P` hoặc `A`. Quét A ba lần và B một lần chỉ quan sát được hai danh tính, không phải bốn kiện. Ngược lại, hai vật thể cùng mang một mã không được tự gộp thành một kiện hợp lệ: phải dừng phần nhận diện mâu thuẫn và giải quyết bằng căn cứ nguồn.

Khối lượng hỗ trợ kiểm tra hợp lý nhưng không thay thế nhận diện. Hai kiện khác nhau có thể nặng bằng nhau. Tổng cân đủ 20 kg không chứng minh đúng năm kiện của danh sách đã được bàn giao; cần cả tập mã và mức kiểm. Khi so khối lượng, phải dùng cùng cơ sở bao bì, cùng đơn vị và phép đo có phạm vi rõ.

## 6. Hồ sơ chấp nhận cần diễn đạt đủ điều gì?

Một hồ sơ có thể trình bày dưới dạng bảng hoặc biểu mẫu. Điều quan trọng không phải có thật nhiều trường mà là không bỏ mất dữ kiện để tái dựng việc chuyển giao.

| Nhóm thông tin | Nội dung cần xác định | Sai sót phải tránh |
|---|---|---|
| Danh tính giao dịch | Mã bàn giao, chuyến, kho, khu nhận, phiên bản danh sách | Dùng số xe làm mã cho mọi lần bàn giao |
| Các bên | Người thực giao, người kiểm, người chấp nhận, căn cứ quyền | Chữ ký bảo vệ bị hiểu thành xác nhận nhận đủ |
| Phạm vi hàng | Mã kiện, vận đơn, đơn vị gom và phiên thành phần nếu có | Một chữ ký cấp bao bị hiểu thành đã kiểm từng kiện con |
| Kết quả quan sát | Có mặt, không thấy, nhãn mâu thuẫn; thời điểm và vị trí quan sát | Kết luận thiếu tại kho từ danh sách đơn chưa được lấy |
| Mức kiểm | Ngoại quan, mã, số kiện hoặc nội dung được phép kiểm | “Đạt” nhưng không biết đã kiểm đến đâu |
| Tình trạng | Bất thường trước và lúc nhận, bằng chứng ảnh/chứng từ | Xóa ghi nhận lúc lấy khi thấy ảnh mới ở kho |
| Quyết định | Nhận, nhận có bảo lưu, chưa nhận, chờ xác minh | Dùng “lỗi” thay cho kết quả và hành động |
| Nhận giữ | Ai xác nhận giữ, từ mốc nào, tại vị trí nào | Cho kiện đi tiếp khi chưa ai nhận giữ |
| Thời gian | Sự việc, xác nhận và hệ thống nhận dữ liệu; múi giờ | Gán giờ tải lên thành giờ hàng thực vào kho |
| Ngoại lệ | Mã hồ sơ, câu hỏi cần làm rõ, chủ xử lý, hạn kiểm lại | Chỉ có ghi chú không người chịu trách nhiệm |
| Dấu vết | Bản gốc, phiên bản, quan hệ sửa/bổ sung và lý do | Sửa lại số nhận trên biên bản đã được ký |

Quy tắc xác nhận cần nêu rõ **ký cho tập nào**. Một chứng từ có phần “người giao khai đã giao năm kiện” và phần “kho xác nhận nhận bốn kiện” là hồ sơ có bất đồng, không phải hai cách nhập cùng một kết quả. Người dùng phải nhìn được cả hai khẳng định và câu hỏi còn mở.

Không cần thu thập dữ liệu cá nhân không phục vụ xác minh quyền và hành động. Hồ sơ ảnh, tài khoản và lịch sử cần được chia sẻ cho đúng vai trò công việc; người nhận cuối không cần nhìn danh tính hoặc thông tin liên hệ nội bộ của toàn bộ nhân viên đã xử lý kiện.

## 7. Những tình huống không được đóng bằng một trạng thái chung

### Thiếu kiện so với danh sách đưa vào kho

Trước hết xác minh mẫu số: kiện đã được lấy thật chưa, có chuyển cho xe khác chưa, có hồ sơ bổ sung chưa và nhãn có được thay hợp lệ không. Nếu chưa đủ căn cứ, dùng kết luận “chưa đối chiếu được E tại bàn giao” thay vì tự khẳng định mất hoặc kho đã nhận thiếu do lỗi của ai.

Cho phần hàng đã đạt đi tiếp chỉ khi chính sách cho phép và phần tách không phá điều kiện của nhóm hàng. Chủ truy tìm và người có quyền quyết định phần còn lại phải được ghi nhận; “cả hai bên phối hợp” chưa phải một người chịu trách nhiệm theo dõi hồ sơ.

### Kiện ngoài danh sách hoặc sai kho

Mã quét hợp lệ không chứng minh kho này phải nhận. Cần liên kết được với người giao, nguồn và nhiệm vụ. Nếu kho nhận giữ tạm theo thẩm quyền, phải có biên nhận giữ tạm và vị trí rõ; không nhập thành hàng chính thức của vận đơn bất kỳ để làm cân số.

### Ngoại quan khác với ghi nhận tại nguồn

Ảnh tại nguồn thể hiện vỏ khô, ảnh ở kho thể hiện một góc ẩm là hai quan sát ở hai thời điểm. Chúng chưa tự chứng minh nội dung hỏng hoặc nguyên nhân thuộc người giao. Ghi tình trạng thật, phạm vi quan sát và quyết định nhận có bảo lưu/chờ xử lý. Không dùng câu “đã ký nên không còn quyền ghi bất thường” để xóa bằng chứng.

### Danh sách thiếu dữ liệu hoặc mất kết nối

Nếu quy trình cho phép tiếp nhận ngoại tuyến, phải quy định cách xác minh quyền, danh tính, số kiện và căn cứ được dùng khi chưa thấy hệ thống. Việc tiếp nhận đó vẫn cần có hồ sơ; kết nối lại không được tạo lần nhận thứ hai. Khi quy trình không cho phép hoặc căn cứ mâu thuẫn, chốt cách giữ hàng và chuyển người xử lý thay vì tự bỏ cổng kiểm.

### Nhận theo bao niêm phong

Một người có thể ký nhận một bao theo mã bao và tình trạng niêm phong. Khi đó, kết quả là nhận một đơn vị gom với mức kiểm đã thỏa thuận, không tự trở thành “đã đếm đủ 20 kiện bên trong”. Danh sách thành phần có thể được dùng để dự kiến và truy vết, nhưng phải giữ riêng phần chưa kiểm.

Khi mở bao, ghi kết quả đối chiếu thành phần với đúng phiên đóng; không cộng lần nhận bao và lần kiểm kiện thành hai lần nhận cùng hàng. Nếu thiếu bên trong, hồ sơ điều tra phải nối được niêm phong, lần đóng, lần giao/nhận và lần mở. Không sửa danh sách nguồn để khớp với số đang thấy.

## 8. Quét trùng, dữ liệu sai thứ tự và sửa kết quả

Nhật ký cần tách ít nhất ba loại mốc:

1. **Thời điểm sự việc:** hàng được xuất trình, kiểm hoặc chấp nhận ngoài thực tế.
2. **Thời điểm hệ thống ghi nhận dữ liệu:** khi bản tin đến và được lưu.
3. **Thời điểm quyết định nghiệp vụ được chấp nhận:** khi kết quả qua đủ điều kiện, có thể cần xác minh sau đó.

EPCIS của GS1 là một nguồn tham khảo để phân biệt thời điểm xảy ra sự kiện với thời điểm repository ghi dữ liệu; hai mốc đó không được dùng thay nhau. Trường thời gian ghi dữ liệu của chuẩn cũng không tự mang nghĩa người quản lý đã duyệt một quyết định nhận hàng. [GS1: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent)

Một sự kiện nhận lúc 10:15 tải lên 10:50 không làm kho nhận lần nữa vào 10:50. Nhưng nếu lúc 10:20 hệ thống chưa có căn cứ đã được chấp nhận, báo cáo tại mốc đó phải thể hiện phần chưa biết. Báo cáo hồi cứu sau xác minh có thể bổ sung sự việc 10:15, đồng thời giữ dấu vết vì sao trước đó chưa kết luận được.

Cần phân biệt hai dạng trùng:

- **Cùng bản tin gửi lại:** cùng định danh nguồn và cùng nội dung; lưu dấu vết tiếp nhận nhưng không tăng số kiện hoặc lần chuyển nhận giữ.
- **Hai bản ghi khác nhau cùng tuyên bố một kết quả:** ví dụ người giao và kho mỗi bên gửi báo cáo cho cùng một bàn giao. Phải liên kết các khẳng định, không tự coi là hai lần nhận hoặc tự xóa một bên khi nội dung chưa khớp.

Cùng định danh nhưng khác nội dung là mâu thuẫn cần xác minh, không phải bản tin trùng được phép bỏ qua. Bản quét “đã dỡ” đến sau xác nhận nhận kho chỉ bổ sung lịch sử nếu hợp lệ; không kéo kiện quay lại bên giao theo quy tắc “dòng mới nhất thắng”.

Khi phát hiện nhận sai mã, không chỉ sửa ô kết quả. Phải giữ bản gốc, căn cứ sửa, người duyệt và phạm vi ảnh hưởng: người giữ hiện tại, công việc chia chọn, nhãn hiển thị, báo cáo và thông báo đã phát. Nếu kiện đã chuyển tiếp, sửa hồ sơ không tự khiến hàng trở lại cửa nhận. Hành động vật lý và hiệu chỉnh dữ liệu cần được theo dõi riêng.

## 9. Ví dụ hoàn chỉnh: kho nhận bốn kiện trước, bổ sung một kiện sau

### 9.1. Dữ kiện và chính sách của dịch vụ giả định

Người gửi S tạo đơn `DH-790` gồm sáu kiện. Các kiện là sách và đồ gia dụng bằng nhựa, không có yêu cầu xử lý hàng nguy hiểm. Nhân viên M thực hiện lần lấy `LL-79`, đi chuyến `CX-79` về kho `WH-01`.

| Kiện | Vận đơn | Khối lượng cả bì khai báo để đối chiếu | COD kế hoạch được phân bổ |
|---|---|---:|---:|
| K-A | VD-79A | 4 kg | 200.000 đồng |
| K-B | VD-79A | 3 kg | 150.000 đồng |
| K-C | VD-79A | 5 kg | 250.000 đồng |
| K-D | VD-79B | 6 kg | 100.000 đồng |
| K-E | VD-79B | 2 kg | 300.000 đồng |
| K-F | VD-79B | 7 kg | 200.000 đồng |
| **Tổng dự kiến nguồn** | Hai vận đơn | **27 kg** | **1.200.000 đồng** |

Các quy tắc đã được chấp thuận cho tình huống:

- Cho phép nhận tách theo kiện. F chưa sẵn sàng, người gửi vẫn giữ; không có bằng chứng M đã nhận F.
- Bằng chứng lấy lúc 09:00 xác nhận M nhận A đến E: **năm kiện, 20 kg**. Khối lượng là cùng cơ sở cả bì trong bài; không dùng tổng cân để thay cho tập mã.
- Danh sách bàn giao kho `DS-KHO-79-v1` gồm A đến E. F nằm trong phần chưa lấy của yêu cầu, không thuộc danh sách đưa vào kho.
- Kho chuyển nhận giữ theo kết quả từng kiện do nhân viên nhận N có quyền xác nhận. Chữ ký gắn đúng phiên bản và bảo lưu.
- Kiện có bất thường ngoại quan có thể được kho nhận giữ vào khu chờ khi người có quyền duyệt; việc đó không chứng minh nội dung đạt hoặc cho phép tự xuất tiếp.
- Tài xế được rời khu dỡ khi phần đã nhận được chốt và phần còn mở có phương án theo dõi được quản lý duyệt. Không tự đóng cả chuyến vì xe rời cửa.
- POD và COD ở giao cuối được xử lý theo từng kiện/lần giao. Phí dịch vụ được người gửi trả riêng, không nằm trong các số COD.

### 9.2. Nhật ký sự việc và căn cứ chấp nhận

Mọi mốc dưới đây ở cùng ngày D, cùng múi giờ UTC+07:00, trừ các dòng ghi D1/D2.

| Sự việc | Bằng chứng và dữ liệu | Kết quả đúng phạm vi |
|---|---|---|
| 09:00, lấy tại S | Biên nhận `BN-LAY-79` xác nhận A–E; F chưa bàn giao | M nhận giữ năm kiện/20 kg; F vẫn thuộc nguồn |
| 09:05, dữ liệu lấy được lưu | Danh sách kho v1 được lập từ A–E | Kho dự kiến năm kiện, không phải sáu |
| 10:00, xe tới WH-01 | Ghi nhận cổng, phương tiện và M | Xe đến; chưa có kết quả kho nhận giữ |
| 10:05–10:10, xuất trình tại cửa R2 | Nhận diện A, B, C, D; E chưa được xuất trình | Bốn kiện có mặt; K-E thuộc tập chờ kho nhưng chưa được đối chiếu |
| 10:12, kiểm ngoại quan D | Một góc vỏ ẩm; ảnh nguồn lúc lấy không ghi nhận ẩm | Ghi quan sát mới, chưa kết luận hàng bên trong hỏng |
| 10:15, N xác nhận `BG-79-01` | A/B/C nhận bình thường, D nhận giữ có bảo lưu; quản lý cho D vào khu Q | Kho nhận giữ bốn kiện/18 kg; D chưa được cho đi tiếp |
| 10:16, M và N ghi phần chưa khớp | Hồ sơ `XN-79-E`: E chưa xuất trình, M là bên giữ được xác nhận gần nhất; quản lý ca làm chủ theo dõi | Không ghi E đã vào kho hoặc đã mất; giao M kiểm xe với hạn báo lại 10:30 |
| 10:25, tìm thấy E trên xe | M và N đối chiếu đúng nhãn E, ghi vị trí và ảnh quan sát | Có căn cứ xác định E vẫn ở xe tại mốc này; chưa lấy việc tìm thấy thay cho nhận kho |
| 10:35, N nhận bổ sung E | `BG-79-02` tham chiếu hồ sơ trước, xác nhận đúng E/2 kg, không sửa phần đã ký | Kho nhận thêm một kiện, tổng lũy kế năm kiện/20 kg |
| 10:45, kho hoàn tất chỗ lưu của A/B/C/E | Có vị trí nội bộ; D vẫn ở Q | Bốn kiện được đưa vào luồng tiếp; D có chủ xử lý và quyền đi tiếp riêng |
| 10:50, thiết bị N kết nối lại | Cùng bản xác nhận 10:15 được gửi lại hai lần | Chỉ có một lần nhận A–D, không tăng thành tám kiện |
| 10:55, máy chủ nhận bản “dỡ A–D” phát sinh 10:10 | Bản tin đúng phạm vi, đến muộn | Bổ sung lịch sử dỡ, không lùi trạng thái đã nhận giữ |
| 11:00, đối chiếu cuối ca nhận | Hai hồ sơ `BG-79-01`/`BG-79-02` và XN-79-E khớp | Đủ bàn giao năm kiện của chuyến; F vẫn chưa lấy tại nguồn |

Việc tải lên muộn ở đây không phải mất bằng chứng tiếp nhận: biên nhận điện tử có phạm vi và quyền được lưu tại thiết bị, có thể được hai bên kiểm theo quy trình ngoại tuyến đã duyệt. Báo cáo tập trung trước khi xác minh được bản đó phải ghi mức chưa biết tương ứng, không giả định rằng mọi người đều đã nhìn thấy thông tin từ 10:15.

### 9.3. Sản phẩm đầu ra sau đối chiếu tại 11:00

| Phạm vi | Đã được xác nhận | Phần còn mở và người theo dõi |
|---|---|---|
| K-A, K-B, K-C | Kho nhận bình thường từ 10:15, đã có vị trí nội bộ | Công đoạn sau theo luồng đã được giao |
| K-D | Kho nhận giữ có bảo lưu từ 10:15, đang ở khu Q | Người phụ trách ngoại lệ của kho xét tình trạng và quyền đi tiếp |
| K-E | Trước 10:35 chưa nhận kho; kho nhận bằng hồ sơ bổ sung lúc 10:35 | Hồ sơ thiếu tại cửa nhận đóng sau khi đối chiếu đủ bằng chứng; không xóa các mốc trước |
| K-F | Người gửi chưa bàn giao, không thuộc năm kiện kho chờ | Điều phối lấy và người gửi xử lý phần chưa lấy theo yêu cầu |
| VD-79A | Ba kiện đã vào kho | Chưa có POD giao cuối hoặc COD thực thu từ việc nhận kho |
| VD-79B | D/E vào kho; F chưa lấy; D còn hạn chế | Không được hiển thị toàn vận đơn “đã nhận đủ, sẵn sàng phát” |
| CX-79 | Đã khớp năm kiện trong phạm vi bàn giao vào kho | Có thể đóng việc chuyển hàng của M theo quy tắc; việc D và yêu cầu F còn chủ riêng |

Các phép đối chiếu bắt buộc:

- Kế hoạch nguồn: **6 kiện = 5 kiện nhân viên nhận + 1 kiện chưa bàn giao**.
- Khối lượng cùng cơ sở: **27 kg = 20 kg đã lấy + 7 kg chưa lấy**.
- Bàn giao kho: **5 kiện = 4 kiện ở BG-79-01 + 1 kiện ở BG-79-02**; hai tập không giao nhau.
- Khối lượng bàn giao: **20 kg = 18 kg + 2 kg**.
- Năm kiện đã vào kho không có nghĩa năm kiện cùng đạt điều kiện đi tiếp: D vẫn nằm trong nhánh ngoại lệ.

### 9.4. Chuỗi POD và COD về sau không được suy từ biên nhận kho

Tại D1, A/B/C được giao có POD hợp lệ theo từng lần giao, tổng thực thu **600.000 đồng**. D sau xác minh được người có quyền chấp thuận hoàn; người gửi nhận hoàn tại D2, không có COD của D được thu. E giao lần đầu không thành công, lần thứ hai có POD hợp lệ và thực thu **300.000 đồng**. F chưa được lấy trong phạm vi bộ dữ liệu này.

Bảng kê nguồn ghi các khoản A 200.000, B 150.000, C 250.000, E 300.000 và một dòng B 150.000 gửi lại cùng mã khoản thu. Tổng dòng thô là **1.050.000 đồng**, nhưng không phải tiền thực thu hợp lệ:

**Thực thu = 1.050.000 − 150.000 trùng = 900.000 đồng.**

Quỹ xác nhận nhận nộp **890.000 đồng** cho các khoản hợp lệ đó, nên còn **10.000 đồng chênh lệch cần xử lý**. Không gọi 300.000 đồng COD kế hoạch của D/F là tiền nhân viên làm mất: các khoản đó chưa được thu. Không sửa kết quả D nhận giữ ở kho hay POD của các kiện đã giao để làm khớp bảng kê.

Hồ sơ hàng của M có thể đã khớp từ ngày D trong khi đối soát tiền ở các lần giao D1/D2 còn việc mở. Nhân viên lấy, người nhận kho, nhân viên giao cuối và người nhận quỹ có thể là những người khác nhau; mã chuyến lấy không đủ xác định ai đang phải nộp khoản tiền.

### 9.5. Vì sao chọn các ranh giới này?

1. **Lấy bằng chứng thực nhận làm mẫu số vào kho:** tránh gán F thành thiếu tại kho dù F chưa rời người gửi.
2. **Chấp nhận theo tập kiện và bảo lưu:** A/B/C không bị chặn chỉ vì E chưa xuất trình, nhưng quyền đi tiếp của D vẫn được giữ riêng.
3. **Bổ sung E bằng giao dịch mới:** biết được tại 10:20 E chưa được xác nhận vào kho, tại 10:25 thấy ở xe, tại 10:35 mới chuyển nhận giữ. Sửa lại phiếu cũ sẽ phá khả năng giải thích này.
4. **Giữ riêng bằng chứng hàng và tiền:** không dùng nhận đủ kho làm bằng chứng giao cuối, không dùng COD kế hoạch làm tiền đang giữ.
5. **Chỉ đóng hồ sơ sau khi kết quả và việc theo sau khớp:** việc tìm thấy E chưa đủ; còn phải có tiếp nhận, cập nhật vị trí và đối chiếu hồ sơ liên quan.

Nhánh biên độc lập: nếu lúc 10:25 không tìm thấy E, không được dùng kết quả của kịch bản bình thường để mặc định kho nhận lúc 10:35. Hồ sơ XN-79-E tiếp tục mở, quản lý ca chuyển cấp theo hạn, lưu bên giữ được xác nhận gần nhất và vị trí đang chưa biết. A–D vẫn theo quyết định nhận đã có; không sửa thành chỉ ba kiện để làm mất D đang được kho giữ.

## 10. Quy tắc và tiêu chí nghiệm thu có thể quan sát

| Mã | Dữ kiện thử | Kết quả cần đạt |
|---|---|---|
| NT-01 | Nguồn dự kiến sáu, bằng chứng lấy chỉ năm | Danh sách kho chờ đúng năm; phần chưa lấy còn hồ sơ nguồn |
| NT-02 | Xe qua cổng nhưng chưa có xác nhận kho | Chỉ ghi tới kho, không ghi nhận đủ hoặc chuyển nhận giữ |
| NT-03 | A bị quét ba lần trong cùng bàn giao | A chỉ tăng số kiện nhận một lần khi đủ điều kiện |
| NT-04 | Người giao khai năm, kho chỉ nhận bốn | Hai khẳng định được giữ; một phần chưa khớp có chủ và hạn xử lý |
| NT-05 | Kho nhận D có bảo lưu | D thuộc nhận giữ kho nhưng bị chặn công đoạn tương ứng tới khi có quyết định |
| NT-06 | E được tìm thấy trên xe | Ghi quan sát tìm thấy; chưa nhận kho nếu thiếu xác nhận tiếp nhận |
| NT-07 | E được nhận bổ sung | Thêm một hồ sơ có liên kết, không mở rộng ngầm chữ ký lần trước |
| NT-08 | Dữ liệu xác nhận 10:15 tải lên hai lần 10:50 | Một kết quả nhận, giữ dấu vết các lần gửi, không tạo hàng hoặc lần bàn giao mới |
| NT-09 | Bản dỡ 10:10 đến sau xác nhận 10:15 | Không lùi bên giữ; xử lý theo quan hệ bằng chứng và thời điểm thật |
| NT-10 | Một chữ ký chỉ xác nhận bao niêm phong | Không hiển thị đã kiểm từng kiện con nếu chưa có mức kiểm đó |
| NT-11 | Chữ ký được sửa hoặc rút vì sai phạm vi sau khi hàng chuyển tiếp | Giữ lịch sử, xét tác động và việc tìm/xác minh hàng hiện tại; không tự quay ngược hàng |
| NT-12 | Tiền COD có dòng trùng hoặc thiếu nộp | Đối chiếu khoản thu và bảng kê riêng, không đóng/đảo hồ sơ nhận kho cho khớp tiền |

Các tiêu chí trên nên được kiểm bằng bản ghi, chứng từ và trạng thái công việc, không chỉ bằng một nhãn hiển thị cuối cùng. Cần xem cả phần hàng chưa nhận và công việc còn mở; màn hình tổng có thể che mất sai lệch nếu người kiểm chỉ nhìn chữ “hoàn tất”.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chép toàn bộ số kiện trong đơn làm số kho phải nhận | Phần chưa lấy tại người gửi bị coi là kho làm thiếu | Lập tập chờ kho từ bằng chứng lấy và các chuyển nhận giữ đã xác nhận |
| Xe vào cổng hoặc dỡ xuống là tự đóng nhận giữ của người giao | Không biết ai phải tìm kiện nằm lại trên xe hoặc khu dỡ | Tách tới cổng, xuất trình, kiểm và chấp nhận; chọn rõ mốc chuyển nhận giữ |
| Ký một con số tổng mà không có danh sách phiên bản | Không biết chữ ký bao trùm kiện nào, không truy được bổ sung sau đó | Gắn xác nhận với tập mã, phiên bản, mức kiểm và bảo lưu |
| Lấy tổng lượt quét hoặc tổng cân để chứng minh nhận đủ | Quét lặp được tính thành hàng, kiện khác bị che bởi tổng kg bằng nhau | Đếm danh tính hợp lệ; dùng cân như căn cứ hỗ trợ có cùng phạm vi |
| Nhận có bảo lưu nhưng không ghi bên giữ/khu chờ/quyền đi tiếp | Hàng đã vào kho vẫn bị đẩy qua lại trách nhiệm hoặc bị xuất sớm | Chốt nhận giữ độc lập, giao chủ ngoại lệ và điều kiện giải phóng |
| Tìm được kiện rồi sửa lại phiếu cũ thành nhận đủ ngay từ đầu | Không giải thích được thiếu tại mốc trước, mất dấu nhiệm vụ truy tìm | Tạo tiếp nhận bổ sung và quan hệ với hồ sơ sai lệch, giữ mốc quan sát thật |
| Dùng bản tin tới sau để ghi đè trạng thái hoặc bỏ bản cùng mã khác nội dung | Hàng đi lùi trên tracking hoặc mâu thuẫn bị xóa như bản trùng | Phân biệt trùng thật với xung đột; xét quan hệ sự kiện và căn cứ quyết định |
| Đóng mọi nghĩa vụ ngay khi bàn giao hàng khớp | Bỏ sót hồ sơ ngoại quan, phần chưa lấy và tiền COD còn chênh | Đóng từng phạm vi; chuyển chủ rõ cho phần việc khác thay vì đóng chung chuyến |

## Bài thực hành

Các tình huống dưới đây độc lập với ví dụ DH-790; không cộng số lượng hoặc tiền giữa các bài.

### Bài 1 — Số nguồn khác số phải giao vào kho

Đơn DH-811 có bảy kiện P1–P7, mỗi kiện 2 kg. Bằng chứng tại người gửi xác nhận nhân viên H nhận P1–P5; P6/P7 chưa sẵn sàng. Không có chuyển xe. Danh sách kho được lập nhầm cả bảy kiện. Khi H tới, kho kiểm và chấp nhận P1–P4; P5 chưa xuất trình. H nói đã để P5 trên xe nhưng chưa có người cùng xác minh. Chính sách cho nhận tách và quản lý ca làm chủ hồ sơ sai lệch.

**Yêu cầu:** lập bảng ba phạm vi nguồn/lấy/kho; nêu số và khối lượng đúng của phần chờ kho, đã nhận kho và chưa đối chiếu. Chỉ ra bên giữ được xác nhận gần nhất của P5, hai việc cần làm tiếp và thông tin không được tự kết luận.

### Bài 2 — Nhận bao không phải kiểm nội dung

Nhân viên giao bao B-21, niêm phong S-21 còn nguyên theo quan sát hai bên. Danh sách đóng phiên v3 ghi tám kiện R1–R8. Lúc 09:10, N ký nhận **một bao theo mã và niêm phong**, không mở kiểm thành phần. Theo chính sách, kho nhận giữ bao từ mốc đó. Lúc 09:35, nhóm mở kiểm có quyền ghi nhận chỉ thấy R1–R7; niêm phong mở được lưu bằng chứng. Chưa có quyết định nguyên nhân hoặc bồi thường.

**Yêu cầu:** diễn đạt kết quả tại 09:10 và 09:35 mà không đếm kép. Nêu phạm vi chữ ký, bộ căn cứ cần nối để xác minh R8 và chủ công việc cần được giao. Có được sửa danh sách v3 thành bảy kiện cho khớp không? Giải thích.

### Bài 3 — Ngoại tuyến, bổ sung và COD trùng

Kho chờ T1/T2/T3, lần lượt 3/4/5 kg. Lúc 10:05, người có quyền ký nhận ngoại tuyến T1/T2, T2 có bảo lưu vỏ móp và ở khu Q. T3 còn trên xe, được hai bên thấy và nhận bổ sung lúc 10:25. Bản tin nhận 10:05 tải lên hai lần lúc 10:40; bản dỡ T1/T2 phát sinh 10:00 tới lúc 10:45. Quy trình ngoại tuyến hợp lệ và các chữ ký được xác minh lúc 10:50.

Về sau T1 có POD và khoản thu C1 là 180.000 đồng; T3 có POD và khoản thu C3 là 320.000 đồng. T2 hoàn, chưa thu. Bảng kê chứa C1, C3 và một dòng C3 gửi lại cùng mã/nội dung. Quỹ xác nhận thực nhận 490.000 đồng cho các khoản này.

**Yêu cầu:** lập bảng thời điểm nhận giữ từng kiện và hạn chế còn mở; giải thích vì sao không có bốn kiện ở lần nhận đầu. Tính số dòng tiền thô, thực thu và chênh nộp; nêu trạng thái công việc hàng và tiền phải tách riêng.

### Bài 4 — Rút căn cứ cũ sau khi hàng đã chuyển vào kho

Kho chờ U1 (6 kg) và U2 (4 kg) theo biên nhận lấy đã được xác minh. Nhân viên M bàn giao cho N; N có quyền nhận theo kiện, quy trình cho phép ngoại tuyến. Lúc 09:20, hồ sơ BG-41 ghi N nhận U1/U2; lúc 09:40 có bản ghi đưa hai mã vào vị trí nội bộ. Khi đồng bộ lúc 10:00, hồ sơ BG-41 đến hai lần cùng mã/nội dung. Lúc 10:10, kiểm soát phát hiện ảnh gắn làm căn cứ đối chiếu U2 thực ra chụp V2 của lần bàn giao khác. Chưa có căn cứ kết luận U2 đã được N kiểm đúng vào 09:20; hồ sơ sửa sai XN-41 được mở, khóa việc xuất U2. Không có giao cuối hay khoản COD thực thu.

Quy tắc đã chốt: không xóa xác nhận cũ; quản lý ca phê duyệt sửa hiệu lực và giao người xác minh hàng. Một bản ghi xếp vị trí không tự thay bằng chứng kiểm nhận. Lúc 10:15, M/N cùng kiểm đúng U1 tại A-01 và U2 tại B-01, đối chiếu mã vật lý với biên nhận lấy; U2 có vỏ ngoài bình thường trong mức kiểm này. Lúc 10:30, quản lý duyệt hồ sơ xác nhận nhận giữ hiện tại BG-41-B cho U2 dựa trên kiểm lúc 10:15, nêu hiệu lực từ 10:30; căn cứ của phần U2 trong BG-41 được đánh dấu đang bị xét lại cho mốc 09:20. Chưa có kết luận đủ để tái dựng mốc chuyển nhận giữ U2 trước 10:30. Việc cập nhật bảng điều hành và thông báo cho điều phối chưa được xác nhận hoàn tất.

**Yêu cầu:** (a) lập bảng kết quả U1/U2 tại 10:10 và 10:30, phân biệt nhận giữ vật lý, căn cứ được chấp nhận và quyền xuất; (b) liệt kê nội dung tối thiểu của hồ sơ sửa/bổ sung và cách xử lý bản gửi lại BG-41; (c) chỉ ra điều kiện đóng XN-41, phần lịch sử còn cần xác minh và ba tiêu chí nghiệm thu. Không suy ra mất kiện, lỗi cá nhân hoặc quyền bồi thường từ dữ kiện trên.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Tách ba phạm vi:** Bảng đối chiếu cần giữ đúng mẫu số:

   | Phạm vi | Kiện | Số kiện | Khối lượng |
   |---|---|---:|---:|
   | Nguồn dự kiến | P1–P7 | 7 | 14 kg |
   | H đã nhận, kho cần đối chiếu | P1–P5 | 5 | 10 kg |
   | Kho đã chấp nhận | P1–P4 | 4 | 8 kg |
   | Chưa đối chiếu tại kho | P5 | 1 | 2 kg |
   | Chưa lấy tại nguồn | P6/P7 | 2 | 4 kg |

   H là người giữ được xác nhận gần nhất của P5, không phải bằng chứng P5 chắc chắn đang trên xe. Quản lý ca giao kiểm xe có người xác nhận và đối chiếu chứng từ lấy với hạn xử lý cụ thể. Chưa được gọi P5 là đã vào kho hoặc đã mất. Chỉnh danh sách chờ kho có lý do và dấu vết, không sửa bằng chứng gốc; giữ P6/P7 ở nhánh điều phối lấy, vì chúng chưa từng được H nhận.

2. **Bài 2 — Giữ đúng mức kiểm:** Tại 09:10, kho nhận giữ một bao B-21 với niêm phong được quan sát; chưa xác nhận kiểm đủ R1–R8. Tại 09:35, có kết quả mở kiểm thấy bảy kiện và một sai lệch R8. Đây là hai mức thông tin của cùng hàng, không cộng thành chín đơn vị hàng. Nối danh sách đóng v3, căn cứ đóng/niêm phong S-21, xác nhận nhận bao và hồ sơ mở kiểm; quản lý kho giao một chủ hồ sơ cùng hạn đối chiếu người giao/nguồn. Không viết lại v3 thành bảy kiện vì sẽ xóa khẳng định cần kiểm chứng. Nhận giữ bao không tự giải quyết nguyên nhân thiếu hoặc mức bồi thường.

3. **Bài 3 — Phân biệt nhận giữ với đồng bộ và tiền:** Sau khi bằng chứng được xác minh lúc 10:50, bảng hồi cứu là:

   | Kiện | Mốc kho nhận giữ được xác minh | Khối lượng | Giới hạn cần giữ |
   |---|---|---:|---|
   | T1 | 10:05 | 3 kg | Công đoạn sau theo quyền đã được giao |
   | T2 | 10:05 | 4 kg | Vỏ móp, khu Q; không tự xuất hoặc coi nội dung đạt |
   | T3 | 10:25, hồ sơ bổ sung | 5 kg | Không mở rộng ngầm xác nhận 10:05 |

   Hai bản tải 10:40 là cùng một kết quả của hai kiện/7 kg; không thành bốn kiện/14 kg. Bản dỡ 10:00 tới sau chỉ bổ sung lịch sử, không trả nhận giữ cho người giao. Tổng lũy kế nhận ba kiện/12 kg; báo cáo tại mốc trước 10:50 phải nêu mức căn cứ đã biết, không giả định việc xác minh đã có từ đầu. Có ba dòng kê tiền: 180.000 + 320.000 + 320.000 = **820.000 đồng thô**; bỏ bản C3 trùng còn **500.000 đồng thực thu**; quỹ nhận 490.000 nên **chênh nộp thiếu 10.000 đồng**. T2 chưa thu thì không tạo tiền phải nộp từ COD kế hoạch. Việc bàn giao ba kiện có thể khớp trong khi hồ sơ ngoại quan/hoàn T2 và chênh tiền vẫn có chủ xử lý riêng.

4. **Bài 4 — Sửa căn cứ không làm hàng quay ngược:** Bảng cần tách kết luận được chứng minh khỏi vị trí đang cần kiểm:

   | Mốc | U1 | U2 | Quyền đi tiếp |
   |---|---|---|---|
   | 10:10 | Phần xác nhận 09:20 chưa có bằng chứng bị sai trong đề | Có khai nhận 09:20 và bản ghi vị trí, nhưng căn cứ kiểm U2 bị tranh chấp; chưa được coi đã chứng minh đúng mốc nhận | U2 bị khóa xuất; giao người xác minh thực tế, không đổi thành đã trả M |
   | 10:30 | Kiểm tại A-01 và căn cứ cũ không bị ảnh hưởng bởi ảnh U2 | U2 được quan sát đúng tại B-01 lúc 10:15; BG-41-B xác nhận kho nhận giữ hiện tại có hiệu lực 10:30; mốc lịch sử 09:20 vẫn cần làm rõ | Hồ sơ mới không tự gỡ khóa; người có quyền phải chốt điều kiện xuất và cập nhật các nơi sử dụng kết quả |

   Việc biết U2 thực sự ở kho tại 10:15 không cho phép bịa rằng đã kiểm đúng U2 lúc 09:20. XN-41 phải nối BG-41, ảnh sai V2, phát hiện 10:10, biên bản kiểm đúng 10:15, người tham gia/quyền, phê duyệt 10:30, BG-41-B, phạm vi U2, lý do sửa, hiệu lực và công việc cập nhật còn mở. Hai bản cùng mã/nội dung của BG-41 được liên kết một xác nhận gốc, không tạo thêm lần nhận hoặc làm căn cứ sai trở thành đúng. Không sửa ảnh V2 thành U2, không xóa bản gốc và không đụng phần U1 khi chưa có căn cứ ảnh hưởng.

   Tại 10:30 chưa đóng toàn bộ XN-41: phải giao chủ/hạn xác minh mốc lịch sử, chốt quyền xuất và có xác nhận bảng điều hành/điều phối đã được cập nhật theo quyết định. Nếu doanh nghiệp tách một hồ sơ nhận giữ hiện tại đã đủ căn cứ khỏi hồ sơ lịch sử còn mở, phải liên kết hai hồ sơ và giữ chủ xử lý, không dùng việc tách để che phần chưa rõ. Ba tiêu chí nghiệm thu: gửi lại BG-41 không tăng số kiện; xác nhận mới không đổi mốc 09:20 thành đã kiểm U2; U2 không được xuất trước quyết định gỡ hạn chế và bằng chứng chỉ dẫn đã được tiếp nhận. Không có POD/COD nên không ghi đã giao hoặc thực thu từ nhận giữ kho.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao xe tới cổng và hàng đã dỡ chưa đủ để kết luận kho nhận giữ?
2. Danh sách người gửi có sáu kiện, nhân viên chỉ nhận năm: mẫu số đối chiếu kho có tự bằng sáu không?
3. Kho nhận một kiện có bảo lưu có đồng nghĩa kiện chưa thuộc nhận giữ kho hay không?
4. Khi cùng một xác nhận ngoại tuyến được tải lên hai lần, cần giữ gì và không được tăng gì?
5. Vì sao tìm thấy kiện trên xe chưa đủ để đóng hồ sơ thiếu tại cửa nhận?
6. Có thể đóng hồ sơ hàng khi COD giao cuối vẫn thiếu nộp không? Điều gì phải giữ riêng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Cổng và dỡ hàng chỉ chứng minh hiện diện/xuất trình trong phạm vi ghi nhận. Chuyển nhận giữ cần đúng tập kiện, mức kiểm, người có quyền và xác nhận theo quy tắc, nếu không sẽ không biết ai phải theo dõi kiện chưa được nhận.
2. Không. Phải lấy tập nhân viên thực nhận và các chuyển giao đã xác minh làm căn cứ; phần chưa lấy ở nguồn có chủ xử lý riêng. Dùng sáu sẽ biến thiếu tại nguồn thành thiếu ở kho.
3. Không. Kho có thể đã nhận giữ nhưng chưa cho đi tiếp hoặc chưa xác nhận nội dung đạt. Phải ghi khu giữ, bất thường, chủ ngoại lệ và điều kiện giải phóng, thay vì đẩy trách nhiệm về người giao.
4. Giữ bản gốc cùng dấu vết gửi/nhận, liên kết hai bản vào một kết quả. Không tăng số kiện, lần nhận giữ hoặc khối lượng; cùng mã khác nội dung lại là xung đột cần xác minh.
5. Tìm thấy chỉ bổ sung vị trí và danh tính tại mốc quan sát. Còn cần quyết định và xác nhận tiếp nhận, cập nhật nơi giữ cùng hồ sơ liên quan; chưa có các việc đó thì kết quả bàn giao vẫn chưa khớp.
6. Có thể chốt phần bàn giao hàng khi đủ điều kiện của nó, nhưng không đóng chung mọi nghĩa vụ. Hồ sơ tiền phải giữ khoản thực thu, người phải nộp, quỹ thực nhận, chênh lệch, chủ và hạn xử lý; COD kế hoạch chưa thu không phải tiền thất thoát.

</details>

## Checklist nghiệm thu

- [ ] Tập kho chờ được truy về biên nhận lấy và các chuyển giao trước đó, không chép số nguồn chưa lấy.
- [ ] Mốc xe tới, xuất trình, kiểm, chấp nhận nhận giữ và lưu kho có ý nghĩa/bằng chứng tách biệt.
- [ ] Mỗi xác nhận chỉ rõ mã kiện hoặc đơn vị gom, phiên bản, mức kiểm, người có quyền và mốc hiệu lực.
- [ ] Tập đã nhận, chưa xuất trình, ngoài danh sách và chưa chấp nhận đối chiếu được, không đếm từ số lượt quét.
- [ ] Kiện nhận có bảo lưu có nơi giữ, chủ ngoại lệ, hạn kiểm lại và quyền đi tiếp được chốt riêng.
- [ ] Nhận theo bao giữ đúng mức kiểm; kết quả mở kiểm nối với đúng phiên đóng, không tính hàng hai lần.
- [ ] Hồ sơ nhận bổ sung nối hồ sơ trước và không mở rộng hồi tố phạm vi của chữ ký cũ.
- [ ] Bản tin gửi lại, bản tới muộn và bản cùng mã khác nội dung có kết quả xử lý khác nhau, có dấu vết.
- [ ] Sửa sai giữ bản gốc, căn cứ, người duyệt, hiệu lực và xác nhận cập nhật các công việc phụ thuộc.
- [ ] Điều kiện đóng bàn giao không tự đóng phần chưa lấy, ngoại quan, hoàn hay chênh COD; mỗi việc còn mở có chủ theo dõi.

## 11. Ghi nhớ khi chốt một lần bàn giao

Hãy lần theo **kiện thực tế → phạm vi kiểm → quyết định chấp nhận → mốc chuyển nhận giữ → người xử lý phần còn lại**. Danh sách dự kiến, lượt quét, xe tới kho và chữ ký không rõ phạm vi đều không đủ để bỏ qua chuỗi đó.

Một lần bàn giao tốt không nhất thiết không có sai lệch. Nó phải giúp người khác tái dựng được điều gì đã được hai bên xác nhận, điều gì còn đang tranh luận và ai phải làm gì tiếp. Chốt đúng bốn kiện trước rồi nhận bổ sung một kiện sau có giá trị vận hành hơn một dòng “đã nhận năm” không giữ được thời điểm, danh tính và bằng chứng.

## Tài liệu tham khảo

1. [GS1 Logistic Label Guideline](https://www.gs1.org/docs/tl/GS1_Logistic_Label_Guideline.pdf) — tra phần Receiver/Customer để đối chiếu thông báo gửi, nhận diện đơn vị logistics, mức kiểm theo thỏa thuận và thông báo sai lệch khi nhận. Các mã và quy tắc nội bộ trong bài là ví dụ riêng, không phải yêu cầu nguyên văn của hướng dẫn.
2. [GS1 Web Vocabulary: Accepting Organization](https://ref.gs1.org/voc/OrganizationRoleType-ACCEPTING_PARTY) — tham khảo cách phân biệt vai trò chấp nhận với vai trò đưa hàng tới, kiểm và lưu kho. Bài học chỉ dùng sự phân biệt vai trò để mô tả vận hành, không lấy thuật ngữ này làm kết luận về chuyển quyền sở hữu hoặc bồi thường trong một giao dịch cụ thể.
3. [GS1 EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent) — tra thông tin sự kiện, thời điểm, điểm ghi nhận và bối cảnh chuyển giao; hỗ trợ tách sự việc ngoài thực tế khỏi thời điểm dữ liệu được lưu. Không thay thế điều kiện chấp nhận nhận giữ do các bên thống nhất.
