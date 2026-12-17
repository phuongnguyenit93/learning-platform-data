# Phân biệt yêu cầu đã gửi, đối tác đã nhận và công việc đã thực hiện

> **Trọng tâm bài học:** Tách xác nhận truyền tin, xác nhận nhận việc và bằng chứng thực hiện để người vận hành biết chính xác hàng hóa, công việc và tiền COD đang ở đâu. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái trong phạm vi đối tượng và hành động mà bằng chứng hợp lệ xác nhận; thiếu phản hồi không đồng nghĩa thất bại, còn nhận dữ liệu không đồng nghĩa đã làm xong.

Trong logistics, thông báo “gửi thành công” có thể xuất hiện rất lâu trước khi một kiện hàng được lấy khỏi kho. Nếu màn hình gộp hai việc này thành một trạng thái “thành công”, nhân viên kho có thể ngừng theo dõi một yêu cầu chưa được đối tác tiếp nhận; chăm sóc khách hàng có thể hứa rằng hàng đã được lấy trong khi mới có lệnh lấy hàng; kế toán có thể cho rằng tiền COD đã về chỉ vì có thông báo giao hàng.

Bài học này tập trung vào cách phân tích ý nghĩa nghiệp vụ của từng xác nhận trong luồng dữ liệu giữa hệ thống quản lý đơn, kho, trung chuyển, giao nhận và đối soát. Mục tiêu là trả lời được ba câu hỏi riêng biệt: **hệ thống của ta đã gửi điều gì, đối tác đã xác nhận điều gì và có bằng chứng nào cho công việc thực tế**. Công nghệ chỉ được xét ở mức ảnh hưởng đến quyết định vận hành và trách nhiệm bàn giao.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại xác nhận gửi, xác nhận nhận, chấp nhận xử lý và kết quả thực hiện.
- Xác định đúng đối tượng, phạm vi, thời điểm và nguồn bằng chứng của một trạng thái.
- Đề xuất quy tắc khi có giao một phần, quét trùng, thông tin đến sai thứ tự, mất kết nối hoặc chênh lệch COD.
- Viết tiêu chí nghiệm thu giúp màn hình và báo cáo không biến “chưa biết” thành “thất bại” hay “đã hoàn thành”.

## 1. Ba mốc chính và hai tầng bên trong xác nhận nhận

Một yêu cầu nghiệp vụ là đề nghị một bên thực hiện một công việc xác định, chẳng hạn tiếp nhận vận chuyển hai kiện, chuẩn bị xuất kho, nhận bàn giao một chuyến trung chuyển hoặc thực hiện một lần giao. Việc truyền yêu cầu và việc làm ngoài hiện trường có vòng đời khác nhau.

| Mốc | Ý nghĩa cần thống nhất | Bằng chứng phù hợp | Chưa được suy ra |
|---|---|---|---|
| Yêu cầu đã gửi | Phía gửi đã chuyển yêu cầu sang kênh tích hợp theo tiêu chí gửi đã thỏa thuận | Nhật ký gửi có mã yêu cầu, đích nhận, phiên bản và thời điểm | Đối tác đã lưu, đã đồng ý hoặc đã làm |
| Đầu mối kỹ thuật đã nhận | Điểm tiếp nhận của đối tác hoặc kênh trung gian đã xác nhận nhận dữ liệu | Phản hồi kỹ thuật có thể liên kết về yêu cầu | Ứng dụng nghiệp vụ đã có công việc hợp lệ |
| Ứng dụng đối tác đã ghi nhận | Đối tác xác nhận đã lưu yêu cầu để kiểm tra hoặc xử lý | Mã tham chiếu phía đối tác và xác nhận ghi nhận theo hợp đồng tích hợp | Yêu cầu đã được chấp nhận hay đã được bố trí nguồn lực |
| Đối tác đã chấp nhận xử lý | Yêu cầu vượt qua kiểm tra nghiệp vụ và được đưa vào quy trình thực hiện | Kết quả chấp nhận có phạm vi, phiên bản và mã công việc | Hàng đã được lấy, đã qua cổng kho hoặc đã giao |
| Công việc đã thực hiện | Một hành động nghiệp vụ xác định đã xảy ra đối với đúng đối tượng | Nhật ký quét hợp lệ, chứng từ bàn giao, bằng chứng giao hàng hoặc bằng chứng tài chính tương ứng | Các hành động kế tiếp và nghĩa vụ khác đều đã hoàn tất |

Ba mốc lớn thường được gọi ngắn là “đã gửi”, “đã nhận”, “đã làm”. Khi phân tích, phải tách rõ các tầng ở giữa. “Đối tác đã nhận” có thể chỉ là máy chủ nhận dữ liệu, cũng có thể là bộ phận nghiệp vụ nhận việc. Nếu hai bên dùng cùng một từ cho hai nghĩa khác nhau, báo cáo tỷ lệ thành công sẽ thiếu giá trị điều hành.

Một mã phản hồi HTTP như `200` hay `202`, một dòng “ACK” hoặc một nhãn “OK” không tự cung cấp đầy đủ ý nghĩa nghiệp vụ. BA phải hỏi chính phản hồi đó xác nhận việc gì theo thỏa thuận tích hợp. Có hệ thống phản hồi sau khi lưu yêu cầu, có hệ thống phản hồi sau kiểm tra nghiệp vụ. Không áp đặt một cách hiểu chung cho mọi đối tác.

### Ví dụ: yêu cầu lấy hàng

Kho gửi yêu cầu lấy hai kiện cho đối tác vận chuyển. Chuỗi bằng chứng có thể là:

```mermaid
flowchart TD
    A["Gửi yêu cầu R01 lấy hai kiện"] --> B["Điểm tiếp nhận xác nhận dữ liệu"]
    A --> C["Hết thời gian chờ: chưa rõ kết quả"]
    C --> D["Tra cứu R01 trước khi yêu cầu làm lại"]
    D --> E["Ứng dụng đã ghi nhận R01, tạo J01"]
    B --> E
    E --> F{"Kết quả kiểm tra nghiệp vụ?"}
    F -->|Từ chối| G["Lưu lý do và phạm vi bị từ chối"]
    F -->|Chấp nhận| H["Điều phối nhận J01, chờ bàn giao"]
    H --> I["Kiểm tra danh sách kiện thực nhận và H01"]
    I --> J["Xác nhận bàn giao đúng các kiện có bằng chứng"]
```

Nhánh tra cứu chỉ đi tới “đã ghi nhận” khi có xác nhận phù hợp; nếu chưa tìm được kết quả thì tiếp tục giữ “chưa rõ” và xử lý ngoại lệ. Chỉ mốc cuối, khi H01 xác nhận đủ hai kiện theo quy tắc đã thống nhất, mới cho phép ghi nhận “đã bàn giao hai kiện”. Nếu mới có J01, màn hình nên thể hiện “đã ghi nhận yêu cầu lấy hàng”, thay vì “đã lấy hàng”. Nếu nhân viên chỉ nhận một kiện thì kết quả phải giới hạn ở kiện đó, dù R01 ban đầu yêu cầu hai kiện.

## 2. Xác định đúng đối tượng trước khi đặt tên trạng thái

Trong module logistics, cần phân biệt tối thiểu bốn đối tượng sau:

| Đối tượng | Dùng để theo dõi | Ví dụ trong bài |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán hoặc yêu cầu phục vụ của khách hàng | Đơn DH701 gồm hai phần hàng |
| Kiện hàng | Đơn vị đóng gói được định danh và xử lý vật lý | Kiện K701A và K701B |
| Vận đơn | Hồ sơ vận chuyển liên kết người gửi, người nhận, phạm vi dịch vụ và các kiện theo mô hình đã chọn | Vận đơn VD701 liên kết hai kiện |
| Lần giao | Một lần thực hiện việc giao đối với phạm vi hàng cụ thể | Lần giao LG701-1 mang hai kiện; LG701-2 chỉ mang kiện còn lại |

