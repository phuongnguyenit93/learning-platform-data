# Kiểm tra ngoại quan và ghi nhận bất thường trước khi nhận trách nhiệm

> Ngoại quan là điều có thể quan sát trên đúng kiện tại một mốc bàn giao, không phải lời bảo đảm rằng hàng bên trong nguyên vẹn. Trước khi chấp nhận nhận giữ, phải nối được mã kiện, phạm vi kiểm, dấu hiệu đã thấy, quyết định có thẩm quyền và bên đang giữ; một lần quét hoặc chữ ký chung không thay thế được chuỗi căn cứ đó.

## Mục tiêu học tập

- Phân biệt quan sát ngoại quan, quyết định nhận theo chính sách và xác nhận nhận giữ trên cùng một kiện.
- Lập hồ sơ bất thường liên kết đúng mã kiện, phạm vi kiểm, ảnh gốc, thời điểm và người có thẩm quyền.
- Thiết kế kết quả nhận từng phần, kiểm lại sau đóng lại và bước xử lý cho phần chưa đủ căn cứ.
- Kiểm chứng tác động của bản tin trùng, dữ liệu đến muộn và sửa liên kết chứng cứ mà không viết lại lịch sử.
- Đối chiếu riêng kết quả lấy, giao cuối và tiền COD để không dùng một kết luận thay cho những nghĩa vụ khác.

Tại điểm lấy hàng, câu “thùng hơi móp nhưng vẫn đi được” có thể che giấu nhiều câu hỏi chưa được giải quyết. Móp ở đâu, đã nhìn thấy trước hay sau khi đưa lên xe, ai đồng ý nhận theo điều kiện nào và hình ảnh thuộc kiện nào? Nếu ba kiện được kiểm cùng lúc nhưng chỉ hai kiện được chấp nhận, vận đơn không thể tự chuyển thành đã nhận đủ vì một người ký ở cuối bảng kê.

Bài học tập trung vào phân tích nghiệp vụ kiểm ngoại quan tại điểm lấy và bàn giao vào mạng vận chuyển. Toàn bộ mã, số tiền, mốc giờ và chính sách trong tình huống là giả định cho học tập. Đây không phải quy trình kiểm định chất lượng, hướng dẫn xử lý hàng nguy hiểm, kết luận pháp lý về thời điểm chuyển rủi ro hay công thức bồi thường của một hãng cụ thể. Khi gặp hàng chưa rõ hoặc có dấu hiệu không an toàn, người thực hiện dừng luồng thường và chuyển người chuyên trách theo quy trình đã được phê duyệt, không tự mở, thử hay xử lý.

## 1. Ngoại quan chứng minh điều gì và không chứng minh điều gì?

**Kiểm ngoại quan** là quan sát phần nhìn thấy của kiện trong phạm vi công việc được phép: nhận diện, vỏ ngoài, vùng đóng kín, nhãn, dấu niêm phong nếu có và dấu hiệu bất thường ở thời điểm kiểm. Đầu ra là một mô tả có căn cứ cùng quyết định tiếp theo, không phải nhãn “hàng tốt” không có giới hạn.

| Điều được ghi nhận | Ví dụ mô tả đủ rõ | Kết luận không được tự suy ra |
| --- | --- | --- |
| Nhận diện kiện | Mã `K-74B` trên nhãn khớp danh sách dự kiến `BK-74-v1`; dấu riêng của người gửi được đối chiếu | Nội dung thực tế giống toàn bộ dòng hàng khai báo |
| Tình trạng vỏ ngoài | Góc dưới phải nhìn từ mặt có nhãn bị lõm; ảnh `ANH-B-02` cho thấy vị trí | Hàng bên trong chắc chắn bị hỏng hoặc chắc chắn không bị hỏng |
| Vùng đóng kín | Băng dán đường giữa mặt trên có hai lớp khác màu; chưa có lịch sử đóng lại được xác nhận | Có hành vi tráo hàng hay người gửi gian dối |
| Dấu niêm phong theo cấu hình | Mã quan sát được `NP-74C-02` khác mã `NP-74C-01` trong bản kê | Niêm phong mới hợp lệ hoặc hàng bị mất; cần xác minh |
| Nhãn và khả năng đọc | Nhãn đủ liên kết với kiện nhưng một góc bong; ảnh chụp trước chỉnh nhãn | Nhãn in lại tạo ra một kiện mới hoặc làm mọi dữ liệu cũ mất hiệu lực |
| Dấu vết hiện tại | Chưa thấy bất thường ở các mặt quan sát được trong điều kiện kiểm đã ghi | Toàn bộ sáu mặt đã được kiểm nếu mặt đáy chưa được nhìn thấy |

Cách diễn đạt “không ghi nhận bất thường trong phạm vi kiểm” khác với “không có bất thường”. Câu thứ nhất giữ được giới hạn bằng chứng. Nếu mặt đáy bị che trong lúc kiện còn trên pallet của người gửi, hồ sơ phải cho biết phần đó chưa được quan sát, thay vì tích sẵn một ô “đạt toàn bộ”. Công đoạn tiếp theo có thể yêu cầu kiểm thêm theo chính sách, nhưng không được tự hoàn thiện bằng chứng hồi tố.

