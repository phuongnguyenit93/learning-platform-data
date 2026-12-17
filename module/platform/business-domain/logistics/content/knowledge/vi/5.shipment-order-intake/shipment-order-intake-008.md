# Hủy đơn khi chưa lấy hàng và khi hàng đã được bàn giao

> Hủy một yêu cầu vận chuyển không làm kiện hàng đang nằm trên xe tự quay về kho người gửi. Phải tách ý định hủy, quyết định chấp thuận, khả năng chặn công việc và kết quả hàng thực tế; mỗi kết luận chỉ áp dụng cho đúng phần hàng có căn cứ.

## Mục tiêu học tập

- Phân biệt hủy yêu cầu chưa nhận hàng với chặn, chuyển hoàn và trả hàng sau giao.
- Xác định phạm vi hủy ở cấp kiện khi một vận đơn có nhiều kết quả nhận giữ hoặc giao nhận.
- Thiết kế quyết định và phản hồi dựa trên bằng chứng, thẩm quyền, phiên bản chỉ dẫn và khả năng thực thi.
- Đối chiếu nhật ký phát sinh với thời điểm tiếp nhận để xử lý hủy cạnh tranh với lấy/giao khi mất kết nối.
- Tính đúng COD thực thu, tiền nộp và chênh lệch còn mở mà không xóa kết quả hàng đã được xác minh.

## Bối cảnh và phạm vi

Một người gửi bấm “Hủy đơn” trong khi nhân viên lấy hàng đang mất mạng. Màn hình trung tâm chưa có bản quét nhận, nhưng nhân viên có thể đã cầm hai trong ba kiện. Nếu hệ thống chỉ kiểm tra trường “chưa lấy” rồi đóng toàn bộ đơn, doanh nghiệp sẽ có hàng đang giữ mà không còn nhiệm vụ xử lý, không biết ai phải bàn giao tiếp và dễ xóa nhầm nghĩa vụ thu hộ.

Bài này phân tích việc hủy từ góc độ tiếp nhận đơn logistics: **chưa nhận hàng**, **đang có công việc lấy hàng**, **đã nhận giữ** và **đã có kết quả giao hoặc thu tiền**. Các mã, giờ, số tiền và điều kiện dưới đây là giả định của dịch vụ học tập, không phải chính sách của một hãng, quy định bồi thường hay lời khuyên pháp lý. Phí đã phát sinh, hoàn tiền và tranh chấp phải được xử lý theo thỏa thuận được phép áp dụng, không suy ra từ tên trạng thái.

## 1. Chốt “hủy cái gì” trước khi chọn hành động

Trong một màn hình, từ “đơn” thường che nhiều đối tượng. Yêu cầu hủy phải chỉ ra đối tượng và phạm vi của nó.

| Đối tượng | Điều cần ghi rõ khi hủy | Không được suy diễn |
| --- | --- | --- |
| Đơn hàng | Phần nhu cầu thương mại nào người gửi không muốn tiếp tục; hệ thống nào có thẩm quyền quyết định | Đơn bán hàng bị hủy thì kiện ở bên vận chuyển đã được nhận lại |
| Yêu cầu dịch vụ logistics | Yêu cầu nào, phiên bản nào, phần lấy/giao nào bị đề nghị dừng | Đã nhận yêu cầu hủy là đã hủy thành công mọi công đoạn |
| Vận đơn | Phạm vi kiện chịu ảnh hưởng và trạng thái nhận giữ của từng kiện | Một vận đơn chỉ có một kiện hoặc mọi kiện đang ở cùng địa điểm |
| Kiện hàng | Mã vật lý bền vững, bên giữ gần nhất được xác nhận, điều kiện dừng/hoàn | Đổi hoặc vô hiệu nhãn làm mất kiện hay xóa lịch sử giữ hàng |
| Nhiệm vụ lấy hàng | Nhân viên/đối tác đã nhận việc chưa, phiên bản chỉ dẫn, kết quả từng kiện | Thu hồi nhiệm vụ trên trung tâm đồng nghĩa nhân viên đã nhận lệnh |
| Lần giao | Lần thực hiện nào phải dừng và phần kiện nào chưa bàn giao người nhận | Hủy một lần giao là xóa các lần trước hoặc xóa POD đã có |

**Hủy yêu cầu chưa thực hiện** và **thay đổi chỉ dẫn đối với hàng đã nhận** là hai loại nghiệp vụ khác nhau. Trường hợp thứ hai có thể dẫn đến giữ tại điểm, chặn giao, đổi đích hoặc chuyển hoàn, nhưng phải có bên thực hiện và kết quả được xác nhận.

Ví dụ, đơn `DH-80` có hai vận đơn. `VD-80A` đã giao một kiện; `VD-80B` chưa nhận hai kiện. Người gửi yêu cầu “hủy phần còn lại” không cho phép hệ thống xóa việc giao của `VD-80A`. Cần xác định tập kiện còn mở, số lượng dòng đơn chưa thực hiện và phần tiền chưa thu. Không chọn tất cả vận đơn chỉ vì chúng cùng tham chiếu `DH-80`.

## 2. Tách bốn lớp kết quả của yêu cầu hủy

Một luồng có thể đã chấp nhận thông điệp nhưng chưa biết có chặn được công việc hay không.

| Lớp | Câu hỏi | Bằng chứng cần có |
| --- | --- | --- |
| Tiếp nhận | Có nhận được đề nghị đúng người, đúng phạm vi không? | Mã yêu cầu, nguồn gửi, thời điểm tiếp nhận, dữ liệu gốc |
| Quyết định | Có cho phép thay đổi chỉ dẫn theo điều kiện dịch vụ không? | Người/quy tắc có thẩm quyền, phiên bản điều kiện, lý do và phạm vi được duyệt |
| Điều hành | Công việc liên quan đã được chặn hoặc đổi chỉ dẫn chưa? | Xác nhận của đơn vị/thiết bị thực thi; nhiệm vụ còn hiệu lực; ngoại lệ chưa xử lý |
| Hàng và tiền | Kiện thực tế đang ở đâu; đã giao, đã hoàn, đã thu/nộp bao nhiêu? | Biên bản bàn giao, POD, xác nhận nhận hoàn, chứng từ thu và nộp |

Nhãn trạng thái minh họa của **hồ sơ hủy** có thể là `Đã tiếp nhận`, `Chờ xác minh`, `Được duyệt một phần`, `Đang thực hiện`, `Kết thúc có kết quả hỗn hợp`. Đây không phải tên trạng thái bắt buộc trong hệ thống thật. Không dùng chúng thay cho trạng thái kiện hay bảng kê COD.