Quan hệ giữa đơn, kiện và vận đơn tùy mô hình doanh nghiệp. Một đơn có thể tách thành nhiều kiện; việc tách hoặc gộp vận đơn phải theo quy tắc đã thống nhất. Không suy rằng mỗi đơn luôn có đúng một kiện hoặc một vận đơn. Trong ví dụ của bài, một đơn được liên kết với một vận đơn có hai kiện để dễ theo dõi, không phải quy tắc chung của mọi hệ thống.

Ngoài các đối tượng vận hành còn có:

- **Yêu cầu logic:** việc muốn đối tác thực hiện, ví dụ tạo công việc lấy hàng cho VD701 phiên bản 1.
- **Lượt gửi:** một lần truyền yêu cầu. Một yêu cầu logic có thể có nhiều lượt gửi do lỗi kết nối.
- **Công việc phía đối tác:** hồ sơ để đối tác điều phối và thực hiện, có mã tham chiếu riêng.
- **Sự kiện thực tế:** một hành động đã xảy ra, như quét kiện tại cửa xuất hoặc xác nhận một lần giao.
- **Chứng từ hoặc bảng kê:** tập hợp bằng chứng cho bàn giao hàng, giao nhận, thu tiền hay nộp tiền.

Các mã trên phục vụ các câu hỏi khác nhau. Mã lượt gửi giúp xem lần truyền nào lỗi; mã yêu cầu logic giúp ngăn tạo hai công việc giống nhau khi gửi lại; mã sự kiện giúp nhận ra cùng một lần quét được đồng bộ nhiều lần. Không dùng một mã duy nhất rồi mặc nhiên coi mọi bản tin có cùng mã là trùng nhau.

### Phạm vi xác nhận phải cụ thể

Câu “VD701 đã được xử lý” chưa đủ để ra quyết định. Cần biết:

1. Xử lý ở bước nào: tạo công việc, nhận tại kho, chia tuyến, bàn giao trung chuyển hay giao người nhận?
2. Đối với toàn bộ vận đơn, một kiện hay một phần số lượng trong kiện?
3. Thuộc phiên bản yêu cầu nào và lần giao nào?
4. Kết quả là hoàn tất, hoàn tất một phần, từ chối hay đang chờ xác minh?
5. Có kèm nghĩa vụ thu tiền, hoàn chứng từ hoặc xử lý kiện còn lại không?

Một xác nhận “đã nhận VD701” chỉ có thể áp dụng cho cả hai kiện nếu nội dung và bằng chứng thật sự bao phủ cả K701A và K701B. Khi bảng kê chỉ có K701A, trạng thái tổng hợp phải biểu thị đã nhận một phần và giữ K701B ở trạng thái phù hợp.

## 3. Mô hình theo dõi: tách truyền tin, xử lý và bằng chứng thực hiện

Một trạng thái chung thường không đủ để mô tả toàn bộ tình hình. Nên phân tích ít nhất ba trục độc lập, sau đó mới thiết kế cách hiển thị tổng hợp.

| Trục | Những giá trị minh họa | Quyết định vận hành được hỗ trợ |
|---|---|---|
| Truyền và ghi nhận yêu cầu | Chưa gửi; đã gửi, chờ xác nhận; đã ghi nhận; lỗi gửi đã xác định; chưa rõ kết quả | Có cần tra cứu, gửi lại hay chuyển xử lý ngoại lệ? |
| Xử lý nghiệp vụ yêu cầu | Chờ kiểm tra; chấp nhận; từ chối có lý do; chờ bổ sung; đang thực hiện | Kho có thể chuẩn bị bàn giao chưa? Ai cần bổ sung dữ liệu? |
| Kết quả và bằng chứng thực hiện | Chưa có bằng chứng; hoàn tất một phần; đủ bằng chứng; bằng chứng mâu thuẫn | Có thể đóng công việc, chuyển trách nhiệm hàng hoặc xác nhận dịch vụ chưa? |

Đối với giao nhận có COD, cần thêm trục tài chính: chưa phát sinh khoản phải thu, đã ghi nhận khoản thu, đã nộp tiền, đã đối soát khớp hoặc đang chênh lệch. Giao hàng và thu tiền có liên quan nhưng không thay thế bằng chứng của nhau.

Các giá trị trong bảng là mô hình phân tích minh họa. Doanh nghiệp cần chọn bộ trạng thái phù hợp quy trình thực tế và định nghĩa điều kiện vào, điều kiện ra cho mỗi trạng thái.

### Phân biệt từ chối, thất bại và chưa rõ

- **Từ chối nghiệp vụ:** đối tác đã nhận đúng yêu cầu và trả lời không chấp nhận, chẳng hạn khu vực ngoài phạm vi phục vụ. Cần lưu lý do và phạm vi bị từ chối.
- **Thất bại thực hiện:** công việc đã được nhận nhưng một lần thực hiện có kết quả không thành công, chẳng hạn lần giao không gặp người nhận. Điều này không tự hủy vận đơn hoặc mọi lần giao tiếp theo.
- **Lỗi truyền đã xác định:** có đủ căn cứ rằng một lượt gửi không đạt tiêu chí truyền đã thống nhất. Việc kết luận yêu cầu logic chưa tồn tại phía đối tác vẫn phụ thuộc điểm lỗi và cam kết của kênh.
- **Chưa rõ kết quả:** chưa nhận được phản hồi đủ tin cậy để biết đối tác đã ghi nhận hay đã làm. Trạng thái này đòi hỏi kiểm tra, không phải một kết luận thất bại.

Một yêu cầu hết thời gian chờ phản hồi có thể đã được đối tác nhận, thậm chí công việc đã bắt đầu. Nếu biến “hết thời gian chờ” thành “chưa tạo công việc” rồi phát sinh công việc mới, hai nhân viên có thể cùng được cử đến một kho. Chiều ngược lại, nếu coi việc gửi thành công là đủ để ngừng giám sát, yêu cầu thất lạc có thể không được phát hiện.

### Trạng thái hiển thị và dữ kiện gốc

Màn hình có thể có một nhãn tổng hợp để nhân viên dễ đọc, nhưng dữ kiện gốc cần được giữ riêng. Ví dụ:

> Đã giao K701A; K701B chờ giao lại. Có bằng chứng giao K701A. Tiền COD của phần đã giao đang chờ nộp.

Thông tin này hữu ích hơn nhãn “thành công một phần” đứng một mình. Không nên dùng việc sửa nhãn tổng hợp để xóa lịch sử cũ, che mất xác nhận trái chiều hoặc tạo bằng chứng chưa tồn tại.

## 4. Hợp đồng bằng chứng cho từng mốc nghiệp vụ

BA không chỉ hỏi “đối tác gửi những trường nào” mà cần thống nhất điều kiện để dữ liệu đó được dùng cho quyết định vận hành. Có thể gọi tập thỏa thuận này là **hợp đồng bằng chứng**: mỗi bên biết điều gì được xác nhận, ai chịu trách nhiệm xác nhận và khi nào cần kiểm tra bổ sung.

### 4.1. Những thông tin tối thiểu cần phân tích

