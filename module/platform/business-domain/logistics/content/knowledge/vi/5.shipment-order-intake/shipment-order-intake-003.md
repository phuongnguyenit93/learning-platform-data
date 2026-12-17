# Phân biệt đơn nháp, đơn đã xác nhận và yêu cầu đã được nhận vận chuyển

> **Trọng tâm bài học:** Phân biệt việc chốt yêu cầu, chấp thuận dịch vụ và nhận giữ hàng theo đúng chủ thể, phiên bản và phạm vi kiện. **Nguyên tắc cốt lõi:** Mã vận đơn, phản hồi nhận dữ liệu và bản quét gửi lại không được thay thế bằng chứng bàn giao hoặc tự tạo kết quả giao và khoản COD thực thu.

## Mục tiêu học tập

- Phân biệt nháp, xác nhận nội dung, phản hồi dữ liệu, chấp thuận dịch vụ và nhận giữ bằng căn cứ của từng mốc.
- Lập bảng trạng thái riêng cho yêu cầu, vận đơn, từng kiện và lần giao khi chỉ nhận một phần hàng.
- Xác định phiên bản mà một phản hồi trả lời để ngăn bản tin cũ chấp thuận nhầm nội dung mới.
- Thiết kế kết quả hủy đúng phạm vi khi chứng cứ nhận hàng đến muộn hoặc thiết bị đang ngoại tuyến.
- Kiểm chứng số kiện và COD từ nhật ký, POD và bảng kê tiền mà không đếm lại bản gửi trùng.

## Bối cảnh và phạm vi

Một cửa hàng đã bấm “Xác nhận”, đã có số vận đơn và đã in nhãn cho ba kiện. Nhân viên lấy hàng mới thực nhận hai kiện, trong khi bản tin nhận hàng chưa tải lên vì mất mạng. Nếu tất cả các mốc này đều được gọi là “đã nhận đơn”, bộ phận kho, chăm sóc khách hàng và đối soát tiền sẽ hiểu khác nhau về cùng một yêu cầu.

Bài học tập trung vào các cổng tiếp nhận trong nghiệp vụ logistics: dữ liệu còn đang soạn, yêu cầu đã được người có thẩm quyền chốt, dịch vụ đã được bên vận chuyển chấp thuận và hàng đã thực sự được nhận giữ. Đây là những kết luận có căn cứ khác nhau. Các mã trạng thái, thời điểm, số tiền và quy tắc trong ví dụ là thiết kế giả định để học phân tích nghiệp vụ, không phải quy trình bắt buộc của mọi nhà vận chuyển hay kết luận về hiệu lực hợp đồng pháp lý.

## 1. Xác định ai xác nhận điều gì trước khi đặt tên trạng thái

Cụm “đơn đã xác nhận” chưa đủ để giao cho đội phát triển hoặc hướng dẫn người vận hành. Cần hỏi ít nhất năm câu:

- **Đối tượng:** đang xác nhận đơn bán hàng, yêu cầu dịch vụ logistics, vận đơn hay một kiện cụ thể?
- **Chủ thể:** khách hàng, cửa hàng, bộ phận điều phối hay bên vận chuyển thực hiện xác nhận?
- **Phạm vi:** toàn bộ yêu cầu, một phiên bản nội dung, một nhóm kiện hay một công đoạn?
- **Căn cứ:** bản thông tin hợp lệ, phản hồi chấp thuận dịch vụ hay biên bản bàn giao thực tế?
- **Hệ quả:** được phép đặt lịch, sửa địa chỉ, hủy yêu cầu, xuất kho hay chuyển trách nhiệm giữ hàng?

Có thể dùng một mẫu diễn đạt ngắn:

> Bên X xác nhận nội dung Y, phiên bản V, trong phạm vi Z, dựa trên bằng chứng B; kể từ mốc T được phép thực hiện hành động A.

Ví dụ: “Người có quyền tại cửa hàng xác nhận yêu cầu lấy ba kiện theo phiên bản 2; bộ phận điều phối được gửi yêu cầu sang nhà vận chuyển.” Câu này chưa nói nhà vận chuyển đã chấp thuận dịch vụ, càng chưa nói ba kiện đã rời kho.

Đối với một mạng cụ thể, các bước có thể được gộp về màn hình hoặc tự động xử lý. Tuy vậy, các ý nghĩa phải vẫn phân biệt được trong dữ liệu và hồ sơ đối chiếu. Không bắt buộc phải có bốn nút bấm, nhưng phải biết bằng chứng nào đang chứng minh mỗi kết luận.

## 2. Ba nhãn thường gặp và hai nghĩa của “nhận vận chuyển”

### 2.1. Đơn nháp: dữ liệu đang được chuẩn bị

Trong bài này, **đơn nháp** là yêu cầu logistics chưa được chủ thể có quyền chốt để gửi thực hiện. Có thể mới có người gửi, điểm lấy và thông tin hàng sơ bộ; địa chỉ đích hoặc COD vẫn đang được bổ sung.

Đơn nháp có một mã nội bộ để tiếp tục soạn và lưu lịch sử. Mã đó không chứng minh bên vận chuyển đã biết yêu cầu hoặc đang giữ hàng. Việc người dùng lưu nháp, tạo bản sao hoặc xem trước nhãn cũng không được tự phát sinh lần lấy hàng mới.

Các thao tác có thể cho phép ở nháp:

- Bổ sung, sửa và xóa dòng thông tin chưa được chốt theo quyền của người dùng.
- Kiểm tra sơ bộ vùng phục vụ, loại hàng và dữ liệu địa chỉ.
- Tính báo giá hoặc lịch dự kiến, nếu màn hình ghi rõ đây là thông tin tham khảo còn phụ thuộc điều kiện.
- Đánh dấu không tiếp tục soạn, thay vì tạo hồ sơ hoàn hàng khi hàng chưa được nhận.

Không được coi nháp là bằng chứng kho phải xuất hàng, nhân viên giao phải đi lấy hoặc đơn vị vận chuyển phải bồi hoàn một sự cố. Các hệ quả này cần căn cứ riêng trong quy trình đã thống nhất.

### 2.2. Đơn đã xác nhận: nội dung được chốt bởi một bên được chỉ rõ

**Đã xác nhận** trong mô hình của bài là cửa hàng hoặc khách hàng có quyền đã chốt phiên bản yêu cầu logistics để gửi thực hiện. Điều kiện kiểm tra có thể gồm:

- Điểm lấy, người bàn giao, thông tin liên lạc và khung sẵn sàng lấy hàng.
- Điểm giao, người nhận và phương thức giao được yêu cầu.
- Số kiện dự kiến, mô tả hàng, khối lượng/kích thước kê khai và điều kiện xử lý liên quan.
- Dịch vụ muốn dùng, phần hàng được phép giao riêng và các lựa chọn cần chấp thuận.
- COD, tiền tệ, căn cứ phân bổ theo phần giao và bên được nhận tiền sau đối soát.
- Tài khoản dịch vụ, phạm vi người xác nhận và phiên bản nội dung.

Chốt dữ liệu không có nghĩa mọi dữ kiện đã được kiểm thực tế. Khối lượng kê khai có thể khác kết quả cân khi nhận; số kiện dự kiến có thể khác số kiện được bàn giao. Phải giữ được nguồn và mức xác minh của từng dữ kiện.

Nếu hệ thống của một doanh nghiệp dùng “đã xác nhận” cho sự chấp thuận của nhà vận chuyển, cần ghi rõ chủ thể đó. Không lấy định nghĩa của bài để ép thay tên mọi trạng thái đang dùng. Việc cần làm là lập bảng ánh xạ để các bên cùng hiểu và tránh dùng một chữ “xác nhận” cho nhiều nghĩa không có ngữ cảnh.