Ví dụ, một yêu cầu được duyệt chặn giao cho kiện A nhưng đối tác chưa xác nhận nhận chỉ dẫn. Kết quả đúng là “đã duyệt, đang chờ xác nhận thực hiện”, không phải “A đã hủy”. Khi đối tác xác nhận đã giữ A tại kho, có thể ghi mốc chặn thành công; vẫn chưa ghi A đã hoàn về người gửi.

Nếu chỉ trả về “thành công” sau khi lưu đề nghị, cần nêu rõ thành công ở lớp **tiếp nhận**. Phản hồi cho người dùng phải cho biết kết quả cuối đang chờ gì và ai đang xử lý. Việc gửi lại đề nghị không được tạo thêm yêu cầu hoàn, nhiệm vụ hay tiền hoàn trùng.

## 3. Hủy khi chưa lấy hàng: chứng minh chưa nhận, không chỉ thấy thiếu bản quét

### 3.1. Yêu cầu chưa được điều phối

Khi chưa có nhận giữ và chưa có công việc lấy đang thực hiện, quy tắc dịch vụ có thể cho phép chấp nhận hủy ngay. Luồng cần:

1. Kiểm tra quyền của người gửi và phiên bản yêu cầu hiện hành.
2. Xác nhận tập kiện chưa nhận; kiểm tra không có nhiệm vụ hoạt động hay hồ sơ bàn giao mâu thuẫn.
3. Chốt quyết định hủy đúng phạm vi, giữ lý do và thời điểm có hiệu lực.
4. Chặn tạo nhiệm vụ lấy/giao mới từ phạm vi đã hủy.
5. Thu hồi khả năng sử dụng nhãn hoặc hồ sơ dịch vụ theo quy tắc đã chấp thuận; giữ liên kết để tra cứu.
6. Xử lý riêng đặt chỗ, khoản trả trước hoặc phí nếu có điều kiện tương ứng; không mặc định mọi tiền đều được hoàn.

Không xóa bản ghi yêu cầu để biểu diễn hủy. Sau hủy vẫn phải giải thích được ai tạo yêu cầu, ai hủy, có phí hoặc chỉ dẫn nào còn mở và mã nào cần ngăn tái sử dụng.

### 3.2. Đã phân công nhưng chưa xác nhận thực nhận

Đây là vùng có rủi ro cạnh tranh giữa lấy hàng và hủy. Nhân viên có thể đang đi đến điểm lấy, đang kiểm kiện hoặc đã nhận nhưng chưa đồng bộ.

Cần thu hồi/đóng công việc theo cơ chế có xác nhận của đơn vị thực hiện. Mốc “trung tâm gửi lệnh” khác mốc “nhân viên đã nhận và áp dụng”. Trong lúc chưa đủ căn cứ:

- Chặn sinh thêm nhiệm vụ mới từ yêu cầu đang chờ hủy.
- Gắn yêu cầu kiểm tra với nhiệm vụ đang hoạt động, không tạo yêu cầu mất hàng chỉ vì thiếu bản quét.
- Xác minh điểm lấy, người gửi, nhân viên, danh sách kiện và bằng chứng đã phát sinh.
- Nêu rõ trên màn hình phần nào chưa được cam kết dừng.
- Nếu có bàn giao thật trước đó, chuyển đúng phần đã nhận sang nhánh xử lý hàng trong mạng.

**Không có bản quét nhận trên máy chủ chỉ chứng minh chưa ghi nhận bản quét tại mốc dữ liệu đó.** Muốn kết luận chưa nhận phải có căn cứ phù hợp với quy trình. Căn cứ có thể là công việc được nhân viên đóng “chưa nhận kiện nào” cùng xác nhận của điểm lấy; không đặt ra một loại chứng từ duy nhất cho mọi doanh nghiệp.

### 3.3. Khách đưa hàng sau khi đã chấp nhận hủy

Một nhãn đã hủy được dán lên kiện rồi mang ra cho nhân viên không làm chỉ dẫn cũ tự sống lại. Công đoạn lấy phải kiểm hiệu lực hồ sơ. Nếu kiểm thấy đã hủy, xử lý theo quy trình ngoại lệ hoặc yêu cầu dịch vụ mới được chấp thuận, không nhận rồi âm thầm đổi trạng thái cũ thành đang vận chuyển.

Nếu nhân viên vẫn nhận thực tế, phải lưu sự việc và giao người giải quyết nhận giữ ngoài chỉ dẫn. Không phủ nhận việc giữ kiện để làm báo cáo hủy đẹp hơn. Mã cũ vẫn cần tra được để liên kết sự cố với yêu cầu đã hủy.

## 4. Hủy sau bàn giao: quản lý một thay đổi vận hành có điều kiện

Khi đã có xác nhận nhận giữ, yêu cầu hủy không còn chỉ tác động đến dữ liệu tiếp nhận. Nó phải chỉ ra **kiện đang do ai giữ, điểm có thể chặn tiếp theo và chỉ dẫn sau khi chặn**.

| Tình huống đã xác minh | Hướng xử lý có thể được cho phép trong dịch vụ | Điều chưa được xác nhận |
| --- | --- | --- |
| Kiện đang tại điểm nhận/kho, chưa xuất chặng | Giữ kiện, hủy phân công đi tiếp, tạo bàn giao trả phù hợp | Chưa được ghi đã trả người gửi |
| Kiện đang trong bao/lồng hoặc trên chặng trục | Gửi yêu cầu chặn tại điểm kiểm soát phù hợp, chờ xác nhận đúng kiện | Không tự coi đã lấy kiện ra khỏi đơn vị gom |
| Đã bàn giao nhà thầu nhưng chưa giao người nhận | Gửi chỉ dẫn đúng đối tác, kiểm khả năng thực hiện, theo dõi phản hồi và nhận giữ | Chưa chứng minh nhà thầu đã nhận lệnh hoặc đã chặn |
| Đang thực hiện lần giao | Kiểm khả năng ngừng trước bàn giao, khóa tác vụ xung đột theo quy tắc | Lệnh chặn không bảo đảm hàng chưa được giao trong khoảng mất thông tin |
| Đã có POD hợp lệ cho một phần hàng | Giữ kết quả thực tế; xử lý yêu cầu trả hàng sau giao nếu được chấp thuận riêng | Không xóa POD, không tự đặt kiện đang ở người nhận thành ở kho |
| Chứng cứ giao/giữ chưa khớp | Mở xác minh đúng kết luận, bảo toàn lịch sử và giao chủ xử lý | Không chọn “hủy” như cách bỏ qua tranh chấp |