| Nhóm thông tin | Câu hỏi cần trả lời | Tác dụng |
|---|---|---|
| Định danh liên kết | Mã yêu cầu logic, phiên bản, lượt gửi, mã công việc đối tác và mã sự kiện có vai trò gì? | Ghép đúng phản hồi, phân biệt gửi lại với công việc mới |
| Đối tượng và phạm vi | Đơn, vận đơn, danh sách kiện, số lượng và lần giao nào? | Tránh hoàn tất nhầm toàn bộ khi chỉ có một phần |
| Ý nghĩa kết quả | Nhận dữ liệu, chấp nhận xử lý hay xác nhận một hành động thực tế? | Ngăn suy diễn vượt quá bằng chứng |
| Nguồn và trách nhiệm | Đơn vị, bộ phận hoặc vai trò nào phát hành? Nguồn nào có quyền xác nhận mốc nào? | Xác định nơi đối chiếu và người xử lý tranh chấp |
| Thời gian | Sự việc xảy ra lúc nào, nguồn ghi nhận lúc nào, hệ thống ta nhận lúc nào? | Xử lý chậm đồng bộ và cập nhật sai thứ tự |
| Bằng chứng liên quan | Bản ghi quét, biên bản bàn giao, bằng chứng giao hàng hay bảng kê nào? | Cho phép truy vết và kiểm tra tính đầy đủ |
| Ngoại lệ và điều chỉnh | Vì sao từ chối, thiếu kiện, thiếu bằng chứng hoặc sửa kết quả? | Tránh biến ngoại lệ thành hoàn tất mặc định |

Thời điểm **xảy ra sự việc** khác thời điểm **hệ thống nhận thông tin**. Khi thiết bị mất kết nối, một lần quét lúc 10:05 có thể chỉ được nhận ở hệ thống lúc 10:40. Cần giữ cả hai thay vì sửa giờ xảy ra thành 10:40. Nếu đồng hồ thiết bị sai hoặc nguồn chưa đáng tin, thời gian đó phải được đánh dấu để kiểm tra, không được dùng máy móc làm cơ sở duy nhất để sắp xếp mọi trạng thái.

### 4.2. Bằng chứng phải phù hợp với hành động

| Hành động muốn xác nhận | Bằng chứng cần phân tích | Giới hạn cần nêu rõ |
|---|---|---|
| Tạo công việc lấy hàng | Mã công việc và kết quả ghi nhận/chấp nhận phía đối tác | Chưa chứng minh hàng đã rời kho |
| Bàn giao kiện từ kho cho đơn vị vận chuyển | Danh sách kiện, kết quả đối chiếu, xác nhận của các vai trò bàn giao theo quy trình | Quét nội bộ để gom hàng có thể chỉ chứng minh bước chuẩn bị |
| Nhận tại điểm trung chuyển | Nhật ký nhận theo kiện, chuyến/bảng kê và sai lệch nếu có | “Đã xuất khỏi điểm trước” chưa chứng minh “điểm sau đã nhận đủ” |
| Hoàn tất một lần giao | Kết quả theo kiện/số lượng, mã lần giao, bằng chứng giao hàng hợp lệ theo dịch vụ | Một thông báo kết thúc tuyến chưa chứng minh mọi kiện đều giao được |
| Thu và nộp COD | Khoản phải thu tương ứng phần giao, bản ghi thu, bảng kê nộp và kết quả đối chiếu tiền | Bằng chứng giao hàng không tự chứng minh tiền đã được nộp hoặc đối soát khớp |
| Nhận hàng hoàn | Phạm vi hàng hoàn và xác nhận nhận tại điểm đích | “Đã tạo lệnh hoàn” chưa chứng minh hàng hoàn đã nhập kho |

Bằng chứng giao hàng, thường gọi là POD, có thể gồm xác nhận điện tử hoặc tham chiếu chứng từ theo mô hình dịch vụ. Không phải mọi dịch vụ đều yêu cầu cùng một loại POD. BA phải quy định thế nào là đủ, thiếu và không hợp lệ; ai có quyền xử lý ngoại lệ. Chỉ hiển thị dữ liệu cần thiết cho từng vai trò, tránh đưa đầy đủ thông tin cá nhân của người nhận vào mọi màn hình đối soát.

### 4.3. Quy tắc khi bằng chứng đến chậm hoặc bị điều chỉnh

Nếu đối tác báo đã giao nhưng POD chưa đến, có thể dùng hai thuộc tính: “đối tác báo đã giao” và “chưa đủ bằng chứng xác nhận”. Màn hình cần cho biết đây là một thông báo có nguồn, thay vì khẳng định chưa giao hoặc đã hoàn tất mọi nghĩa vụ. Quyết định tạm ghi nhận dịch vụ đến đâu phải theo quy trình được duyệt.

Nếu sau đó có điều chỉnh, giữ bản ghi cũ, nguồn cũ và liên kết bản điều chỉnh với lý do, người/đơn vị xử lý và phạm vi ảnh hưởng. Nếu thông tin mới trái ngược bằng chứng đã chốt, mở ngoại lệ kiểm tra thay vì lặng lẽ thay thế lịch sử. Một yêu cầu hủy được gửi đi cũng chưa đủ chứng minh công việc đã dừng; phải xét phản hồi hủy và công việc đã xảy ra trước khi hủy có hiệu lực.

## 5. Sản phẩm mẫu: hai kiện và giao một phần

Toàn bộ dữ liệu dưới đây là tình huống học tập giả định. Hàng là hàng tiêu dùng thông thường, không có yêu cầu vận chuyển đặc biệt. Các quy tắc giao một phần và COD được giả định đã được bên gửi chấp thuận cho tình huống này.

### 5.1. Dữ kiện và quy tắc đã thỏa thuận

- Đơn DH701 liên kết vận đơn VD701 gồm K701A và K701B.
- Khoản COD gắn với phần hàng trong K701A là 300.000 đồng; K701B là 200.000 đồng. Tổng COD của đơn là 500.000 đồng, không gồm phí vận chuyển trong ví dụ.
- Được phép giao một phần. Khi chỉ giao K701A, khoản phải thu của lần giao đó là 300.000 đồng, không phải 500.000 đồng. Nếu không có thỏa thuận giao một phần này, không được tự phân bổ COD theo suy đoán.
- Bàn giao kho hoàn tất theo từng kiện khi kiện có trong danh sách thực nhận được xác nhận theo quy trình bàn giao. Quét gom hàng chưa chuyển trách nhiệm giữ hàng.
- Một lần giao hoàn tất về mặt dịch vụ cho phần hàng đã giao khi đủ kết quả theo kiện và POD theo quy trình giả định. Phần chưa giao tiếp tục được theo dõi riêng.
- Ghi nhận nhân viên đã thu tiền, ghi nhận đã nộp tiền và ghi nhận đối soát khớp là ba mốc tài chính khác nhau.

### 5.2. Chuỗi sự việc

Tất cả thời điểm trong bảng thuộc cùng một ngày và cùng múi giờ vận hành. “Nhận tin” là lúc hệ thống bên gửi nhận dữ liệu tương ứng.

| Xảy ra | Nhận tin | Dữ kiện | Kết luận được phép |
|---|---|---|---|
| 08:00 | 08:00 | Bên gửi phát yêu cầu R701 phiên bản 1 để tiếp nhận vận chuyển hai kiện | Đã gửi R701, chờ xác nhận phù hợp |
| 08:01 | 08:01 | Điểm tiếp nhận trả xác nhận kỹ thuật cho R701 | Điểm tiếp nhận có dữ liệu; chưa kết luận đã tạo công việc |
| 08:03 | 08:04 | Ứng dụng đối tác xác nhận R701 được chấp nhận, tạo J701 | Đối tác đã nhận việc vận chuyển; hàng vẫn chưa được chứng minh là đã bàn giao |
| 09:00 | 09:01 | Bàn giao H701 có đủ K701A và K701B, có xác nhận theo quy trình | Đã bàn giao đủ hai kiện cho bên vận chuyển |
| 10:05 | 10:40 | Sự kiện E701A ghi nhận K701A được nhận ở điểm trung chuyển, đồng bộ chậm | K701A đã được nhận tại điểm đó lúc 10:05; không suy ra K701B cũng được nhận |
| 10:06 | 10:41 | Sự kiện E701B ghi nhận K701B được nhận ở cùng điểm trung chuyển | Đã có xác nhận nhận đủ hai kiện tại điểm này |
| 14:00 | 14:30 | LG701-1 giao được K701A, có POD hợp lệ; K701B giao không thành công và đang được nhân viên giao giữ theo quy trình. Bản ghi thu tiền của lần giao ghi 300.000 đồng | K701A đã giao; K701B chờ xử lý tiếp; đã ghi nhận thu 300.000 đồng, chưa xác nhận nộp tiền |
| 14:10 | 14:12 | Bản tin kết thúc lần giao báo “một phần”, POD đang đồng bộ | Tại 14:12 mới có thông báo giao một phần, chưa đủ hồ sơ để chốt bằng chứng theo quy trình giả định |
| 14:00 | 14:32 | Bản tin lặp của sự kiện giao K701A đã nhận ở 14:30, cùng mã sự kiện | Ghi nhận nhận lặp; không tăng số kiện giao hay số tiền thu |
| 17:00 | 17:10 | Bảng kê nộp tiền BK701 ghi 290.000 đồng cho khoản thu của LG701-1; không có điều chỉnh hay khấu trừ được duyệt | Chênh lệch thiếu 10.000 đồng, chờ đối chiếu |