### 2.3. Nhận yêu cầu dịch vụ và nhận giữ hàng là hai mốc riêng

“Yêu cầu đã được nhận vận chuyển” có thể được hiểu theo hai cách:

1. **Bên vận chuyển chấp thuận thực hiện dịch vụ:** đã kiểm những điều kiện thuộc cổng tiếp nhận và chấp thuận đúng phiên bản/phạm vi. Hàng vẫn có thể đang ở cửa hàng.
2. **Bên vận chuyển đã thực nhận hàng:** bên nhận giữ có quyền đã xác nhận số kiện và tình trạng được chấp nhận theo bằng chứng bàn giao. Đây là mốc về hàng vật lý, không chỉ về dữ liệu.

Vì vậy, trong sản phẩm phân tích nên thay cụm mơ hồ bằng nhãn cụ thể như **“Dịch vụ đã được chấp thuận”** và **“Đã nhận thực tế 2/3 kiện”**. Nếu buộc phải giữ tên giao diện cũ, phần mô tả và lịch sử phải giải thích nó tương ứng với mốc nào.

Một mốc khác dễ bị nhầm là **hệ thống đối tác đã nhận bản tin**. Phản hồi kỹ thuật chỉ cho biết dữ liệu đã đến hoặc đã được lưu theo ý nghĩa giao tiếp của đối tác. Nó không tự chứng minh dịch vụ được chấp thuận hoặc hàng đã được bàn giao. Phải đọc hợp đồng dữ liệu và kết quả nghiệp vụ đi kèm.

### 2.4. Bảng đối chiếu để dùng trong đặc tả

| Mốc cần phân biệt | Chủ thể/căn cứ giả định | Kết luận được phép | Kết luận chưa đủ căn cứ |
| --- | --- | --- | --- |
| Nháp đã được lưu | Người soạn và mã bản nháp | Có dữ liệu đang chuẩn bị | Đã có cam kết thực hiện hoặc có hàng trong mạng |
| Yêu cầu đã xác nhận | Người có quyền chốt phiên bản | Có yêu cầu được phép gửi thực hiện | Đối tác đã chấp thuận hoặc đã nhận kiện |
| Đối tác nhận dữ liệu | Phản hồi nhận bản tin đúng yêu cầu | Bản tin đã đến bước được phản hồi | Hàng đã được lấy; dịch vụ chắc chắn hợp lệ |
| Dịch vụ đã được chấp thuận | Kết quả nghiệp vụ đúng phiên bản/phạm vi | Có phương án dịch vụ được chấp thuận | Đã nhận đủ số kiện kê khai |
| Đã phân công lấy | Phân công có người/đối tác thực hiện | Có nhiệm vụ lấy đang có hiệu lực | Nhân viên đã đến hoặc đã nhận hàng |
| Đã nhận giữ từng kiện | Bằng chứng chấp nhận bàn giao hợp lệ | Bên nhận giữ xác nhận đúng kiện/phạm vi | Khách đã nhận hàng hoặc COD đã được thu |