Quá trình hoàn cần tối thiểu các mốc tách biệt: **được duyệt hoàn → bàn giao vào luồng hoàn → vận chuyển hoàn → bên nhận hoàn xác nhận**. Điểm kết thúc phải theo phạm vi từng kiện, tình trạng nhận và ngoại lệ. Một thông điệp “return requested” không đủ thay cho biên bản người gửi đã nhận lại.

Nếu nơi trả khác nơi lấy ban đầu, phải xác minh người có quyền đổi đích, địa chỉ, khả năng nhận và liên kết chỉ dẫn. Không gửi hàng về một địa chỉ được suy từ hồ sơ khách khi chưa xác nhận nó là đích hoàn được chấp thuận.

### Quyền rút đề nghị hủy cũng có ranh giới

Người gửi có thể đổi ý trước khi đề nghị được thực hiện, nhưng rút yêu cầu không tự khôi phục mọi nhiệm vụ cũ. Nếu kiện đã chuyển sang mạng hoàn, phải xác minh nơi đang giữ và khả năng đổi hướng. Lịch sử quyết định hủy, chặn, hoàn và rút phải nối được; không xóa bản trước rồi cho các bên tiếp tục theo chỉ dẫn khác nhau.

## 5. Quy tắc quyết định cần dựa trên bằng chứng và phạm vi

Một bộ quyết định gọn có thể dùng các yếu tố sau, không chỉ dùng một điều kiện `status = chưa lấy`:

- **Thẩm quyền:** người đề nghị có quyền với khách hàng, dịch vụ và tập kiện này không?
- **Phạm vi:** yêu cầu áp dụng cả vận đơn hay chỉ các kiện/phần hàng còn mở?
- **Căn cứ nhận giữ:** đã chấp nhận kiện nào, bên giữ được xác nhận gần nhất là ai?
- **Công việc đang hiệu lực:** lấy, xuất, trung chuyển, phát hoặc hoàn nào có thể xung đột?
- **Chất lượng dữ liệu:** có thiết bị mất kết nối, bản tin đến muộn hoặc chứng từ đang tranh chấp không?
- **Kết quả đã phát sinh:** POD, nhận hoàn, thu/nộp tiền nào không được xóa bằng yêu cầu hủy?
- **Điều kiện dịch vụ:** thời điểm có thể hủy, khả năng chặn, yêu cầu phê duyệt và cách xử lý phí nào đã được chốt?

| Mã quyết định minh họa | Điều kiện | Kết quả được phép | Kiểm soát bắt buộc |
| --- | --- | --- | --- |
| Q1 | Chưa nhận, không công việc đang thực hiện, đủ quyền | Hủy phần chưa thực hiện | Chặn nhiệm vụ mới, giữ lịch sử và hiệu lực nhãn |
| Q2 | Nhiệm vụ lấy đang chạy, dữ liệu chưa đủ | Chờ xác minh/thu hồi công việc | Có người xử lý, không thông báo đã hủy hàng thực tế |
| Q3 | Chưa nhận một số kiện, đã nhận các kiện khác | Quyết định tách theo kiện | Tổng hợp kết quả hỗn hợp, không hủy dây chuyền toàn vận đơn |
| Q4 | Đã nhận, chưa giao, có thể chặn | Duyệt thay đổi và yêu cầu chặn/hoàn | Đối tác xác nhận thực thi, theo dõi nhận giữ đến đích |
| Q5 | Đã giao được xác minh | Không hủy hồi tố kết quả giao | Tạo hồ sơ trả sau giao riêng nếu được chấp thuận |
| Q6 | Cùng yêu cầu gửi lại, nội dung không đổi | Trả hồ sơ/kết quả đã có | Không tạo nhiệm vụ hoàn hoặc hoàn tiền lần hai |
| Q7 | Cùng mã yêu cầu nhưng khác tập kiện hoặc chỉ dẫn | Xung đột cần xử lý/phiên bản mới có quy tắc | Giữ bản gốc, không chọn bản đến sau một cách mù quáng |

Điều kiện quyền và phạm vi được kiểm tra khi nhận đề nghị, trước quyết định và ở điểm thực thi phù hợp. Quyền gửi của người yêu cầu không cho họ quyền viết lại bằng chứng của nhân viên hoặc người nhận.

```mermaid
flowchart TD
    A["Tiếp nhận đề nghị đúng phạm vi"] --> B["Kiểm quyền, phiên bản và công việc liên quan"]
    B --> C{"Đủ căn cứ về nhận giữ?"}
    C -->|Chưa| D["Chờ xác minh, giao người xử lý"]
    D --> C
    C -->|Đủ| E{"Đã nhận kiện thực tế?"}
    E -->|Chưa| F["Thu hồi công việc và chặn nhiệm vụ mới"]
    F --> G["Chốt hủy phần chưa thực hiện"]
    E -->|Đã nhận| H{"Đã giao có bằng chứng?"}
    H -->|Có| I["Giữ kết quả giao, xét trả sau giao riêng"]
    H -->|Chưa| J["Duyệt chỉ dẫn chặn hoặc chuyển hoàn"]
    J --> K["Đơn vị đang giữ xác nhận thực hiện"]
    K --> L["Bàn giao và theo dõi luồng hoàn"]
    L --> M["Xác nhận nhận hoàn đúng từng kiện"]
    G --> N["Tổng hợp kết quả và nghĩa vụ tiền riêng"]
    I --> N
    M --> N
```

Sơ đồ mô tả quyết định nghiệp vụ, không bảo đảm một yêu cầu được dừng tức thời. Nếu có bằng chứng mới trong lúc xử lý, phải xem lại đúng nhánh; không đổi toàn bộ hồ sơ chỉ vì một kiện đi sang nhánh khác.

## 6. Nhật ký hủy phải giữ được ý định lẫn việc thực thi

Các thời điểm đều có ý nghĩa riêng. Chúng không được gộp thành một trường “ngày hủy”.

| Dữ kiện | Ý nghĩa cần bảo toàn |
| --- | --- |
| Thời điểm khách đề nghị | Khi khách tạo/gửi ý định; không tự là lúc hãng đã nhận hay chặn |
| Thời điểm hệ thống tiếp nhận | Mốc hệ thống biết đề nghị; dùng giải thích hàng chờ và phản hồi |
| Thời điểm quyết định có hiệu lực | Mốc chỉ dẫn mới được chấp thuận theo quy tắc, có phạm vi và người duyệt |
| Thời điểm đơn vị thực thi xác nhận | Khi nơi đang giữ/đang làm biết và áp dụng kết quả; có thể khác từng bên |
| Thời điểm sự việc thực tế | Nhận kiện, giao, bàn giao hoàn hoặc thu tiền đã xảy ra khi nào |
| Thời điểm chấp nhận bằng chứng | Khi đủ căn cứ để dùng sự việc trong kết luận vận hành |