Bảng tách thời điểm xảy ra khỏi thời điểm nhận tin. Thứ tự hệ thống thực sự nhận bản tin cần được xem riêng: lúc 14:12 đã có thông báo tổng hợp, đến 14:30 mới có bộ thông tin chi tiết và POD. Quy tắc cập nhật cần xử lý được cả hai góc nhìn.

### 5.3. Kết quả đúng sau khi đã nhận đủ dữ liệu trong bảng

**Về hàng hóa:** K701A đã giao, K701B chưa giao và cần quyết định nghiệp vụ tiếp theo. VD701 ở trạng thái giao một phần. Đơn DH701 chưa thể được coi là hoàn thành toàn bộ chỉ từ kết quả giao K701A. LG701-1 đã kết thúc với kết quả một phần; điều đó khác việc toàn bộ vận đơn đã hoàn tất. Nếu tổ chức giao lại K701B, tạo hoặc xác định LG701-2 theo quy trình, không ghi đè kết quả của LG701-1.

**Về trách nhiệm giữ hàng:** có căn cứ kho đã bàn giao hai kiện và điểm trung chuyển đã nhận hai kiện. Sau lần giao, trách nhiệm giữ K701B tiếp tục gắn với bên/vai trò đang giữ theo dữ kiện, cho đến khi có bằng chứng bàn giao tiếp theo. Kết quả “giao không thành công” không tự chứng minh kiện đã được nhận lại tại kho hoặc điểm trung chuyển.

**Về tài chính:** khoản phải thu của phần đã giao là 300.000 đồng; bản ghi thu cũng là 300.000 đồng. Bảng kê nộp mới ghi 290.000 đồng, nên chênh lệch cần làm rõ là:

`300.000 - 290.000 = 10.000 đồng thiếu so với khoản đã ghi nhận thu`.

Số 200.000 đồng gắn với K701B chưa giao là nghĩa vụ thu của phần hàng còn lại theo quy tắc giả định, không phải khoản đã thu nhưng chưa nộp. Không được cộng nó vào chênh lệch 10.000 đồng. Giao hàng đúng và nộp tiền thiếu là hai kết quả có thể cùng tồn tại; không sửa K701A thành “chưa giao” để làm cho báo cáo tiền có vẻ khớp.

**Về tích hợp:** R701 đã được ghi nhận và chấp nhận; có công việc thực tế đã thực hiện theo phạm vi. Bản tin gửi lại lúc 14:32 không tạo thêm kết quả giao hoặc thêm khoản thu. Việc nhận chậm ở điểm trung chuyển là độ trễ đồng bộ, không phải bằng chứng hàng đến muộn 35 phút so với thời điểm quét thực tế.

### 5.4. Phiếu kết luận vận hành và cơ sở thiết kế

Sản phẩm đầu ra dưới đây là phiếu kết luận sau khi nhận dữ liệu lúc 17:10, dùng cùng các quy tắc quyết định và tiêu chí nghiệm thu ở mục 7. Phiếu lưu tham chiếu bằng chứng, không sao chép thông tin cá nhân trong POD vào mọi báo cáo.

| Hạng mục | Kết luận được chốt | Tham chiếu và việc còn mở |
|---|---|---|
| Yêu cầu R701 phiên bản 1 | Đã được đối tác chấp nhận cho hai kiện; liên kết J701 | Xác nhận nghiệp vụ nhận lúc 08:04; không suy mốc bàn giao từ đây |
| Bàn giao kho và nhận trung chuyển | Kho bàn giao đủ hai kiện; điểm trung chuyển đã nhận đủ | H701, E701A, E701B; giữ riêng giờ xảy ra và giờ nhận tin |
| K701A / LG701-1 | Đã giao với POD hợp lệ | Bộ kết quả nhận lúc 14:30; lần nhận lặp 14:32 không tăng sản lượng |
| K701B / LG701-1 | Giao không thành công; nhân viên giao vẫn đang giữ | Cần quyết định giao lại hoặc hoàn theo quy trình; chưa có bàn giao về kho |
| VD701 và DH701 | Giao một phần, chưa hoàn tất toàn bộ | Một lần giao kết thúc không đóng phần hàng K701B còn lại |
| Thu COD của LG701-1 | Ghi nhận thu 300.000 đồng | Khoản 200.000 đồng của K701B chưa giao được theo dõi riêng |
| Nộp và đối soát | BK701 ghi nộp 290.000 đồng; thiếu 10.000 đồng so với khoản thu | Mở ngoại lệ tài chính liên kết BK701 và LG701-1; chưa chốt khớp |

Ba lựa chọn thiết kế cần giải thích được:

1. **Theo dõi kết quả ở cấp kiện và lần giao trước khi tổng hợp:** K701A có thể đã giao trong khi K701B vẫn do nhân viên giữ. Cách này ngăn nhãn hoàn tất ở cấp vận đơn làm mất trách nhiệm với kiện chưa giao.
2. **Tách báo cáo kết quả khỏi kiểm tra bằng chứng:** lúc 14:12 chỉ được ghi đối tác báo giao một phần; đến 14:30 mới đủ POD cho phần đã giao. Nhánh thiếu POD giữ trạng thái chờ hồ sơ, không tạo xác nhận giao giả và không phủ nhận thông báo đã nhận.
3. **Tách lịch sử sự kiện và sổ theo dõi COD:** sự kiện trùng không nhân đôi kết quả; bằng chứng giao không đóng ngoại lệ thiếu 10.000 đồng. Nhờ vậy chậm đồng bộ hoặc lệch tiền không làm thay đổi sai sự thật vận hành.

## 6. Quy tắc cho các tình huống dễ gây hiểu sai

### 6.1. Mất kết nối sau khi gửi yêu cầu

Giả sử bên gửi không nhận được xác nhận R701 nhưng đối tác đã tạo J701. Nếu sinh mã yêu cầu logic mới rồi gửi lại như một yêu cầu mới, có nguy cơ tạo J702 cho cùng việc lấy hàng.

Quy tắc nghiệp vụ cần thống nhất:

1. Giữ R701 ở tình trạng chưa rõ kết quả và lưu lượt gửi đã xảy ra.
2. Tra cứu hoặc đối chiếu bằng mã yêu cầu logic đã thống nhất, theo khả năng của đối tác.
3. Nếu gửi lại cùng ý định và cùng dữ liệu, giữ định danh chống tạo việc lặp mà hai bên đã thỏa thuận; có thể tạo mã lượt gửi mới để theo dõi đường truyền.
4. Nếu đối tác không hỗ trợ nhận biết yêu cầu lặp, chuyển đầu mối xử lý ngoại lệ hoặc xác minh có kiểm soát trước khi tạo thêm công việc vật lý.
5. Chỉ tạo yêu cầu mới khi thực sự có công việc mới hoặc có quyết định thay thế rõ ràng. Liên kết yêu cầu thay thế với yêu cầu cũ để tránh hai bên cùng làm.