UPS phân biệt trạng thái nhận dữ liệu tạo nhãn với mốc đã có hàng trong mạng trong tài liệu tracking của họ. Đây là một ví dụ thực tế cho việc tách hai loại bằng chứng, không phải cơ sở để suy mọi tên trạng thái UPS áp dụng được cho doanh nghiệp khác. [Nguồn: UPS, Understanding Tracking Status](https://www.ups.com/vn/en/support/tracking-support/where-is-my-package/understanding-tracking-status).

## 3. Gắn mốc tiếp nhận với đúng đối tượng logistics

### 3.1. Đơn hàng thể hiện nhu cầu; kiện thể hiện phạm vi vật lý

Một đơn thương mại có thể thực hiện từ nhiều kho, qua nhiều vận đơn. Trong từng vận đơn lại có nhiều kiện và nhiều lần giao. Do đó:

- Đơn đã xác nhận có thể vẫn còn phần hàng chưa đóng kiện.
- Một số kiện đã được nhà vận chuyển nhận không làm mọi kiện khác được coi là đã nhận.
- Vận đơn đã tạo chỉ định danh phạm vi vận chuyển; nhãn trên kiện cần được liên kết và đối chiếu, không thay thế xác nhận nhận giữ.
- Lần giao là lượt thực hiện việc giao cho người nhận; chưa được sinh giả chỉ vì tiếp nhận một bản tin đặt đơn.

Cần giữ quan hệ ít nhất từ **dòng nhu cầu → nội dung kiện → phạm vi vận đơn → lần giao và kết quả từng kiện**. Không cần biến bài toán tiếp nhận thành một mô hình dữ liệu khổng lồ, nhưng phải truy ra được phần hàng nào đang được kết luận ở từng cổng.

### 3.2. Tách số lượng dự kiến khỏi số lượng đã được chấp nhận

Với ba kiện A, B, C, một hồ sơ tiếp nhận nên thể hiện đồng thời:

| Chỉ tiêu | Giá trị minh họa | Ý nghĩa |
| --- | ---: | --- |
| Số kiện theo yêu cầu đã chốt | 3 | Phạm vi người gửi muốn thực hiện |
| Số kiện có nhãn đã phát hành | 3 | Phạm vi đã cấp nhãn; chưa phải số kiện nhận giữ |
| Số kiện thực trình tại lấy hàng | 2 | A và B được đưa ra kiểm |
| Số kiện bên nhận chấp nhận | 2 | Có bằng chứng nhận A và B theo quy tắc |
| Số kiện chưa bàn giao | 1 | C vẫn ở chủ hàng, cần theo dõi quyết định tiếp |

Nếu B có bao bì trầy và bên nhận chỉ ghi “giữ chờ kiểm” theo quy trình, B không được tự tính vào tập đã chấp nhận nhận vận chuyển. Phải tách trạng thái giữ tạm, bên đang kiểm soát vật lý và phạm vi trách nhiệm đã xác nhận. Trong ví dụ hoàn chỉnh phía sau, B được chấp nhận với ghi chú tình trạng, không phải giữ chờ kiểm.

Tổng hợp phải xuất phát từ tập mã kiện phân biệt. Hai lượt quét cùng A không được biến thành hai kiện. Một lần quét mã vận đơn cũng không tự xác nhận đủ ba kiện bên trong phạm vi vận đơn.

### 3.3. COD có vòng đời riêng

COD ở bước xác nhận là thông tin phải thu theo chính sách được chấp thuận, chưa phải tiền đã có. Khi tiếp nhận mới có thể phát hiện số tiền kê khai chưa được phân bổ rõ cho các kiện giao riêng. Phải giải quyết điều kiện này trước khi cho phép giao tách, thay vì để nhân viên giao tự chia đều tại điểm giao.

Các mốc tiền cần giữ riêng:

1. Giá trị COD theo yêu cầu/chính sách được chấp thuận.
2. Khoản phải thu của đúng phần hàng được giao theo điều kiện.
3. Khoản thực thu có bằng chứng và chủ thể thu.
4. Khoản đã nộp, được bên nhận tiền xác nhận.
5. Khoản đã chuyển cho bên hưởng theo kỳ và quy tắc đối soát.

Việc yêu cầu được chấp thuận hoặc hàng được lấy không được tự tạo khoản thực thu. Ngược lại, một khoản thiếu nộp không được xử lý bằng cách sửa lùi đơn thành nháp hay xóa POD của kiện đã giao.

## 4. Thiết kế cổng chuyển trạng thái bằng bằng chứng và quyền

Thay vì mô tả “bấm nút thì đổi trạng thái”, hãy chỉ rõ điều kiện đầu vào, người có quyền, kết quả chấp nhận và trường hợp bị chặn.

| Chuyển mốc | Điều kiện chính trong mô hình giả định | Bằng chứng phải giữ | Nếu không đạt |
| --- | --- | --- | --- |
| Nháp → xác nhận | Đủ trường bắt buộc của dịch vụ; người dùng có quyền; phiên bản còn hiện hành | Người xác nhận, thời điểm, nội dung đã chốt và kết quả kiểm | Giữ nháp hoặc chờ bổ sung, nêu chính xác dữ kiện thiếu |
| Xác nhận → gửi đối tác | Đúng đối tác/tài khoản, đúng phạm vi, chưa có yêu cầu trùng đang hiệu lực | Mã yêu cầu, phiên bản, nguồn gửi và đối tượng tham chiếu | Không tạo bản gửi nghiệp vụ mới khi chỉ đang thử lại cùng yêu cầu |
| Dữ liệu đã đến → dịch vụ chấp thuận | Có phản hồi nghiệp vụ đúng phiên bản và thẩm quyền | Phản hồi gốc, điều kiện được chấp thuận hoặc từ chối | Giữ chờ xử lý hoặc từ chối; không gọi là đã nhận hàng |
| Chấp thuận → phân công lấy | Hàng sẵn sàng và có điều phối phù hợp theo cấu hình | Mã nhiệm vụ, phạm vi kiện và người/đơn vị nhận việc | Không giả lập mốc đã lấy để giữ chỉ tiêu |
| Phân công lấy → nhận giữ | Nhận đúng mã kiện, kiểm điều kiện, ghi ngoại lệ, bên nhận có quyền chấp nhận | Bên giao/nhận, kiện, tình trạng, thời điểm và biên bản | Ghi riêng chưa trình, từ chối hoặc chờ xác minh theo từng kiện |
| Nhận giữ → tiếp tục vận chuyển | Có đầu ra được chấp nhận của công đoạn trước và nhiệm vụ tiếp | Chuỗi bàn giao và phạm vi chặng | Không xóa việc đã nhận để biểu diễn thay đổi sau nhận |

Các tiêu chí này là cổng nghiệp vụ, không phải hướng dẫn xây API. Khi triển khai qua nhiều kênh, cùng một kết luận phải có ý nghĩa nhất quán dù được nhập tại quầy, từ cửa hàng trực tuyến hay qua đối tác.

```mermaid
flowchart TD
    A["Soạn yêu cầu logistics"] --> B["Kiểm dữ kiện và quyền xác nhận"]
    B --> C["Chốt một phiên bản yêu cầu"]
    C --> D["Gửi và nhận phản hồi dữ liệu"]
    D --> E{"Dịch vụ được chấp thuận đúng phạm vi?"}
    E -->|Chưa| F["Chờ bổ sung hoặc xử lý từ chối"]
    F --> C
    E -->|Có| G["Phân công lấy theo tập kiện dự kiến"]
    G --> H["Kiểm hàng thực trình và bằng chứng bàn giao"]
    H --> I{"Kết quả từng kiện?"}
    I -->|Chấp nhận| J["Ghi nhận giữ đúng kiện và tình trạng"]
    I -->|Chưa nhận| K["Giữ phần chưa bàn giao với người xử lý"]
    J --> L["Tiếp tục vận chuyển và lần giao"]
    K --> M["Bổ sung, đổi yêu cầu hoặc hủy phần chưa nhận"]
    L --> N["Đối chiếu kết quả hàng, POD và COD riêng"]
```

Sơ đồ không hàm ý mọi bản nháp đều được chấp thuận hoặc mọi trường hợp chưa nhận đều bị từ chối vĩnh viễn. Mỗi nhánh cần lý do, đối tượng phụ trách và điều kiện chuyển tiếp có thể kiểm chứng.

## 5. Phiên bản, sửa đổi và hủy ở mỗi giai đoạn

### 5.1. Xác nhận phải gắn với nội dung đã chốt

Giả sử cửa hàng xác nhận phiên bản 1 với địa chỉ X và COD 600.000 đồng; sau đó sửa địa chỉ thành Y và COD 700.000 đồng. Nếu phản hồi cũ của đối tác trở về muộn, không được dùng nó để chấp thuận ngầm phiên bản 2.

Hồ sơ cần trả lời được:

- Phiên bản nào đã được người gửi xác nhận?
- Phiên bản nào đã gửi và được đối tác trả lời?
- Những trường nào thay đổi làm phải kiểm lại vùng, dịch vụ, phân công lấy hoặc khoản COD?
- Phần hàng nào đã có hành động thực tế theo bản cũ?
- Quyết định tiếp theo giữ hiệu lực bản nào và ai chịu trách nhiệm xử lý chỗ chưa khớp?

Không nhất thiết mọi sửa lỗi chính tả đều phải mở một yêu cầu mới. Nhưng mọi thay đổi ảnh hưởng đến hành động, nghĩa vụ hoặc cách nghiệm thu phải có quy tắc hiệu lực rõ. Phản hồi không chỉ nối vào mã đơn chung mà còn phải xác định được phạm vi nội dung nó đang trả lời.

### 5.2. Hủy trước nhận khác với đổi chỉ dẫn sau nhận

| Tình huống | Cách mô tả nghiệp vụ phù hợp | Điều cần tránh |
| --- | --- | --- |
| Nháp không tiếp tục | Ngừng soạn theo quyền; giữ lịch sử cần thiết | Tạo đơn hoàn cho hàng chưa ra khỏi kho |
| Đã xác nhận nhưng chưa gửi | Rút yêu cầu trước gửi nếu chưa có xử lý khác | Xóa mọi dấu vết người đã chốt nội dung |
| Đã gửi nhưng kết quả chưa rõ | Yêu cầu rút/hủy, chờ phản hồi hoặc kiểm chồng lấn | Báo hủy thành công chỉ vì màn hình chưa thấy mốc lấy |
| Dịch vụ chấp thuận, chưa nhận kiện | Hủy phạm vi chưa nhận khi đủ điều kiện, thu hồi phân công và nhãn theo quy tắc | Giữ nhiệm vụ lấy còn hiệu lực để nhân viên vẫn đến nhận |
| Đã nhận A, chưa nhận B | Tách phạm vi: A cần chỉ dẫn sau nhận; B có thể hủy trước nhận nếu được chấp thuận | Đặt cả vận đơn về nháp hoặc coi A chưa từng được bàn giao |
| A đã giao có POD và thu tiền | Mở nghiệp vụ xử lý sau giao nếu phù hợp; giữ POD và tiền gốc | “Hủy đơn” để xóa khoản thu hoặc biến giao thành chưa giao |

Hủy yêu cầu không phải chứng cứ hàng đã quay về. Khi đã có nhận giữ, quy trình có thể cần chặn xuất, đổi tuyến, giữ chờ quyết định hoặc chuyển hoàn theo thẩm quyền. Mỗi hành động mới phải gắn với nơi đang giữ kiện và bằng chứng thực hiện, không chỉ sửa một nhãn trên đầu đơn.

### 5.3. Cùng một lệnh hủy có thể có kết quả khác nhau theo kiện

Một yêu cầu hủy hai kiện không nhất thiết trả một kết quả nhị phân cho toàn bộ. Có thể B đã được nhận, C chưa nhận. Đầu ra phù hợp là:

- B: không thể hủy trước nhận; yêu cầu chỉ dẫn sau nhận, nêu nơi đang giữ và người xử lý.
- C: hủy phần chưa nhận đã được chấp thuận; không còn được đưa vào phạm vi lấy hiện hành.
- Vận đơn: phạm vi dự kiến và phạm vi thực nhận được giữ trong lịch sử; trạng thái tổng giải thích được kết quả hỗn hợp.

Nếu chứng cứ chưa đủ, phản hồi “đang xác minh kết quả hủy” tốt hơn một xác nhận hủy không có căn cứ. Tuy nhiên, phải có thời hạn và chủ thể xử lý để “chờ xác minh” không thành chỗ treo vô hạn.

## 6. Quét trùng, phản hồi sai thứ tự và thiết bị mất mạng

### 6.1. Phân biệt gửi lại bản tin với tạo yêu cầu nghiệp vụ mới

Khi không nhận được phản hồi, cửa hàng có thể gửi lại cùng yêu cầu. Cần có căn cứ để xác định đó là thử lại cùng một lần xác nhận, không tự tạo thêm vận đơn, lịch lấy hoặc khoản COD.

Các thuộc tính phải đọc được từ hồ sơ gồm mã yêu cầu nguồn, bên gửi, tài khoản, phiên bản nội dung và liên kết với kết quả trước đó. Mã đơn riêng của một cửa hàng không nên được coi là duy nhất trên toàn mạng nếu chưa có quy tắc như vậy. Hai khách khác nhau có thể cùng dùng tham chiếu “1001”.

Không chỉ dựa vào việc nội dung hai bản tin giống nhau. Hai đơn hợp lệ có thể chứa cùng hàng, địa chỉ và số tiền; ngược lại, cùng mã gửi lại với nội dung khác có thể là xung đột, không phải lệnh cập nhật được phép. Cần một kết quả xử lý có lý do và dấu vết.

### 6.2. Không lấy bản tin đến sau cùng làm sự thật mới nhất

Có thể xảy ra chuỗi sau:

1. Yêu cầu phiên bản 2 được đối tác chấp thuận.
2. Phản hồi “đã nhận dữ liệu phiên bản 1” đến muộn.
3. Nhân viên lấy A và B khi ngoại tuyến.
4. Yêu cầu hủy B và C đến máy chủ trước bản tin đã nhận A và B.
5. Bản tin nhận hàng được gửi hai lần khi có mạng lại.

Nếu áp dụng theo thứ tự máy chủ nhận, hệ thống có thể lùi dịch vụ về bản cũ, hủy một kiện đã nhận hoặc đếm nhận hàng hai lần. Cách phân tích đúng cần phân biệt:

| Mốc | Câu hỏi |
| --- | --- |
| Thời điểm sự việc | Bàn giao hoặc chấp thuận thực tế diễn ra lúc nào theo bằng chứng? |
| Thời điểm hệ thống nhận dữ liệu | Tại thời điểm ra quyết định, hệ thống đã biết đến thông tin nào? |
| Thời điểm kết luận được xác minh | Bằng chứng được người/quy trình có quyền chấp nhận khi nào? |
| Phiên bản và quan hệ | Sự kiện trả lời yêu cầu nào, thay thế điều gì hay chỉ bổ sung lịch sử? |

Không được tin thời gian trên thiết bị một cách vô điều kiện. Cần xác minh theo quyền thao tác, hồ sơ nhiệm vụ, bằng chứng hai bên và quy tắc giải quyết xung đột. Khi chưa đủ, giữ kết luận “chưa rõ đã nhận hay chưa” trong phạm vi liên quan và giao người xử lý.

GS1 EPCIS là một nguồn tham khảo về mô tả sự kiện gắn với đối tượng, thời gian và bối cảnh nghiệp vụ. Sự phân biệt thời điểm sự kiện với thời điểm được ghi vào kho dữ liệu giúp phân tích dữ liệu đến muộn; chuẩn này không tự quyết định chính sách hủy hay COD của doanh nghiệp. [Nguồn: GS1 EPCIS Standard 2.0.0](https://ref.gs1.org/standards/epcis/2.0.0/).

### 6.3. Dữ liệu ngoại tuyến không được làm chuyển nhận giữ giả

Nếu thiết bị mới lưu “đã kiểm nhãn” nhưng chưa có xác nhận nhận giữ, không được đổi thành đã nhận hàng khi đồng bộ. Ngược lại, nếu có biên bản nhận giữ hợp lệ được xác minh đến muộn, phải cập nhật kết luận với dấu vết đúng, không bắt người dùng ghi một lần nhận mới để sửa màn hình.

Phản hồi cho người dùng nên tách:

- “Đã ghi nhận yêu cầu hủy, đang kiểm tra bàn giao” với “hủy thành công”.
- “Có bằng chứng nhận A và B, đã xác minh” với “đối tác đã nhận bản tin”.
- “Chưa có dữ liệu về C” với “C chắc chắn chưa từng được nhận”, nếu còn nguồn ngoại tuyến chưa đối chiếu.

Trong một bộ dữ liệu đã đối chiếu đầy đủ, có thể kết luận C chưa được nhận. Không dùng câu khẳng định đó sớm hơn bằng chứng cho phép.

## 7. Ví dụ hoàn chỉnh: ba kiện trên nhãn, hai kiện được nhận và một phần hủy

### 7.1. Dữ kiện cùng chính sách đã chốt

Cửa hàng `CH-41` tạo yêu cầu logistics `YC-4103`, tham chiếu đơn thương mại `DH-4103`. Người có quyền xác nhận phiên bản 2 lúc 08:20 ngày D1. Một vận đơn `VD-41` được cấp cho phạm vi dự kiến gồm ba kiện:

| Kiện | Phần hàng quy ước | COD phân bổ đã được chấp thuận |
| --- | --- | ---: |
| `K-A` | Nhóm hàng A | 300.000 đồng |
| `K-B` | Nhóm hàng B | 500.000 đồng |
| `K-C` | Nhóm hàng C | 200.000 đồng |
| **Tổng** | Ba kiện giao độc lập | **1.000.000 đồng** |

Các quy tắc giả định của dịch vụ:

- Cửa hàng có quyền xác nhận yêu cầu; bên vận chuyển có quyền chấp thuận dịch vụ và xác nhận nhận giữ.
- Cho phép lấy và giao từng kiện; COD thu theo phần được giao, không chia lại khoản của C cho A hoặc B.
- Trước nhận giữ có thể đề nghị hủy từng kiện. Kết quả hủy cần kiểm tra nhiệm vụ và bằng chứng bàn giao, không tự thành công ngay khi gửi.
- Sau nhận giữ, thay đổi chỉ dẫn cần quy trình được đơn vị vận chuyển chấp thuận; yêu cầu hủy trước nhận không xóa mốc đã nhận.
- Nhân viên lấy hàng được phép chấp nhận B với ghi chú xước bao bì do hai bên xác nhận; đây không phải tình trạng giữ tạm chờ kiểm.
- Phí vận chuyển trả riêng, không nằm trong COD. Không có khoản khấu trừ tự động trong bảng kê tiền của tình huống.
- Các mốc đều trong cùng múi giờ của mạng minh họa. D1, D2, D3 là ngày tình huống, không gắn với một lịch nghỉ thực tế.

### 7.2. Nhật ký và quyết định được phép

| Mốc | Dữ kiện/bằng chứng | Kết luận đúng phạm vi | Điều chưa được suy ra |
| --- | --- | --- | --- |
| D1 08:00 | Lưu nháp ban đầu | Có yêu cầu đang soạn | Có lịch lấy hoặc đã nhận tiền |
| D1 08:20 | Cửa hàng xác nhận phiên bản 2 | Phiên bản 2 được phép gửi thực hiện | Đối tác đã chấp thuận |
| D1 08:25 | Phản hồi đối tác nhận dữ liệu | Bản tin phiên bản 2 đã được tiếp nhận theo phản hồi | Đã lấy ba kiện |
| D1 08:35 | Bên vận chuyển chấp thuận dịch vụ, cấp `VD-41` | Phạm vi ba kiện có dịch vụ được chấp thuận | Ba kiện đã rời kho |
| D1 08:40 | Tạo nhiệm vụ lấy `LH-41` | Có người được phân công lấy | Nhân viên đã nhận hàng |
| D1 09:15, gửi lên 10:05 | Biên bản `BG-41`: nhận `K-A`, `K-B`; C chưa được trình, B có ghi chú tình trạng. Thiết bị mất mạng | Sau xác minh, A và B được nhận giữ từ mốc trong biên bản | C cũng được nhận; đã có lần giao cho người nhận |
| D1 09:30, nhận 09:31 | Cửa hàng đề nghị hủy B và C | Mở hồ sơ hủy theo từng kiện, chờ đối chiếu ngoại tuyến | B và C đã hủy thành công |
| D1 10:06 | Gửi lại đúng sự kiện nhận A/B trong `BG-41` | Lưu dấu vết thử lại, không tăng số kiện nhận | Có thêm hai kiện hoặc một lần lấy mới |
| D1 10:10 | Điều phối xác minh biên bản cùng bên giao/nhận và đối chiếu yêu cầu hủy | B đã nhận trước, không hủy trước nhận; điều phối có quyền chốt tiếp tục chỉ dẫn giao gốc. C chưa nhận, chấp thuận hủy C | Được xóa lịch sử B hoặc đánh dấu C đã hoàn |
| D1 10:12 | Phản hồi cũ chỉ xác nhận nhận dữ liệu phiên bản 1 đến muộn | Lưu liên kết bản cũ, không thay thế quyết định cho phiên bản 2 | Dịch vụ quay về chờ nhận dữ liệu |
| D2 15:00 | `LG-A-01` có POD hợp lệ của A, thu 300.000 đồng | A đã giao; thực thu 300.000 | Toàn đơn đã giao hoặc đã thu 1.000.000 |
| D2 16:00 | `LG-B-01`: người nhận vắng; B vẫn do mạng vận chuyển giữ | Lần giao B thất bại; chưa thu 500.000 | B đã hủy trước nhận hoặc đã hoàn |
| D3 10:00 | `LG-B-02` có POD của B, thu 500.000 đồng | B đã giao; tổng thực thu A+B là 800.000 | C cũng được giao hoặc thu tiền |
| D3 theo kỳ nộp | Bảng kê `BK-41`: số tiền được quỹ xác nhận thực nhận là 790.000 đồng | Chênh lệch thiếu nộp 10.000 cần xử lý | 200.000 của C là tiền thất thoát |

Tại 09:31 D1, hệ thống chưa có đủ dữ liệu để quyết định B đã nhận hay chưa. Có thể hiển thị “B: hủy đang đối chiếu bàn giao”, đồng thời giữ câu hỏi vận hành cho điều phối. Sau 10:10, có kết luận có căn cứ và liên kết với biên bản đã xác minh. Không sửa báo cáo tại 09:31 để làm như hệ thống đã biết thông tin từ đầu; nếu có báo cáo hồi cứu, cần ghi rõ nó dùng chứng cứ bổ sung sau mốc đó.

### 7.3. Sản phẩm đầu ra: bảng kết quả và phạm vi còn mở

Sau các mốc trên, hồ sơ phải cho phép lập bảng:

| Phạm vi | Tiếp nhận | Kết quả dịch vụ/hàng | COD và phần việc còn mở |
| --- | --- | --- | --- |
| `YC-4103`, phiên bản 2 | Đã xác nhận và được chấp thuận dịch vụ | Hai kiện đã thực hiện giao; phần C hủy trước nhận | Không tự đồng nhất hoàn tất hàng với đóng đối soát |
| `K-A` | Nhận theo `BG-41` | Đã giao theo `LG-A-01` và POD A | Thực thu 300.000 đồng |
| `K-B` | Nhận theo `BG-41`, giữ ghi chú xước | `LG-B-01` thất bại, `LG-B-02` thành công | Thực thu 500.000 đồng; không tăng thành hai khoản vì có hai lần giao |
| `K-C` | Chưa được nhận; hủy phần chưa nhận đã được chấp thuận | Không nằm trong luồng vận chuyển thực tế; không tạo hoàn | 200.000 đồng kế hoạch chưa từng thu, không tạo khoản thiếu nộp |
| `VD-41` | Có ba kiện dự kiến, hai kiện thực nhận | Giao đủ phần đã nhận; phạm vi C được kết thúc bằng kết quả hủy riêng | Theo dõi đối soát tiền thực thu 800.000 đồng |
| `BK-41` | Quỹ nhận 790.000 đồng | Không thay đổi kết quả hàng | Thiếu nộp 10.000, giao đúng người xử lý và giữ lịch sử bổ sung |

Một trạng thái tổng có thể là “phần đã nhận đã giao; một kiện hủy trước nhận; COD còn chênh lệch”. Nếu màn hình chỉ cho một nhãn ngắn, phải có số đếm và chi tiết để không che mất một trong ba kết luận này. Không buộc ba chiều dữ liệu hàng, yêu cầu và tiền cùng dùng một danh sách trạng thái.

### 7.4. Vì sao chọn cách thiết kế này?

1. **Giữ phiên bản được trả lời:** phản hồi cũ của phiên bản 1 không được dùng cho phiên bản 2. Khi truy tìm vì sao nhiệm vụ lấy được tạo, có đúng nội dung và phản hồi chấp thuận tương ứng.
2. **Nhận giữ theo từng kiện:** tổng dự kiến là ba nhưng biên bản chỉ nhận hai. Phần C không vô tình đi vào chỉ tiêu đã nhận, không bị mở hồ sơ tìm hàng trong mạng khi vẫn ở chủ hàng.
3. **Hủy có điều kiện và có kết quả từng phần:** sự chậm dữ liệu không tạo quyền xóa việc nhận B. C được giải phóng khỏi nhiệm vụ đang hiệu lực sau khi hủy được chấp thuận, tránh bị lấy nhầm về sau.
4. **Dòng tiền tách khỏi kế hoạch và giao hàng:** 800.000 đã thu so với 790.000 thực nộp tạo chênh lệch 10.000. Phần 200.000 chưa thu của C vẫn được giải thích mà không biến thành nghĩa vụ nộp tiền giả.

Nhánh biên cần thêm: nếu sau đó một đối tác gửi chứng cứ cho thấy C đã bị nhận nhầm dù quyết định hủy trước đó đã có hiệu lực, không được đơn giản kích hoạt lại C như yêu cầu mới. Phải mở ngoại lệ nhận hàng ngoài phạm vi, xác minh nơi đang giữ, thẩm quyền xử lý và bằng chứng; chấp thuận hủy, hành động nhận nhầm và hướng xử lý mới đều được giữ riêng. Không kết luận ngay ai phải bồi thường hoặc tạo nghĩa vụ COD chỉ từ sự kiện nhận nhầm này.

## 8. Bộ quy tắc nghiệm thu cho tiếp nhận đơn

Bộ quy tắc sau dùng chính dữ kiện của mô hình, có thể chuyển thành kịch bản kiểm thử và đối chiếu vận hành:

| Mã | Dữ kiện đầu vào | Kết quả cần quan sát |
| --- | --- | --- |
| NT-01 | Lưu nháp chưa có đủ dữ liệu dịch vụ | Giữ nháp; không tạo nhiệm vụ lấy hay khoản thực thu |
| NT-02 | Người không có quyền bấm xác nhận | Chặn xác nhận, giữ nội dung và ghi rõ lý do |
| NT-03 | Phiên bản 2 được người gửi xác nhận | Lưu đúng phiên bản, chủ thể và thời điểm; chưa đánh dấu đã nhận kiện |
| NT-04 | Đối tác chỉ phản hồi nhận dữ liệu | Hiển thị đúng mốc dữ liệu; không suy dịch vụ chấp thuận hoặc hàng vào mạng |
| NT-05 | Gửi lại cùng yêu cầu đã được xử lý | Trả/ghi nhận kết quả gắn với lần xử lý có căn cứ; không tạo thêm yêu cầu nghiệp vụ |
| NT-06 | Phản hồi nghiệp vụ bản 1 đến sau bản 2 | Không lùi bản hiện hành; giữ phản hồi cùng phiên bản nó trả lời |
| NT-07 | Nhận A và B theo biên bản, C chưa trình | Tập đã nhận có đúng A/B, số đếm là hai; C còn phạm vi riêng |
| NT-08 | Bản tin nhận A/B tải lên hai lần | Một kết quả nhận cho mỗi kiện; có dấu vết bản gửi lại |
| NT-09 | Hủy B/C đến trước dữ liệu nhận ngoại tuyến | Chờ xác minh; không tự kết luận chưa nhận chỉ vì thiếu dữ liệu tại máy chủ |
| NT-10 | Xác minh B đã nhận, C chưa nhận | Kết quả hủy khác nhau theo phạm vi; không xóa `BG-41` và không mở hoàn cho C |
| NT-11 | A có POD, B còn giao lại | Tổng hợp giao một phần; không đóng cả đơn/vận đơn theo A |
| NT-12 | Thực thu 800.000, quỹ nhận 790.000, C chưa từng thu | Chênh lệch 10.000; kết quả giao giữ nguyên, phần C không thành thiếu nộp |

Bằng chứng nghiệm thu phải đọc được từ hồ sơ, không chỉ là màu của một nút. Một màn hình báo “thành công” nhưng thiếu phiên bản, chủ thể hoặc phạm vi cần thiết chưa đủ chứng minh quy tắc nghiệp vụ đã được thực hiện đúng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng một trạng thái “đã xác nhận” cho cửa hàng lẫn nhà vận chuyển | Kho xuất khi đối tác chưa chấp thuận, hoặc chăm sóc khách báo hàng đã lấy | Ghi chủ thể/mốc cụ thể; tách xác nhận yêu cầu, chấp thuận dịch vụ và nhận giữ |
| Có mã vận đơn là coi đã nhận hàng | Ba nhãn trở thành ba kiện giả trong mạng; khó xác định thiếu ở khâu nào | Dùng mã để định danh, dùng biên bản nhận đúng phạm vi để xác nhận hàng |
| Đếm số lượt quét thay vì mã kiện đã chấp nhận | Quét lại A làm tổng nhận tăng từ hai lên ba | Đối chiếu tập kiện và kết quả chấp nhận, giữ quét trùng chỉ như dấu vết |
| Phản hồi nhận bản tin được coi là chấp thuận mọi nội dung | Yêu cầu bị từ chối nghiệp vụ vẫn được lập lịch lấy | Ánh xạ riêng phản hồi kỹ thuật với kết quả nghiệp vụ theo đúng hợp đồng dữ liệu |
| Sửa trực tiếp bản đã xác nhận mà không giữ nội dung cũ | Không biết đối tác chấp thuận địa chỉ/COD nào, không giải thích được nhiệm vụ đã chạy | Lưu phiên bản hoặc dấu vết thay đổi có hiệu lực và phản hồi tương ứng |
| Cho hủy thành công ngay khi chưa thấy mốc nhận | Thiết bị ngoại tuyến vẫn đang giữ hàng trong khi đơn đã biến mất | Kiểm nguồn còn chờ và phạm vi bàn giao, có trạng thái chờ đối chiếu với người xử lý |
| Đặt toàn vận đơn về nháp khi một kiện chưa được nhận | Mất chuỗi nhận giữ và nghĩa vụ đối với các kiện đã vào mạng | Hủy/điều chỉnh đúng phần chưa nhận, xử lý phần đã nhận bằng chỉ dẫn sau nhận |
| Coi toàn bộ COD kế hoạch là tiền đã thu khi tạo đơn | Phần hàng hủy tạo thiếu nộp giả; nhân viên bị yêu cầu nộp tiền chưa nhận | Giữ kế hoạch, phải thu theo phần giao, thực thu và thực nộp tách biệt |

## Bài thực hành

Các tình huống dưới đây độc lập với ví dụ `YC-4103`. Không cộng tiền, kiện hoặc số lần giao giữa các bài.

### Bài 1. Có nhãn nhưng chưa có hàng

Một cửa hàng lưu yêu cầu `YC-71` gồm hai kiện. Người quản lý cửa hàng xác nhận phiên bản 1. Đối tác phản hồi “đã nhận dữ liệu”, sau đó cấp hai nhãn và báo “đang kiểm vùng phục vụ”. Chưa có lịch lấy, chưa có biên bản bàn giao. Nhân viên hỗ trợ muốn báo với khách: “Đơn vị vận chuyển đã nhận hai kiện và sẽ giao theo lịch.”

Yêu cầu:

1. Lập bảng các mốc đã có căn cứ, chủ thể xác nhận và những mốc chưa được chứng minh.
2. Viết lại thông báo sao cho không hứa lịch chưa được chấp thuận.
3. Nêu hai điều kiện đầu vào cần có trước khi chuyển sang mốc nhận giữ hàng.

<details>
<summary>Đáp án gợi ý Bài thực hành 1</summary>

1. **Bài 1:** đã có xác nhận nội bộ và phản hồi dữ liệu; hai nhãn chỉ là định danh được cấp. Kết quả kiểm vùng/dịch vụ còn mở. Thông báo có thể ghi: “Yêu cầu đã được cửa hàng xác nhận và gửi sang đối tác; đối tác đang kiểm tra điều kiện phục vụ. Chưa có xác nhận đã lấy hàng hoặc lịch giao được chấp thuận.” Trước nhận giữ cần có hàng được trình đúng phạm vi và xác nhận chấp nhận bàn giao hợp lệ từ bên có quyền, cùng các kiểm tra điều kiện dịch vụ áp dụng.

| Mốc | Chủ thể/căn cứ hiện có | Giới hạn kết luận |
| --- | --- | --- |
| Chốt phiên bản 1 | Quản lý cửa hàng | Yêu cầu đã được cửa hàng xác nhận |
| Nhận dữ liệu | Phản hồi của đối tác | Chưa có chấp thuận dịch vụ; đang kiểm vùng |
| Cấp hai nhãn | Đối tác cấp định danh | Chưa có bằng chứng nhận hai kiện |
| Lấy/giao hàng | Chưa có lịch hoặc biên bản | Không hứa lịch và không ghi đã lấy |

</details>

### Bài 2. Một yêu cầu hủy, hai kết quả khác nhau

Yêu cầu `YC-72` có `K-X` và `K-Y`, đã được chấp thuận dịch vụ. Lúc 10:00, nhân viên lấy hàng nhận X theo biên bản hai bên; Y chưa được cửa hàng đưa ra. Dữ liệu nhận X được lưu ngoại tuyến. Cửa hàng gửi hủy cả X/Y lúc 10:10; hệ thống nhận lệnh hủy lúc 10:11. Biên bản nhận X đến lúc 10:30 và được xác minh hợp lệ lúc 10:35. Giả định chính sách cho phép hủy Y trước nhận, nhưng X phải có chỉ dẫn sau nhận; chưa có chỉ dẫn đó.

Yêu cầu:

1. Xác định câu trả lời được phép tại 10:11 và sau 10:35, tách theo từng kiện.
2. Lập bảng bên đang giữ và phần việc còn mở.
3. Nêu ba hành động hệ thống không được tự làm để “đồng bộ trạng thái”.

<details>
<summary>Đáp án gợi ý Bài thực hành 2</summary>

2. **Bài 2:** tại 10:11, kết quả hủy đang kiểm tra bàn giao, không tự khẳng định X chưa nhận. Sau 10:35, X đã nhận theo mốc trong biên bản, việc hủy trước nhận không được chấp thuận; bên vận chuyển còn giữ X và chờ chỉ dẫn được duyệt. Y chưa nhận, có thể chốt hủy theo chính sách và thu hồi phạm vi nhiệm vụ tương ứng. Không xóa biên bản X, không coi X đã hoàn về chủ hàng và không chuyển toàn yêu cầu thành nháp. Báo cáo theo mốc 10:11 cần giữ giới hạn dữ liệu đã biết, còn hồ sơ hồi cứu sử dụng chứng cứ bổ sung phải nói rõ điều đó.

| Mốc chốt | K-X | K-Y | Người/công việc tiếp theo |
| --- | --- | --- | --- |
| 10:11 | Chưa đủ dữ liệu để kết luận hủy trước nhận; không khẳng định chưa có hàng | Phần hủy cũng đang kiểm tra bàn giao | Điều phối đối chiếu nhân viên/cửa hàng và nguồn ngoại tuyến |
| Sau 10:35 | Đã nhận từ 10:00 theo biên bản được xác minh; bên vận chuyển giữ; chờ chỉ dẫn sau nhận được duyệt | Chưa nhận; chốt hủy theo chính sách, hàng vẫn ở cửa hàng | Điều phối thu hồi phạm vi lấy Y; người có quyền xử lý chỉ dẫn cho X |

</details>

### Bài 3. Từ phạm vi tiếp nhận đến khoản thiếu nộp

Đơn `DH-73` có ba kiện độc lập M, N, P với COD đã phân bổ lần lượt 250.000, 350.000 và 400.000 đồng. Dịch vụ cho phép nhận/giao theo kiện, phí vận chuyển ngoài COD. M và N được nhận thực tế; P bị hủy trước nhận có kết quả chấp thuận. M giao thành công trong một lần; N giao không thành công một lần rồi giao thành công ở lần tiếp theo. Mỗi kết quả giao thành công có POD và khoản thu đúng số phân bổ. Thiết bị gửi lại sự kiện giao M một lần với cùng định danh. Quỹ xác nhận thực nộp M+N là 580.000 đồng, không có khấu trừ đã được chấp thuận.

Yêu cầu:

1. Lập bảng số kiện dự kiến, số kiện nhận, số kiện giao, số kiện hủy trước nhận và số lần giao thực tế.
2. Tính COD kế hoạch ban đầu, COD thực thu và chênh lệch thiếu nộp.
3. Viết kết luận tổng cho đơn, giải thích vì sao 400.000 đồng của P không phải khoản tiền đang thiếu ở người thu.

<details>
<summary>Đáp án gợi ý Bài thực hành 3</summary>

3. **Bài 3:** dự kiến ba kiện, nhận hai, giao hai, hủy trước nhận một. Có ba lần giao thực tế: một của M và hai của N; bản gửi lại không tạo lần giao thứ tư. COD kế hoạch ban đầu là 1.000.000 đồng; thực thu M+N là 600.000 đồng; thiếu nộp là 600.000 − 580.000 = **20.000 đồng**. P chưa từng phát sinh thực thu nên 400.000 đồng không nằm trong nghĩa vụ nộp tiền của người thu ở dữ kiện này. Kết quả tổng cần giữ đồng thời phần M/N đã giao, P đã hủy trước nhận và chênh lệch tiền 20.000 còn mở; không sửa lùi kết quả giao để làm số tiền khớp.

| Chỉ tiêu | Kết quả |
| --- | ---: |
| Kiện dự kiến / thực nhận / đã giao / hủy trước nhận | 3 / 2 / 2 / 1 |
| Lần giao thực tế M / N / tổng | 1 / 2 / 3 |
| COD kế hoạch ban đầu | 1.000.000 đồng |
| COD thực thu được xác nhận | 600.000 đồng |
| Tiền quỹ thực nhận | 580.000 đồng |
| Chênh thiếu nộp | 20.000 đồng |

</details>

### Bài 4. Phiên bản được xác nhận chưa phải phiên bản được chấp thuận

Yêu cầu **YC-74** gồm R và S, dự kiến giao riêng. Phiên bản 1 được cửa hàng xác nhận và bên vận chuyển chấp thuận lúc 08:30, COD của R/S lần lượt 400.000/200.000 đồng. Lúc 08:35 cửa hàng xác nhận phiên bản 2, chỉ tăng COD R thành 450.000; lúc 08:36 đối tác mới phản hồi nhận dữ liệu phiên bản 2. Nhân viên nhận nhiệm vụ lấy theo phiên bản 1 lúc 08:40.

Lúc 08:45 nhân viên thực nhận R theo biên bản ghi rõ phiên bản 1; S chưa được trình. Thiết bị lưu ngoại tuyến. Lúc 09:00 đối tác từ chối thay đổi phiên bản 2 vì chưa hoàn tất phê duyệt, không rút chấp thuận phiên bản 1. Biên bản R đến hệ thống lúc 09:10 và được xác minh lúc 09:15. Chưa có lần giao, POD hoặc khoản thu nào. Chính sách giả định quy định chỉ dẫn COD mới phải được bên vận chuyển chấp thuận; sau nhận giữ phải xử lý thay đổi theo quy trình sau nhận, không sửa ngầm biên bản.

Yêu cầu:

1. Lập bảng tại 09:05 và 09:20, tách nội dung cửa hàng đã xác nhận, phiên bản dịch vụ được chấp thuận, phạm vi nhận giữ và phần chờ xử lý.
2. Chỉ ra COD được chấp thuận cho R và COD thực thu tại 09:20; giải thích khoản tăng 50.000 có phải thiếu nộp không.
3. Viết ba tiêu chí nghiệm thu về phản hồi phiên bản 2, bản nhận R gửi lại và thay đổi COD sau nhận.

<details>
<summary>Đáp án gợi ý Bài thực hành 4</summary>

4. **Bài 4 — Hai lớp phiên bản và nhận giữ:** phiên bản cửa hàng xác nhận gần nhất không tự trở thành phiên bản dịch vụ có hiệu lực. Từ chối sửa đổi phiên bản 2 không xóa chấp thuận phiên bản 1 hay việc thực nhận R.

| Mốc | Cửa hàng đã xác nhận | Dịch vụ được chấp thuận | Nhận giữ và phần còn mở |
| --- | --- | --- | --- |
| 09:05 | Phiên bản 2 với R 450.000 | Phiên bản 1: R 400.000, S 200.000; thay đổi bị từ chối | Máy chủ chưa có biên bản R; không suy chưa nhận; điều phối phải đối chiếu nhiệm vụ và nguồn ngoại tuyến. S cũng chưa được kết luận nhận chỉ từ nhãn |
| 09:20 | Giữ lịch sử xác nhận phiên bản 2 và kết quả từ chối | Phiên bản 1 vẫn là căn cứ được chấp thuận | Đã xác minh nhận R từ 08:45; S chưa trình; R có yêu cầu thay đổi sau nhận cần người có quyền xử lý |

COD được chấp thuận cho R là **400.000 đồng**, COD thực thu là **0 đồng** vì chưa giao/thu. Khoản tăng 50.000 chỉ là nội dung sửa đổi chưa được chấp thuận, không phải tiền đã thu hoặc thiếu nộp. Không mặc định thu 450.000 hoặc yêu cầu nhân viên nộp 400.000 lúc mới nhận hàng.

Ba tiêu chí nghiệm thu:

- Khi nhận phản hồi dữ liệu hoặc từ chối phiên bản 2, hồ sơ vẫn gắn đúng phiên bản và giữ chấp thuận phiên bản 1; không đổi R thành nháp hay ghi đã lấy S.
- Khi biên bản R được gửi lại cùng định danh, chỉ có một kết quả nhận R từ bằng chứng 08:45; số kiện nhận vẫn là một và COD thực thu vẫn bằng 0.
- Khi có đề nghị tăng COD sau nhận, giữ biên bản và căn cứ cũ; chỉ áp dụng chỉ dẫn mới sau kết quả chấp thuận đúng quyền/phạm vi, lưu hiệu lực và thông báo cho bên đang giữ R.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao cấp nhãn và số vận đơn chưa đủ để kết luận bên vận chuyển đã nhận hàng?
2. Hai bên cùng dùng nhãn “đã xác nhận” thì một đặc tả cần bổ sung những thông tin nào để hết mơ hồ?
3. Phản hồi chấp thuận phiên bản 1 có thể tự áp dụng cho phiên bản 2 chỉ vì cùng mã yêu cầu không? Vì sao?
4. Một kiện đã nhận, một kiện chưa nhận: tại sao không nên đưa toàn vận đơn về nháp khi có lệnh hủy?
5. Bản tin nhận hàng đến sau lệnh hủy thì phải ưu tiên thời điểm máy chủ nhận hay đối chiếu điều gì?
6. Phân biệt COD kế hoạch, thực thu và thiếu nộp giúp ngăn sai sót nào khi hủy phần chưa nhận?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Nhãn xác định đối tượng/phạm vi và có thể được cấp khi mới có dữ liệu; nhận giữ cần hàng thực tế, bên nhận có quyền cùng bằng chứng chấp nhận đúng kiện. Dùng nhãn thay biên bản sẽ tạo hàng giả trong mạng.
2. Cần đối tượng, chủ thể, phiên bản, phạm vi, căn cứ và hệ quả được phép. Chốt nội dung bởi cửa hàng và chấp thuận dịch vụ bởi nhà vận chuyển là hai kết luận khác nhau, dù giao diện dùng chung chữ.
3. Không. Phản hồi phải nối vào nội dung/phạm vi nó trả lời; thay đổi địa chỉ, COD hay dịch vụ có thể làm điều kiện tiếp nhận thay đổi. Gán vào bản mới sẽ tạo chấp thuận không có căn cứ.
4. Vì làm mất kết quả nhận giữ và nghĩa vụ của kiện đã vào mạng. Phần chưa nhận có thể hủy đúng điều kiện; phần đã nhận phải có chỉ dẫn sau nhận và tiếp tục biết ai đang giữ.
5. Phải đối chiếu thời điểm sự việc, bằng chứng, quyền, phiên bản và mốc xác minh. Thứ tự máy chủ nhận không chứng minh thứ tự bàn giao; thiết bị ngoại tuyến có thể báo một việc đã xảy ra trước lệnh hủy.
6. Hủy phần chưa nhận loại khoản chưa thu khỏi nghĩa vụ nộp, không tạo thiếu nộp giả. Thiếu nộp phải đối chiếu khoản thực thu với tiền bên nhận quỹ xác nhận trong cùng phạm vi/kỳ; không xóa POD để cân sổ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nhãn trạng thái nêu được đối tượng và bên đã xác nhận, không dùng chung “đã nhận đơn” cho dữ liệu và hàng.
- [ ] Yêu cầu được xác nhận lưu người có quyền, thời điểm và đúng phiên bản nội dung.
- [ ] Phản hồi nhận dữ liệu không tự kích hoạt chấp thuận dịch vụ, nhận giữ hoặc thực thu COD.
- [ ] Phản hồi nghiệp vụ cũ được gắn đúng phiên bản, không thay bản hiện hành chỉ vì đến muộn.
- [ ] Số kiện nhận được tính từ tập mã có bằng chứng chấp nhận, không từ số nhãn hay lượt quét.
- [ ] Hồ sơ nhận một phần giữ rõ phần chưa trình, bị từ chối hoặc giữ tạm và người phải xử lý.
- [ ] Lệnh hủy khi còn nguồn ngoại tuyến được đối chiếu trước khi chốt; hủy có kết quả từng kiện.
- [ ] Phần hủy trước nhận được thu hồi khỏi nhiệm vụ lấy có hiệu lực; phần đã nhận không bị xóa lịch sử.
- [ ] Bản gửi lại không tạo thêm yêu cầu nghiệp vụ, lần lấy, lần giao hoặc khoản thu.
- [ ] Bảng kết quả tách COD kế hoạch, thực thu và thực nộp, có đầu mối cho mọi chênh lệch còn mở.

## 9. Ghi nhớ khi bàn giao đặc tả

Một tên trạng thái có ích khi người kho, điều phối, bên vận chuyển và đối soát cùng hiểu nó xác nhận điều gì. Với tiếp nhận đơn, luôn chỉ ra **ai chốt nội dung**, **bên nào chấp thuận dịch vụ**, **kiện nào đã được nhận giữ** và **phần nào vẫn đang chờ căn cứ**. Các mốc có thể được tự động hóa, nhưng không được đánh tráo ý nghĩa.

Khi có trùng, sai thứ tự hoặc mất mạng, hãy quay về phiên bản yêu cầu, bằng chứng bàn giao và phạm vi từng kiện. Khi có COD, đi tiếp từ khoản kế hoạch đến thực thu và thực nộp thay vì gắn mọi thứ vào nhãn “đã nhận đơn”. Đây là cách giữ được cả vận hành thực tế lẫn khả năng giải thích lịch sử mà không mở rộng bài toán sang kiến thức BA nền tảng hoặc coi trạng thái hệ thống là kết luận pháp lý.

## Tài liệu tham khảo

- [UPS: Understanding Tracking Status](https://www.ups.com/vn/en/support/tracking-support/where-is-my-package/understanding-tracking-status): đối chiếu mốc tạo nhãn/nhận dữ liệu với mốc nhà vận chuyển đã có hàng trong mạng. Chỉ sử dụng cách giải thích của UPS cho phạm vi được tài liệu mô tả, không coi tên trạng thái là chuẩn dùng chung.
- [DHL: Shipment Tracking Unified API Status Codes](https://support-developer.dhl.com/support/solutions/articles/47001197243-what-are-the-different-status-codes-available-in-the-dhl-shipment-tracking-unified-api-): tham khảo sự phân biệt trước khi có hàng với quá trình vận chuyển; tài liệu cũng lưu ý dữ liệu đến từ các hệ thống nền khác nhau. Không dùng danh sách mã API để thay cho điều kiện chấp thuận dịch vụ hay chứng từ nhận hàng của doanh nghiệp.
- [GS1: EPCIS Standard 2.0.0](https://ref.gs1.org/standards/epcis/2.0.0/): tra cứu cách mô tả sự kiện, đối tượng và các mốc thời gian khi xây hồ sơ dữ liệu đến muộn. Các trạng thái nháp/xác nhận, chính sách hủy và phép tính COD trong bài là mô hình học tập riêng, không được trích như quy tắc của EPCIS.