Một hồ sơ hủy cần nối được: mã yêu cầu và nguồn gửi; yêu cầu/vận đơn gốc; tập kiện; lý do; phiên bản đề nghị và chỉ dẫn; người duyệt; công việc bị thu hồi; phản hồi từng đối tác; bằng chứng kết quả; phần còn mở và chủ xử lý. Mã gửi lại dùng để nhận diện thông điệp, không thay cho mã kiện hay mã lần giao.

### Ba xung đột phải có cách xử lý khác nhau

1. **Bản gửi lại trùng:** cùng ý định và cùng nội dung, không tạo thêm hành động. Lưu lần tiếp nhận để tra soát, trả lại hồ sơ đã có.
2. **Sự kiện đến muộn:** nhân viên nhận lúc 09:04 nhưng máy chủ nhận tin lúc 09:12. Không giả sử kiện được lấy sau khi có lệnh hủy chỉ vì tin đến sau. Xác minh bằng chứng, giữ cả thời điểm xảy ra và thời điểm biết.
3. **Chỉ dẫn trái nhau:** hủy, giao tiếp và đổi địa chỉ cùng tồn tại. Cần xác định phiên bản, phạm vi, thẩm quyền và mức thực thi; không dùng quy tắc “bản mới nhất thắng” để đảo hàng hoặc tiền đã phát sinh.

Nếu hệ thống phát hiện kết luận “hủy chưa nhận” trước đó sai, phải lưu hiệu chỉnh và ảnh hưởng dẫn xuất, không xóa dấu vết quyết định ban đầu. Một thay đổi nhãn trên giao diện chưa đủ; nhiệm vụ lấy/phát, chỉ dẫn đối tác, báo cáo trạng thái và hồ sơ tiền liên quan phải được xử lý đúng phạm vi.

## 7. Ví dụ hoàn chỉnh: một đơn, ba kiện và kết quả hủy hỗn hợp

### 7.1. Dữ kiện và chính sách giả định

Đơn `DH-880`, yêu cầu logistics `YC-880`, vận đơn `VD-880` có ba kiện độc lập:

| Kiện | Phần hàng | COD kế hoạch được duyệt |
| --- | --- | ---: |
| `K-880A` | Một nhóm hàng A | 300.000 đồng |
| `K-880B` | Một nhóm hàng B | 500.000 đồng |
| `K-880C` | Một nhóm hàng C | 200.000 đồng |
| **Tổng** | Ba kiện | **1.000.000 đồng** |

Dịch vụ cho phép giao và xử lý hủy theo kiện; COD của phần giao được thu riêng, không thu cho phần chưa giao. Phí dịch vụ được quyết toán trên hồ sơ khác và không được cấn vào số tiền COD trong ví dụ. Người gửi có quyền đề nghị hủy phần dịch vụ còn mở. Đơn vị vận chuyển chỉ cam kết kết quả chặn sau xác nhận của điểm thực thi, không bảo đảm mọi đề nghị chặn đều thành công.

Điểm lấy ở cùng khu phục vụ với một tuyến giao trực tiếp. Nhiệm vụ lấy `NH-01` và nhiệm vụ giao `LG-880B-01` có định danh khác nhau. Thiết bị của người thực hiện chặng B mất mạng; cấu hình cho phép ghi nhận kết quả ngoại tuyến theo chỉ dẫn đã tải, nên có rủi ro chưa nhận chỉ dẫn chặn. Đây là rủi ro được phát hiện trong tình huống, không phải khuyến nghị áp dụng cho mọi dịch vụ.

### 7.2. Nhật ký nghiệp vụ và quyết định

Các giờ D1 thuộc cùng ngày, cùng múi giờ UTC+07:00. Mốc D2 là ngày kế tiếp.

| Thời điểm xảy ra / tiếp nhận | Bằng chứng hoặc đề nghị | Cách xử lý được phép |
| --- | --- | --- |
| D1 08:30 | Người gửi xác nhận yêu cầu có A, B, C; điều phối `NH-01` | Có danh sách dự kiến, chưa kết luận nhận đủ |
| D1 09:04 và 09:05 / nhận dữ liệu 09:12 | Điểm lấy và nhân viên chấp nhận bàn giao A, B; C chưa đưa ra | Ghi nhận A, B đã vào mạng theo bằng chứng; C chưa được nhận |
| D1 09:08 | Người gửi tạo đề nghị hủy `HUY-01` cho cả ba kiện; máy chủ chưa có kết quả lấy | Tiếp nhận, tạm chặn tạo việc mới; chờ xác minh `NH-01`, không trả “đã hủy cả ba” |
| D1 09:09 | Nguồn gửi lại đúng `HUY-01`, nội dung không đổi | Trả cùng hồ sơ, không tạo yêu cầu thứ hai |
| D1 09:15 | Điểm lấy xác nhận C vẫn tại người gửi; nhiệm vụ không nhận C được đóng | Đủ căn cứ chấp nhận hủy C trước nhận, giữ danh tính và lịch sử C |
| D1 09:18 | Người có quyền duyệt dừng/hoàn A và B; phát chỉ dẫn mới | Có quyết định, nhưng phải theo dõi xác nhận thực thi từng kiện |
| D1 09:20 | Kho đang giữ A xác nhận giữ được A trước xuất | A chặn thành công tại kho; mở bàn giao hoàn, chưa ghi đã nhận hoàn |
| D1 09:22 | Không liên lạc được thiết bị đang thực hiện B | B chưa được xác nhận chặn; chuyển cấp cho điều phối và phản hồi đúng mức chắc chắn |
| D1 10:05 / tiếp nhận 10:20 | Người giao B báo đã giao theo tác vụ cũ, có POD và thu 500.000 đồng; thiết bị vừa kết nối lại | Mở kiểm tra xung đột với chỉ dẫn chặn; không tự xóa POD hay khẳng định B đã hoàn |
| D1 10:30 | Kiểm chứng độc lập chấp nhận POD, người nhận và khoản thu B đúng phạm vi | B đã giao, đề nghị chặn B không thành công; giữ hồ sơ nguyên nhân/chuyển cấp theo quy trình |
| D1 17:00 | Bảng kê nộp tiền B: quỹ nhận 490.000 đồng | Đối chiếu thực thu 500.000, mở thiếu nộp 10.000; không sửa số thu thành 490.000 |
| D2 09:00 | Người gửi ký nhận A theo hồ sơ hoàn `RH-880A`, đúng kiện và tình trạng chấp nhận | Kết thúc luồng hoàn A; không tạo POD giao cho người nhận cuối |