Việc gửi lại bản tin là vấn đề truyền tin; việc yêu cầu làm lại một hành động ngoài hiện trường là quyết định nghiệp vụ khác. Chẳng hạn gửi lại yêu cầu lấy hàng không được mặc nhiên tạo thêm một lượt xe đến kho.

### 6.2. Quét trùng và nhận bản tin lặp

Cần phân biệt ba trường hợp:

- Cùng mã sự kiện được đồng bộ lại: thường là cùng một bằng chứng đến nhiều lần, không được cộng lại kết quả.
- Cùng kiện được quét hai lần ở cùng công đoạn: có thể là thao tác kiểm tra lại hoặc quét nhầm; phải xét quy tắc công đoạn và định danh sự kiện, không chỉ nhìn mã kiện.
- Cùng kiện xuất hiện ở hai công đoạn hoặc hai lần giao khác nhau: có thể là các sự kiện hợp lệ, không được loại hết vì trùng mã kiện.

Ví dụ, K701B thất bại ở LG701-1 rồi được giao thành công ở LG701-2 là hai kết quả khác nhau. Ngược lại, việc nhận lặp xác nhận thu 300.000 đồng của LG701-1 không được tạo thêm một khoản thu 300.000 đồng. Nếu hai bản ghi có cùng định danh sự kiện nhưng nội dung khác nhau, cần ghi nhận xung đột dữ liệu và kiểm tra nguồn, không âm thầm chọn một bản theo thời điểm đến.

### 6.3. Dữ liệu đến sai thứ tự

Một bản tin “đã xuất điểm trung chuyển” có thể đến sau bản tin “đã giao”, vì thiết bị ở điểm trung chuyển đồng bộ muộn. Không nên cập nhật trạng thái hiện tại bằng cách lấy bản tin đến sau cùng rồi ghi đè mọi thứ trước đó.

Quy tắc nên dựa trên ý nghĩa sự kiện, đối tượng, phiên bản, lần thực hiện, quan hệ công đoạn và độ tin cậy của thời gian. Sự kiện cũ hợp lệ được bổ sung vào lịch sử. Nó chỉ thay đổi trạng thái hiện tại nếu thực sự bổ sung hoặc điều chỉnh kết luận hiện hành theo quy tắc đã định. Khi chưa thể xác định, đưa vào danh sách cần xác minh.

Nếu kết quả thực hiện đến trước xác nhận ghi nhận yêu cầu, vẫn lưu dữ kiện và tìm cách liên kết. Có thể hiển thị “đã có kết quả, thiếu xác nhận liên kết yêu cầu” thay vì loại bỏ kết quả thật hoặc tự tạo một xác nhận nhận giả. Khi phản hồi ghi nhận đến muộn, hoàn thiện chuỗi truy vết mà không kéo trạng thái hàng hóa lùi lại.

### 6.4. Giao một phần và chấp nhận một phần

Chấp nhận một phần yêu cầu và thực hiện một phần công việc là hai tình huống khác nhau:

- Đối tác chỉ chấp nhận K701A, từ chối K701B ngay từ đầu: phạm vi công việc được nhận chỉ gồm K701A; bên gửi phải quyết định cách xử lý K701B.
- Đối tác chấp nhận cả hai, nhưng lần giao chỉ thành công K701A: công việc ban đầu có phạm vi hai kiện, kết quả hiện tại là một phần; phần còn lại vẫn cần theo dõi.

Với cả hai tình huống, không dùng một cờ thành công duy nhất ở cấp vận đơn. Cần danh sách đối tượng được chấp nhận/đã thực hiện và danh sách còn lại, có lý do. Chỉ tổng hợp “hoàn tất toàn bộ” khi điều kiện toàn bộ theo mô hình dịch vụ được đáp ứng. Nếu được phép giao một phần số lượng trong một kiện, cần có dữ liệu mức số lượng và quy tắc đóng gói/giao nhận tương ứng; không giả định một lần quét mã kiện đã chứng minh từng sản phẩm bên trong được giao đủ.

### 6.5. Chênh lệch COD và thay đổi bằng chứng

Khi bảng kê nộp tiền khác khoản đã ghi nhận thu, tạo ngoại lệ tài chính gắn với đúng lần giao và khoản thu. Cần phân biệt ít nhất:

- Chưa có dữ liệu nộp tiền vì chưa đến kỳ hoặc đang chậm đồng bộ.
- Đã có bảng kê nhưng số tiền không khớp.
- Có khoản điều chỉnh hợp lệ, được phê duyệt và liên kết đủ chứng từ.
- Có xung đột giữa kết quả giao, khoản phải thu và khoản đã ghi nhận thu.

Không tự coi mọi khoản thiếu là phí được khấu trừ, cũng không sửa số tiền gốc để làm hết chênh lệch. Giữ nguyên dữ kiện, bổ sung điều chỉnh có căn cứ và chỉ đóng ngoại lệ khi quy trình đối soát cho phép. Một phản hồi “đã nhận bảng kê” chỉ chứng minh việc tiếp nhận bảng kê ở mức đã thỏa thuận, chưa chứng minh số liệu đúng hoặc tiền đã vào tài khoản.

## 7. Từ phân tích sang quy tắc vận hành và tiêu chí nghiệm thu

### 7.1. Bảng quyết định mẫu

Các hành động dưới đây minh họa cách thiết kế quy tắc. Mốc thời gian theo dõi, người phụ trách và kênh xử lý cần được hai bên thống nhất cho từng dịch vụ.

| Tình trạng quan sát | Cách thể hiện | Hành động được phép | Hành động cần ngăn |
|---|---|---|---|
| Có nhật ký gửi, chưa có xác nhận đối tác | Đã gửi, đang chờ xác nhận hoặc chưa rõ kết quả | Tra cứu và xử lý theo thời hạn phản hồi | Tự kết luận đã nhận việc hoặc tạo việc mới không kiểm tra |
| Có xác nhận kỹ thuật, chưa có kết quả nghiệp vụ | Dữ liệu đã được tiếp nhận, chờ kết quả kiểm tra | Theo dõi phản hồi nghiệp vụ | Đóng công việc lấy hàng |
| Đối tác chấp nhận yêu cầu, chưa có bàn giao hàng | Đã nhận việc, chưa có xác nhận bàn giao | Chuẩn bị hàng, phối hợp thực hiện | Giảm trách nhiệm giữ hàng của kho chỉ từ xác nhận nhận việc |
| Có bằng chứng bàn giao một trong hai kiện | Đã bàn giao một phần | Theo dõi kiện còn lại và trách nhiệm giữ hàng | Ghi đã bàn giao cả vận đơn |
| Đối tác báo đã giao, còn thiếu POD bắt buộc | Có kết quả thông báo, chờ đủ bằng chứng | Yêu cầu bổ sung theo quy trình, giữ truy vết nguồn | Khẳng định đã đủ hồ sơ nghiệm thu |
| Đủ POD cho phần giao, tiền nộp đang lệch | Giao hàng đã xác nhận; COD đang chênh lệch | Mở đối soát khoản tiền tương ứng | Xóa kết quả giao hoặc đánh dấu tài chính đã khớp |
| Có bản tin lặp của một sự kiện đã xử lý | Kết quả không đổi, có lịch sử nhận lặp | Ghi nhận lặp phục vụ kiểm tra | Cộng thêm số kiện, lần giao hoặc tiền |

### 7.2. Tiêu chí nghiệm thu mẫu

Các tiêu chí cần kiểm tra cả màn hình vận hành, báo cáo và lịch sử truy vết, không chỉ kiểm tra việc có nhận được dữ liệu.

**AC1: Gửi yêu cầu chưa phải nhận việc**

