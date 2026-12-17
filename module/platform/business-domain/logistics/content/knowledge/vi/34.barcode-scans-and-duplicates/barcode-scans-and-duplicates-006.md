# Ngăn một kiện được ghi vào hai bao hoặc hai chuyến đang hoạt động

> **Trọng tâm bài học:** Ngăn một kiện có hai bao hiện hành hoặc hai quyền vận chuyển hiện hành mâu thuẫn, kể cả khi quét đồng thời, gửi lại hoặc đồng bộ muộn. **Nguyên tắc cốt lõi:** Giữ đầy đủ lịch sử quét và bằng chứng bàn giao, nhưng chỉ công nhận một kết quả nghiệp vụ hợp lệ; mọi chuyển nguồn–đích phải có điều kiện và trách nhiệm rõ ràng.

## Mục tiêu học tập

- Phân biệt quan hệ kiện–bao, kiện–chuyến và bao–chuyến với liên kết đơn hàng, vận đơn và lần giao.
- Phát biểu các điều kiện duy nhất theo kiện chuẩn, chặng và vòng đời hiệu lực, kể cả chuyến mới chỉ nằm trong kế hoạch.
- Phân loại yêu cầu gửi lại, quét lại cùng đích, xung đột đích và sự kiện đến muộn để xác định phản hồi và tác động bảng kê.
- Lập bảng quyết định và tiêu chí nghiệm thu cho chuyển bao, xếp bao lên chuyến, cạnh tranh giữa hai cửa và đồng bộ ngoại tuyến.
- Đối chiếu nhật ký, quan hệ hiện hành và chứng từ để xác định trách nhiệm mà không cộng trùng số kiện, lần giao hoặc khoản COD.

Một mã kiện xuất hiện hai lần trong nhật ký quét chưa chắc là hai lần xếp hàng. Nhân viên có thể bấm lại sau khi thiết bị chưa phản hồi, máy có thể gửi lại dữ liệu khi nối mạng, hoặc hai cửa kho có thể cùng thao tác trên một kiện. Vấn đề nghiệp vụ cần ngăn là **hai quan hệ chứa hoặc vận chuyển cùng được công nhận là hiện hành**, khiến hai tổ vận hành đều tin rằng mình có quyền đưa kiện đi.

Bài học này tập trung vào các quy tắc phân tích nghiệp vụ logistics để giữ một nguồn thông tin nhất quán về kiện đang nằm trong bao nào, đi trên chuyến nào và do ai chịu trách nhiệm. Mục tiêu không phải xóa dấu vết quét trùng, mà là giữ đủ bằng chứng trong khi chỉ cho phép một kết quả nghiệp vụ hợp lệ. Các ví dụ dưới đây là tình huống giả định với hàng thông thường, không phải dữ liệu vận hành thật.

## 1. Xác định đúng đối tượng cần bảo vệ

### Không dùng đơn hàng hoặc vận đơn thay cho kiện

| Đối tượng | Ý nghĩa trong bài | Điều không nên suy ra |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán hoặc yêu cầu thực hiện dịch vụ cho khách | Một đơn luôn chỉ có một vật thể cần quét |
| Kiện hàng | Đơn vị vật lý có định danh để theo dõi việc chứa, xếp và bàn giao | Hai kiện thuộc cùng đơn phải luôn cùng bao, cùng chuyến |
| Vận đơn | Hồ sơ vận chuyển, có thể liên kết một hoặc nhiều kiện theo mô hình của doanh nghiệp | Mã vận đơn luôn định danh duy nhất một kiện |
| Bao | Đơn vị gom chứa các kiện để vận hành và bàn giao, có mã riêng | Chỉ cần quét mã bao là đã chứng minh từng kiện có mặt |
| Chuyến | Một lần vận chuyển cụ thể giữa các điểm theo phạm vi đã định | Mã tuyến hoặc biển số xe đủ để nhận diện một chuyến |
| Lần giao | Một lần thực hiện giao nhận tại địa chỉ nhận, gắn với kết quả và bằng chứng riêng | Chuyến trung chuyển và lần giao là cùng một đối tượng |

Ví dụ, đơn `DH-240` có hai kiện `K-240-01` và `K-240-02`, cùng liên kết vận đơn `VD-240`. Kiện thứ nhất có thể đi bao `B-18`, kiện thứ hai đi bao `B-19`. Điều này không vi phạm quy tắc nếu mỗi kiện chỉ có một bao hiện hành và các điều kiện tách kiện đã được nghiệp vụ cho phép. Ngược lại, chỉ một kiện `K-240-01` cùng lúc hiện hành trong cả `B-18` và `B-19` là xung đột dù cả hai bao đi cùng một chuyến.

Nếu nhãn đang dùng là mã vận đơn cho nhiều kiện, BA phải làm rõ cách nhận diện từng kiện trước khi đặc tả chống trùng. Không thể bảo đảm duy nhất ở cấp kiện bằng một mã không phân biệt được các kiện. Nhãn thay thế cũng phải quy về đúng định danh kiện gốc, tránh biến một kiện thành hai hồ sơ chỉ vì in lại nhãn.

### Phạm vi của từ “một” và “đang hoạt động”

Quy tắc phải được phát biểu trong một phạm vi vận hành cụ thể:

- **Một kiện** là một định danh kiện chuẩn sau khi đối chiếu các nhãn hợp lệ, không phải chuỗi mã thô mà thiết bị vừa đọc.
- **Một bao hiện hành** là quan hệ kiện–bao còn hiệu lực, chưa được kết thúc bằng nghiệp vụ lấy ra, chuyển bao, tháo gom hoặc xử lý ngoại lệ được phê duyệt.
- **Một chuyến hiện hành** là quan hệ vận chuyển đang có hiệu lực đối với chặng hiện tại, chưa hoàn tất bàn giao hoặc kết thúc theo quy trình được phê duyệt.
- **Đang hoạt động** không chỉ có nghĩa xe đang chạy. Bao đã chốt nhưng chưa xuất, chuyến đang xếp hàng, hoặc chuyến đã tới nhưng còn chờ xác nhận nhận hàng vẫn có thể giữ quyền vận hành đối với kiện.

Không áp đặt cùng một danh sách trạng thái cho mọi doanh nghiệp. BA cần chốt danh sách nào giữ quan hệ hiện hành trong mô hình cụ thể. Điểm quan trọng là khi có tranh chấp, chỉ có một cách xác định có hiệu lực hay không.

## 2. Các bất biến nghiệp vụ cần thống nhất

Bất biến là điều hệ thống không được làm sai dù thao tác đến từ thiết bị, màn hình kho hay tích hợp đối tác.

| Mã | Quy tắc | Ý nghĩa vận hành |
|---|---|---|
| BR-01 | Mỗi kiện có tối đa một quan hệ kiện–bao hiện hành trong phạm vi mô hình này | Không có hai bao cùng được xác nhận đang chứa một kiện |
| BR-02 | Mỗi kiện có tối đa một chuyến hiệu lực cho chặng đang thực hiện | Không có hai chuyến cùng được công nhận đang nhận chở kiện |
| BR-03 | Quan hệ bao–chuyến phải nhất quán với chuyến hiệu lực của các kiện trong bao | Không cho một kiện “đi theo bao” trên chuyến này nhưng “đi trực tiếp” trên chuyến khác |
| BR-04 | Một bao không được nằm trên hai chuyến hiện hành | Không nhân bản trách nhiệm vận chuyển toàn bộ thành phần bao |
| BR-05 | Gửi lại đúng một yêu cầu không tạo thêm hiệu lực nghiệp vụ | Không tăng số kiện, trọng lượng cộng dồn hoặc dòng bảng kê lần nữa |
| BR-06 | Chuyển bao hoặc chuyển chuyến không được tạo khoảng thời gian hai quan hệ cùng hiện hành | Không có hai bên đồng thời được quyền xuất cùng kiện |
| BR-07 | Kết thúc quan hệ phải có sự kiện nghiệp vụ và bằng chứng phù hợp | Không giải phóng kiện chỉ vì mất mạng, hết giờ hoặc muốn xử lý nhanh |
| BR-08 | Mọi quyết định chấp nhận, trùng hoặc xung đột đều có dấu vết | Có thể giải thích vì sao bảng kê cuối cùng khác số lượt quét |

### Một kiện trong bao và trên chuyến không phải tự thân là trùng

Quan hệ hợp lệ có thể là:

```text
Kiện K-240-01 → Bao B-18 → Chuyến C-HN-07
```

Kiện có bao hiện hành `B-18` và chuyến hiệu lực `C-HN-07` được suy ra qua bao. Đây là hai cấp khác nhau, không phải hai lần vận chuyển.

Hai đường đi mâu thuẫn lại là lỗi:

```text
K-240-01 → B-18 → C-HN-07
K-240-01 ─────────→ C-HN-08
```

Nếu hệ thống lưu cả dòng kiện trực tiếp trên bảng kê chuyến và thành phần bao, cần quy định rõ dòng trực tiếp là **bản chiếu từ bao** hay **một quan hệ xếp độc lập**. Bản chiếu không được cộng lại vào số kiện. Với quan hệ xếp độc lập, nên yêu cầu đưa kiện ra khỏi bao bằng quy trình hợp lệ trước khi xếp trực tiếp; không để hai nguồn tự tranh quyền quyết định.