Việc giao B sau quyết định chặn là một **ngoại lệ điều hành cần được điều tra**, không được mô tả là thao tác được phép chỉ vì thiết bị chưa biết lệnh. Cần phân tích phạm vi chỉ dẫn đã duyệt, khả năng truyền nhận, cách cho phép làm ngoại tuyến và trách nhiệm xử lý; không quy kết cá nhân hoặc bồi thường từ bảng dữ liệu học tập.

Nếu người gửi muốn lấy B về sau khi POD đã được xác minh, tạo hồ sơ trả sau giao theo chính sách và sự chấp thuận cần thiết. Không tự đến thu hồi từ người nhận chỉ vì có `HUY-01`. Nhánh trả sau giao đó chưa được thực hiện và không cộng vào kết quả hoàn A.

### 7.3. Sản phẩm đầu ra tại D2 09:00

| Phạm vi | Kết quả hủy/thay đổi | Kết quả hàng đã xác minh | Kết quả COD |
| --- | --- | --- | --- |
| A | Chặn được; hoàn được thực hiện | Người gửi đã nhận hoàn theo `RH-880A` | Không thu COD A; 300.000 kế hoạch không phải tiền đã mất |
| B | Không chặn được; ngoại lệ đã có kết luận về hàng, việc điều tra có thể còn mở | Đã giao theo POD gắn `LG-880B-01`; chưa có trả sau giao | Đã thu 500.000; quỹ nhận 490.000; thiếu nộp 10.000 đang xử lý |
| C | Hủy trước nhận được chấp nhận | Chưa nhận vào mạng; vẫn ở người gửi theo căn cứ đã xác minh | Không thu COD C; không lập nghĩa vụ nộp 200.000 |
| `HUY-01` | Kết quả hỗn hợp theo ba kiện; không đạt mục tiêu dừng mọi phần | Nối được từng kết quả và các công việc còn mở | Không được dùng “đã hủy” để xóa dòng tiền B |
| `VD-880` | Không gán cả vận đơn thành “hủy trước lấy” | Một kiện giao, một kiện nhận hoàn, một kiện chưa nhận đã hủy | COD thực thu 500.000; không phải 1.000.000 hoặc 0 |

Đối chiếu tiền trong phạm vi ví dụ:

- COD kế hoạch ban đầu: `300.000 + 500.000 + 200.000 = 1.000.000 đồng`.
- COD thực thu được chấp nhận: chỉ B, bằng `500.000 đồng`.
- Khoản phải đối chiếu nộp theo các biên nhận đã thu: `500.000 đồng`.
- Quỹ đã xác nhận nhận: `490.000 đồng`.
- Chênh lệch nộp chưa xử lý: `500.000 − 490.000 = 10.000 đồng`.

Không gọi 500.000 của A và C là thiếu nộp: số đó chưa được thu. Cũng chưa đủ dữ kiện để kết luận 490.000 đã chuyển cho chủ hàng. Việc chuyển trả là mốc tài chính khác.

### 7.4. Vì sao thiết kế theo cách này?

1. **Quyết định theo kiện:** A, B, C khác nhận giữ và khả năng dừng; một cờ hủy trên vận đơn sẽ tạo kết luận sai ít nhất ở một nhánh.
2. **Tách đề nghị và kết quả:** `HUY-01` giúp theo dõi ý định người gửi, còn các mốc chặn/hoàn/POD cho biết đã thực hiện được gì; không hứa quá mức khi còn mất liên lạc.
3. **Giữ hai trục thời gian:** dữ liệu nhận A, B đến 09:12 nhưng sự việc có từ 09:04–09:05. Lịch sử không được viết thành “lấy sau hủy” chỉ do thứ tự nhận tin.
4. **Không dùng hủy để xóa tiền:** dù B không còn mục tiêu giao tiếp, khoản đã thu vẫn phải nộp/đối soát; hồ sơ chênh lệch cần chủ xử lý riêng.
5. **Có điểm kết thúc thật:** A chỉ hoàn tất hoàn khi có người gửi chấp nhận nhận lại; C chỉ hủy trước nhận khi đã giải quyết xung đột nhiệm vụ; B cần ghi không chặn được thay vì kéo dài trạng thái chờ vô hạn.

## 8. Bộ tiêu chí nghiệm thu cho luồng hủy

| Tình huống kiểm | Kết quả cần quan sát |
| --- | --- |
| Yêu cầu chưa phân công, không có nhận giữ, người có quyền hủy | Chốt hủy đúng phần chưa thực hiện; không sinh nhiệm vụ mới; lịch sử còn tra được |
| Đang lấy, máy chủ chưa thấy kết quả và chưa có xác nhận thu hồi | Hồ sơ chờ xác minh; phản hồi không khẳng định chưa nhận hoặc đã hủy thành công |
| Một trong nhiều kiện đã nhận | Quyết định theo từng kiện; giữ phần đã nhận và việc hoàn/chặn tương ứng |
| Cùng `HUY-01` gửi lại ba lần, nội dung không đổi | Một hồ sơ nghiệp vụ, một bộ công việc được tạo; có thể lưu ba lần tiếp nhận |
| Cùng mã yêu cầu nhưng tập kiện thay đổi | Phát hiện xung đột hoặc xử lý phiên bản có căn cứ; không mở rộng im lặng |
| Bằng chứng nhận phát sinh trước hủy nhưng đến máy chủ sau | Cập nhật kết luận có lịch sử; không bỏ sự việc hoặc sửa giờ cho vừa trạng thái |
| Đối tác chỉ xác nhận đã nhận thông điệp chặn | Chưa ghi đã giữ được kiện; theo dõi kết quả thực thi riêng |
| Có quyết định hoàn nhưng chưa có bàn giao hoàn | Không ghi đang ở đích hoàn hoặc đã nhận hoàn |
| Một kiện có POD hợp lệ sau xung đột chặn | Lưu sự việc, xác minh và giải quyết ngoại lệ; không xóa POD chỉ để hoàn thành yêu cầu hủy |
| Đã thu COD trước hoặc trong ngoại lệ giao | Khoản thu/nộp còn nguyên; không đặt tổng tiền bằng 0 theo cờ hủy |
| Rút hủy sau khi hàng đã đi luồng hoàn | Kiểm chỉ dẫn và vị trí hiện hành, không tái kích hoạt nhiệm vụ cũ tự động |
| Hồ sơ kết thúc có phần việc tài chính/điều tra chưa xong | Hiển thị rõ hồ sơ liên quan còn mở, chủ xử lý và căn cứ kết thúc phần hủy |