- Với R701 đã có nhật ký gửi nhưng chưa có xác nhận ghi nhận phía đối tác, khi nhân viên xem vận đơn, hệ thống thể hiện đang chờ xác nhận/chưa rõ kết quả theo quy tắc thời gian.
- Không hiển thị J701 nếu chưa nhận được mã công việc tương ứng; không chuyển kiện sang đã bàn giao chỉ từ nhật ký gửi.

**AC2: Xác nhận chấp nhận không hoàn tất công việc vật lý**

- Khi nhận kết quả chấp nhận R701 và mã J701, trạng thái xử lý yêu cầu đổi thành đã chấp nhận.
- Trước khi có bằng chứng bàn giao phù hợp, K701A và K701B vẫn chưa được xác nhận đã bàn giao cho bên vận chuyển. Màn hình phân biệt được hai kết luận này.

**AC3: Gửi lại không tạo công việc lặp**

- Với cùng yêu cầu logic, cùng phiên bản và cùng phạm vi, nếu lượt gửi đầu mất phản hồi nhưng đối tác đã tạo J701, lượt gửi lại được đối tác nhận diện theo thỏa thuận không tạo công việc thứ hai.
- Nếu kết quả trả về không đủ xác định việc tạo trùng, hệ thống giữ tình trạng cần xác minh và không tự xác nhận rằng chỉ có một công việc. Nhân viên có đường tra cứu và đầu mối xử lý.

**AC4: Giao một phần được tổng hợp theo đúng phạm vi**

- Với LG701-1 giao K701A có POD hợp lệ và K701B chưa giao, vận đơn hiển thị giao một phần; kết quả K701A không làm K701B thành đã giao.
- Khoản phải thu của LG701-1 là 300.000 đồng theo thỏa thuận giả định. Phần 200.000 đồng của K701B được theo dõi riêng, chưa đưa vào khoản đã thu của lần giao này.

**AC5: Nhận lặp không làm tăng kết quả**

- Khi nhận lại sự kiện giao K701A với cùng định danh và cùng nội dung, số kiện đã giao vẫn là một; số tiền đã ghi nhận thu của LG701-1 vẫn là 300.000 đồng.
- Lịch sử cho phép thấy có lần nhận lặp. Một sự kiện hợp lệ khác của K701B ở LG701-2 không bị loại chỉ vì cùng vận đơn.

**AC6: Bổ sung lịch sử không làm lùi trạng thái hiện tại vô lý**

- Khi K701A đã được xác nhận giao, một sự kiện nhận tại trung chuyển xảy ra trước đó nhưng đến muộn được bổ sung vào lịch sử đúng nguồn và thời điểm.
- Sự kiện này không đổi K701A từ đã giao về đang trung chuyển. Nếu dữ kiện mâu thuẫn về đối tượng hoặc trình tự, tạo ngoại lệ theo quy tắc thay vì tự sửa bằng chứng.

**AC7: Bằng chứng tài chính độc lập với bằng chứng giao**

- Với khoản thu 300.000 đồng và bảng kê nộp 290.000 đồng, không có điều chỉnh được duyệt, ngoại lệ thể hiện thiếu 10.000 đồng và liên kết LG701-1, khoản thu, BK701.
- Kết quả giao K701A vẫn được giữ. Khoản thu không được đánh dấu đối soát khớp chỉ vì bảng kê đã được hệ thống nhận thành công.

**AC8: Dữ liệu có thể đến trước xác nhận liên kết**

- Khi có kết quả thực hiện mang mã tham chiếu đối tác nhưng chưa liên kết chắc chắn được với yêu cầu bên gửi, hệ thống giữ dữ liệu có nguồn và phạm vi để xử lý đối chiếu.
- Không gán kết quả cho một vận đơn chỉ dựa trên thông tin gần giống; không loại bỏ bằng chứng chỉ vì xác nhận nhận yêu cầu đến muộn. Sau khi ghép đúng, kết quả và toàn bộ lịch sử tiếp nhận vẫn truy vết được.

### 7.3. Thời hạn phản hồi và đầu mối chịu trách nhiệm

Tách riêng thời hạn xác nhận nhận dữ liệu, thời hạn chấp nhận yêu cầu, thời hạn thực hiện công việc, thời hạn cung cấp bằng chứng và kỳ đối soát COD. Một đối tác có thể phản hồi dữ liệu rất nhanh nhưng thực hiện lấy hàng chậm; dùng một chỉ số “thành công tích hợp” sẽ không phản ánh được vấn đề này.

Mỗi thời hạn cần có điểm bắt đầu, điều kiện dừng, giờ phục vụ, quy tắc tạm dừng nếu có và người nhận ngoại lệ. Ví dụ, quá thời hạn cung cấp POD thì chuyển đầu mối vận hành kiểm tra bằng chứng; quá kỳ nộp COD thì chuyển đối soát tài chính. Không dùng cùng một hành động “gửi lại yêu cầu” cho mọi loại quá hạn.

Khi đo tỷ lệ, phải nêu mẫu số và phạm vi: tỷ lệ yêu cầu được ghi nhận, tỷ lệ yêu cầu được chấp nhận, tỷ lệ kiện thực hiện đúng hạn và tỷ lệ khoản thu đối soát khớp là các chỉ số khác nhau. Một yêu cầu được gửi ba lần không được tự làm mẫu số thành ba công việc vận hành.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Nhận phản hồi kỹ thuật rồi ghi “đã lấy hàng” | Gộp tầng truyền tin với tầng vật lý; kho ngừng theo dõi hàng chưa bàn giao | Sai: ACK → đã lấy. Đúng: ACK → dữ liệu đã tiếp nhận; chỉ H701 đủ phạm vi mới xác nhận hai kiện đã bàn giao |
| Hết thời gian chờ R701 thì tự tạo yêu cầu mới | Coi chưa biết là chưa tồn tại; có thể điều hai người cùng đến kho | Giữ R701 chưa rõ kết quả, tra cứu mã logic/phiên bản; gửi lại theo thỏa thuận nhận biết lặp hoặc chuyển đầu mối xác minh |
| POD của K701A làm VD701 thành giao đủ | Tổng hợp từ một kiện thay cho toàn bộ phạm vi; bỏ sót K701B và trách nhiệm giữ hàng | Tính kết quả theo danh sách kiện và lần giao; chỉ đánh hoàn tất toàn bộ khi mọi điều kiện tương ứng đều đạt |
| Nhận lặp một sự kiện thì cộng lại số kiện hoặc COD | Đếm bản tin thay vì hành động thực tế; báo cáo tăng sản lượng và thu tiền gấp đôi | Cùng mã sự kiện, cùng nội dung chỉ áp dụng một lần; vẫn lưu lần nhận lặp. Cùng mã nhưng khác nội dung phải mở xung đột |
| Bản tin trung chuyển đến cuối cùng ghi đè “đã giao” | Dùng thứ tự nhận tin thay cho ý nghĩa và trình tự nghiệp vụ; điều hành sai vị trí hàng | Giữ giờ xảy ra, giờ nhận và nguồn; bổ sung lịch sử, không kéo lùi kết quả giao đã đủ bằng chứng chỉ vì dữ liệu đến muộn |
| Nhận BK701 thành công là đóng COD hoặc sửa tiền thu thành 290.000 đồng | Nhầm tiếp nhận bảng kê với đối soát khớp; che mất chênh lệch 10.000 đồng | Giữ khoản thu 300.000 đồng và số kê nộp 290.000 đồng riêng, mở ngoại lệ; chỉ đóng khi có kết quả kiểm tra/điều chỉnh được duyệt |
| Giao không thành công là tự ghi kiện đã về kho | Nhầm kết quả lần giao với bàn giao ngược; mất dấu bên đang giữ hàng | Giữ K701B gắn với nhân viên giao cho đến khi có xác nhận bàn giao tiếp theo; lệnh hoàn chỉ là yêu cầu, chưa phải nhập hoàn |

## Bài thực hành