Từ vựng GS1 CBV phân biệt hoạt động xem xét đối tượng như `inspecting` với bước nhận tại địa điểm như `receiving`. Đây là tham khảo để tránh nhập quan sát và tiếp nhận thành một kết luận; việc mã hóa theo GS1 không tự quyết định trách nhiệm giữ hàng hay quyền nhận của doanh nghiệp. [GS1 CBV: inspecting](https://ref.gs1.org/cbv/BizStep-inspecting).

## 2. Tách đối tượng và các mốc để không nhận nhầm phạm vi

Trước khi thiết kế màn hình kiểm hay phiếu bàn giao, cần đặt đúng các đối tượng:

- **Đơn hàng:** yêu cầu thương mại hoặc yêu cầu dịch vụ có các phần hàng cần thực hiện. Một đơn có thể có nhiều kiện, nhiều lần lấy và nhiều vận đơn.
- **Kiện hàng:** đơn vị vật lý được nhận diện để kiểm, nhận giữ và vận chuyển. Ngoại quan tại điểm lấy chủ yếu gắn với từng kiện hoặc đúng cấp đơn vị gom được kiểm.
- **Vận đơn:** phạm vi dịch vụ và thông tin vận chuyển. Quét mã vận đơn không chứng minh mọi kiện tham chiếu trên đó đã được nhìn thấy hoặc nhận giữ.
- **Lần đến lấy:** lượt công việc tại một điểm lấy với phạm vi được giao. Một lượt có thể kiểm nhiều kiện nhưng chỉ nhận một phần.
- **Lần giao:** lượt thực hiện giao đến bên nhận sau đó. Kết quả kiểm khi lấy không thay thế POD của lần giao, và POD không xóa hồ sơ ngoại quan nguồn.

Cùng một kiện có thể có nhiều **lần quan sát**. Quan sát lúc người gửi xuất trình, kiểm lại sau khi người gửi đóng lại và kiểm tiếp ở kho đích là ba hồ sơ khác nhau. Không ghi đè ảnh lần đầu bằng ảnh đẹp hơn sau chỉnh sửa, vì người xem cần biết tình trạng nào đã được thấy ở mỗi mốc.

| Mốc vận hành | Câu hỏi phải trả lời | Căn cứ điển hình trong mô hình giả định |
| --- | --- | --- |
| Dự kiến lấy | Khách đề nghị giao những kiện nào? | Danh sách mã, phần hàng và phiên bản yêu cầu |
| Xuất trình để kiểm | Kiện đã có mặt ở đâu, ai đang giữ? | Ghi nhận tại điểm, mã đối chiếu và người xuất trình |
| Quan sát | Đã kiểm phần nào và thấy gì? | Hồ sơ kiểm, ảnh, mốc phát sinh, người thực hiện |
| Quyết định nhận | Ai cho phép nhận, nhận theo điều kiện nào? | Quyết định theo từng kiện, lý do và quyền duyệt |
| Bàn giao thực tế | Bên nào xác nhận nhận giữ đúng kiện? | Bảng kê đã xác nhận, thời điểm, phạm vi và bảo lưu |
| Kết thúc lượt lấy | Những phần nào đã nhận, chưa nhận hoặc cần lần lấy khác? | Đối chiếu tập kiện thực nhận với tập dự kiến |

Các mốc trên không luôn là sáu thao tác bấm riêng. Một nghiệp vụ có thể ghi nhiều mốc trong cùng lần xác nhận, nhưng dữ liệu vẫn phải phân biệt được ý nghĩa. Ngược lại, **chỉ tạo bản kiểm đạt** không được tự sinh xác nhận đã đưa kiện lên xe.

Trong bài này, “bên giữ được xác nhận” là người/tổ chức đã được hồ sơ vận hành chấp nhận đang nhận giữ kiện. Nó không tự đồng nghĩa chủ sở hữu hàng, bên phải bồi thường hay bên có lỗi gây ra dấu vết. Các vấn đề đó có căn cứ và thẩm quyền riêng. Nếu người lấy đã cầm giữ thực tế nhưng thủ tục quyết định còn thiếu, hệ thống phải phản ánh sự việc và ngoại lệ, không dùng ô “chưa nhận dịch vụ” để che khuất nơi kiện thực tế đang nằm.

## 3. Tổ chức phép kiểm trước khi chốt nhận giữ

Một phép kiểm hữu ích cần được cấu hình theo loại hàng thông thường, cấu trúc bao gói và dịch vụ cụ thể. Không lấy một danh sách chung làm điều kiện nhận cho mọi nhóm hàng. Người phân tích phải chốt với vận hành **ai được kiểm, kiểm đến đâu, thiếu bước nào thì dừng và ai có thể quyết định ngoại lệ**.

### 3.1. Nhận diện và phạm vi quan sát

Bắt đầu từ nhiệm vụ lấy đang có hiệu lực và phần hàng được xuất trình. Đối chiếu mã kiện với danh sách theo vận đơn, không đếm số lần thiết bị phát tiếng quét. Hai vật thể cùng mang một mã là xung đột định danh cần giải quyết; hai ảnh cùng mã cũng chưa chứng minh có hai kiện.

Ghi mức kiểm rõ ràng: chỉ quan sát các mặt nhìn thấy, kiểm ngoại quan đủ các mặt theo quy trình, đối chiếu dấu đóng/niêm phong, hay kiểm phần bên trong bằng một nghiệp vụ có thẩm quyền riêng. Bài này không xem mở kiện là bước mặc định. Khi không được phép mở, ghi giới hạn đó và đánh giá theo cấu hình dịch vụ; không tích “nội dung đủ” để bỏ qua giới hạn.

### 3.2. Vỏ ngoài, vùng đóng và nhãn

Mô tả điều quan sát được bằng vị trí và trạng thái, không chỉ mã lý do. Một hồ sơ “rách bao bì” quá rộng để đối chiếu giữa hai lần bàn giao; “vết rách ở mặt trái của thùng khi nhìn từ mặt nhãn, chưa thấy lộ nội dung từ góc quan sát, ảnh ANH-03” giúp người sau hiểu phạm vi hơn. Các chi tiết kích thước nếu được đo thì ghi phương pháp và đơn vị; không tự bịa con số để làm mô tả có vẻ chính xác.

Các nhóm kiểm thường cần phân biệt trong mô hình:

| Nhóm quan sát | Dữ liệu tối thiểu cần làm rõ | Quyết định không được tự động hóa từ một dấu hiệu |
| --- | --- | --- |
| Biến dạng vỏ | Mã kiện, mặt/góc, trạng thái nhìn thấy, thời điểm và ảnh liên kết | Cứ móp là từ chối; hoặc cứ móp nhẹ là được nhận |
| Rách/hở vùng đóng | Vị trí, có quan sát được nội dung hay không, giới hạn phép kiểm | Khẳng định đủ hàng; tự dán kín rồi xóa dấu vết |
| Dấu ẩm/vết bẩn không rõ nguồn | Điều đã thấy, phạm vi, người quyết định an toàn và nhận gửi | Tự xác định chất, mở thử hoặc xử lý như hàng thường khi chưa rõ |
| Mã niêm phong | Mã dự kiến, mã quan sát, nguồn đối chiếu và lịch sử thay hợp lệ nếu có | Coi mọi mã khác là đã bị tráo; hoặc chấp nhận vì có một dấu niêm phong bất kỳ |
| Nhãn/mã đọc | Khớp đối tượng, tình trạng gắn nhãn, liên kết với phần hàng | Nhận một vật thể chưa phân giải được mã chỉ vì vận đơn đã có |
| Bao gói đã thay đổi | Lần đóng trước/sau, người thực hiện, căn cứ xác nhận lại danh tính kiện | Ảnh sau đóng lại chứng minh tình trạng của kiện tại lần kiểm trước |

“Bất thường” không phải luôn là một lỗi đã được xác nhận. Nó có thể là chênh lệch cần làm rõ, chẳng hạn thùng cũ có dấu móp nhưng quy trình nhận hàng đã cho phép đúng phạm vi đó. Cần giữ riêng **mô tả quan sát**, **kết quả đối chiếu điều kiện** và **quyết định nhận** để tránh biến mã lý do thành phán quyết.

### 3.3. Kết quả phải dẫn đến một hành động có chủ thể

Bốn đầu ra có thể dùng trong dịch vụ giả định:

1. **Đủ điều kiện để thực hiện bàn giao:** phép kiểm trong phạm vi yêu cầu đã đạt, nhưng còn phải có xác nhận nhận giữ thực tế.
2. **Chờ xác minh hoặc khắc phục:** chưa được cho vào luồng thường; hồ sơ nêu rõ người giữ hiện tại, việc cần làm, người quyết định và mốc xử lý theo thỏa thuận.
3. **Được nhận kèm ghi nhận bất thường:** chỉ khi chính sách cho phép và người có quyền chấp thuận; bảo lưu phải gắn đúng dấu hiệu/kiện, không phải câu miễn mọi trách nhiệm.
4. **Không nhận trong lần này:** nêu lý do, phần hàng và ai tiếp tục giữ. Nếu hãng đã cầm giữ tạm, cần có bàn giao trả thực tế để kết thúc việc giữ tạm, không chỉ bấm từ chối.

Không dùng “đã báo khách” như trạng thái cuối. Báo cho người không có quyền, chưa được chấp thuận hoặc không xác định được phần hàng thì chưa tạo ra quyết định có hiệu lực.

## 4. Hồ sơ bất thường phải nối được với sự việc

Một bộ hồ sơ đủ để tra soát không nhất thiết có nhiều ảnh nhất. Nó cần làm rõ được **đúng kiện, đúng mốc, đúng điều quan sát và đúng quyết định**. Quy tắc chụp/giữ ảnh cụ thể thuộc chính sách có hiệu lực, điều kiện dịch vụ và quyền riêng tư; không đưa thông tin cá nhân không cần thiết vào ảnh hoặc công bố toàn bộ hồ sơ ra ngoài phạm vi được phép.

| Nhóm trường | Ví dụ giá trị | Mục đích và giới hạn |
| --- | --- | --- |
| Định danh hồ sơ | `KNG-74B-01` | Phân biệt một lần quan sát với lần khác của cùng kiện |
| Đối tượng/phạm vi | `K-74B`, `VD-74`, lần đến `LL-74-01` | Không gắn kết luận của B sang A/C/D |
| Sự việc gốc | Kiểm ngoại quan trước bàn giao tại `KHO-S` | Cho biết công đoạn, không chỉ một tên trạng thái |
| Thời điểm xảy ra | D0 08:22, múi giờ đã thống nhất | Đối chiếu vị trí quan sát trong chuỗi bàn giao |
| Thời điểm tiếp nhận | D0 09:10 | Cho biết vì sao dữ liệu chưa xuất hiện ở mốc báo cáo trước đó |
| Người/thiết bị | Nhân viên lấy `NV-L`, thiết bị `TB-07` | Giữ nguồn và thẩm quyền, không coi tài khoản dùng chung là đủ truy trách nhiệm cá nhân |
| Mức kiểm | Ngoại quan các mặt theo quy trình; không mở kiện | Không suy đủ số món hoặc chất lượng bên trong |
| Điều quan sát | Góc lõm tại mặt nhãn, vùng đóng còn kín trong phạm vi nhìn thấy | Mô tả thực chất, tách khỏi kết luận nguyên nhân |
| Tệp chứng cứ | `ANH-B-01`, `ANH-B-02`, bản gốc và liên kết hồ sơ | Không dùng cùng ảnh làm chứng cứ cho hai kiện mà không giải thích phạm vi |
| Phản hồi các bên | Người gửi xác nhận đã thấy mô tả; giám sát duyệt nhận có ghi nhận | Xác nhận đã đọc khác với chấp thuận quyết định; phải tách vai trò |
| Kết quả và bước tới | Cho nhận B theo cấu hình `CS-NHAN-v2`; chờ ký nhận thực tế | Không tự đóng luôn trách nhiệm giao cuối hay tiền |

Ảnh cận nhãn giúp nối tệp với đối tượng; ảnh toàn cảnh và ảnh vùng bất thường giúp thấy bối cảnh. Nếu chụp riêng mà không có liên kết đủ tin cậy, một ảnh nhãn của A và ảnh góc móp của B có thể bị ghép nhầm thành hồ sơ A. Cần thiết kế trình tự, định danh phiên kiểm và điều kiện nghiệm thu theo thực tế, không chỉ bắt buộc tải ba tệp bất kỳ.

Trong quy trình yêu cầu bồi thường của UPS Việt Nam, tài liệu hỗ trợ có thể bao gồm ảnh mặt ngoài, nhãn và cách đóng gói, cùng thông tin bổ sung tùy hồ sơ. Nguồn này cho thấy giá trị của chứng cứ có bối cảnh, **không phải quy định số ảnh bắt buộc cho mọi lượt lấy** trong bài. [UPS Việt Nam: Supporting Documents for Claims](https://www.ups.com/vn/en/support/file-a-claim/supporting-documents).

Khi mất mạng, giữ được định danh hồ sơ và bản gốc tại nguồn theo cơ chế đã phê duyệt. Mốc nhận trên máy chủ không thay mốc đã quan sát ngoài hiện trường. Nếu không thể tạo đủ bằng chứng cho quyết định nhận, không tự coi mất mạng là quyền bỏ bước; giữ đúng công việc chờ và quyền xử lý ngoại tuyến đã được cho phép.

## 5. Từ quan sát đến quyết định và bàn giao

Một luồng nghiệp vụ cần có đường xử lý cho trường hợp thiếu căn cứ, không chỉ đường “đạt”. Sơ đồ dưới mô tả dịch vụ giả định của bài, không phải sơ đồ bắt buộc của tiêu chuẩn ngành.

```mermaid
flowchart TD
    A["Kiện được xuất trình tại đúng điểm lấy"] --> B["Đối chiếu mã và phạm vi nhiệm vụ"]
    B --> C["Kiểm ngoại quan trong quyền được giao"]
    C --> D["Ghi quan sát và chứng cứ đúng kiện"]
    D --> E{"Đủ căn cứ theo điều kiện nhận?"}
    E -->|Có| F["Cho phép thực hiện bàn giao"]
    E -->|Chưa| G["Giữ phần hàng chờ, giao người xác minh"]
    G --> H["Khắc phục hoặc bổ sung căn cứ có kiểm soát"]
    H --> I["Kiểm lại và giữ hồ sơ trước sau"]
    I --> E
    E -->|Không được nhận| J["Xác nhận từ chối và bên tiếp tục giữ"]
    F --> K["Hai bên chốt tập kiện thực bàn giao"]
    K --> L["Xác nhận nhận giữ và bảo lưu đúng phạm vi"]
    L --> M["Đối chiếu phần chưa nhận và bước tiếp theo"]
```

| Điều kiện tại lượt kiểm | Quyết định trong mô hình giả định | Trạng thái không được ghi |
| --- | --- | --- |
| Mã khớp, đủ phạm vi kiểm, không ghi nhận bất thường theo điều kiện xét | Cho thực hiện bàn giao, sau đó nhận giữ khi có xác nhận | Đã nhận giữ ngay lúc quét mã |
| Có dấu vết cho phép xem xét nhận có ghi nhận; giám sát đã duyệt đúng kiện | Lưu quyết định, bảo lưu, rồi xác nhận bàn giao theo thực tế | Mọi hàng bên trong đều nguyên vẹn; mọi trách nhiệm đã được miễn |
| Mã niêm phong/vùng đóng chưa khớp, chưa có căn cứ giải thích | Chờ xác minh; không đưa vào luồng thường; ghi ai giữ | Đạt vì ảnh tổng thể đẹp hoặc nhân viên sắp hết ca |
| Người gửi đóng lại trong quyền của họ và xuất trình lại | Tạo hồ sơ kiểm mới, xác nhận lại danh tính/phạm vi, giữ bản cũ | Xóa hồ sơ lần đầu; nhận hai lần cùng một kiện |
| Không đáp ứng điều kiện, người gửi giữ kiện | Kết thúc phần không nhận, lưu lý do và phần còn mở | Đã hoàn hàng: hàng chưa từng vào mạng thì chưa có luồng hoàn |
| Hãng đã giữ tạm theo thỏa thuận nhưng sau đó không nhận dịch vụ | Theo dõi giữ tạm và bàn giao trả riêng | Chưa từng giữ hàng chỉ vì hệ thống chưa ghi nhận dịch vụ |
| Không rõ an toàn hay thành phần hàng | Chuyển bộ phận chuyên trách, giữ luồng thường không tiếp tục theo quy định | Tự kiểm thử/mở để “xác minh cho nhanh” |

Một điểm quan trọng của thiết kế là **chấp thuận và thực hiện không đồng thời trong mọi tình huống**. Giám sát duyệt nhận B lúc 08:25 nhưng người gửi chỉ bàn giao B lúc 08:30; bên giữ được xác nhận trong khoảng giữa vẫn phải theo sự việc đã được chứng minh. Nếu điều kiện đã thay đổi trước bàn giao, quyết định cũ có thể cần xét lại trong đúng phạm vi, không áp như một quyền vô thời hạn.

## 6. Ví dụ hoàn chỉnh: kiểm bốn kiện, nhận ba và giữ dấu vết trước sau

### 6.1. Dữ kiện và chính sách đã chốt

Người gửi `CH-74` xuất trình bốn kiện cho đơn `DH-74`, vận đơn `VD-74`, tại kho `KHO-S`. `NV-L` được giao lần đến lấy `LL-74-01`. Hàng đều là sách, đồ lưu trữ nhựa hoặc văn phòng phẩm thông thường, không phải hàng nguy hiểm.

| Kiện | Nội dung do người gửi khai | COD dự kiến được phân bổ | Dữ kiện ngoại quan khi xuất trình |
| --- | --- | ---: | --- |
| `K-74A` | Sách | 300.000 đồng | Các mặt đã kiểm không ghi nhận bất thường; nhãn khớp |
| `K-74B` | Hộp lưu trữ nhựa | 450.000 đồng | Góc dưới phía mặt nhãn lõm; vùng đóng quan sát được còn kín |
| `K-74C` | Văn phòng phẩm | 150.000 đồng | Băng dán hai lớp và mã niêm phong khác bản kê; chưa có hồ sơ đóng lại |
| `K-74D` | Sách | 200.000 đồng | Vùng đóng đáy hở; người gửi không đồng ý khắc phục trong lượt này |
| **Tổng** | **Bốn kiện dự kiến** | **1.100.000 đồng** | **Chưa có kết luận nhận đủ** |

Cấu hình giả định `CS-NHAN-v2` quy định:

- Được nhận từng kiện trong một vận đơn; COD theo phần giao được chấp nhận, không chia lại tùy ý.
- Người lấy quan sát ngoại quan theo quy trình, không được tự mở kiểm nội dung. Kết quả không xác nhận số món bên trong.
- B có thể được giám sát xét nhận kèm mô tả bất thường nếu tình trạng và căn cứ phù hợp. Người gửi xác nhận ghi nhận không thay quyết định giám sát.
- C chưa được nhận vào mạng khi căn cứ đóng/niêm phong chưa khớp. Người gửi có thể đóng lại trong phạm vi của họ; lần xuất trình sau phải được nhận diện và kiểm lại, không thừa nhận mặc định nội dung đã được hãng kiểm.
- D không đủ điều kiện nhận trong lượt này và tiếp tục do người gửi giữ. Không có nghiệp vụ giữ tạm D của hãng.
- Phí dịch vụ do người gửi thanh toán riêng; không nằm trong số COD của bảng. Quy tắc giá hay bồi thường không phát sinh trong tình huống.

### 6.2. Nhật ký sự việc và dữ liệu tiếp nhận

Tất cả giờ D0 bên dưới dùng cùng múi giờ của kho. Thiết bị mất mạng từ 08:20 đến 09:08; chế độ ngoại tuyến cho phép lưu quan sát và xác nhận bàn giao theo đúng quyền đã cấp, không cho phép tự duyệt ngoại lệ. Giám sát và người gửi xác nhận quyết định B tại kho bằng hồ sơ theo quy trình ngoại tuyến được chấp thuận.

| Mốc xảy ra | Đối tượng/căn cứ | Sự việc và quyết định | Kết quả đúng phạm vi |
| --- | --- | --- | --- |
| 08:18 | `BK-74-v1` | Người gửi xuất trình A/B/C/D tại khu bàn giao | Bốn kiện được xuất trình; chưa nhận giữ |
| 08:21 | A, hồ sơ `KNG-A-01` | Đối chiếu mã và kiểm ngoại quan đạt phạm vi quy định | A đủ điều kiện để bàn giao |
| 08:22 | B, `KNG-B-01`, ảnh `ANH-B-01/02` | Ghi vị trí lõm; người gửi xác nhận mô tả; giám sát xem xét | B còn chờ quyết định, không tự nhận giữ |
| 08:25 | Quyết định `QD-B-01` | Giám sát cho nhận B kèm ghi nhận ngoại quan theo `CS-NHAN-v2` | Cho phép nhận B trong phạm vi điều kiện đã chốt |
| 08:26 | C, `KNG-C-01` | Mã niêm phong khác bản kê; người gửi chưa cung cấp căn cứ | C chờ; người gửi vẫn giữ |
| 08:27 | D, `KNG-D-01` | Người gửi không khắc phục trong lượt; xác nhận không nhận D | D ở người gửi; không vào mạng, chưa có COD thực thu |
| 08:30 | `BG-74-01` | Hai bên chốt và xác nhận bàn giao A/B, gắn B với `QD-B-01` | Hãng nhận giữ hai kiện, không phải bốn |
| 08:40 | C tại khu của người gửi | Người gửi đóng lại và lập bản kê đóng `DG-C-v2`; hãng không kiểm nội dung | Hồ sơ lần đóng mới, chưa có kết luận đã bàn giao C |
| 08:48 | C, `KNG-C-02` | Đối chiếu danh tính C, phiên bản đóng, vùng đóng và mã niêm phong mới đã chốt; ảnh trước/sau tách riêng | C đủ điều kiện bàn giao sau kiểm lại |
| 08:52 | `BG-74-02` | Hai bên xác nhận hãng nhận C | Tổng hãng nhận ba kiện A/B/C |
| 09:10 nhận dữ liệu | `BG-74-01` | Bản đồng bộ đầu tiên đến máy chủ | Hệ thống biết kết quả phát sinh 08:30 |
| 09:11 nhận dữ liệu | Gửi lại cùng `BG-74-01` | Thiết bị chưa nhận phản hồi nên gửi lại cùng định danh | Không tăng thành bốn kiện; không tạo bàn giao mới |
| 09:14 nhận dữ liệu | `KNG-C-02`, `BG-74-02` | Hồ sơ sau đóng lại và nhận C được xác minh theo quyền | Hệ thống biết nhận C tại 08:52 |
| 09:18 nhận dữ liệu | `KNG-C-01` đến muộn | Quan sát trước đóng lại được tải sau bản kiểm mới | Giữ lịch sử lúc 08:26; không hạ C về đang chờ của phiên cũ |
| 09:30 | Kho đích, `BG-KHO-74` | Kho nhận đủ A/B/C và đối chiếu hồ sơ bất thường B | Nhận giữ ba kiện cùng thông tin cần theo dõi; không sửa ảnh nguồn |

Đọc nhật ký phải phân biệt **sự việc ngoài hiện trường** và **thời điểm hệ thống có căn cứ biết**. Tại mốc dữ liệu 09:12, máy chủ mới có xác nhận A/B, chưa thể báo đã nhận C dựa trên dữ liệu chưa tiếp nhận. Sau 09:14, có thể lập kết quả nhận C ở mốc phát sinh 08:52 với dấu vết dữ liệu đến 09:14. Không sửa bản báo cáo 09:12 như thể lúc ấy đã biết mọi thứ; nếu cập nhật báo cáo hồi cứu, ghi rõ loại báo cáo và phiên bản.

### 6.3. Sản phẩm đầu ra tại kết thúc lượt lấy

| Kiện | Kết quả ngoại quan và quyết định | Bên giữ được xác nhận | Hồ sơ phải liên kết | COD ở mốc kết thúc lượt lấy |
| --- | --- | --- | --- | --- |
| A | Đạt trong phạm vi đã kiểm | Hãng, sau `BG-74-01` | `KNG-A-01`, `BG-74-01` | Dự kiến 300.000; chưa thu người nhận |
| B | Nhận kèm bất thường góc lõm đã ghi nhận | Hãng, sau `BG-74-01` | `KNG-B-01`, ảnh gốc, `QD-B-01`, bảo lưu, `BG-74-01` | Dự kiến 450.000; chưa thu |
| C | Lần đầu chờ, sau đóng lại/kiểm lại được nhận | Hãng, sau `BG-74-02` | Hai hồ sơ kiểm, `DG-C-v2`, ảnh trước/sau, `BG-74-02` | Dự kiến 150.000; chưa thu |
| D | Không nhận trong lượt, không giữ tạm | Người gửi | `KNG-D-01`, lý do, kết quả không nhận | Dự kiến 200.000 chưa thực hiện; chưa thu |

Đối chiếu lượng: **4 kiện dự kiến = 3 kiện hãng thực nhận + 1 kiện không nhận còn ở người gửi**. Hai bảng kê bàn giao không phải hai lần nhận toàn bộ vận đơn. C được kiểm hai lần nhưng chỉ được nhận vào mạng một lần. Người có quyền xử lý phần D phải chốt bước tiếp theo theo yêu cầu dịch vụ, chẳng hạn lượt lấy mới hoặc hủy phần chưa nhận; không tự sinh một nghiệp vụ hoàn D.

Sản phẩm phân tích còn cần bốn quyết định thiết kế:

1. **Tách quan sát và kết luận nhận:** giữ được khoảng 08:22–08:30 của B và 08:26–08:52 của C; người xem không nhầm đang kiểm với đã nhận giữ.
2. **Bất thường có phạm vi riêng:** vết lõm B đi cùng B qua bàn giao kho, không gắn cả vận đơn là hàng hỏng và không suy nội dung hỏng.
3. **Lần đóng và lần kiểm có lịch sử:** hồ sơ C lần đầu vẫn tồn tại sau khi C đã được nhận; ảnh sau đóng lại không thay chứng cứ trước đó.
4. **Tổng hợp từ tập kiện chấp nhận:** bản gửi lại và nhiều lần kiểm không làm số nhận tăng; phần D vẫn có chủ thể và kết quả riêng.

### 6.4. Theo dõi giao cuối và COD không xóa ngoại quan nguồn

Ngày D1, A được người nhận nhận trong `LG-A-01` với POD hợp lệ và thu 300.000 đồng. C được nhận trong `LG-C-01` với POD hợp lệ và thu 150.000 đồng. B được xuất giao trong `LG-B-01`, nhưng người nhận không chấp nhận do dấu biến dạng quan sát được; nhân viên ghi kết quả chưa giao, không thu 450.000 đồng. Người gửi sau đó chấp thuận hoàn B; D2 có bằng chứng người gửi nhận B hoàn về.

Không được kết luận dấu biến dạng D1 do hãng tạo ra hay đã có toàn bộ từ D0 chỉ từ mô tả ngắn “móp”. Cần đối chiếu vị trí, hình ảnh, các lần kiểm và chuỗi bàn giao; hồ sơ xác minh nguyên nhân hay trách nhiệm là công việc riêng. Chấp thuận nhận B ở D0 cũng không ép người nhận cuối phải nhận B ở D1.

| Phạm vi | Kết quả hàng sau D2 | Kết quả tiền |
| --- | --- | --- |
| A | Đã giao, có POD đúng kiện/lần giao | Thực thu 300.000 đồng |
| B | Chưa giao người nhận; sau đó đã nhận hoàn về theo chứng từ | Thực thu 0; 450.000 dự kiến chưa từng được thu |
| C | Đã giao, có POD đúng kiện/lần giao | Thực thu 150.000 đồng |
| D | Không vào mạng trong lượt lấy | Thực thu 0; không có nghiệp vụ hoàn |
| `VD-74` | Nhận ba trong bốn kiện dự kiến; hai giao, một hoàn, một chưa nhận | Tổng thực thu 450.000 đồng |

Bảng kê thu tiền gửi về có giao dịch A 300.000, C 150.000 và một dòng C 150.000 bị gửi lại cùng mã khoản thu. Tổng cộng số dòng thô là 600.000, nhưng tổng khoản thu hợp lệ vẫn là **450.000 đồng** sau đối chiếu định danh và bằng chứng. Quỹ thực nhận 440.000 đồng, vì vậy chênh nộp cần xử lý là **10.000 đồng**, không phải 160.000 hay 650.000. Không xóa POD C để cân tiền, không giảm số đã thu A/C và không coi COD kế hoạch của B/D là khoản nhân viên đã làm mất.

Tình huống minh họa rằng kiểm ngoại quan nguồn là một phần của chuỗi bằng chứng. Nó có thể giúp xác minh sau đó, nhưng không tự hoàn tất việc giao cuối, chứng minh nguyên nhân tổn thất hoặc đối soát tiền.

## 7. Quy tắc nghiệm thu cho kiểm và ghi nhận bất thường

Các quy tắc dưới đây là sản phẩm nghiệp vụ của dịch vụ giả định, cần được chuyển thành dữ liệu kiểm chứng được khi nghiệm thu, không chỉ xác nhận màn hình có đủ ô.

| Mã | Điều kiện đưa vào kiểm thử | Kết quả phải quan sát được |
| --- | --- | --- |
| NT-01 | Bốn kiện dự kiến, chỉ A/B đã được chấp nhận bàn giao | Tập nhận giữ là A/B; C/D không bị kéo thành đã nhận |
| NT-02 | B có ảnh/mô tả nhưng thiếu quyết định của người có quyền | Chưa được dùng hồ sơ đó làm căn cứ nhận có ghi nhận; có công việc chờ và bên giữ rõ |
| NT-03 | Người gửi chỉ xác nhận đã đọc mô tả | Không tự tạo chấp thuận nghiệp vụ nếu quyền đó thuộc giám sát |
| NT-04 | C được người gửi đóng lại | Có phiên bản mới và kiểm lại đúng C; hồ sơ cũ còn truy được |
| NT-05 | Gửi lại cùng xác nhận A/B sau mất mạng | Không tăng số nhận giữ, không tạo hồ sơ nhận lần hai hay COD thực thu |
| NT-06 | Hồ sơ C lần đầu đến sau kết quả kiểm lại đã được chấp nhận | Lưu đúng mốc cũ, không tự hạ trạng thái hiện tại; nếu mâu thuẫn mới thì mở xác minh đúng phạm vi |
| NT-07 | C chưa có bằng chứng nhận giữ tại mốc báo cáo | Báo cáo giữ “chưa có căn cứ nhận” trong dữ liệu đang biết, không suy từ kế hoạch |
| NT-08 | D không được nhận và vẫn do người gửi giữ | Không sinh hàng trong kho hãng, không ghi đã hoàn; phần chưa thực hiện có đầu mối |
| NT-09 | Kho sau thấy bất thường B khác mô tả nguồn | Mở hồ sơ mới, giữ cả hai quan sát và căn cứ so sánh; không sửa ảnh nguồn |
| NT-10 | Tệp ảnh đúng định dạng nhưng thuộc mã kiện khác | Không nghiệm thu đủ bằng chứng cho kiện đang xét; xử lý liên kết sai có lịch sử |
| NT-11 | POD A/C hợp lệ nhưng tiền quỹ thiếu | Kết quả giao vẫn đúng; mở chênh tiền độc lập với hồ sơ ngoại quan |
| NT-12 | Đối tượng có dấu hiệu chưa rõ an toàn | Luồng thường không tiếp tục ngoài quyền; có chuyển chuyên trách, không phát sinh hướng dẫn tự kiểm thử |

Điều kiện đạt cần phủ cả **dữ liệu đúng** và **hành vi không được phép**. Nếu hệ thống vẫn cho “nhận toàn bộ” sau khi đã chọn D không nhận mà không có giải thích và thẩm quyền phù hợp, giao diện có ô bất thường vẫn chưa đáp ứng nghiệp vụ.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Ghi “nguyên vẹn” sau khi chỉ nhìn mặt có nhãn | Người sau tưởng mọi mặt và nội dung đều được kiểm | Ghi phạm vi, điều đã thấy, phần chưa kiểm và căn cứ quyết định; không dùng kết luận rộng hơn phép kiểm |
| Quét vận đơn rồi nhận đủ toàn bộ danh sách dự kiến | Hãng bị ghi nhận đang giữ kiện chưa bàn giao | Xác nhận tập mã kiện thực nhận, phần không nhận và người giữ từng phần; tổng hợp vận đơn sau đó |
| Gộp “đã chụp ảnh” với “đã duyệt nhận” | Nhận một kiện đang chờ người có quyền quyết định | Tách trạng thái thu thập chứng cứ, quyết định và nhận giữ; mỗi mốc có chủ thể và quyền |
| Dán lại rồi chỉ giữ ảnh sau sửa | Không giải thích được dấu hiệu ban đầu và ai thực hiện thay đổi | Giữ bản gốc, lần đóng/kiểm trước sau và liên kết theo đúng kiện; kiểm lại trước nhận |
| Dùng câu “khách tự chịu trách nhiệm” thay hồ sơ bảo lưu | Không rõ tình trạng nào đã ghi, phạm vi nào đã được chấp thuận | Mô tả cụ thể bất thường, người quyết định và điều kiện được nhận; không viết lời miễn trách nhiệm pháp lý chung |
| Gửi lại dữ liệu làm tăng số kiện hoặc thay trạng thái theo thứ tự nhận | Báo nhận gấp đôi hoặc C quay lại chờ sau khi đã nhận hợp lệ | Đối chiếu định danh hồ sơ, mốc xảy ra, hiệu lực phiên bản và bằng chứng; lưu trùng mà không áp kết quả lần nữa |
| Lấy vết móp ở điểm nhận làm kết luận người gây hỏng | Kết luận vượt bằng chứng, che khuất công việc tra soát | Tách quan sát, giả thuyết, kết luận được duyệt và trách nhiệm; đối chiếu chuỗi bàn giao trước khi quyết định |
| Khớp tiền bằng cách sửa số thu hoặc đổi POD | Mất dấu giao dịch thật và khó tìm chênh nộp | Đối chiếu khoản thu theo định danh, bảng kê và quỹ; giữ hàng/giao/tiền thành các chiều liên quan nhưng độc lập |

## Bài thực hành

### Bài 1 — Ba kiện, một ảnh bị gắn nhầm

Lượt lấy `LL-81` có A/B/C. A đã kiểm ngoại quan và hai bên xác nhận nhận giữ lúc 09:00. B được xuất trình với vùng đóng bị hở và chờ người gửi khắc phục; B vẫn ở khu người gửi. C có ảnh góc thùng móp nhưng chưa kiểm đủ phạm vi theo cấu hình. Người thao tác tải ảnh B vào hồ sơ C và bấm “đã nhận đủ” ở đầu vận đơn. Không có xác nhận nhận giữ B/C.

Yêu cầu: lập bảng ba kiện với điều đã có căn cứ, kết luận cần thu hồi/xác minh, bên giữ được xác nhận và bước tiếp theo. Viết hai tiêu chí nghiệm thu để bản ảnh đúng định dạng không bị coi là bằng chứng đúng đối tượng và sửa đầu vận đơn không tạo nhận giữ giả.

### Bài 2 — Kiểm lại trước, hồ sơ cũ tải lên sau

C của một lượt khác được kiểm lúc 08:10, niêm phong chưa khớp nên chờ. Người gửi đóng lại theo hồ sơ `DG-C-v2` lúc 08:25; người lấy đối chiếu danh tính, ghi phép kiểm mới hợp lệ lúc 08:35 và xác nhận nhận giữ lúc 08:40. Máy chủ nhận hồ sơ mới và xác nhận bàn giao lúc 09:00; nhận hồ sơ cũ lúc 09:05. Bản gửi lại của xác nhận 08:40 đến lúc 09:07 cùng định danh và cùng nội dung.

Yêu cầu: nêu kết quả tại hai mốc dữ liệu 09:02 và 09:08, số kiện thực nhận, các hồ sơ lịch sử phải giữ và điều kiện mở xác minh khi một bản gửi lại có nội dung khác với bản gốc. Không giả định bên trong đã được kiểm chỉ vì người gửi đã đóng lại.

### Bài 3 — Bất thường ngoại quan và đối soát không cùng một kết luận

Vận đơn `VD-83` dự kiến D/E, COD phân bổ D 400.000 và E 250.000 đồng. D được nhận kèm một vết lõm đã mô tả và duyệt; E không được nhận và vẫn ở người gửi. D sau đó giao thành công có POD hợp lệ, thực thu 400.000 đồng. Bảng kê điện tử có hai dòng 400.000 cùng mã khoản thu do gửi lại. Quỹ xác nhận nhận 390.000. Người vận hành đề nghị sửa POD D thành thất bại để đóng chênh tiền và ghi E đã hoàn.

Yêu cầu: lập kết quả hàng và tiền theo từng kiện, tính thực thu và chênh nộp hợp lệ, chỉ ra hai đề nghị không được thực hiện, nêu hồ sơ nào tiếp tục mở. Phân biệt điều chưa biết về chất lượng nội dung D với điều đã được POD xác nhận.

### Bài 4 — Rút căn cứ duyệt sau khi đã nhận giữ ngoại tuyến

Lượt lấy `LL-84` dự kiến hai kiện H/I chứa sách và hộp nhựa thông thường. Cấu hình giả định yêu cầu ảnh gốc đúng kiện; vùng đóng hở phải được xét riêng trước khi cho đi tiếp. H được kiểm đúng và hai bên xác nhận hãng nhận giữ lúc 09:10. Với I, người lấy quan sát vùng băng dán hở lúc 09:05 nhưng gắn nhầm ảnh H vào hồ sơ `KNG-I-01`, đồng thời ghi “vùng đóng kín”. Giám sát dựa vào hồ sơ đó duyệt I lúc 09:07. Hai bên thực tế xác nhận hãng nhận giữ I lúc 09:12; toàn bộ dữ liệu này được lưu ngoại tuyến và tới máy chủ lúc 09:25.

Lúc 09:30, người gửi cung cấp ảnh gốc đúng I và bản ghi kiểm có mốc 09:05; bộ phận xác minh xác nhận ảnh trong `KNG-I-01` thuộc H. I đang ở trên xe của hãng, H không có mâu thuẫn chứng cứ. Chưa có phép kiểm lại hoặc quyết định mới cho I. Chưa giao người nhận và chưa có khoản COD thực thu.

Yêu cầu: (a) lập bảng H/I tại mốc dữ liệu 09:31, tách quan sát đã xác minh, quyết định cần xét lại, bên giữ đã xác nhận và việc tiếp theo; (b) mô tả lịch sử sửa phải giữ, không thay ảnh âm thầm hoặc ghi lùi kết quả kiểm mới; (c) viết ba tiêu chí nghiệm thu để sửa sai chứng cứ không xóa nhận giữ thật, không kéo H vào cùng lỗi và không tự tạo COD.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Sửa liên kết ảnh và kết luận tổng:** bảng kết quả có thể lập như sau.

   | Kiện | Điều đã có căn cứ | Kết luận phải xử lý | Bên giữ và bước tiếp |
   | --- | --- | --- | --- |
   | A | Đã kiểm và có xác nhận bàn giao 09:00 | Giữ nhận giữ hợp lệ của A | Hãng giữ theo xác nhận; theo dõi công đoạn tiếp |
   | B | Vùng đóng hở, chưa khắc phục, chưa có xác nhận nhận giữ | Không được kéo B thành đã nhận từ nút đầu vận đơn | Người gửi giữ; chờ khắc phục và xuất trình lại |
   | C | Chưa kiểm đủ phạm vi, ảnh B bị gắn nhầm | Bỏ hiệu lực kết luận dựa trên ảnh sai theo cơ chế sửa được duyệt; xác minh phạm vi còn thiếu | Chưa có căn cứ hãng nhận giữ; xác minh bên đang giữ thực tế trước quyết định tiếp |

   Ảnh B không chứng minh tình trạng C. Hồ sơ sửa giữ liên kết ban đầu, tệp gốc, người sửa, lý do và kết quả được duyệt; không xóa dấu vết để báo như chưa từng gắn nhầm. Kết luận “nhận đủ” ở đầu vận đơn phải được hiệu chỉnh về đúng phạm vi có bằng chứng. Hai tiêu chí nghiệm thu: ảnh mã B hợp lệ về định dạng không làm C đạt; sửa đầu vận đơn không tạo bàn giao B/C hoặc xóa bàn giao thật của A. Chỉ nhận giữ A được xác nhận từ dữ kiện đề, không tự bịa vị trí C.

2. **Bài 2 — Lịch sử kiểm cũ không đảo kết quả nhận mới:** tại 09:02, máy chủ đã biết phép kiểm lại và nhận giữ C lúc 08:40; tại 09:08, số kiện thực nhận vẫn là **một**. Giữ hồ sơ kiểm 08:10, đóng lại `DG-C-v2`, phép kiểm 08:35, bàn giao 08:40, cùng các mốc máy chủ tiếp nhận. Quan sát cũ tới 09:05 chỉ bổ sung lịch sử, không đưa C trở lại chờ ở phiên đã được xử lý. Bản gửi lại giống hệt tới 09:07 không tạo lần nhận thứ hai. Nếu cùng định danh mà khác kiện, mốc hoặc nội dung trọng yếu, giữ các bản nguồn và mở xung đột có chủ thể, không chọn bản tới sau làm đúng mặc định. Việc người gửi đóng lại và hãng kiểm ngoại quan không chứng minh nội dung đã được mở kiểm; kết luận phải giữ giới hạn đó.

3. **Bài 3 — Hàng và tiền là hai kết luận riêng:** bảng đối chiếu đúng là:

   | Phạm vi | Kết quả hàng | COD kế hoạch | Thực thu hợp lệ | Việc còn mở |
   | --- | --- | ---: | ---: | --- |
   | D | Đã giao, POD hợp lệ | 400.000 | 400.000 | Giữ hồ sơ ngoại quan nguồn; xác minh chất lượng nếu có căn cứ mới |
   | E | Chưa vào mạng, người gửi giữ | 250.000 | 0 | Chốt xử lý phần chưa thực hiện, không sinh hoàn |
   | Tổng | Một giao, một chưa nhận | 650.000 | **400.000** | Quỹ nhận 390.000, chênh nộp **10.000** |

   Hai dòng cùng mã khoản thu là bản gửi lại của cùng khoản, không thành 800.000. Không sửa POD D thành thất bại để cân tiền và không ghi E đã hoàn khi chưa nhận vận chuyển. Hồ sơ chênh nộp có người xử lý riêng; nghĩa vụ tiếp theo của E vẫn cần đầu mối. POD xác nhận kết quả nhận trong phạm vi của nó, không chứng minh mọi món trong D đều đạt chất lượng, không xóa giới hạn phép kiểm ngoại quan trước đó và không kết luận ai gây hỏng.

4. **Bài 4 — Căn cứ duyệt sai không xóa sự việc nhận giữ:** tại 09:31, bảng đúng có thể là:

   | Kiện | Quan sát và chứng cứ đã xác minh | Quyết định dịch vụ | Bên giữ được xác nhận | Việc tiếp theo |
   | --- | --- | --- | --- | --- |
   | H | Hồ sơ và ảnh đúng H; không có mâu thuẫn được nêu | Quyết định hợp lệ không bị kéo vào lỗi của I | Hãng từ 09:10 | Đi tiếp theo quy trình nếu không có điều kiện cản khác |
   | I | Vùng băng dán hở ở mốc 09:05; ảnh từng dùng để duyệt thuộc H | Căn cứ `KNG-I-01` sai, quyết định 09:07 phải được người có quyền xét lại; chưa có quyền đi tiếp được xác nhận từ dữ kiện mới | Hãng từ 09:12, không được phủ nhận đang giữ I | Giao chủ hồ sơ, ngăn I vào công đoạn kế tiếp theo quyền; kiểm lại/khắc phục và quyết định mới trong phạm vi được duyệt |

   Lưu bản `KNG-I-01` cũ, ảnh H đã gắn, ảnh I gốc, bản ghi 09:05, quyết định 09:07, bàn giao 09:12 và các mốc tiếp nhận 09:25/09:30. Bản sửa phải nêu liên kết sai, căn cứ, người duyệt và các kết quả dẫn xuất cần cập nhật. Phép kiểm mới nếu diễn ra sau 09:31 có mốc thực riêng; không viết lùi rằng I đã được kiểm đúng lúc 09:05. Nếu quyết định cuối là không nhận dịch vụ, vẫn theo dõi giữ và bàn giao trả thực tế để kết thúc nhận giữ, không chỉ đổi trạng thái đơn.

   Ba tiêu chí nghiệm thu: sửa căn cứ I không xóa bàn giao I 09:12; hồ sơ I sai không thu hồi nhận giữ hay kết quả kiểm đúng H; khi chưa có giao cuối/khoản thu, tổng COD thực thu vẫn bằng 0 dù hồ sơ nhận giữ đã có. Các tiêu chí này bảo toàn sự việc hàng và giới hạn sửa, thay vì “sửa cho sạch” bằng cách xóa mọi mốc.

</details>


## Câu hỏi tự kiểm tra

1. Vì sao “không ghi nhận bất thường trong phạm vi kiểm” chính xác hơn “hàng nguyên vẹn” khi chưa quan sát được mặt đáy?
2. Người gửi đã xác nhận đọc mô tả và giám sát đã duyệt nhận có ghi nhận. Hai xác nhận đó khác nhau ở điều gì, và đã đủ để ghi hãng đang giữ kiện chưa?
3. Vì sao ảnh đẹp chụp sau đóng lại không được thay ảnh kiểm lần đầu?
4. Cùng một hồ sơ bàn giao được gửi lại sau mất mạng có làm tăng số kiện thực nhận không? Khi nào bản gửi lại phải được đưa vào xác minh?
5. Từ chối dịch vụ đối với kiện đang do hãng giữ tạm khác gì với không nhận kiện vẫn nằm ở người gửi?
6. Một POD hợp lệ và quỹ thiếu tiền có mâu thuẫn đến mức phải đổi kết quả giao không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Câu thứ nhất gắn kết luận với phần đã thực sự quan sát; mặt đáy chưa nhìn thấy vẫn là giới hạn cần lưu. Câu “nguyên vẹn” rộng hơn bằng chứng và có thể khiến công đoạn sau bỏ bước kiểm còn thiếu.
2. Người gửi xác nhận điều đã được mô tả; giám sát quyết định trong quyền và chính sách của hãng. Cả hai chưa tự chứng minh đã bàn giao vật lý; chỉ ghi nhận giữ khi có căn cứ xác nhận đúng tập kiện tại mốc thực tế.
3. Ảnh sau đóng lại mô tả một trạng thái mới. Giữ ảnh cũ, lần đóng và kiểm lại cho phép so sánh tình trạng theo thời gian; thay ảnh sẽ làm mất căn cứ giải thích quyết định ban đầu.
4. Không tăng, vì cùng định danh và cùng nội dung chỉ là một kết quả nghiệp vụ. Cùng mã nhưng khác kiện, thời điểm hoặc nội dung trọng yếu là xung đột cần giữ các bản nguồn và xác minh, không lấy bản đến sau thắng.
5. Khi hãng giữ tạm, việc từ chối dịch vụ không kết thúc giữ hàng: phải có người giữ, quyền xử lý và bằng chứng bàn giao trả. Nếu người gửi vẫn giữ và hãng chưa nhận, không được tạo hàng trong mạng hoặc gán một luồng hoàn chưa xảy ra.
6. Không. POD chứng minh kết quả giao trong phạm vi của nó; quỹ thiếu tạo công việc đối soát khoản đã thu, bảng kê và tiền thực nhận. Chỉ sửa kết quả giao khi có căn cứ cho thấy chính kết quả đó sai, không dùng sửa POD để cân tiền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phép kiểm gắn đúng kiện, lần đến lấy, địa điểm và phiên bản danh sách đang được xét.
- [ ] Mô tả nêu rõ vị trí dấu hiệu, mức kiểm đã làm và phần chưa được quan sát; không suy chất lượng nội dung.
- [ ] Ảnh gốc nối được với đúng kiện và phiên kiểm; tệp đúng định dạng nhưng sai đối tượng không được nghiệm thu.
- [ ] Quan sát, quyết định có thẩm quyền và xác nhận nhận giữ có mốc và phạm vi phân biệt được.
- [ ] Nhận có ghi nhận chỉ có hiệu lực cho đúng bất thường/kiện đã được duyệt; không dùng bảo lưu miễn trách nhiệm chung.
- [ ] Lần đóng hoặc kiểm lại giữ được bản trước/sau và xác nhận lại danh tính; không nhân đôi kiện.
- [ ] Tập thực nhận khớp bảng kê được hai bên chấp nhận; phần không nhận/chờ có bên giữ và việc tiếp theo.
- [ ] Bản tin trùng không tăng số nhận/COD; dữ liệu cũ đến muộn không tự đảo kết quả có căn cứ mới.
- [ ] Khi sửa chứng cứ hoặc rút căn cứ duyệt, lịch sử và nhận giữ thật vẫn còn; việc đi tiếp được xét đúng quyền.
- [ ] POD, hoàn và tiền được đối chiếu riêng; hàng chưa rõ an toàn được chuyển chuyên trách, không tự mở/thử để bỏ cổng.

## 8. Ghi nhớ khi thiết kế điểm kiểm trước nhận

Ngoại quan hữu ích khi người sau có thể truy từ một kết quả về **đúng kiện, đúng thời điểm, đúng phạm vi quan sát và quyết định**. Hãy giữ riêng hiện tượng nhìn thấy, phần chưa biết, quyết định nhận theo chính sách và xác nhận nhận giữ thực tế. Điều đó làm rõ cả phần đi tiếp lẫn phần đang chờ, thay vì dùng một dòng “đã kiểm” để che mọi khoảng trống.

Khi có thay đổi sau kiểm, dữ liệu muộn hoặc bản gửi lại, lịch sử phải được bổ sung có căn cứ chứ không bị viết lại theo bản đến sau. Khi phát sinh giao thất bại, hoàn hoặc lệch COD, tiếp tục nối bằng chứng đúng phạm vi; không dùng ảnh nguồn để kết luận vượt quyền hay dùng kết quả tiền để sửa sự việc hàng.

## Tài liệu tham khảo

- [GS1 CBV: inspecting](https://ref.gs1.org/cbv/BizStep-inspecting): tra cứu cách phân biệt hoạt động xem xét đối tượng với các bước nhận và xử lý khác; không dùng mã bước để tự kết luận chuyển trách nhiệm pháp lý.
- [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tham khảo mô tả sự kiện, đối tượng, thời điểm và bối cảnh khi thiết kế lịch sử kiểm/bàn giao xuyên hệ thống. Bài dùng bộ mã và chính sách học tập riêng, không triển khai schema EPCIS.
- [UPS Việt Nam: Supporting Documents for Claims](https://www.ups.com/vn/en/support/file-a-claim/supporting-documents): đối chiếu vai trò ảnh nhãn, bao gói và tình trạng hư hỏng trong hồ sơ hỗ trợ tra soát; yêu cầu xử lý claim không được áp nguyên xi thành quy tắc kiểm trước nhận cho mọi dịch vụ.