Các tiêu chí cần được thử với cả phản hồi tức thời lẫn chậm, không chỉ tình huống mọi thiết bị luôn kết nối. Tuy nhiên, không được dùng “đã gửi” như bằng chứng tất cả hệ thống đã đồng thuận. Nếu quy trình yêu cầu xác nhận từ nhà thầu, phải nhìn thấy đúng xác nhận ấy.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Có nút hủy là cho hủy mọi trạng thái | Hàng đang giữ bị mất nhiệm vụ xử lý | Tách quyền đề nghị, quyền duyệt và điều kiện thực thi theo kiện |
| Không có scan trên máy chủ thì kết luận chưa lấy | Hủy nhầm kiện đã nhận khi thiết bị mất mạng | Kiểm nhiệm vụ đang chạy và bằng chứng nhận; giữ chờ xác minh khi chưa đủ |
| Xóa đơn/vận đơn sau hủy | Không truy được nhãn, bên giữ hoặc lý do phát sinh phí | Giữ hồ sơ và hiệu lực, chặn sử dụng tiếp thay vì xóa lịch sử |
| Một kiện chặn được thì hủy cả vận đơn | Che khuất kiện đã giao hoặc còn trên chặng | Lưu kết quả từng kiện, tổng hợp thành kết quả hỗn hợp |
| Đối tác trả đã nhận lệnh thì đánh dấu đã hoàn | Hệ thống báo hàng về trong khi còn trên xe | Phân biệt nhận thông điệp, giữ được kiện, bàn giao hoàn và nhận hoàn |
| POD xung đột với hủy thì xóa POD | Mất bằng chứng hàng và tiền thực tế | Mở xác minh; nếu giao được chấp nhận, giữ kết quả và xử lý ngoại lệ chỉ dẫn riêng |
| Hủy thì COD và cước đều bằng 0 | Mất kiểm soát tiền đã thu, nhầm tiền chưa thu với thiếu nộp | Tách kế hoạch, thu, nộp, chuyển trả và phí; chỉ điều chỉnh có căn cứ |
| Khách rút hủy thì khôi phục nguyên nhiệm vụ cũ | Hai bên theo hai chỉ dẫn; kiện đi sai hướng | Kiểm mức thực hiện và ban hành chỉ dẫn mới có liên kết, thu hồi tác vụ xung đột |

## Bài thực hành

### Bài 1 — Trước nhận hay chỉ trước khi máy chủ biết?

Yêu cầu `YC-91` có hai kiện A và B, đã phân công nhiệm vụ lấy `NH-91`. Lúc 09:00, khách đề nghị hủy cả hai. Máy chủ chưa có scan lấy; điện thoại nhân viên mất mạng từ 08:45. Lúc 09:10, nhân viên xác nhận bằng biên bản đã nhận A tại 08:55; B vẫn ở quầy người gửi và không được nhận. Quy tắc cho phép hủy B trước nhận, còn A phải xin chặn/hoàn.

**Yêu cầu đầu ra:** lập bảng kết quả tại 09:00 và sau xác minh 09:10 cho từng kiện; nêu hai thông báo không được gửi cho khách và hai bằng chứng cần giữ. Không tự giả định A đã được hoàn.

### Bài 2 — Hủy một vận đơn có giao một phần và thiếu nộp

Vận đơn `VD-92` gồm C có COD 450.000 đồng và D có COD 250.000 đồng. Dịch vụ cho phép giao theo kiện. C đã giao với POD được xác minh và thực thu 450.000; quỹ nhận 440.000. D chưa giao, hiện do nhà thầu giữ. Người gửi yêu cầu hủy toàn vận đơn. Nhà thầu mới xác nhận nhận thông điệp chặn D, chưa báo có giữ được hay đã vào luồng hoàn.

**Yêu cầu đầu ra:** bảng hàng/tiền cho C và D; số thiếu nộp trong phạm vi dữ kiện; ba điều kiện phải có trước khi đánh dấu D đã nhận hoàn; cách xử lý nếu người gửi muốn nhận lại C.

### Bài 3 — Gửi lại yêu cầu, rút hủy và chỉ dẫn trái nhau

Yêu cầu `HUY-93` cho kiện E được tiếp nhận 14:00. Đối tác xác nhận giữ E tại điểm X lúc 14:08 và bàn giao vào chuyến hoàn `RH-93` lúc 14:15. Khách gửi lại cùng đề nghị lúc 14:02 và 14:06, không đổi nội dung. Lúc 14:20, khách yêu cầu tiếp tục giao địa chỉ cũ; trung tâm chưa biết E đã xuất hoàn vì dữ liệu 14:15 đến 14:25. Chính sách yêu cầu điều phối duyệt mọi đổi hướng sau khi đã xuất chặng.

**Yêu cầu đầu ra:** xác định số hồ sơ hủy và số kết quả chặn; lập quyết định tại 14:20 và sau 14:25; nêu người/bằng chứng cần cho đổi hướng và ba tiêu chí chống chỉ dẫn kép.

### Bài 4 — Rút hủy khi kết quả hoàn đã phát sinh nhưng chưa đồng bộ

Vận đơn `VD-94` có hai kiện F và G, mỗi kiện có COD kế hoạch 200.000 đồng. Dịch vụ giả định cho phép hủy theo kiện; chỉ điều phối được duyệt đổi hướng sau khi đã bàn giao vào chặng hoàn. Chỉ dẫn cũ chỉ hết hiệu lực đối với công việc đi tiếp khi nơi thực thi xác nhận đã áp dụng chỉ dẫn mới; trước xác nhận phải giữ trạng thái chờ, không tạo thêm nhiệm vụ đối nghịch. Đến 14:30, toàn bộ sự việc sau đã có bằng chứng được chấp nhận:

| Sự việc | Thời điểm xảy ra | Máy chủ nhận dữ liệu |
| --- | --- | --- |
| Điều phối duyệt `HUY-94` cho F và G, cả hai được giữ tại kho X | 13:00 | 13:00 |
| X bàn giao F vào chuyến hoàn `RH-F`; G vẫn ở X | 13:40 | 14:10 |
| Người gửi rút đề nghị hủy và xin giao tiếp cả hai | 13:50 | 13:50 |
| Đối tác chỉ phản hồi đã nhận thông điệp xin đổi hướng F | 14:00 | 14:00 |
| Điều phối duyệt chỉ dẫn mới cho G; X xác nhận áp dụng và thu hồi công việc hoàn G | 14:05 | 14:05 |
| G được giao trong lần `LG-G-01`, POD hợp lệ, thực thu 200.000; cùng sự kiện gửi lại hai lần | 14:20 | 14:25 và 14:26 |
| Quỹ nhận tiền G theo bảng kê được xác nhận | 14:30, số tiền 195.000 | 14:30 |