### Kế hoạch chặng sau không phải quyền chở hiện tại

Một kiện có thể được dự kiến đi `C-HN-07` rồi nối tiếp `C-DN-02`. Hai dòng kế hoạch không vi phạm BR-02 nếu chuyến sau chưa có quyền nhận chở hiện hành. Cần tách:

- Dự kiến tuyến hoặc giữ chỗ năng lực.
- Đã xác nhận xếp cho chặng hiện tại.
- Đã xuất phát.
- Đã bàn giao và kết thúc chặng.

Đặt tên tất cả các dòng trên là “đã gán chuyến” sẽ khiến người dùng và kiểm thử không biết lúc nào phải chặn trùng. Trong mô hình nhiều chặng, ràng buộc theo chặng không được dùng làm cớ để hai chặng vật lý cùng nhận một kiện là đang chở; điểm chuyển tiếp phải có điều kiện bàn giao rõ ràng.

## 3. Mô hình quan hệ và vòng đời hiệu lực

Chỉ lưu `bao_hien_tai` hoặc `chuyen_hien_tai` mà không giữ lịch sử là chưa đủ. Khi có sai sót, cần biết quan hệ nào đã tồn tại, ai kết thúc nó và trên căn cứ nào.

### Dữ liệu tối thiểu của một quan hệ

| Nhóm dữ liệu | Nội dung cần làm rõ |
|---|---|
| Định danh | Mã quan hệ, mã kiện chuẩn, mã bao hoặc chuyến đích, loại quan hệ trực tiếp hay suy ra |
| Hiệu lực | Trạng thái quan hệ, sự kiện bắt đầu, sự kiện kết thúc nếu có |
| Phạm vi | Kho, cửa thao tác, chặng, bên đang giữ trách nhiệm |
| Phiên bản | Phiên bản quan hệ hoặc bảng kê dùng để phát hiện người khác đã thay đổi |
| Nguồn thao tác | Người thao tác, thiết bị, yêu cầu gốc, nguồn tích hợp |
| Bằng chứng | Nhật ký quét liên quan, bảng kê, biên bản hoặc mã bàn giao |
| Quyết định | Kết quả chấp nhận, không tạo hiệu lực do trùng, chờ xử lý hay từ chối xung đột |

Không bắt buộc lưu tất cả trong một bảng. Đây là hợp đồng thông tin mà giải pháp phải đáp ứng, không phải một thiết kế công nghệ duy nhất.

### Ví dụ vòng đời quan hệ kiện–bao

```text
Chưa có quan hệ
    ↓ nhận quét hợp lệ
Đang nằm trong bao
    ↓ lấy ra hoặc chuyển bao được xác nhận
Đã kết thúc quan hệ
```

“Bao đang mở”, “bao đã niêm phong” và “bao đã tới kho nhận” là trạng thái của bao, không tự động là trạng thái kết thúc mọi quan hệ kiện–bao.

| Sự kiện | Quan hệ kiện–bao có kết thúc không? | Điều kiện cần chú ý |
|---|---|---|
| Bao được chốt và niêm phong | Không | Kiện vẫn thuộc bao; việc thêm hoặc lấy ra thông thường phải bị khóa |
| Bao được xếp lên chuyến | Không | Phát sinh hoặc cập nhật quan hệ vận chuyển qua bao |
| Xe tới kho nhận | Không mặc định | Tới địa điểm chưa chứng minh kiện đã được nhận hoặc lấy ra |
| Bao được nhận nguyên bao | Theo mô hình bàn giao bao | Chuyển trách nhiệm có thể đã xảy ra nhưng quan hệ chứa vẫn tiếp tục |
| Kiện được quét lấy ra khi tháo bao | Có, nếu sự kiện lấy ra được chấp nhận | Phải kiểm tra đúng bao nguồn, quyền thao tác và tình trạng bao |
| Chuyển kiện sang bao khác | Kết thúc nguồn và mở đích trong một quyết định | Giữ liên kết giữa hai quan hệ và bằng chứng chuyển |
| Bao bị báo thiếu kiện | Không tự coi kiện đã được lấy ra | Cần quy trình đối soát, xác định trách nhiệm và kết thúc hoặc điều chỉnh quan hệ đúng thẩm quyền |

Tương tự, “chuyến đã tới” không đồng nghĩa “mọi kiện đã hoàn tất chặng”. Nếu bên nhận chưa xác nhận đủ, các kiện chưa đối soát phải được giữ ở trạng thái thể hiện đúng trách nhiệm. Không tự giải phóng toàn chuyến để nhân viên kho nhận có thể quét tiếp cho tiện.

Thời gian bắt đầu và kết thúc giúp đọc lịch sử, nhưng thứ tự hiệu lực không nên phụ thuộc riêng đồng hồ thiết bị. Thiết bị lệch giờ vẫn có thể gửi một sự kiện hợp lệ; quyết định cuối phải dựa vào chuỗi nghiệp vụ và phiên bản được công nhận.

## 4. Phân loại lượt quét trước khi quyết định

Quét cùng một mã có ít nhất bốn ý nghĩa khác nhau. BA cần tách chúng trong đặc tả và thông báo người dùng.

| Tình huống | Ví dụ | Kết quả mong muốn |
|---|---|---|
| Gửi lại đúng yêu cầu cũ | Thiết bị gửi lại yêu cầu `RQ-101` sau khi chưa nhận được phản hồi | Trả lại kết quả gốc; không thêm quan hệ, không cộng số lượng |
| Quét lại cùng kết quả nghiệp vụ | Yêu cầu mới, cùng kiện, cùng bao, quan hệ hiện hành vẫn đúng | Báo “kiện đã có trong bao này”; không tạo hiệu lực lần hai |
| Xung đột đích | Kiện đang ở `B-18`, nhân viên quét vào `B-19` | Chặn gán mới; chỉ hướng tới quy trình kiểm tra hoặc chuyển bao |
| Yêu cầu cũ không còn phù hợp | Lượt quét vào `B-18` gửi chậm sau khi kiện đã chuyển hợp lệ sang `B-19` | Không phục hồi quan hệ cũ; ghi nhận sự kiện đến muộn và kết quả xử lý |

Một mã yêu cầu đã được xử lý phải gắn với nội dung ban đầu. Nếu cùng mã yêu cầu nhưng đích hoặc kiện khác, không được coi là gửi lại bình thường. Hệ thống cần trả kết quả không hợp lệ và ghi dấu vết để xử lý lỗi dữ liệu.

“Đã xử lý yêu cầu này” và “kiện hiện đang ở bao này” là hai phát biểu khác nhau. Khi gửi lại một yêu cầu từng thành công nhưng quan hệ đã thay đổi, phản hồi nên cho biết cả kết quả gốc lẫn trạng thái hiện tại, chẳng hạn:

> Yêu cầu trước đã ghi nhận K-240-01 vào B-18. Kiện hiện đã chuyển sang B-19 theo giao dịch CH-06. Không phát sinh thay đổi mới.

Cách trả lời này tránh hiển thị một phản hồi thành công cũ như thể nó đang cho phép lấy kiện từ bao hiện tại.

Không dùng quy tắc “trùng mã trong 30 giây thì bỏ” làm bảo đảm nghiệp vụ. Một kiện có thể được quét lấy ra rồi đưa vào lại hợp lệ trong thời gian ngắn; ngược lại một yêu cầu gửi lại sau nhiều giờ vẫn không được tạo hiệu lực mới.

## 5. Hợp đồng nghiệp vụ khi xác nhận xếp kiện

### Dữ liệu đầu vào cần có

Một thao tác xác nhận không nên chỉ chứa mã kiện. Ít nhất phải xác định được:

- Kiện nào, thao tác gì, đích nào.
- Đang thao tác ở kho hoặc điểm bàn giao nào.
- Người và thiết bị gửi; mã yêu cầu được giữ nguyên khi gửi lại.
- Thời điểm thiết bị ghi nhận và thời điểm hệ thống nhận.
- Phiên bản hoặc quan hệ nguồn mà nhân viên đang dựa vào, nếu là thao tác chuyển.
- Bằng chứng bắt buộc theo loại thao tác, nhất là khi bao đã chốt hoặc chuyến đã xuất.

Nếu nhân viên quét mã vận đơn để tìm kiện, hệ thống phải hoàn tất việc xác định kiện trước khi xác nhận xếp. Không tự chọn ngẫu nhiên một kiện trong vận đơn có nhiều kiện.

### Trình tự quyết định ở mức nghiệp vụ

1. Xác định yêu cầu gửi lại và đối chiếu nội dung với yêu cầu gốc.
2. Nhận diện kiện chuẩn, bao hoặc chuyến đích; kiểm tra chúng tồn tại và đúng loại.
3. Kiểm tra quyền thao tác, điểm vận hành, trạng thái khóa hoặc đang đối soát.
4. Xác định quan hệ hiện hành của kiện, của bao nguồn nếu có, và chuyến hiệu lực suy ra.
5. Kiểm tra trạng thái đích: bao có nhận thêm được không, chuyến có còn ở bước được phép xếp không, có đúng chặng không.
6. Kiểm tra BR-01 đến BR-04 và mọi điều kiện chuyển nguồn–đích.
7. Công nhận thay đổi quan hệ, cập nhật bảng kê và ghi kết quả yêu cầu như một quyết định nhất quán.
8. Trả phản hồi cụ thể, đủ để người vận hành biết được tiếp tục xếp, giữ kiện hay gọi người xử lý.