Các ca sau độc lập với nhau. Không cộng dồn số kiện hay tiền giữa các ca. Chỉ dùng dữ kiện của từng ca và quy tắc nêu trong đề.

### Bài 1 — Ca A: Chưa có phản hồi

Kho gửi yêu cầu R801 lấy một kiện K801. Kết nối hết thời gian chờ sau khi gửi, chưa có phản hồi nghiệp vụ và chưa tra cứu được phía đối tác. Nhân viên đề nghị tạo yêu cầu R802 cho cùng kiện vì cho rằng R801 đã thất bại.

1. Hiện có thể kết luận đối tác chưa nhận R801 không?
2. Nên hiển thị trạng thái gì và làm gì trước khi tạo công việc mới?
3. Cần phân biệt những mã nào khi theo dõi lần gửi lại?

### Bài 2 — Ca B: Giao một phần và bản tin lặp

VD802 gồm K802A có COD 180.000 đồng và K802B có COD 120.000 đồng. Được phép giao một phần và thu theo phần hàng trong từng kiện. LG802-1 giao K802A có POD hợp lệ, không giao được K802B, ghi nhận thu 180.000 đồng. Hệ thống nhận hai lần cùng sự kiện giao K802A, cùng định danh và nội dung. Chưa có thông tin nộp tiền; theo quy tắc của ca này, kỳ nộp tiền vẫn chưa đến.

1. Có bao nhiêu kiện đã giao và bao nhiêu tiền đã ghi nhận thu?
2. Có thể ghi VD802 hoàn tất toàn bộ không?
3. Có đủ căn cứ kết luận đang thiếu tiền nộp không?

### Bài 3 — Ca C: Cập nhật chậm và bảng kê lệch

Một lần giao có đầy đủ bằng chứng giao một kiện và ghi nhận thu 250.000 đồng. Sau đó hệ thống nhận sự kiện xuất trung chuyển xảy ra trước lần giao, có định danh và nguồn hợp lệ. Cuối kỳ, bảng kê nộp tiền cho đúng khoản thu chỉ có 240.000 đồng; không có khoản khấu trừ hay điều chỉnh được duyệt.

1. Có đưa kiện từ đã giao về đang trung chuyển không?
2. Khoản chênh lệch cần kiểm tra là bao nhiêu?
3. Việc nhận thành công bảng kê có đủ để đóng đối soát không?

### Bài 4 — Ca D: Thiết kế điều kiện nhận việc và nghiệm thu

Đây là ca riêng, không có COD. R804 phiên bản 1 yêu cầu vận chuyển K804A và K804B. Dịch vụ chỉ nghiệm thu giao khi có kết quả theo kiện và POD hợp lệ. Hai bên thống nhất xác nhận kỹ thuật chưa phải xác nhận nghiệp vụ. Nguồn dữ liệu có quyền phát hành kết quả nhưng mọi xung đột nội dung phải được xác minh.

| Mốc nhận dữ liệu | Dữ kiện đầu vào |
|---|---|
| 08:01 | Có xác nhận kỹ thuật cho R804, chưa có xác nhận ghi nhận nghiệp vụ |
| 08:05 | Đối tác tạo J804, chỉ chấp nhận K804A; từ chối K804B vì ngoài phạm vi phục vụ |
| 09:00 | H804 xác nhận bên vận chuyển nhận K804A từ kho; K804B vẫn ở kho |
| 11:00 | Sự kiện E804 báo giao K804A, chưa có POD bắt buộc |
| 11:20 | POD hợp lệ đến và liên kết chắc chắn với K804A, J804 |
| 11:21 | Một bản tin có cùng mã E804 nhưng nội dung đổi thành giao không thành công; không kèm điều chỉnh được duyệt |

Yêu cầu đầu ra:

1. Lập bảng kết luận ở ba mốc 08:01, 09:00, 11:20, tách nhận việc, hàng hóa và hồ sơ nghiệm thu; nêu việc còn mở cho K804B.
2. Viết bốn tiêu chí Given–When–Then kiểm tra: xác nhận kỹ thuật, chấp nhận một phần, thiếu POD và xung đột cùng mã sự kiện. Nêu rõ điều không được tự động kết luận.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1 — Ca A:** Chưa đủ căn cứ kết luận đối tác chưa nhận. Trạng thái phù hợp là đã gửi nhưng chưa rõ kết quả, cần tra cứu/đối chiếu hoặc xử lý ngoại lệ theo thỏa thuận. Trước khi tạo thêm công việc phải kiểm tra nguy cơ công việc cũ đã tồn tại. Phân biệt mã yêu cầu logic, phiên bản, mã lượt gửi và mã công việc đối tác; gửi lại cùng ý định không mặc nhiên tạo yêu cầu công việc mới.

**Bài 2 — Ca B:** Một kiện đã giao; khoản đã ghi nhận thu là 180.000 đồng, không phải 360.000 đồng. VD802 đang giao một phần; K802B còn phải được xử lý. Chưa có dữ liệu nộp và chưa đến kỳ không đủ để kết luận thiếu tiền. Cần theo dõi nghĩa vụ nộp 180.000 đồng theo kỳ; khoản 120.000 đồng của kiện chưa giao không được tính là đã thu nhưng chưa nộp.

**Bài 3 — Ca C:** Bổ sung sự kiện trung chuyển vào lịch sử, không kéo lùi trạng thái đã giao chỉ vì tin đến muộn. Chênh lệch thiếu cần kiểm tra là `250.000 - 240.000 = 10.000 đồng`. Nhận được bảng kê chỉ là một mốc tiếp nhận dữ liệu; đối soát vẫn chưa khớp. Giữ bằng chứng giao hàng và mở ngoại lệ tài chính gắn với đúng khoản thu.

**Bài 4 — Ca D:**

| Mốc | Nhận việc | Hàng hóa | Nghiệm thu và việc còn mở |
|---|---|---|---|
| 08:01 | Chỉ có xác nhận kỹ thuật; chưa kết luận có công việc nghiệp vụ | Chưa có bằng chứng bàn giao kiện nào | Chưa có kết quả giao/POD; tiếp tục theo dõi xác nhận nghiệp vụ |
| 09:00 | J804 chỉ nhận K804A; K804B bị từ chối | K804A đã bàn giao theo H804; K804B còn ở kho | Bên gửi xử lý phương án phục vụ K804B, không coi yêu cầu hai kiện đã hoàn thành |
| 11:20 | Phạm vi nhận việc vẫn chỉ K804A | Có kết quả giao K804A và POD hợp lệ | Đủ điều kiện nghiệm thu phần giao K804A; K804B chưa được phục vụ theo yêu cầu ban đầu |

Bốn tiêu chí mẫu:

1. **Given** R804 đã gửi, chưa có xác nhận nghiệp vụ, **When** nhận xác nhận kỹ thuật lúc 08:01, **Then** chỉ ghi dữ liệu được tiếp nhận; không tự tạo kết luận đã nhận việc hoặc đã bàn giao hàng, vì ACK không bao phủ các hành động này.
2. **Given** R804 yêu cầu hai kiện, **When** đối tác chỉ chấp nhận K804A, **Then** J804 có phạm vi K804A, K804B có lý do từ chối và việc cần xử lý ở kho; không đánh chấp nhận toàn bộ vì phạm vi xác nhận chỉ là một phần.
3. **Given** POD là điều kiện nghiệm thu, **When** nhận E804 lúc 11:00 chưa có POD, **Then** ghi đối tác báo giao/chờ bằng chứng; chỉ khi POD hợp lệ được ghép đúng lúc 11:20 mới xác nhận đủ hồ sơ cho K804A. Không tự tạo POD hoặc lan kết quả sang K804B.
4. **Given** E804 và POD đã hỗ trợ kết luận giao K804A, **When** nhận cùng mã sự kiện với nội dung trái chiều lúc 11:21, **Then** lưu cả hai nội dung và mở ngoại lệ xác minh có nguồn; giữ kết luận đã chốt kèm cảnh báo xung đột, không tự đảo về chưa giao hoặc coi đây là bản lặp vô hại. Đóng ngoại lệ cần kết quả điều chỉnh hợp lệ, vì thứ tự nhận tin không phân xử được sự thật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hết thời gian chờ phản hồi khác với đối tác từ chối nghiệp vụ?
2. Vì sao một vận đơn có kết quả giao không đồng nghĩa cả đơn hàng đã hoàn tất, và vì sao cần mã lần giao?
3. Phản hồi HTTP `202` có đủ để xác nhận công việc ngoài hiện trường đã thực hiện không?
4. Hai bản tin cùng mã sự kiện nhưng khác nội dung có được xử lý giống bản tin lặp cùng nội dung không?
5. Nếu kết quả thực hiện đến trước xác nhận ghi nhận yêu cầu, có nên bỏ kết quả hoặc tự tạo xác nhận nhận cho đủ chuỗi không?
6. Tại sao không dùng tỷ lệ “lượt gửi thành công” thay cho tỷ lệ “kiện giao đủ bằng chứng” hay “khoản thu đối soát khớp”?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Hết thời gian chờ chỉ cho biết bên gửi chưa có phản hồi trong khoảng theo dõi; đối tác có thể đã nhận và đang làm. Từ chối nghiệp vụ là kết quả có nguồn, lý do và phạm vi không được chấp nhận; hai tình huống dẫn tới hành động xử lý khác nhau.
2. Một đơn có thể tách nhiều kiện/vận đơn và vẫn còn phần chưa phục vụ; phải tổng hợp theo mô hình thực tế. Mã lần giao tách kết quả từng lần thử, giúp lần giao lại không ghi đè thất bại hoặc giao một phần trước đó.
3. Không. Theo ngữ nghĩa HTTP, `202` nói yêu cầu được chấp nhận để xử lý nhưng việc xử lý chưa hoàn tất; nó không phải bằng chứng hàng đã được lấy hoặc giao. Các lớp xác nhận nghiệp vụ còn phải được định nghĩa trong hợp đồng tích hợp.
4. Không. Cùng mã, cùng nội dung có thể là cùng sự kiện được gửi lại; cùng mã nhưng khác nội dung là xung đột cần xác minh hoặc điều chỉnh có kiểm soát. Tự chọn bản đến sau có thể làm mất bằng chứng và đảo sai kết luận vận hành.
5. Không làm cả hai. Giữ dữ liệu có nguồn trong diện chờ liên kết, kiểm tra mã và phạm vi rồi ghép đúng; việc thiếu xác nhận liên kết không cho phép bỏ bằng chứng thật hoặc tạo xác nhận chưa tồn tại.
6. Mẫu số, điều kiện đạt và nghĩa vụ được đo khác nhau. Một yêu cầu gửi ba lần có thể chỉ tạo một công việc; gửi tốt không chứng minh giao đủ, và giao đủ không chứng minh tiền đã đối soát khớp.

</details>

## Checklist nghiệm thu

- [ ] Mỗi xác nhận nêu được đang xác nhận truyền tin, ghi nhận yêu cầu, nhận việc hay thực hiện hành động nào.
- [ ] Quy tắc liên kết phân biệt mã yêu cầu logic, phiên bản, lượt gửi, công việc đối tác và mã sự kiện.
- [ ] Kết quả có phạm vi kiện/số lượng, vận đơn và lần giao; không tự mở rộng ra toàn đơn.
- [ ] Xác nhận nhận việc không làm giảm trách nhiệm giữ hàng của kho trước bằng chứng bàn giao phù hợp.
- [ ] Ca mất phản hồi giữ được “chưa rõ kết quả”, có đường tra cứu và kiểm soát trước khi phát sinh việc vật lý mới.
- [ ] Bản tin lặp cùng nội dung không tăng sản lượng/COD; cùng mã khác nội dung tạo ngoại lệ có nguồn truy vết.
- [ ] Dữ liệu đến muộn giữ giờ xảy ra và giờ tiếp nhận, không tự kéo trạng thái đã giao về trung chuyển.
- [ ] Giao một phần giữ riêng kết quả từng kiện, phần chưa giao và bên đang giữ; giao thất bại không tự nhập hoàn.
- [ ] Thiếu POD bắt buộc được ghi chờ bằng chứng; đủ POD chỉ nghiệm thu đúng phạm vi và không lộ dữ liệu cá nhân không cần thiết.
- [ ] Thu, nộp và đối soát COD có điều kiện riêng; khoản chưa giao không bị tính thành tiền đã thu, chênh lệch không bị xóa bằng sửa dữ kiện gốc.
- [ ] Ca kết quả đến trước xác nhận liên kết và ca điều chỉnh có lịch sử, người xử lý cùng điều kiện đóng ngoại lệ.
- [ ] Màn hình, báo cáo và lịch sử cho cùng kết luận; mỗi loại quá hạn có thời điểm tính, điều kiện dừng và đầu mối chịu trách nhiệm.

## 8. Những điểm cần mang vào buổi làm việc với đối tác

Khi rà soát một luồng tích hợp logistics, hãy dùng một yêu cầu và một kiện cụ thể để đi hết chuỗi từ gửi yêu cầu đến bằng chứng thực hiện. Với mỗi thông báo, yêu cầu làm rõ:

- **Ý nghĩa:** thông báo xác nhận nhận dữ liệu, nhận việc hay làm xong hành động nào?
- **Phạm vi:** áp dụng cho yêu cầu, đơn, vận đơn, kiện, số lượng hay lần giao nào?
- **Bằng chứng:** nguồn có quyền xác nhận gì, bằng chứng nào còn thiếu, ai được xử lý điều chỉnh?
- **Thời gian:** thời điểm xảy ra và thời điểm nhận khác nhau thế nào; quá hạn nào dẫn đến hành động gì?
- **Lặp và thứ tự:** gửi lại có tạo thêm việc không; nhận lặp có tăng sản lượng hay tiền không; dữ liệu cũ đến muộn được dùng ra sao?
- **Trách nhiệm:** sau mỗi bàn giao ai đang giữ hàng, ai đang chịu trách nhiệm thu/nộp tiền, ai phải làm rõ ngoại lệ?

Một luồng dữ liệu đáng tin giúp người vận hành biết cả điều đã được xác nhận lẫn điều còn chưa biết. “Đã gửi”, “đã nhận” và “đã thực hiện” chỉ hữu ích khi gắn với đúng đối tượng, đúng phạm vi và đúng bằng chứng. Tách các mốc này giúp tránh điều xe trùng, bỏ sót kiện, kết luận giao đủ sai và đóng đối soát COD khi tiền vẫn còn lệch.

## Tài liệu tham khảo

- [IETF — RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): Tra mục 15.3.1 và 15.3.3 về ý nghĩa `200 OK`, `202 Accepted`; dùng để phân biệt kết quả ở giao thức với bằng chứng hoàn tất công việc logistics.
- [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis): Tra mô hình sự kiện truy xuất nguồn gốc, đối tượng, thời điểm, địa điểm và ngữ cảnh nghiệp vụ; hỗ trợ thiết kế nhật ký bàn giao và phân biệt thời điểm sự kiện với thời điểm ghi nhận dữ liệu.
- [GS1 — Core Business Vocabulary, tra trong danh mục tiêu chuẩn chính thức](https://www.gs1.org/standards): Tra bộ từ vựng dùng cùng EPCIS cho bước nghiệp vụ và tình trạng đối tượng; hỗ trợ thống nhất nghĩa “nhận”, “giao”, “đang vận chuyển” thay vì suy diễn từ nhãn OK. Quy tắc POD, giao một phần và COD cụ thể vẫn phải theo hợp đồng dịch vụ được phê duyệt, không được suy ra chỉ từ bộ từ vựng.