Chưa có xác nhận đổi hướng F từ điểm đang thực thi chặng, cũng chưa có bằng chứng người gửi nhận hoàn F. **Yêu cầu đầu ra:** (a) lập bảng quyết định tại 13:50 và kết quả có căn cứ tại 14:30 cho từng kiện; (b) tính số hồ sơ rút hủy, số lần giao/thu G được tính, tiền thiếu nộp; (c) nêu ba tiêu chí nghiệm thu để ngăn chỉ dẫn kép và không báo hoàn sớm. Không suy ra F đã quay đầu hoặc đã hoàn về.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Phải giải quyết khoảng chưa biết, không coi thiếu quét là chưa lấy.**

   | Mốc chốt | A | B |
   | --- | --- | --- |
   | 09:00 | Chờ xác minh `NH-91`; chưa được khẳng định chưa nhận | Chờ xác minh phạm vi cùng nhiệm vụ; chưa chốt hủy chỉ bằng màn hình |
   | Sau xác minh 09:10 | Đã nhận thực tế 08:55; xử lý xin chặn/hoàn theo thẩm quyền, chưa có kết quả hoàn | Có căn cứ chưa nhận; có thể chấp nhận hủy trước nhận sau kiểm quyền và đóng phần nhiệm vụ liên quan |

   Hai thông báo không được gửi là “chưa lấy cả hai kiện” và “đã trả lại cả hai kiện”. Bằng chứng cần giữ ít nhất gồm đề nghị hủy kèm phạm vi/thời điểm và biên bản nhận A kèm thời điểm xảy ra/tiếp nhận. Liên kết thêm xác nhận B vẫn ở điểm gửi và kết quả đóng công việc không nhận B. Lý do là dữ liệu 09:10 làm rõ sự việc 08:55 chứ không biến nó thành lần nhận mới sau hủy.

2. **Bài 2 — Hủy phần chưa giao không xóa kết quả đã giao và tiền đã thu.**

   | Kiện | Kết quả hàng và cách xử lý | Kết quả tiền |
   | --- | --- | --- |
   | C | Giữ POD đã xác minh; không hủy hồi tố. Nếu muốn lấy lại, mở hồ sơ trả sau giao với điều kiện/chấp thuận cần thiết | Thực thu 450.000; quỹ nhận 440.000; thiếu nộp 10.000 |
   | D | Mới có xác nhận nhận thông điệp; chưa có kết quả chặn hay nhận hoàn. Nhà thầu vẫn là bên giữ được xác nhận gần nhất | Chưa có thực thu; 250.000 kế hoạch không phải thiếu nộp |

   Thiếu nộp của dữ kiện là `450.000 − 440.000 = 10.000 đồng`; chưa có căn cứ rằng quỹ đã chuyển tiền cho chủ hàng. Trước khi chốt D đã nhận hoàn cần (1) chỉ dẫn hoàn đúng thẩm quyền/phạm vi/đích, (2) chuỗi bàn giao và vận chuyển thực tế nối được D, (3) bên nhận hoàn xác nhận đúng kiện và tình trạng theo điều kiện đã chấp thuận. Nhận thông điệp không đáp ứng ba điều kiện đó.

3. **Bài 3 — Một ý định có nhiều lần gửi và mức thực thi phải được xác minh.** Ba lần gửi cùng `HUY-93` tạo **một hồ sơ hủy**, có **một kết quả giữ E lúc 14:08**. Không đếm bàn giao hoàn 14:15 thành kết quả chặn thứ hai.

   | Mốc chốt | Quyết định có căn cứ |
   | --- | --- |
   | 14:20 | Tiếp nhận ý định giao tiếp; giữ chờ xác minh mức thực thi, chưa tự khôi phục tác vụ giao cũ |
   | Sau 14:25 | Biết E đã được bàn giao hoàn lúc 14:15; chuyển yêu cầu đổi hướng cho điều phối duyệt, xác định điểm có thể thực hiện và chờ đối tác xác nhận chỉ dẫn hiệu lực |

   Cần người gửi có quyền đề nghị, điều phối có quyền duyệt, điểm đang giữ/đối tác đang vận chuyển và bằng chứng bàn giao `RH-93` cùng phản hồi áp dụng chỉ dẫn mới. Ba tiêu chí có thể kiểm là: không tạo nhiệm vụ giao mới trước đủ duyệt/xác nhận theo quy tắc; không có hai chỉ dẫn giao và hoàn đối nghịch cùng được phép thực thi cho E; lịch sử bàn giao 14:15 còn nguyên khi rút hủy. Điểm quyết định không phải thông điệp nào đến sau mà là thực tế đã làm đến đâu.

4. **Bài 4 — Rút hủy không tự đổi đường đi của F, còn kết quả G chỉ được ghi một lần.**

   | Kiện | Tại 13:50 | Tại 14:30 sau khi chấp nhận đủ bằng chứng |
   | --- | --- | --- |
   | F | Tiếp nhận ý định rút hủy; cần xác minh mức thực thi vì dữ liệu chuyến hoàn chưa về, không tự khôi phục giao | Đã bàn giao chặng hoàn từ 13:40; đề nghị đổi hướng mới có ACK thông điệp, chưa có xác nhận áp dụng. Chưa có nhận hoàn; không báo đã quay đầu |
   | G | Chờ quyết định giao tiếp và thu hồi công việc hoàn, chưa tự cho giao | Chỉ dẫn mới được duyệt và X xác nhận lúc 14:05; giao `LG-G-01` hợp lệ, thu 200.000; công việc hoàn xung đột đã bị thu hồi |

   Có **một hồ sơ rút hủy cho phạm vi F/G** theo đề nghị 13:50; hai bản gửi cùng kết quả G chỉ được tính **một lần giao, một khoản thu 200.000**. Quỹ nhận 195.000 nên thiếu nộp `200.000 − 195.000 = 5.000 đồng`. COD F chưa thu không phải thiếu nộp; chưa có chứng từ chuyển tiền cho chủ hàng.

   Ba tiêu chí nghiệm thu: (i) gửi lại POD/khoản thu G không tạo lần giao hoặc khoản phải nộp thứ hai; (ii) ACK đổi hướng F không kích hoạt tác vụ giao đối nghịch khi chưa đủ quyết định và xác nhận tại điểm thực thi, lịch sử `RH-F` vẫn tra được; (iii) F chỉ thành đã nhận hoàn sau chứng từ nhận hoàn hợp lệ, còn hồ sơ thiếu nộp G giữ riêng người xử lý và số 5.000. Bảng có thể kết thúc phần giao G nhưng không được đóng chung mọi việc của F/G theo một cờ “đã rút hủy”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trạng thái “chưa lấy” trên máy chủ không luôn đủ để chấp nhận hủy khi có nhiệm vụ lấy đang chạy?