**Điểm kiểm tra và điểm ghi nhận phải cùng bảo vệ điều kiện duy nhất.** Hai thiết bị cùng đọc được “chưa thuộc bao nào” không phải lý do để cả hai được ghi thành công. Khi hai yêu cầu cạnh tranh, chỉ một yêu cầu được tạo quan hệ hiện hành; yêu cầu còn lại phải nhìn thấy kết quả đã có và được phân loại lại.

Đây là tiêu chí cho mọi kênh ghi dữ liệu, không chỉ nút bấm trên màn hình. Màn hình có thể cảnh báo sớm để hỗ trợ nhân viên, nhưng cảnh báo đó không thay thế sự kiểm soát tại nơi quyết định nghiệp vụ được công nhận.

### Sơ đồ quyết định cho lượt quét xếp thông thường

```mermaid
flowchart TD
    A["Nhận yêu cầu xếp kiện"] --> B{"Đúng yêu cầu gốc đã xử lý?"}
    B -->|Có| C["Trả quyết định gốc và hiện trạng; không ghi hiệu lực mới"]
    B -->|Không| D{"Định danh, quyền và trạng thái thao tác hợp lệ?"}
    D -->|Không| E["Dừng xác nhận; nêu điều kiện chưa đạt"]
    D -->|Có| F["Đối chiếu quan hệ bao và chuyến hiện hành"]
    F --> G{"Có đích hiện hành mâu thuẫn?"}
    G -->|Có| H["Chặn xếp; giữ kiện và giao người đối soát"]
    G -->|Không| I{"Đã có cùng đích hiện hành?"}
    I -->|Có| J["Báo đã có; giữ nguyên số lượng"]
    I -->|Không| K["Công nhận quan hệ và bảng kê trong một quyết định"]
    C --> L["Lưu dấu vết kết quả và trả hướng xử lý tại kho"]
    E --> L
    H --> L
    J --> L
    K --> L
```

Sơ đồ dành cho yêu cầu xếp thông thường, không thay thế quy trình chuyển bao ở mục 7. Cùng mã yêu cầu nhưng khác nội dung phải dừng ở kiểm tra dữ liệu, không đi theo nhánh gửi lại. Khi hai cửa cùng đi tới bước công nhận, điều kiện duy nhất phải được kiểm tra cùng quyết định ghi nhận; yêu cầu không còn phù hợp được phân loại lại theo hiện trạng mới.

### Kết quả trả về nên phân biệt rõ

| Kết quả | Thông tin tối thiểu | Hành động tại hiện trường |
|---|---|---|
| Đã xác nhận | Kiện, đích, mã quyết định, trạng thái hiện tại | Tiếp tục theo quy trình xếp |
| Đã có cùng đích | Quan hệ đang tồn tại; xác nhận không cộng thêm | Không cần quét để tăng số lượng |
| Xung đột bao | Bao hiện hành, đích vừa yêu cầu, hướng xử lý được phép | Giữ kiện, kiểm tra nguồn hoặc yêu cầu chuyển |
| Xung đột chuyến | Chuyến hiệu lực hiện tại và chuyến yêu cầu | Không đưa kiện lên chuyến mới |
| Đích không nhận thêm | Trạng thái chốt, niêm phong hoặc đã xuất | Chuyển sang thao tác ngoại lệ có thẩm quyền |
| Chờ đồng bộ hoặc chờ đối soát | Phân biệt chưa xác nhận với đã xác nhận | Không coi là đủ điều kiện xuất |
| Không hợp lệ | Lý do nhận diện, quyền hoặc dữ liệu thiếu | Sửa dữ liệu hoặc liên hệ đúng vai trò |

Thông báo phải chỉ ra vấn đề có thể xử lý, không chỉ ghi “lỗi trùng”. Đồng thời chỉ hiển thị thông tin phù hợp vai trò; nhân viên không cần thấy dữ liệu khách hàng không liên quan để xử lý xung đột bao.

## 6. Đưa bao lên chuyến: bảo vệ cả thành phần bên trong

Nếu chỉ kiểm tra mã bao, hệ thống có thể nhận `B-18` vào `C-HN-07` dù một kiện bên trong đã có quan hệ xếp trực tiếp lên `C-HN-08`. Vì vậy, xác nhận bao–chuyến phải xét chuyến hiệu lực của các kiện thuộc bao.

Một thiết kế nghiệp vụ rõ ràng có thể chọn:

- **Bao còn mở:** Chưa được xác nhận xếp lên chuyến; phải chốt thành phần trước.
- **Bao đã chốt:** Có phiên bản bảng kê thành phần, số kiện và dữ liệu đối chiếu liên quan.
- **Khi xác nhận xếp bao:** Kiểm tra bao chưa thuộc chuyến hiện hành khác; không có kiện bên trong mang chuyến hiệu lực mâu thuẫn.
- **Sau khi xác nhận xếp:** Không thay thành phần bao bằng thao tác quét thêm thông thường. Mọi thay đổi phải mở lại hoặc điều chỉnh theo quy trình có kiểm soát và kiểm tra lại bảng kê chuyến.

Nếu một kiện trong bao bị xung đột, phương án trong bài này là **không xác nhận toàn bộ lần xếp bao**, giữ nguyên dữ liệu trước đó và trả danh sách lỗi để đối soát. Không âm thầm xếp phần còn lại nhưng vẫn báo cả bao thành công. Doanh nghiệp muốn cho phép tách phần hợp lệ phải đặc tả thành thao tác tách bao hoặc bàn giao từng kiện, cập nhật nhãn, thành phần và bằng chứng tương ứng.

### Đếm đúng khi bảng kê có cả bao và kiện

Giả sử `B-18` có 12 kiện và được đưa lên `C-HN-07`. Chuyến cũng hiển thị chi tiết 12 kiện bên trong để tra cứu:

- Số bao: 1.
- Số kiện vật lý: 12.
- Không tính thành 24 kiện chỉ vì có 12 quan hệ qua bao và 12 dòng hiển thị chi tiết.
- Quét lại bao không làm số bao thành 2 hoặc số kiện thành 24.

Thành phần bao và phiên bản bảng kê phải khớp tại thời điểm chốt xếp. Không để bao được xác nhận với 12 kiện rồi âm thầm thay thành 13 kiện trong khi người phụ trách chuyến vẫn đang nhìn xác nhận cũ.

## 7. Chuyển bao, chuyển chuyến và xử lý sai thao tác

Một xung đột không chứng minh rằng kiện đã được xếp vật lý đúng theo dữ liệu. Có thể bản ghi đầu đúng và lượt sau sai, hoặc ngược lại. Hệ thống phải chặn trạng thái mâu thuẫn trước, sau đó hỗ trợ xác minh thực tế.

### Chuyển bao có nguồn và đích rõ ràng

Ví dụ kiện đang được công nhận ở `B-18` cần chuyển sang `B-19` trước khi chốt xuất:

1. Xác nhận kiện, bao nguồn `B-18`, bao đích `B-19` và lý do chuyển.
2. Đối chiếu quan hệ nguồn còn hiện hành; kiểm tra cả hai bao và chuyến liên quan còn cho phép điều chỉnh.
3. Kiểm tra kiện có mặt ở vị trí cho phép chuyển, xác định người chịu trách nhiệm thực hiện.
4. Kết thúc quan hệ nguồn và mở quan hệ đích trong một quyết định không cho phép ghi nhận một nửa.
5. Cập nhật số lượng và bảng kê của hai bao; đánh dấu phiên bản hoặc chứng từ phải xác nhận lại nếu bị ảnh hưởng.
6. Giữ liên kết giữa bản ghi nguồn đã kết thúc, quan hệ đích mới, người thao tác và bằng chứng chuyển.

Nếu quá trình kiểm tra cho thấy quan hệ nguồn đã thay đổi, không tiếp tục chuyển theo thông tin cũ. Trả lại hiện trạng mới để người thao tác kiểm tra.

### Không dùng xóa lịch sử làm cách sửa

Các tình huống cần tách biệt:

| Tình huống | Hướng xử lý |
|---|---|
| Ghi nhầm bao khi kiện chưa thực sự được xếp | Điều chỉnh có lý do, quyền và bằng chứng; giữ bản ghi cũ là đã được điều chỉnh |
| Chuyển kiện vật lý từ bao này sang bao khác | Thao tác chuyển nguồn–đích, cập nhật trách nhiệm và bảng kê |
| Bao đã niêm phong | Theo quy trình mở lại, kiểm đếm, lập lại niêm phong và xác nhận bảng kê nếu được phép |
| Chuyến đã xuất | Không đổi bằng màn hình xếp hàng thông thường; cần xác định vị trí thực, sự kiện dỡ/chuyển và bên bàn giao |
| Thiếu kiện khi nhận | Lập ngoại lệ thiếu, đối soát bằng chứng; không tự gán sang chuyến khác để hết cảnh báo |
| Hai hồ sơ mã khác nhau thực ra cùng một kiện | Quy trình sửa định danh có thẩm quyền, đối chiếu lịch sử trước khi hợp nhất |