2. Xác nhận đã nhận thông điệp chặn khác xác nhận đã giữ được kiện ở điểm nào?
3. Vì sao một yêu cầu hủy cả vận đơn có thể kết thúc với kết quả hỗn hợp theo kiện?
4. Khi POD được xác minh sau lúc phát chỉ dẫn chặn, có được xóa POD để hoàn thành yêu cầu hủy không?
5. Rút đề nghị hủy sau khi đã xuất hoàn cần kiểm tra thêm những gì trước khi giao tiếp?
6. Khi kiện chưa giao có COD kế hoạch 300.000 đồng, còn kiện đã giao thực thu 500.000 và quỹ nhận 490.000, số thiếu nộp có phải 310.000 không? Vì sao?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Không thấy bản quét chỉ phản ánh dữ liệu tại mốc đó; nhân viên có thể nhận kiện ngoại tuyến. Phải đối chiếu công việc, điểm lấy và bằng chứng để tránh hủy một phần hàng đã vào mạng.
2. ACK thông điệp chứng minh một hệ thống đã tiếp nhận chỉ dẫn, chưa chứng minh hàng vật lý đã được giữ. Kết quả chặn cần xác nhận thực thi đúng kiện, địa điểm và chỉ dẫn hiệu lực.
3. Từng kiện có thể chưa nhận, còn chặn được hoặc đã giao; quyền và khả năng dừng khác nhau. Phải tổng hợp từ kết quả từng kiện, không dùng một kiện đại diện cho toàn bộ vận đơn.
4. Không. Cần lưu POD và xung đột, kiểm chứng sự việc rồi xử lý ngoại lệ điều hành; nếu kết quả giao hợp lệ thì giữ hàng/tiền thực tế, xét trả sau giao riêng nếu được chấp thuận.
5. Kiểm bên đang giữ và mức thực hiện, vị trí có thể đổi hướng, thẩm quyền duyệt, khả năng của đối tác và phản hồi áp dụng chỉ dẫn mới. Nếu không kiểm, tác vụ cũ có thể vẫn chạy trong khi tác vụ mới tạo chỉ dẫn kép.
6. Không; thiếu nộp là `500.000 − 490.000 = 10.000 đồng`. Số 300.000 chưa từng được thu không thuộc khoản phải nộp theo biên nhận thực thu; không cộng tiền kế hoạch vào chênh lệch nộp.

</details>

## Checklist nghiệm thu

- [ ] Yêu cầu hủy chỉ rõ khách, nguồn, phiên bản và tập kiện chịu ảnh hưởng, không chỉ mã đơn tổng.
- [ ] Quyền đề nghị, quyền duyệt và quyền thực thi được kiểm ở đúng cổng; mỗi quyết định có chủ thể và căn cứ.
- [ ] Nhiệm vụ lấy đang chạy hoặc mất kết nối không bị coi là bằng chứng chưa nhận; phần chưa rõ có hồ sơ xác minh.
- [ ] Hủy trước nhận chặn được công việc mới và thu hồi công việc xung đột theo xác nhận cần thiết, không xóa hồ sơ cũ.
- [ ] Phản hồi phân biệt tiếp nhận, được duyệt, nhận thông điệp và chặn thành công; không hứa dừng hàng khi chưa có căn cứ.
- [ ] Kết quả hủy được giữ theo kiện và tổng hợp hỗn hợp khi cần; một POD không đại diện mọi kiện.
- [ ] Hoàn được theo dõi đến xác nhận nhận hoàn đúng phạm vi, không kết thúc ngay khi gửi lệnh hoặc xuất chặng.
- [ ] Rút hủy/đổi hướng không tự khôi phục tác vụ cũ và không cho hai chỉ dẫn đối nghịch cùng thực thi.
- [ ] Bản tin trùng, dữ liệu muộn và hiệu chỉnh giữ được thời điểm, nguồn và lịch sử, không tạo giao/thu/hoàn trùng.
- [ ] POD, COD thực thu, tiền nộp, tiền chuyển trả và phí được đối chiếu riêng; phần tài chính/điều tra còn mở có người xử lý.

## 9. Ghi nhớ khi thiết kế yêu cầu hủy

Luồng hủy tốt phải trả lời được năm câu: **hủy phạm vi nào, căn cứ hàng thực tế là gì, ai đã chấp thuận, bên thực hiện đã làm được gì và việc hàng/tiền nào còn mở**. Trước lấy, trọng tâm là ngăn công việc chưa thực hiện và xử lý cạnh tranh với nhận hàng. Sau bàn giao, trọng tâm chuyển sang chỉ dẫn, nhận giữ, khả năng chặn và chuỗi hoàn có bằng chứng.

Đừng làm màn hình “hủy thành công” bằng cách xóa sự việc. Một kết quả hỗn hợp được giải thích rõ và có người xử lý đáng tin cậy hơn một cờ hủy xanh trong khi kiện, POD và COD vẫn tồn tại ở các hệ thống khác.

## Tài liệu tham khảo

- [UPS Việt Nam — How To Void a UPS Shipment](https://www.ups.com/vn/en/support/shipping-support/view-void-shipments): tham khảo phạm vi vô hiệu hóa kiện chưa gửi và cách hãng thể hiện kết quả; không dùng thao tác vô hiệu nhãn để suy hàng trong mạng đã quay về.
- [UPS — Delivery Intercept](https://www.ups.com/us/en/support/tracking-support/change-delivery-options/delivery-intercept): đối chiếu ví dụ dịch vụ thay đổi chỉ dẫn đối với kiện đủ điều kiện trước giao, gồm chuyển trả người gửi; điều kiện của UPS không phải quy tắc mặc định cho mọi mạng logistics.
- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra cứu dữ liệu sự kiện theo đối tượng, địa điểm, thời điểm và bối cảnh khi thiết kế nhật ký nhận giữ; mô hình hủy và COD trong bài là quy tắc học tập riêng.