Quyền phê duyệt ngoại lệ không phải quyền cho phép hai quan hệ hiện hành cùng tồn tại. Nó cho phép kết thúc hoặc điều chỉnh quan hệ đúng căn cứ, rồi tạo quan hệ mới theo cùng bất biến.

### Bàn giao chặng tiếp theo

Đối với kiện đi qua kho trung chuyển, trình tự hợp lý là xác nhận điều kiện kết thúc quyền vận chuyển của chặng trước rồi xác nhận quyền vận chuyển chặng sau. Có thể là hai thao tác kế tiếp có kiểm soát, hoặc một giao dịch bàn giao kết hợp nếu nghiệp vụ cho phép. Không bắt buộc “xe cũ phải kết thúc toàn bộ chuyến” nếu doanh nghiệp nhận từng phần; nhưng phải chỉ rõ kiện nào đã được nhận và được giải phóng cho chặng sau.

Trường hợp nhận 8/10 kiện, 8 kiện đã có bằng chứng nhận hợp lệ có thể đủ điều kiện đi tiếp theo chính sách. Hai kiện chưa nhận không được giải phóng chỉ vì tám kiện kia đã xong. Đây là kiểm soát ở cấp kiện, không phải chỉ ở cấp trạng thái chung của chuyến.

## 8. Mất kết nối, cập nhật sai thứ tự và nhiều cửa quét

### Mất mạng không làm biến mất ràng buộc duy nhất

Thiết bị ngoại tuyến có thể ghi nhận “đã quét tại chỗ”, nhưng không biết chắc thiết bị khác đã xác nhận cùng kiện ở nơi nào. Trong phương án thận trọng của bài này:

- Lượt quét ngoại tuyến được hiển thị là **tạm ghi nhận, chưa xác nhận xếp**.
- Khi có mạng, thiết bị gửi lại cùng mã yêu cầu, không sinh mã mới cho mỗi lần thử lại.
- Hệ thống kiểm tra trên trạng thái hiện hành khi nhận; không mặc định chấp nhận vì thời điểm quét sớm hơn.
- Bao hoặc chuyến còn yêu cầu tạm ghi nhận chưa được đối soát không đủ điều kiện chốt xuất theo luồng thông thường.
- Nếu kết quả đồng bộ là xung đột, nhân viên phải đối chiếu kiện thực tế; không tiếp tục dựa vào màu “đã quét” cũ.

Nếu doanh nghiệp bắt buộc xuất trong thời gian mất mạng, BA phải đặc tả riêng cơ chế phân giao độc quyền trước đó: phạm vi kiện hoặc bao, người chịu trách nhiệm, điều kiện bàn giao quyền, kiểm soát khi quyền hết hiệu lực và cách ngăn hai nơi cùng được phép xuất. Chỉ lưu một danh sách ngoại tuyến rồi hy vọng đối soát cuối ngày không đáp ứng mục tiêu ngăn trùng. Hết hạn quyền cũng không tự chứng minh kiện đã quay lại kho; phải xử lý trạng thái không chắc chắn trước khi tái giao cho nơi khác.

### Sự kiện đến muộn không được viết đè hiện trạng

Giả sử chuỗi đã được công nhận là:

```text
A. K-240-01 được đưa vào B-18.
B. K-240-01 được chuyển hợp lệ từ B-18 sang B-19.
C. Thiết bị gửi muộn một yêu cầu cũ muốn đưa K-240-01 vào B-18.
```

Ở C, hệ thống không dùng giờ trên thiết bị để thay hiện trạng về `B-18`. Nó giữ `B-19` hiện hành, ghi nhận yêu cầu đến muộn và trả kết quả phù hợp với quan hệ đã thay đổi. Nếu yêu cầu C là gửi lại đúng yêu cầu A đã xử lý, kết quả gốc được tham chiếu nhưng không được tạo lại hiệu lực.

Nếu chưa từng có A trong hệ thống mà sự kiện chuyển B đã đến trước, cũng không tự bịa quan hệ nguồn để làm B thành công. Có thể đưa vào chờ đối soát hoặc từ chối với lý do thiếu điều kiện nguồn theo chính sách đã chốt. Cần có người phụ trách hàng đợi ngoại lệ và thời hạn xử lý, thay vì để kiện kẹt vô thời hạn.

### Hai nhân viên thao tác gần như cùng lúc

| Bước | Cửa kho 1 | Cửa kho 2 | Kết quả hợp lệ |
|---|---|---|---|
| 1 | Quét K-240-01 vào B-18 | Quét K-240-01 vào B-19 | Hai yêu cầu có thể cùng tới |
| 2 | Yêu cầu được quyết định trước | Yêu cầu còn lại đang chờ | Chưa được báo cả hai đã xác nhận |
| 3 | B-18 được công nhận hiện hành | Nhận xung đột với B-18 | Chỉ một quan hệ hiện hành |
| 4 | Thực hiện theo xác nhận | Giữ kiện và kiểm tra thực tế | Không tự chuyển bao vì lượt quét sau |

“Được quyết định trước” là thứ tự công nhận nhất quán của hệ thống, không phải một khẳng định chắc chắn về ai chạm vào kiện trước ngoài đời. Nếu thực tế khác dữ liệu, dùng bằng chứng và quy trình điều chỉnh, không dùng suy đoán từ tốc độ phản hồi.

## 9. Nhật ký, bảng kê và trách nhiệm khi có xung đột

Ngăn dữ liệu trùng chỉ có ý nghĩa nếu người quản lý truy ra được kiện đang ở đâu và ai phải xử lý. Một nhật ký phục vụ điều tra nghiệp vụ nên cho phép nối các thông tin:

```text
Yêu cầu quét
  → định danh kiện chuẩn
  → quan hệ hiện hành trước quyết định
  → kết quả kiểm tra
  → quan hệ sau quyết định hoặc lý do không thay đổi
  → bảng kê / bàn giao liên quan
  → người xử lý ngoại lệ nếu có
```

Cần giữ riêng hai thước đo:

- **Số lượt quét:** Có thể lớn vì gửi lại, quét kiểm tra hoặc quét sai.
- **Số kiện được xác nhận:** Đếm theo quan hệ có hiệu lực, không đếm số dòng nhật ký.

Một lượt quét bị chặn không được làm tăng số kiện, khối lượng cộng dồn, số tiền COD dự kiến trên bảng kê hoặc số lần giao. Việc đưa kiện lên chuyến không có nghĩa đã giao thành công hay đã thu tiền. Nếu vận đơn nhiều kiện có COD, cách phân bổ tiền phải theo quy tắc riêng; không nhân bản toàn bộ COD cho mỗi kiện hoặc mỗi lần quét.

Bằng chứng giao hàng thuộc lần giao cuối có thể giúp đối soát hành trình, nhưng không tự thay thế bằng chứng một kiện đã rời bao ở kho trung chuyển. Cần dùng đúng bằng chứng cho đúng bước: nhật ký quét để nhận diện thao tác, bảng kê và xác nhận giao nhận để xác định bàn giao, bằng chứng giao hàng để xác định kết quả lần giao, bảng kê COD để đối chiếu tiền.

### Hàng đợi ngoại lệ cần có chủ sở hữu

Khi một kiện bị chặn, nên có trạng thái xử lý rõ ràng như “chờ kiểm tra tại cửa kho”, người hoặc nhóm phụ trách, vị trí giữ thực tế, thời điểm phát hiện và kết quả cuối. Không cần đổi quan hệ chứa chỉ để tạo một phiếu xử lý.

Các chỉ số hữu ích gồm tỷ lệ lượt quét bị phân loại trùng, số xung đột đích, thời gian giải quyết, số lần sửa sau niêm phong và số ngoại lệ còn mở trước giờ chốt chuyến. Tỷ lệ trùng cao có thể do mạng hoặc phản hồi thiết bị chậm, không mặc định do nhân viên làm sai. Chỉ số để phát hiện quy trình cần sửa, không thay cho xác minh từng kiện.

## 10. Sản phẩm mẫu: hai bao, hai chuyến và một lượt gửi chậm

### Dữ kiện

Tại kho `HN-01`, hai bao `B-18` và `B-19` đang mở. Chuyến `C-HN-07` và `C-HN-08` đang ở giai đoạn chuẩn bị xếp hàng, chưa xuất. Áp dụng các chính sách sau:

- Một kiện chỉ có một bao hiện hành và một chuyến hiệu lực cho chặng hiện tại.
- Bao phải chốt thành phần trước khi xếp lên chuyến.
- Chỉ chuyển bao khi cả nguồn và đích còn được phép điều chỉnh.
- Lượt quét ngoại tuyến chưa đủ điều kiện chốt xuất.
- Gửi lại đúng yêu cầu không tạo hiệu lực mới.

Các kiện đều là hàng thông thường:

| Kiện | Liên kết vận đơn | Trạng thái ban đầu |
|---|---|---|
| K-240-01 | VD-240 | Chưa có bao, chưa có chuyến hiện hành |
| K-240-02 | VD-240 | Chưa có bao, chưa có chuyến hiện hành |
| K-241-01 | VD-241 | Đã xếp trực tiếp lên C-HN-08, chưa thuộc bao |

Xử lý theo đúng thứ tự trong mỗi nhánh; B tiếp nối kết quả A, còn C là ca dữ liệu độc lập:

**Nhánh A: hai cửa cùng xếp một kiện**

1. Cửa 1 gửi `RQ-101`: xếp `K-240-01` vào `B-18`.
2. Cửa 2 gửi `RQ-102`: xếp cùng kiện vào `B-19` gần như đồng thời.
3. Hệ thống đã công nhận `RQ-101` trước.
4. Cửa 1 gửi lại `RQ-101` vì mất phản hồi.

**Nhánh B: chuyển bao rồi nhận dữ liệu cũ**

Bắt đầu từ kết quả hợp lệ của nhánh A. Nhân viên được phép chuyển `K-240-01` từ `B-18` sang `B-19`, cả hai bao còn mở. Sau khi chuyển thành công, một yêu cầu `RQ-099` chưa từng được hệ thống xử lý, được thiết bị ghi từ trước đó, mới gửi tới với nội dung xếp kiện vào `B-18`.

**Nhánh C: bao có kiện đang thuộc chuyến khác**

Đây là ca kiểm tra dữ liệu cũ độc lập, không cộng tiếp thành phần từ hai nhánh trên. Bảng kê `B-18` ở trạng thái đã chốt đang ghi hai kiện `K-240-02` và `K-241-01`. Kiện `K-241-01` vẫn có quan hệ xếp trực tiếp hiện hành lên `C-HN-08`. Nhân viên yêu cầu xếp cả bao `B-18` lên `C-HN-07`.

### Đầu ra hoàn chỉnh của luồng A → B

Sau khi xử lý lượt gửi chậm trong B, đối chiếu thực tế xác nhận `B-19` chỉ chứa `K-240-01`. Nhân viên có quyền chốt thành phần bao, rồi xác nhận xếp `B-19` lên `C-HN-07` khi chuyến vẫn nhận xếp và không có xung đột. Đây là bước hoàn tất bổ sung của luồng A → B, không dùng thành phần bao của ca C.

| Bước | Quyết định được công nhận | Quan hệ và tác động bảng kê |
|---|---|---|
| A — `RQ-101` lần đầu | Chấp nhận xếp vào `B-18` | Tạo một quan hệ `K-240-01`–`B-18`; bao tăng một kiện |
| A — `RQ-102` | Chặn xung đột đích | Giữ `B-18` hiện hành; `B-19` không tăng kiện |
| A — gửi lại `RQ-101` | Tham chiếu quyết định gốc | Không tạo thêm quan hệ hoặc cộng lại bảng kê |
| B — chuyển có kiểm soát | Kết thúc nguồn và mở đích trong cùng quyết định | `B-18` giảm một, `B-19` tăng một; lịch sử hai quan hệ liên kết với bằng chứng chuyển |
| B — `RQ-099` đến muộn | Chặn yêu cầu xếp thông thường vào nguồn cũ | Giữ `B-19` hiện hành; lưu lý do không thay đổi |
| Hoàn tất — chốt và xếp `B-19` lên `C-HN-07` | Chấp nhận sau đối chiếu thành phần và chuyến | Một bao, một kiện vật lý trên chuyến; chuyến hiệu lực của kiện suy ra qua bao, không cộng thêm một dòng xếp độc lập |
| C — ca độc lập xếp `B-18` lên `C-HN-07` | Không xác nhận cả lần xếp bao | Không thêm kiện nào vào chuyến mới; giữ nguyên quan hệ cũ và mở việc đối soát |

Kết thúc riêng luồng A → B, `K-240-01` có một bao hiện hành `B-19` và một chuyến hiệu lực `C-HN-07`; `K-240-02` chưa được xếp vì không có thao tác nào xác nhận kiện này. Nhật ký vẫn có ba lần gửi của A, quyết định chuyển, yêu cầu đến muộn và quyết định chốt/xếp bao. Bộ đầu ra bàn giao gồm bảng trên, bảng kê thành phần đã chốt của `B-19`, bảng kê chuyến thể hiện một kiện qua bao và liên kết bằng chứng chuyển; không phát sinh kết quả giao hàng hoặc thu COD.

### Vì sao chọn thiết kế này?

1. **Ràng buộc theo kiện, không theo vận đơn:** `K-240-01` và `K-240-02` cùng `VD-240` nhưng chỉ kiện đã được xác nhận mới vào bảng kê. Cách này ngăn cả bỏ sót kiện lẫn nhân bản kiện từ một lần quét vận đơn.
2. **Tách gửi lại khỏi xung đột:** `RQ-101` gửi lại nhận kết quả gốc, còn `RQ-102` phải bị chặn. Một thông báo “trùng” chung không đủ chỉ dẫn nhân viên có được tiếp tục xếp hay cần giữ kiện.
3. **Chuyển nguồn–đích có liên kết:** Kết thúc `B-18` và mở `B-19` trong cùng quyết định tránh hai nơi cùng giữ quyền hoặc mất dấu kiện do chỉ ghi được một nửa. Giờ thiết bị của `RQ-099` không được đảo ngược quyết định đó.
4. **Bảo vệ toàn bộ thành phần bao:** Nhánh C không được xếp riêng phần hợp lệ mà báo cả bao thành công. Muốn tách phải có quy trình và bảng kê mới, vì người nhận chuyến cần biết đúng số kiện và bên còn giữ trách nhiệm.

### Câu hỏi

1. Nhánh A có bao nhiêu lượt yêu cầu gửi đến và bao nhiêu quan hệ kiện–bao hiện hành?
2. Phản hồi cho `RQ-102` và lần gửi lại `RQ-101` khác nhau thế nào?
3. Nhánh B có được dùng giờ ghi trên thiết bị để khôi phục `B-18` không? Lịch sử cần giữ những gì?
4. Ở nhánh C, chỉ kiểm tra bao chưa thuộc chuyến khác có đủ không? Cần xử lý số kiện nào trên chuyến mới?
5. Nếu nhãn vận đơn `VD-240` được dùng cho cả hai kiện mà không có định danh phân biệt, điểm nào trong luồng xác nhận phải dừng?

<details>
<summary>Tự đối chiếu năm câu hỏi của sản phẩm mẫu</summary>

1. **Nhánh A:** Có ba lần gửi: `RQ-101`, `RQ-102`, rồi gửi lại `RQ-101`. Chỉ có một quan hệ kiện–bao hiện hành: `K-240-01` trong `B-18`. Số lần gửi không phải số kiện được xếp.
2. **Hai phản hồi:** `RQ-102` là xung đột đích nên phải giữ kiện và kiểm tra; gửi lại `RQ-101` là trả lại quyết định gốc, không tạo quan hệ mới. Một bên chưa được chấp nhận, bên kia đã có kết quả hợp lệ từ trước.
3. **Nhánh B:** Sau chuyển, `B-19` là bao hiện hành. `RQ-099` không được khôi phục `B-18`. Giữ quan hệ từng có ở `B-18`, sự kiện kết thúc, quan hệ mới ở `B-19`, quyết định chuyển, bằng chứng và yêu cầu đến muộn bị chặn. Không xóa lịch sử để chỉ còn một dòng trông có vẻ sạch.
4. **Nhánh C:** Kiểm tra riêng mã bao là chưa đủ. Có xung đột ở chuyến hiệu lực của `K-241-01`. Theo chính sách của bài, không xác nhận cả lần xếp bao, không thêm hai kiện vào `C-HN-07`, không âm thầm thêm riêng `K-240-02`. Phải đối soát dữ liệu cũ, điều chỉnh hoặc tách bao bằng quy trình hợp lệ rồi yêu cầu xếp lại. Việc bao đã chốt cũng cần được xử lý đúng quy trình khi thay thành phần.
5. **Nhận diện:** Nếu chỉ biết `VD-240` mà chưa biết kiện nào, phải dừng trước khi công nhận xếp, yêu cầu nhận diện kiện. Không suy ra hai kiện cùng được xếp từ một lần quét vận đơn.

</details>

## 11. Tiêu chí nghiệm thu có thể quan sát được

Các tiêu chí sau kiểm tra kết quả nghiệp vụ, không ràng buộc nhóm phát triển vào một loại cơ sở dữ liệu hoặc cơ chế khóa cụ thể.

| Mã | Điều kiện và hành động | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Kiện chưa có bao, quét vào bao mở hợp lệ | Một quan hệ hiện hành được tạo; bảng kê tăng đúng một kiện |
| AC-02 | Gửi lại đúng mã yêu cầu và nội dung của AC-01 | Không tạo thêm quan hệ, không cộng chỉ tiêu lần nữa; tham chiếu được quyết định gốc |
| AC-03 | Yêu cầu mới quét lại cùng kiện vào cùng bao hiện hành | Báo đã có; số kiện không đổi |
| AC-04 | Kiện đang ở B-18, quét thông thường vào B-19 | Bị chặn xung đột; B-18 vẫn hiện hành; không tự chuyển |
| AC-05 | Hai yêu cầu đồng thời đưa kiện vào hai bao | Tối đa một yêu cầu tạo hiệu lực; dữ liệu sau xử lý có đúng một bao hiện hành |
| AC-06 | Xếp trực tiếp kiện đã có chuyến hiệu lực sang chuyến khác | Không tạo chuyến hiệu lực thứ hai; chỉ ra chuyến đang giữ quan hệ |
| AC-07 | Xếp bao có một kiện mâu thuẫn chuyến | Không xác nhận toàn bộ lần xếp bao theo chính sách đã chọn; không cập nhật bảng kê một phần mà báo thành công toàn bộ |
| AC-08 | Chuyển bao hợp lệ | Nguồn kết thúc và đích bắt đầu cùng một quyết định; không có trạng thái đã công nhận ở cả hai hoặc mất cả hai do lỗi giữa chừng |
| AC-09 | Chuyển bao nhưng quan hệ nguồn đã đổi | Từ chối dựa trên thông tin cũ; giữ hiện trạng mới, không chuyển nhầm |
| AC-10 | Quét thêm vào bao đã niêm phong hoặc chuyến không còn nhận xếp | Bị chặn ở luồng thông thường; không tự mở khóa hoặc sửa thành phần |
| AC-11 | Đồng bộ lượt quét ngoại tuyến bị xung đột | Từ tạm ghi nhận sang cần xử lý, không báo đã xác nhận; chưa đủ điều kiện chốt xuất |
| AC-12 | Lượt quét cũ đến sau chuyển bao | Không phục hồi nguồn cũ; nhật ký giữ được kết quả xử lý và hiện trạng đúng |
| AC-13 | Gửi lại yêu cầu cũ đã thành công nhưng kiện đã chuyển đi | Không tái tạo quan hệ cũ; phân biệt kết quả gốc và vị trí hiện hành |
| AC-14 | Chuyến tới nhưng một kiện chưa có xác nhận nhận hợp lệ | Không giải phóng kiện đó chỉ dựa vào trạng thái chung của chuyến |
| AC-15 | Một đơn có hai kiện hợp lệ đi hai bao | Không chặn chỉ vì trùng đơn hoặc vận đơn; vẫn kiểm soát từng kiện |
| AC-16 | Nhãn thay thế trỏ về cùng định danh kiện | Chống trùng theo kiện chuẩn, không tạo một kiện logic mới |
| AC-17 | Bảng kê hiển thị cả bao và chi tiết kiện | Số kiện vật lý không bị cộng hai lần; quét lại không làm đổi tổng |
| AC-18 | Bất kỳ yêu cầu bị chặn hoặc trùng | Không phát sinh giao thành công, lần giao mới hay khoản COD mới từ lượt quét đó |

Ngoài phản hồi trên màn hình, nghiệm thu cần đối chiếu quan hệ hiện hành, lịch sử kết thúc, bảng kê nguồn–đích và nhật ký quyết định. Một màn hình báo lỗi đúng nhưng dữ liệu vẫn ghi thêm quan hệ thứ hai là chưa đạt. Ngược lại, dữ liệu không trùng nhưng thiết bị vẫn báo “đã xếp thành công” cho yêu cầu bị chặn cũng chưa đạt vì có thể dẫn tới xếp vật lý sai.

## 12. Những điểm BA cần chốt với vận hành

Trước khi bàn giao đặc tả, phải trả lời dứt khoát các câu hỏi gắn với quy trình thực tế:

- Định danh nào duy nhất cho kiện? Nhãn in lại và vận đơn nhiều kiện được xử lý ra sao?
- Trạng thái nào giữ hoặc kết thúc quan hệ kiện–bao, kiện–chuyến và bao–chuyến?
- Chuyến tương lai chỉ là kế hoạch hay đã được phép nhận hàng? Điều kiện chuyển chặng là gì?
- Kiện đi qua bao được suy ra chuyến thế nào? Có cho phép xếp trực tiếp song song với quan hệ qua bao không?
- Bao phải chốt ở bước nào? Thay thành phần làm vô hiệu xác nhận hoặc bảng kê nào?
- Có chấp nhận một phần khi xếp bao không? Nếu có, phần còn lại được tách, giữ và bàn giao theo chứng từ nào?
- Ai được lấy ra, chuyển bao, chuyển chuyến và xử lý sau niêm phong? Cần bằng chứng gì?
- Khi ngoại tuyến, đâu là tạm ghi nhận và đâu là xác nhận có quyền xuất? Ai chịu trách nhiệm xử lý xung đột đồng bộ?
- Khi thiếu kiện hoặc không chắc kiện đang ở đâu, ai giữ trách nhiệm cho tới khi có kết luận?
- Số kiện, khối lượng và COD trên từng bảng kê lấy từ quan hệ hiệu lực nào, tránh cộng lại ở đâu?

Quy tắc cốt lõi có thể diễn đạt ngắn gọn: **giữ mọi bằng chứng cần thiết, nhưng chỉ công nhận một quan hệ chứa và một quyền vận chuyển hiện hành phù hợp cho mỗi kiện.** Lượt quét lặp cần được giải thích; thay đổi nguồn–đích cần được kiểm soát; một trạng thái không chắc chắn không được biến thành xác nhận xuất hàng chỉ để quy trình tiếp tục.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chặn mọi kiện cùng vận đơn vào bao thứ hai | Dùng vận đơn nhiều kiện làm khóa duy nhất khiến kiện khác của cùng khách bị chặn nhầm | Sai: khóa theo `VD-240`. Đúng: phân giải `K-240-01`, `K-240-02` rồi kiểm tra từng kiện chuẩn; nhãn thay thế trỏ về cùng kiện gốc |
| Chỉ bỏ lượt quét lặp trong một cửa sổ thời gian | Nhầm thời gian gần nhau với cùng tác động nghiệp vụ; gửi lại muộn vẫn có thể tăng bảng kê | Sai: sau cửa sổ thời gian thì cộng lại. Đúng: tra mã yêu cầu và nội dung gốc, đồng thời kiểm tra quan hệ hiện hành với yêu cầu mới |
| Tin cảnh báo ở màn hình là đủ ngăn hai cửa cùng xếp | Hai thiết bị đều có thể đọc trạng thái cũ “chưa có bao”; cả hai báo thành công và dẫn đến tranh chấp trách nhiệm | Đặt tiêu chí AC-05 cho nơi công nhận nghiệp vụ và mọi kênh ghi; kiểm thử hai yêu cầu cạnh tranh, chỉ một quan hệ được tạo, phản hồi còn lại là xung đột |
| Ghi đè bao hiện tại theo giờ quét cũ được đồng bộ | Đồng hồ thiết bị bị coi như thứ tự hiệu lực; kiện đã chuyển sang bao mới lại xuất hiện ở bao nguồn | Giữ quan hệ hiện hành và lịch sử chuyển; lưu riêng thời điểm quét, thời điểm nhận và lý do chặn yêu cầu cũ, như `RQ-099` sau nhánh B |
| Cộng cả số kiện trong bao lẫn dòng chi tiết trên chuyến | Không phân biệt bản chiếu với quan hệ xếp độc lập; bảng kê phình số kiện và có thể nhân bản COD dự kiến | Sai: 12 kiện qua bao + 12 dòng chi tiết = 24. Đúng: 12 kiện chuẩn duy nhất; chỉ tiêu tiền lấy từ quy tắc COD, không từ số dòng quét |
| Thêm hoặc bỏ kiện trong bao đã niêm phong rồi giữ nguyên xác nhận chuyến | Bỏ qua phiên bản thành phần làm chứng từ không còn khớp hàng thực tế | Chặn thao tác thường; nếu được phê duyệt mở lại thì kiểm đếm, lập bằng chứng, chốt phiên bản và xác nhận lại các bảng kê bị ảnh hưởng |
| Thấy chuyến “đã tới” thì giải phóng toàn bộ kiện, hoặc lấy bằng chứng giao hàng để thay xác nhận kho | Trộn trạng thái chuyến với bàn giao từng kiện và kết quả lần giao; kiện chưa nhận có thể bị giao tiếp cho chuyến khác | Chỉ kết thúc quyền chặng trước cho kiện có xác nhận nhận hợp lệ; kiện thiếu vào hàng đợi ngoại lệ có người chịu trách nhiệm. Dùng chứng từ bàn giao kho cho chuyển chặng, không tự suy từ bằng chứng giao hàng cuối |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với sản phẩm mẫu; không cộng dồn dữ kiện giữa các bài. Giữ chính sách mỗi kiện tối đa một bao hiện hành, một quyền vận chuyển hiện hành phù hợp; quét ngoại tuyến chưa đủ điều kiện xuất.

### Bài 1 — Phân loại bốn lần gửi

**Đầu vào:** `K-310-01` chưa có bao hoặc chuyến. `B-31` và `B-32` đều mở, đúng kho, người thao tác có quyền. Hệ thống nhận tuần tự:

1. `RQ-3101`: xếp `K-310-01` vào `B-31`.
2. Gửi lại đúng `RQ-3101` với cùng nội dung.
3. `RQ-3102`: quét lại kiện đó vào `B-31`.
4. `RQ-3103`: quét kiện đó vào `B-32` bằng thao tác xếp thông thường.

**Đầu ra:** Lập bảng bốn dòng gồm phân loại, thay đổi quan hệ và phản hồi tại kho. Tính số lần gửi, số mã yêu cầu khác nhau, số kiện cuối cùng của từng bao và số quan hệ kiện–bao hiện hành của kiện.

### Bài 2 — Chuyển bao, dữ liệu muộn và nguồn đã cũ

**Đầu vào:** `K-420-01` thuộc `B-41`, quan hệ nguồn phiên bản 3. `B-41`, `B-42`, `B-43` đều mở, chưa thuộc chuyến; các thao tác có quyền và bằng chứng phù hợp trừ khi điều kiện nguồn không còn đúng. Nhận theo thứ tự:

1. Yêu cầu `CH-4201` chuyển từ `B-41`, phiên bản nguồn 3, sang `B-42`; đã được công nhận thành công.
2. `RQ-4209` là yêu cầu mới trong hệ thống, quét xếp vào `B-41` từ thiết bị ngoại tuyến; giờ quét trước bước 1 nhưng mới gửi tới.
3. Thiết bị gửi lại đúng `CH-4201`, cùng toàn bộ nội dung gốc.
4. `CH-4202` yêu cầu chuyển từ `B-41`, phiên bản nguồn 3, sang `B-43` theo thông tin cũ.

**Đầu ra:** Xác định bao hiện hành sau từng bước, phân biệt phản hồi ở bước 2 và 3, quyết định ở bước 4. Liệt kê ít nhất bốn nhóm bằng chứng cần nối được để điều tra; giải thích vì sao không được xóa quan hệ `B-41` khỏi lịch sử.

### Bài 3 — Một kiện xung đột trong bao đã chốt

**Đầu vào:** Ca kiểm tra dữ liệu cũ tại kho có `B-51` đã chốt, ghi ba kiện `K-510-01`, `K-510-02`, `K-510-03`, chưa gán chuyến cho bao. Riêng `K-510-02` còn một quan hệ xếp trực tiếp hiện hành trên `C-52`. Yêu cầu `RQ-5101` xếp cả bao lên `C-51`; cả hai chuyến chưa xuất. Chính sách không chấp nhận xếp một phần bao. Nhân viên gửi lại đúng yêu cầu này sau khi mất phản hồi; chưa có điều chỉnh dữ liệu giữa hai lần gửi.

**Đầu ra:** Ghi quyết định cho hai lần gửi và mức tăng số kiện của `C-51`. Đề xuất trình tự đối soát để có thể yêu cầu xếp lại sau đó mà không sửa âm thầm bao đã chốt. Viết hai tiêu chí Given–When–Then cho lần đầu và lần gửi lại, bao gồm cả dữ liệu và thông báo thiết bị.

### Bài 4 — Bàn giao một phần, ngoại tuyến và COD

**Đầu vào:** `C-61` xếp trực tiếp bốn kiện `K-610-01` đến `K-610-04`, đã tới kho nhận. Bên nhận có xác nhận hợp lệ cho ba kiện đầu và đã kết thúc quyền vận chuyển chặng trước của chúng; `K-610-04` chưa được nhận, vẫn giữ quyền vận chuyển của `C-61`. Không kiện nào thuộc bao. `C-62` đang nhận xếp; quy trình cho phép ba kiện đã nhận đi tiếp. Hệ thống nhận tuần tự:

1. `RQ-6101`: xếp `K-610-03` lên `C-62`, các điều kiện đều đạt.
2. Một yêu cầu ngoại tuyến `RQ-6102` xếp `K-610-04` lên `C-62` được đồng bộ, chưa có xác nhận nhận kiện bổ sung.
3. Gửi lại đúng `RQ-6101`.

Vận đơn `VD-6103` gắn riêng `K-610-03` có COD dự kiến `250.000 đồng`; chưa có lần giao cuối hoặc chứng từ thu tiền. Báo cáo thử nghiệm lại hiển thị “đã thu `500.000 đồng`” sau bước 3.

**Đầu ra:** Lập bảng quyết định ba sự kiện và quyền vận chuyển cuối của cả bốn kiện. Chỉ ra số kiện được thêm vào `C-62`, cách thể hiện hai kiện đã nhận nhưng chưa xếp tiếp, bên chịu trách nhiệm đối soát kiện chưa nhận và chứng từ phải kiểm tra. Viết bốn AC cho nhận một phần, đồng bộ ngoại tuyến, gửi lại và COD; xác định thông tin tiền nào được phép hiển thị từ dữ kiện đã có.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Lần gửi | Phân loại | Quan hệ / bảng kê | Phản hồi |
|---|---|---|---|
| 1 | Yêu cầu mới hợp lệ | Tạo quan hệ với `B-31`, tăng một kiện | Đã xác nhận vào `B-31` |
| 2 | Gửi lại đúng yêu cầu | Không thay đổi | Quyết định gốc của `RQ-3101`, hiện vẫn ở `B-31` |
| 3 | Quét lại cùng đích bằng yêu cầu mới | Không thay đổi | Đã có trong bao này, không cộng thêm |
| 4 | Xung đột đích | Giữ `B-31`, không tạo quan hệ `B-32` | Giữ kiện và kiểm tra hoặc dùng quy trình chuyển hợp lệ |

Có **4 lần gửi, 3 mã yêu cầu khác nhau, 1 kiện trong `B-31`, 0 kiện trong `B-32`, 1 quan hệ kiện–bao hiện hành**. Nhật ký bốn lần gửi không phải bốn tác động nghiệp vụ; hai kiểu lặp được giải thích riêng để nhân viên không tiếp tục quét nhằm tăng số lượng.

### Bài 2

1. Sau `CH-4201`, `B-42` hiện hành; quan hệ `B-41` đã kết thúc, hai đầu liên kết cùng quyết định chuyển.
2. Sau `RQ-4209`, vẫn là `B-42`. Yêu cầu mới đến muộn xung đột với hiện trạng nên bị chặn, không dùng giờ thiết bị để khôi phục nguồn cũ.
3. Gửi lại `CH-4201` trả quyết định chuyển gốc và hiện trạng `B-42`, không chuyển lần nữa. Khác bước 2, đây là một yêu cầu đã có kết quả thành công chứ không phải yêu cầu xếp mới bị xung đột.
4. `CH-4202` bị từ chối do nguồn `B-41` phiên bản 3 không còn hiện hành; không tạo quan hệ với `B-43`.

Bằng chứng cần nối gồm: **nội dung và các lần nhận yêu cầu; quan hệ nguồn cùng phiên bản và sự kiện kết thúc; quan hệ đích cùng quyết định chuyển; người, vị trí và bằng chứng kiểm đếm/chuyển; các phiên bản bảng kê và kết quả chặn yêu cầu muộn**. Giữ lịch sử `B-41` để giải thích kiện đã ở đâu và ai chuyển; xóa nó sẽ làm mất căn cứ quyết định, không làm dữ liệu vận hành đúng hơn.

### Bài 3

Lần đầu bị chặn vì `K-510-02` đang có quyền vận chuyển của `C-52`; lần gửi lại tham chiếu cùng kết quả chặn. **Cả hai lần đều tăng 0 kiện vào `C-51`**, không chỉ loại riêng kiện xung đột rồi xếp hai kiện kia.

Người đối soát phải giữ bao tại vị trí kiểm soát, kiểm tra quan hệ trực tiếp `C-52`, bảng kê thành phần và bằng chứng xếp thực tế. Nếu xác minh cần điều chỉnh hoặc tách bao, người có thẩm quyền thực hiện quy trình mở lại, kiểm đếm, kết thúc/điều chỉnh đúng quan hệ, chốt thành phần và niêm phong lại theo chính sách. Không kết thúc `C-52` chỉ để hết cảnh báo. Sau khi dữ kiện được sửa hợp lệ, dùng yêu cầu nghiệp vụ mới để xếp lại; không sửa nội dung `RQ-5101` đã có kết quả.

- **AC lần đầu:** Given `B-51` có một kiện còn trên `C-52`, When yêu cầu xếp cả bao lên `C-51`, Then không tạo quan hệ bao–`C-51` hay quan hệ kiện–`C-51`, số kiện tăng 0, thiết bị chỉ rõ kiện/chuyến xung đột và không báo đã xếp bao.
- **AC gửi lại:** Given `RQ-5101` đã bị chặn và dữ kiện chưa đổi, When gửi lại đúng mã và nội dung, Then tham chiếu kết quả chặn gốc, hiện trạng không đổi, không tăng số kiện và không đổi thông báo thành thành công.

### Bài 4

| Sự kiện | Quyết định | Tác động |
|---|---|---|
| `RQ-6101` | Chấp nhận | `K-610-03` có quyền vận chuyển của `C-62`; thêm đúng một kiện |
| Đồng bộ `RQ-6102` | Chặn xung đột; chuyển việc tạm ghi nhận sang cần đối soát | `K-610-04` vẫn thuộc trách nhiệm chặng `C-61`, không được xác nhận xếp lên `C-62` |
| Gửi lại `RQ-6101` | Trả quyết định gốc | Không thêm kiện, quyền `C-62` của `K-610-03` giữ nguyên |

Cuối cùng, `K-610-01` và `K-610-02` đã được kho nhận, chưa có quyền vận chuyển của chuyến mới; phải thể hiện “đã nhận, chờ xếp chặng tiếp” cùng bên giữ trách nhiệm tại kho, không tự gán `C-62`. `K-610-03` thuộc `C-62`, `K-610-04` chưa được giải phóng khỏi `C-61`. Chuyến mới tăng **1 kiện**, không phải 3 hoặc 4.

Nhóm phụ trách đối soát bàn giao kho–chuyến nhận việc thiếu `K-610-04`, xác định vị trí giữ thực tế và trách nhiệm theo quy trình; không mặc định nhân viên quét đã nhận kiện. Kiểm tra bảng kê bốn kiện của `C-61`, xác nhận nhận từng kiện, nhật ký nguồn/nhận của `RQ-6102` và bảng kê `C-62`. Với tiền phải đối chiếu riêng vận đơn và bảng kê/biên nhận COD; bằng chứng giao hàng cuối, nếu sau này có, không tự thay thế chứng từ nhận ở kho.

- **AC nhận một phần:** Given chỉ ba kiện có xác nhận nhận hợp lệ, When đóng bước đối soát nhận hiện tại, Then chỉ ba kiện được kết thúc quyền chặng trước; kiện thứ tư vẫn thể hiện trách nhiệm chưa hoàn tất.
- **AC ngoại tuyến:** Given `K-610-04` chưa có xác nhận nhận và còn thuộc `C-61`, When đồng bộ `RQ-6102`, Then không tạo quyền `C-62`, thiết bị báo cần xử lý thay vì đã xác nhận và không cho dùng lượt quét đó làm căn cứ xuất kiện.
- **AC gửi lại:** Given `RQ-6101` thành công, When gửi lại đúng nội dung, Then `C-62` vẫn chỉ tăng một kiện so với trước cả chuỗi, không tạo thêm quyền vận chuyển.
- **AC COD:** Given COD dự kiến của `VD-6103` là `250.000 đồng` và không có chứng từ thu tiền, When xếp kiện hoặc gửi lại yêu cầu, Then giữ nguyên COD dự kiến `250.000 đồng`, không tạo khoản thu, không hiển thị “đã thu `500.000 đồng`”. Trong phạm vi dữ kiện bài, tiền thu được xác nhận từ các sự kiện này là **0 đồng**; không được đổi nhãn “dự kiến” thành “đã thu” chỉ từ quét xếp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một bao hiện hành cùng một chuyến suy ra qua bao không nhất thiết là hai quyền vận chuyển?
2. Khi người vận hành in lại nhãn kiện, yếu tố nào phải giữ nguyên để quy tắc chống trùng còn đúng?
3. Vì sao “chuyến đã tới” và “kiện đã kết thúc quyền chặng trước” cần hai điều kiện khác nhau?
4. Nếu mã yêu cầu cũ được gửi lại với bao đích khác, có được trả thành công như một lần gửi lại thông thường không? Vì sao?
5. Vì sao kết quả dữ liệu đúng nhưng thiết bị vẫn báo thành công cho lượt bị chặn là chưa đạt nghiệm thu?
6. Một người được phê duyệt xử lý ngoại lệ có thể cho một kiện ở hai bao hiện hành để sửa sau không? Cần làm gì thay thế?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Bao mô tả quan hệ chứa, chuyến mô tả quyền vận chuyển; kiện có thể đi qua bao tới đúng một chuyến. Chỉ mâu thuẫn khi tồn tại thêm đường xếp hiệu lực không nhất quán hoặc bị đếm như một kiện thứ hai.
2. Định danh kiện chuẩn phải giữ nguyên; nhãn mới là cách nhận diện thay thế, không phải kiện logic mới. Nếu tạo hồ sơ mới theo mã in lại, hệ thống có thể chấp nhận cùng vật thể ở hai đích mà không nhận ra.
3. Xe tới chỉ chứng minh mốc của chuyến, không chứng minh từng kiện đã được bàn giao. Kiện thiếu xác nhận nhận phải giữ trách nhiệm chặng trước hoặc trạng thái ngoại lệ đúng quy trình, không được tự giải phóng để xếp chuyến sau.
4. Không. Cùng mã nhưng khác nội dung là dữ liệu không hợp lệ, vì kết quả gốc chỉ áp dụng cho nội dung gốc. Phải lưu dấu vết, yêu cầu sửa cách gửi hoặc tạo thao tác mới hợp lệ, không làm đổi quyết định cũ.
5. Nhân viên có thể xếp hàng vật lý theo thông báo thành công dù bảng kê không nhận. Nghiệm thu phải kiểm tra đồng thời quan hệ, chỉ tiêu bảng kê và hướng dẫn tại hiện trường, tránh tạo chênh lệch hàng–chứng từ.
6. Không; thẩm quyền ngoại lệ không hủy bất biến duy nhất. Người đó phải xác minh hàng và bằng chứng rồi kết thúc/điều chỉnh nguồn, mở đích theo quy trình có kiểm soát, giữ liên kết và trách nhiệm rõ ràng.

</details>

## Checklist nghiệm thu

- [ ] Có định danh kiện chuẩn; đã kiểm thử một vận đơn nhiều kiện và nhãn in lại, không chặn nhầm hoặc nhân bản kiện.
- [ ] Đã liệt kê trạng thái bắt đầu/kết thúc hiệu lực của quan hệ kiện–bao, kiện–chuyến, bao–chuyến và phân biệt kế hoạch chặng sau.
- [ ] Hai cửa gửi yêu cầu cạnh tranh chỉ tạo tối đa một quan hệ hiện hành; yêu cầu còn lại không nhận phản hồi thành công sai.
- [ ] Gửi lại cùng mã và nội dung trả quyết định gốc; cùng mã khác nội dung bị chặn và có nhật ký.
- [ ] Quét lại cùng đích bằng mã yêu cầu mới không tăng số kiện, khối lượng hay COD dự kiến lần nữa.
- [ ] Chuyển bao kiểm tra đúng nguồn và phiên bản, kết thúc nguồn/mở đích trong cùng quyết định; lỗi giữa chừng không để dữ liệu hai đầu lệch nhau.
- [ ] Xếp bao kiểm tra chuyến hiệu lực của từng kiện; ca một kiện xung đột tăng 0 kiện theo chính sách không nhận một phần bao.
- [ ] Bao đã chốt/niêm phong không bị thay thành phần bằng thao tác thường; điều chỉnh được phê duyệt làm rõ phiên bản và bảng kê cần xác nhận lại.
- [ ] Sự kiện ngoại tuyến hoặc đến muộn không ghi đè hiện trạng mới; màn hình phân biệt tạm ghi nhận, xác nhận và cần đối soát.
- [ ] Khi nhận một phần, chỉ kiện có bằng chứng hợp lệ được giải phóng chặng trước; kiện chưa nhận có bên chịu trách nhiệm xử lý.
- [ ] Tổng chuyến đếm kiện chuẩn duy nhất qua bao và xếp trực tiếp; quét xếp không tạo kết quả lần giao, bằng chứng giao hàng hoặc khoản thu COD.
- [ ] Từ mỗi kết quả chấp nhận/trùng/xung đột truy được yêu cầu, quan hệ trước–sau, chứng từ liên quan và người phụ trách ngoại lệ; không lộ thông tin khách không cần thiết.

## Tài liệu tham khảo

- [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis)
  Tra cứu mô hình sự kiện theo dõi vật thể, quan hệ gom chứa và thông tin thời điểm/địa điểm để thiết kế dấu vết cho kiện–bao và bàn giao; nhật ký sự kiện không tự thay cho quyết định về quan hệ hiện hành.
- [GS1 — Core Business Vocabulary, tra cứu tại danh mục chuẩn](https://www.gs1.org/standards)
  Tra cứu từ vựng thống nhất về bước nghiệp vụ và trạng thái trong sự kiện logistics, hỗ trợ phân biệt xếp, dỡ, nhận và các mốc xử lý thay vì gom tất cả vào “đã quét”.
- [GS1 — General Specifications](https://www.gs1.org/standards/barcodes-epcrfid-id-keys/gs1-general-specifications)
  Tra cứu các khóa định danh và nguyên tắc dùng mã nhận diện đơn vị logistics, đặc biệt SSCC, khi làm rõ mã kiện, mã đơn vị gom và nhãn thay thế. Việc chọn cấp định danh phải khớp đơn vị vật lý doanh nghiệp theo dõi.

Các chuẩn trên hỗ trợ định danh và trao đổi bằng chứng; các bất biến một bao/một quyền vận chuyển hiện hành, điều kiện chuyển chặng và chính sách không xếp một phần bao trong bài vẫn phải được doanh nghiệp chốt trong quy trình và tiêu chí nghiệm thu, không mặc định là quy định chung do GS1 áp đặt.
