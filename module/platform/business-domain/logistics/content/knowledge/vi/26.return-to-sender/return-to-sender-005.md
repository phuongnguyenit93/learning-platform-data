# Theo dõi kiện hoàn đi qua các điểm trung chuyển

> **Trọng tâm bài học:** Thiết kế dòng theo dõi từng kiện hoàn qua các điểm trung chuyển bằng nhật ký quét, bảng kê và bằng chứng bàn giao, đồng thời chỉ rõ vị trí đã xác nhận và bên đang chịu trách nhiệm. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái theo bằng chứng hợp lệ của đúng kiện và đúng chặng; kế hoạch tuyến, tổng số kiện hoặc dữ liệu đến muộn không được thay thế bằng chứng thực tế.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và hồ sơ hoàn để không cập nhật nhầm kết quả khi một phần đơn đã giao.
- Thiết kế dữ liệu sự kiện và điều kiện chuyển trạng thái để xác định vị trí, chặng đang mở, bên chịu trách nhiệm và mức xác nhận tại từng điểm.
- Đối chiếu tập mã thực nhận với bảng kê, phát hiện thiếu, thừa và quét trùng dù tổng số kiện có thể bằng nhau.
- Xử lý cập nhật sai thứ tự, mất kết nối và sai tuyến mà vẫn giữ lịch sử gốc, không lùi trạng thái hoặc tạo bằng chứng giả.
- Tính thời gian vận chuyển, lưu kho, độ trễ đồng bộ và xây dựng tiêu chí nghiệm thu tách luồng hàng khỏi đối soát COD.

Theo dõi chuyển hoàn không chỉ là hiển thị một dòng “đang hoàn hàng”. Với mỗi kiện, bộ phận vận hành cần biết kiện đã được xác nhận ở đâu, đang do ai chịu trách nhiệm giữ hoặc vận chuyển, còn thiếu bằng chứng nào và phải xử lý gì nếu kiện không xuất hiện tại điểm tiếp theo. BA logistics phải biến những câu hỏi đó thành dữ liệu sự kiện, quy tắc chuyển trạng thái và tiêu chí nghiệm thu có thể kiểm tra được.

Bài này tập trung vào hành trình từ khi kiện được phép chuyển hoàn đến khi bàn giao lại cho người gửi, qua một hoặc nhiều điểm trung chuyển. Các ví dụ là tình huống học tập giả định về hàng hóa thông thường, không nguy hiểm; mã, giờ và ngưỡng xử lý chỉ phục vụ minh họa, không phải quy định chung của mọi doanh nghiệp.

## 1. Xác định đúng đối tượng đang theo dõi

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao không phải một

| Đối tượng | Ý nghĩa trong bài toán chuyển hoàn | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán của khách; có thể được đóng thành nhiều kiện | Một kiện bị hoàn không đồng nghĩa toàn bộ đơn hàng bị hoàn |
| Kiện hàng | Đơn vị vật lý được gắn mã để quét và bàn giao | Trạng thái của bao chứa không tự chứng minh mọi kiện bên trong đã hiện diện |
| Vận đơn | Hồ sơ nghiệp vụ vận chuyển, liên kết người gửi, người nhận, dịch vụ và các kiện theo mô hình doanh nghiệp | Không mặc định mọi hệ thống đều có quan hệ một vận đơn với đúng một kiện |
| Lần giao | Một lần nhân viên thực hiện việc giao cho người nhận, có kết quả và bằng chứng riêng | Giao không thành công chưa tự động là quyết định chuyển hoàn |
| Lệnh hoặc hồ sơ chuyển hoàn | Quyết định được phê duyệt, xác định kiện nào cần hoàn, về đâu và theo điều kiện nào | Không dùng việc tạo hồ sơ thay cho bằng chứng đã có kiện tại kho |
| Chặng hoàn | Một đoạn di chuyển giữa hai điểm, gắn với chuyến và lần bàn giao cụ thể | Chặng dự kiến không phải chặng đã thực hiện |

Ví dụ, đơn `DH-410` có hai kiện `K-410-A` và `K-410-B`. Kiện A đã giao thành công, kiện B được phê duyệt hoàn. Màn hình phải biểu diễn được “đã giao một kiện, đang hoàn một kiện”, không đổi cả đơn sang “đã hoàn”. Nếu doanh nghiệp cho phép nhận một phần hàng bên trong một kiện, phải có quy trình kiểm đếm, đóng gói lại và truy vết quan hệ hàng còn lại với kiện mới. Một lần quét mã vỏ kiện không đủ xác nhận số lượng hàng bên trong.

### 1.2. Đơn vị kiểm soát ở điểm trung chuyển

Đơn vị theo dõi gốc trong bài là **kiện hoàn**. Bao, lồng, pallet hoặc xe là đơn vị gom và vận chuyển. Mỗi lần gom phải có danh sách thành viên có hiệu lực tại thời điểm chốt bàn giao.

Một kiện được chuyển từ bao này sang bao khác cần được ghi nhận việc tách và ghép, không chỉ cập nhật “bao hiện tại”. Nếu chỉ giữ danh sách cuối cùng, khi phát sinh thiếu kiện sẽ không thể xác định kiện nằm trong bao nào tại một lần bàn giao trước đó.

Doanh nghiệp có thể cho phép nhận theo bao nguyên niêm phong. Khi đó cần phân biệt:

- Đã nhận bao theo niêm phong và bảng kê.
- Kiện được kỳ vọng có trong bao.
- Đã mở bao, quét và kiểm đếm xác nhận từng kiện.

Nếu hợp đồng vận hành cho phép xác lập trách nhiệm ở cấp bao, cần ghi rõ thời điểm và điều kiện xác lập đó. Không được trình bày “đã quét nhận kiện” khi thực tế mới quét bao.

## 2. Mô hình hóa hành trình hoàn và trách nhiệm

### 2.1. Luồng nghiệp vụ tham chiếu

```mermaid
flowchart TD
    A["Quyết định hoàn được phê duyệt"] --> B["Xác nhận kiện tại điểm phát"]
    B --> C["Chốt bảng kê và xác nhận bàn giao đi"]
    C --> D["Vận chuyển chặng hoàn"]
    D --> E["Nhận thực tế và đối chiếu tập mã tại điểm đến"]
    E --> F{"Đủ điều kiện đi tiếp hoặc trả?"}
    F -->|Không| G["Ghi ngoại lệ, bên xử lý và lệnh giữ nếu cần"]
    G --> H["Xác minh hoặc phê duyệt phương án theo thẩm quyền"]
    H --> F
    F -->|Có| I{"Đã tới điểm trả người gửi?"}
    I -->|Chưa| J["Phân tuyến và lập bàn giao chặng kế tiếp"]
    J --> D
    I -->|Rồi| K["Chờ xác minh người nhận lại và bàn giao"]
    K --> M{"Bằng chứng bàn giao đạt yêu cầu?"}
    M -->|Chưa| K
    M -->|Đạt| L["Lưu bằng chứng, kết thúc hành trình hàng"]
```

Số điểm trung chuyển phụ thuộc mạng lưới. Có tuyến hoàn trực tiếp, tuyến phải qua kho gom và tuyến cần đổi đường do gián đoạn. Mô hình không nên bắt buộc đúng hai điểm trung chuyển, nhưng mọi chặng thực tế đều phải có điểm đi, điểm đến, đơn vị chịu trách nhiệm và bằng chứng phù hợp.

### 2.2. Không nhồi mọi ý nghĩa vào một trường trạng thái

Một thiết kế dễ gây nhầm lẫn là dùng trạng thái “tại kho” cho cả kiện đã nhận thực tế, kiện chỉ nằm trong bảng kê sắp tới và kiện bị giữ vì sai tuyến. Nên tách ít nhất các chiều sau:

| Chiều dữ liệu | Ví dụ giá trị | Câu hỏi được trả lời |
|---|---|---|
| Giai đoạn hoàn | Chờ xuất hoàn, đang vận chuyển hoàn, chờ trả người gửi, đã trả người gửi | Hành trình đã đi đến bước nào? |
| Vị trí được xác nhận cuối | Kho phát P, điểm trung chuyển H1 | Lần cuối có bằng chứng hiện diện ở đâu? |
| Chặng đang mở | H1 → H2, chuyến `CH-72` | Kiện đang được chuyển theo chặng nào? |
| Bên chịu trách nhiệm giữ hoặc vận chuyển | Kho H1, đội vận tải, điểm trả S | Ai phải tìm và xử lý kiện lúc này? |
| Ngoại lệ | Thiếu quét nhận, sai tuyến, hư hỏng, chưa khớp kiểm đếm | Vì sao cần can thiệp? |
| Đối soát tài chính | Không áp dụng, chờ đối soát, có chênh lệch, đã đối soát | Tiền và phí đã được xử lý đến đâu? |

Khi xe đã rời H1 nhưng chưa có bằng chứng nhận tại H2, hệ thống có thể hiển thị “đang vận chuyển H1 → H2; vị trí quét cuối H1”. Không được suy diễn “đã ở H2” chỉ vì đã qua giờ đến dự kiến. Bên chịu trách nhiệm trong chặng đang mở được xác định theo biên bản bàn giao và quy tắc doanh nghiệp, không phải luôn là điểm có lần quét cuối.

### 2.3. Điều kiện chuyển trạng thái mẫu

Bảng dưới đây là một thiết kế tham chiếu để BA thống nhất với vận hành. Tên trạng thái thực tế có thể khác, nhưng điều kiện và bằng chứng phải rõ.

| Chuyển đổi | Điều kiện tối thiểu | Khi điều kiện không đạt |
|---|---|---|
| Chưa có hành trình hoàn → chờ xuất hoàn | Có quyết định hoàn hợp lệ cho đúng kiện; xác nhận nơi đang giữ kiện | Chỉ ghi nhận yêu cầu hoàn hoặc mở việc tìm kiện, không giả lập nhập kho |
| Chờ xuất hoàn → đang vận chuyển hoàn | Kiện thuộc bảng kê đã chốt; bên giao và bên nhận vận chuyển được xác nhận theo quy trình | Giữ chờ bàn giao; nêu phần xác nhận còn thiếu |
| Đang vận chuyển hoàn → đã nhận tại điểm trung chuyển | Sự kiện nhận hợp lệ tại đúng điểm; kiểm đếm đạt hoặc đã lập ngoại lệ có kiểm soát | Ghi nhận thực tế đã thấy kiện và ngoại lệ, không tự coi chặng khớp hoàn toàn |
| Đã nhận tại điểm trung chuyển → chờ xuất chặng kế tiếp | Có tuyến hoàn đang có hiệu lực; không có lệnh giữ chặn xuất | Chuyển hàng sang khu chờ xử lý, chỉ rõ người phụ trách |
| Chờ xuất chặng kế tiếp → đang vận chuyển hoàn | Hoàn tất lần bàn giao mới, không tái dùng lần bàn giao cũ | Không mở chặng mới chỉ từ kế hoạch xếp xe |
| Đã nhận tại điểm trả → đã trả người gửi | Xác minh đúng người nhận lại hàng, đúng kiện; có bằng chứng bàn giao đạt yêu cầu | Vẫn chờ trả; ghi lần trả không thành công nếu đã thực hiện |

Một ngoại lệ không nhất thiết phủ nhận vị trí vật lý. Kiện có mặt ở H2 nhưng thiếu sự kiện xuất H1 vẫn có thể được ghi nhận “đã thấy tại H2, hành trình cần xác minh”. Không nên xóa bằng chứng nhận thực tế chỉ để giữ cho sơ đồ trạng thái trông liên tục.

### 2.4. Trách nhiệm qua mỗi lần bàn giao

Mỗi lần bàn giao phải trả lời được: giao những kiện nào, từ ai sang ai, ở đâu, lúc nào, theo bảng kê phiên bản nào, có chênh lệch gì và ai chấp nhận ngoại lệ.

BA cần chốt với các bên thời điểm trách nhiệm chuyển giao: lúc hai bên xác nhận, lúc nhận bao nguyên niêm phong hay sau kiểm đếm từng kiện. Không có một mốc duy nhất phù hợp mọi doanh nghiệp. Trường hợp bên nhận chưa xác nhận, hệ thống phải cho thấy “đã khai báo giao, đang chờ xác nhận”, thay vì âm thầm đổi bên chịu trách nhiệm.

## 3. Thiết kế dữ liệu sự kiện đủ để truy vết

### 3.1. Bộ dữ liệu tối thiểu của một lần quét hoặc bàn giao

| Nhóm | Dữ liệu nên có | Tác dụng vận hành |
|---|---|---|
| Định danh | Mã sự kiện, mã kiện, mã hồ sơ hoàn, mã vận đơn liên quan | Không gộp nhầm kiện hoặc nhầm một chu kỳ hoàn với chu kỳ khác |
| Nội dung nghiệp vụ | Loại sự kiện, kết quả, lý do, chiều hàng hoàn | Phân biệt nhận hoàn với nhận hàng đi, xuất hoàn với xuất giao |
| Không gian | Mã điểm thực tế, khu vực xử lý nếu cần, điểm đến dự kiến | So sánh tuyến dự kiến và nơi phát sinh thực tế |
| Thời gian | Thời điểm thao tác, thời điểm máy chủ nhận, múi giờ | Giải thích sự kiện ngoại tuyến đến muộn |
| Trách nhiệm | Người thao tác, đơn vị, bên giao, bên nhận | Xác định đầu mối kiểm tra và người xác nhận bàn giao |
| Liên kết vận chuyển | Chuyến, chặng, bảng kê và phiên bản, bao hoặc lồng tại thời điểm bàn giao | Nối kiểm đếm kiện với hành trình thực tế |
| Bằng chứng | Tham chiếu biên bản, chữ ký hoặc bằng chứng phù hợp; tình trạng kiện | Chứng minh bàn giao, tiếp nhận và bất thường |
| Kiểm soát xử lý | Nguồn ghi nhận, thiết bị, khóa chống lặp, kết quả kiểm tra, liên kết sự kiện điều chỉnh | Đồng bộ không tạo hai lần chuyển trạng thái và có thể kiểm tra sửa sai |

Nên lưu thời điểm thao tác và thời điểm hệ thống nhận thành hai trường khác nhau. Thiết bị ngoại tuyến có thể gửi sự kiện lúc 10:20 cho thao tác lúc 09:10. Chỉ lưu 10:20 sẽ làm sai thời gian lưu kho; chỉ lưu 09:10 lại che mất việc dữ liệu đến trễ.

Ví dụ cấu trúc dữ liệu minh họa độc lập với nhật ký ở mục 6, không thay thế các mốc thời gian của ca đó và không phải yêu cầu dùng một công nghệ cụ thể:

```json
{
  "event_id": "EV-H2-087",
  "parcel_id": "K-410-B",
  "return_case_id": "HT-410-B-01",
  "event_type": "RETURN_HUB_RECEIVED",
  "actual_node": "H2",
  "leg_id": "CHANG-H1-H2-01",
  "manifest_id": "BK-72",
  "manifest_version": 1,
  "occurred_at": "2025-04-08T09:10:00+07:00",
  "received_at": "2025-04-08T10:20:00+07:00",
  "operator_ref": "NV-H2-06",
  "evidence_ref": "BB-NHAN-72",
  "condition": "nguyen_ven",
  "source": "offline_handheld"
}
```

Các trường tham chiếu phải dẫn tới hồ sơ được phân quyền, không đưa dữ liệu cá nhân người nhận hàng vào màn hình điều phối nếu không cần. Mã người thao tác trong ví dụ là mã giả định; khi triển khai cần có khả năng truy vết người thực hiện qua quyền truy cập phù hợp.

### 3.2. Tuyến dự kiến và tuyến thực tế

Tuyến dự kiến được phê duyệt có thể là `P → H1 → H2 → S`. Nhật ký thực tế có thể cho thấy kiện được nhận ở H3. Cần lưu đồng thời hai thứ:

- Phiên bản tuyến đã được phép thực hiện tại thời điểm phát sinh sự kiện.
- Chuỗi điểm và lần bàn giao thực tế có bằng chứng.

Không sửa tuyến cũ để biến một lần đi sai thành đi đúng. Nếu điều phối phê duyệt đổi tuyến, tạo phiên bản mới, ghi lý do, người phê duyệt, thời điểm có hiệu lực và các chặng chịu ảnh hưởng. Kiện xuất theo tuyến cũ trước thời điểm đổi phải vẫn giải thích được bằng phiên bản cũ.

Tương tự, nếu điểm S chỉ là điểm chờ trả người gửi, việc nhận tại S không được hiển thị thành “người gửi đã nhận”. Hai mốc có bên nhận và bằng chứng khác nhau.

## 4. Xử lý quét trùng, sai thứ tự và mất kết nối

### 4.1. Quét trùng có hai loại

**Gửi lại cùng một sự kiện:** thiết bị gửi lại `EV-H2-087` do không nhận được phản hồi. Hệ thống trả lại kết quả đã xử lý, không cộng thêm một kiện nhận, không đóng chặng lần hai và không tạo thêm trách nhiệm bàn giao.

**Hai sự kiện khác mã nhưng cùng thao tác thực tế:** nhân viên quét lại cùng kiện tại cùng điểm. Không thể chỉ dựa vào mã sự kiện để giải quyết. Quy tắc nghiệp vụ cần xét loại sự kiện, kiện, hồ sơ hoàn, chặng, bảng kê và ngữ cảnh thao tác. Nếu xác định trùng, lưu dấu vết và liên kết sự kiện bị coi là trùng; nếu chưa chắc, đưa vào kiểm tra thay vì xóa tự động.

Không chống trùng bằng quy tắc “mỗi kiện chỉ được quét một lần tại một kho”. Một kiện có thể hợp lệ quay lại cùng kho trong một chặng khác, được kiểm đếm lại hoặc được quét xuất sau quét nhận. Cần định danh đúng lần xử lý, không chặn hoạt động hợp lệ.

### 4.2. Sự kiện đến sai thứ tự

Sắp xếp theo giờ máy chủ nhận chỉ cho biết thứ tự dữ liệu đến, không nhất thiết là thứ tự hàng di chuyển. Sắp theo giờ thiết bị cũng chưa đủ vì đồng hồ thiết bị có thể sai. BA cần yêu cầu kết hợp:

1. Thời điểm thao tác và độ tin cậy của nguồn thời gian.
2. Quan hệ chặng, chuyến và lần bàn giao.
3. Bằng chứng của bên giao và bên nhận.
4. Quy tắc chuyển trạng thái được phép.
5. Cơ chế tạm giữ sự kiện mâu thuẫn và người có thẩm quyền xác minh.

Ví dụ, hệ thống đã xác nhận nhận tại H2 lúc 09:10, sau đó mới nhận dữ liệu xuất H1 lúc 05:15. Khi xác minh dữ liệu xuất này hợp lệ và thuộc đúng chặng, nhật ký được bổ sung ở vị trí lịch sử tương ứng; trạng thái hiện tại không lùi về “vừa xuất H1”. Nếu giờ xuất được gửi là 11:00, sau giờ nhận H2, cần kiểm tra đồng hồ hoặc sai hồ sơ. Không tự đổi giờ để nối luồng cho đẹp.

### 4.3. Mất kết nối không được che khuất mức độ xác nhận

Ở thiết bị cầm tay nên phân biệt ít nhất:

- Đã ghi tại thiết bị, chưa đồng bộ.
- Đã gửi, chờ phản hồi.
- Máy chủ đã chấp nhận.
- Bị từ chối hoặc cần xác minh, kèm lý do.

Người vận hành cần thấy có bao nhiêu thao tác chưa đồng bộ trước khi kết thúc ca hoặc bàn giao thiết bị. Khi kết nối trở lại, đồng bộ phải giữ nguyên mã sự kiện và thời điểm thao tác ban đầu. Nếu dùng ứng dụng dự phòng hay biên bản giấy theo quy trình được phê duyệt, việc nhập bổ sung phải chỉ rõ nguồn; không ghi như thể đã quét trực tiếp tại thời điểm đó.

### 4.4. Điều chỉnh sai sót có kiểm soát

Quét nhầm kiện, nhầm điểm hoặc nhầm chiều đi/hoàn cần một nghiệp vụ điều chỉnh. Nhật ký gốc được giữ lại; bản điều chỉnh ghi rõ sửa điều gì, lý do, người đề nghị, người duyệt theo phân quyền và bằng chứng liên quan. Trạng thái suy ra được tính lại từ những sự kiện còn hiệu lực.

Nếu điều chỉnh ảnh hưởng bàn giao đã đóng hoặc đối soát đã chốt, phải có quy trình mở lại hoặc ghi điều chỉnh liên quan theo quyền hạn. Không cho người quét tự xóa bản ghi để né chênh lệch và không cho thay mã kiện trong một bảng kê đã ký mà không để lại phiên bản.

## 5. Đối chiếu kiện, bảng kê và hàng thực tế tại điểm trung chuyển

### 5.1. Đối chiếu theo tập mã, không chỉ theo số lượng

Gọi:

- `E`: tập mã kiện được kỳ vọng nhận theo bảng kê có hiệu lực.
- `A`: tập mã kiện duy nhất đã nhận hợp lệ trong lần kiểm đếm.
- `M = E \ A`: kiện kỳ vọng nhưng chưa được xác nhận nhận.
- `U = A \ E`: kiện thực nhận ngoài bảng kê.

Ví dụ `E = {K1, K2, K3}` và `A = {K1, K2, K4}`. Hai phía đều có ba kiện nhưng vẫn thiếu K3 và thừa K4. Không thể đóng bàn giao “khớp đủ” chỉ vì tổng số bằng nhau. Quét K1 hai lần cũng không làm tập A có thêm một kiện.

“Chưa xác nhận nhận” chưa phải kết luận “đã mất”. Có thể kiện vẫn nằm trong bao chưa mở, thiếu đồng bộ, bị đưa nhầm khu hoặc không được xếp lên chuyến. Cần phân loại nguyên nhân sau khi kiểm tra bằng chứng và hàng thực tế.

### 5.2. Khi nhận thiếu, thừa hoặc sai tuyến

| Hiện tượng | Ghi nhận ngay | Xử lý cần được phân công | Điều không nên làm |
|---|---|---|---|
| Thiếu so với bảng kê | Mã kiện thiếu, bảng kê, chuyến, thời điểm kiểm đếm và trạng thái đồng bộ | Kiểm tra bên giao, khu nhận, bao chứa, sự kiện xuất và hàng còn tại điểm trước | Tự quét nhận kiện chưa thấy để đóng bảng kê |
| Thực nhận ngoài bảng kê | Mã thực nhận, điểm nhận thực tế, tình trạng, bảng kê đang đối chiếu | Xác minh hồ sơ và người điều phối cho chặng tiếp theo | Đẩy đi tiếp khi chưa biết thuộc tuyến nào |
| Nhận ở điểm ngoài tuyến | Bằng chứng hiện diện, tuyến và phiên bản đang có hiệu lực | Điều phối phê duyệt phương án trả tuyến hoặc đổi tuyến | Đổi tên điểm thực tế thành điểm đúng tuyến |
| Bao rách hoặc kiện có dấu hiệu hư hỏng | Tình trạng khi nhận, người chứng kiến theo quy trình, bằng chứng phù hợp | Tách khu xử lý, xác minh trách nhiệm và quyết định tiếp tục vận chuyển | Ghi “nguyên vẹn” chỉ để xuất được chặng kế tiếp |
| Không xác định được mã | Định danh tạm có kiểm soát và vị trí giữ hàng | Xác minh từ chứng từ, nhãn còn đọc được và đơn vị bàn giao | Ghép đại vào một vận đơn đang thiếu |

Nếu cho phép nhận một phần bảng kê, phần đã nhận và phần chưa nhận phải được quản lý riêng. Việc đóng phần đủ không làm biến mất danh sách thiếu; trách nhiệm tìm kiện thiếu vẫn có người nhận và hạn xử lý.

### 5.3. Khi nào được xuất chặng tiếp theo?

Một kiện có thể được xuất tiếp khi đã xác định đúng kiện, có tuyến được phép, có bên tiếp nhận và không có lệnh giữ đang hiệu lực. Điều kiện “đã nhận đủ toàn bộ bảng kê trước” phụ thuộc mô hình khai thác. Nếu doanh nghiệp cho phép xuất tiếp phần đã kiểm đếm, bảng kê đi mới chỉ chứa những kiện thực sự đủ điều kiện. Các kiện còn tranh chấp không được tự động đi theo chỉ vì cùng bao hoặc cùng vận đơn.

## 6. Sản phẩm mẫu: một kiện hoàn qua hai điểm trung chuyển

### 6.1. Dữ kiện

Tất cả thời gian sau dùng múi giờ UTC+7, ngày 08/04/2025. Đây là một ca độc lập giả định.

- Đơn `DH-410` gồm `K-410-A` và `K-410-B`. Kiện A đã giao thành công; bằng chứng giao và phần COD của A được quản lý riêng.
- Kiện B là hàng thông thường, đã có quyết định hoàn `HT-410-B-01`. Chưa thu COD đối với B; không có yêu cầu thu COD ở các điểm trung chuyển.
- Tuyến hoàn được phê duyệt: `P → H1 → H2 → S`, trong đó S là điểm bàn giao lại cho người gửi.
- Trước khi xuất từ P, kho xác nhận đang giữ B. Các lần bàn giao dưới đây đều có liên kết biên bản và bên xác nhận theo quy trình giả định.
- Bảng kê `BK-72`, phiên bản 1, cho chặng H1 → H2 có ba kiện: B, C và D. C và D thuộc hồ sơ hoàn khác, chỉ dùng để minh họa kiểm đếm.
- Tại H2, doanh nghiệp cho phép xuất tiếp những kiện đã nhận và đủ điều kiện, không phải giữ B chờ giải quyết kiện D.

### 6.2. Nhật ký liên quan đến kiện B

| Mã sự kiện | Thao tác | Giờ thao tác | Giờ máy chủ nhận | Diễn giải |
|---|---|---|---|---|
| EV-01 | Bàn giao xuất hoàn P → H1 | 01:00 | 01:01 | Đủ xác nhận mở chặng |
| EV-02 | Nhận hoàn tại H1 | 04:00 | 04:01 | Đóng chặng P → H1 sau đối chiếu |
| EV-03 | Bàn giao xuất H1 → H2 theo BK-72 | 05:15 | 10:30 | Thiết bị tại H1 mất mạng, gửi muộn |
| EV-04 | Nhận B tại H2 | 09:10 | 09:12 | Có bằng chứng nhận, nhưng lúc này máy chủ chưa thấy EV-03 |
| EV-04, gửi lại | Gửi lại đúng sự kiện nhận B | 09:10 | 09:14 | Không phát sinh lần nhận mới |
| EV-05 | Bàn giao xuất H2 → S | 12:00 | 12:01 | B đủ điều kiện xuất tiếp, thuộc bảng kê mới |
| EV-06 | Nhận tại S | 15:00 | 15:02 | Chỉ xác nhận điểm trả đã nhận |
| EV-07 | Bàn giao lại cho người gửi tại S | 16:00 | 16:03 | Có bằng chứng bàn giao đúng kiện và đúng bên nhận |

Lúc 09:30, H2 đã nhận hợp lệ B và C nhưng chưa xác nhận nhận D. Không có mã ngoài bảng kê. Vì vậy:

```text
E = {B, C, D}
A = {B, C}
M = {D}
U = {}
Tỷ lệ xác nhận nhận theo mã duy nhất = 2 / 3
```

Bản gửi lại EV-04 không làm tổng đã nhận thành ba. D chưa được xác nhận nhận là ngoại lệ của bảng kê BK-72, không phải lý do để báo B còn ở H1. Bài này không giả định kết quả xử lý D.

### 6.3. Cách diễn giải tại từng thời điểm

**Lúc 09:13:** hệ thống đã thấy bằng chứng nhận B tại H2 nhưng thiếu dữ liệu xuất tương ứng từ H1. Kết quả nên là “đã ghi nhận tại H2, thiếu liên kết xuất chặng trước cần xác minh”. Không tạo tự động một lần xuất H1; đầu mối khai thác kiểm tra chặng và tình trạng đồng bộ.

**Lúc 09:15:** bản gửi lại EV-04 đã được nhận. Trạng thái và số kiện nhận không đổi. Thiết bị nhận được kết quả xử lý của sự kiện gốc để nhân viên không tiếp tục quét chỉ vì nghĩ thao tác thất bại.

**Lúc 10:31:** EV-03 đã tới. Sau khi kiểm tra đúng kiện, chặng, bảng kê và thời điểm có thể tin cậy, lịch sử B thể hiện xuất H1 lúc 05:15 rồi nhận H2 lúc 09:10. Ngoại lệ thiếu dữ liệu xuất của B được giải quyết, nhưng ngoại lệ D chưa nhận vẫn mở. Trạng thái B không lùi về đang ở trên xe từ H1.

**Lúc 12:02:** B đang vận chuyển H2 → S; lần xác nhận hiện diện cuối ở H2. Bên chịu trách nhiệm là bên được xác lập trong bàn giao chặng này. Không báo B đã tới S trước EV-06.

**Lúc 15:03:** B đã tới điểm trả S, chưa có bằng chứng người gửi nhận lại. Không đóng kết quả “đã trả người gửi”.

**Lúc 16:04:** EV-07 đạt điều kiện, B được ghi nhận đã trả người gửi. Đơn DH-410 vẫn có kết quả hỗn hợp: A giao thành công, B hoàn lại. Các việc đối soát tiền, phí hoặc chênh lệch nếu có được đóng theo điều kiện riêng.

### 6.4. Các phép tính có thể kiểm tra

Sau khi dữ liệu đã được xác minh:

- Thời gian vận chuyển H1 → H2 của B: 09:10 − 05:15 = **3 giờ 55 phút**.
- Thời gian lưu tại H2 của B: 12:00 − 09:10 = **2 giờ 50 phút**.
- Độ trễ dữ liệu EV-03: 10:30 − 05:15 = **5 giờ 15 phút**.
- Từ bàn giao xuất P đến người gửi nhận lại B: 16:00 − 01:00 = **15 giờ**.

Không gọi 15 giờ này là toàn bộ thời gian xử lý hoàn, vì chưa biết thời điểm quyết định hoàn và thời gian chờ xuất tại P. Cũng không dùng 10:30 làm giờ xuất H1 để tính thời gian di chuyển; đó là giờ dữ liệu được máy chủ nhận.


### 6.5. Sản phẩm đầu ra: phiếu theo dõi và quy tắc nghiệm thu

BA bàn giao một đặc tả gồm dòng theo dõi kiện, bảng kê đối chiếu và điều kiện đóng hành trình. Với dữ kiện trên, phiếu của B sau khi xử lý EV-07 có thể điền đầy đủ như sau; các mã bằng chứng cụ thể được truy xuất từ hồ sơ đã liên kết, không tự sinh thêm chứng từ:

| Trường | Giá trị đầu ra |
|---|---|
| Đối tượng | Kiện K-410-B; hồ sơ HT-410-B-01; thuộc đơn DH-410 |
| Tuyến thực tế đã xác minh | P → H1 → H2 → S, đủ liên kết EV-01 đến EV-07 |
| Giai đoạn hàng tại 16:04 | Đã trả người gửi; không còn chặng vận chuyển mở của B |
| Bằng chứng kết thúc | EV-07, thao tác 16:00, máy chủ nhận 16:03, tham chiếu hồ sơ bàn giao đúng người và đúng kiện |
| Bên nhận bàn giao cuối | Người gửi đã được xác minh theo quy trình; trách nhiệm giữ/vận chuyển trước đó kết thúc theo điều kiện bàn giao được duyệt |
| Lịch sử ngoại lệ của B | Thiếu dữ liệu xuất H1 khi EV-04 tới; tại 10:31 đã giải quyết sau xác minh EV-03 đến lúc 10:30; vẫn giữ dấu vết sự cố đồng bộ |
| Bảng kê BK-72 phiên bản 1 | B, C đã nhận; D chưa xác nhận nhận; ngoại lệ D vẫn mở, không coi bảng kê khớp đủ |
| Kết quả đơn DH-410 | A giao thành công; B đã trả người gửi; không gộp thành cả đơn giao thành công hoặc cả đơn hoàn |
| Tiền và phí | B chưa thu COD; không phát sinh thu COD ở trung chuyển; COD của A và tiền/phí khác chưa đủ dữ kiện để kết luận đã đối soát |
| Chỉ số đã xác minh | H1 → H2: 3 giờ 55 phút; lưu H2: 2 giờ 50 phút; EV-03 trễ đồng bộ: 5 giờ 15 phút; xuất P → trả người gửi: 15 giờ |

Bộ quy tắc nghiệm thu của sản phẩm được viết theo điều kiện cụ thể:

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| AC-01 | Có nhận B tại H2, chưa nhận EV-03 | Mở dòng theo dõi lúc 09:13 | Hiện diện được xác nhận ở H2; cảnh báo thiếu liên kết xuất H1; không tự tạo xuất H1 hoặc kết luận toàn bộ trách nhiệm đã khớp |
| AC-02 | EV-04 đã được xử lý | Nhận lại cùng mã lúc 09:14 | Trả cùng kết quả nghiệp vụ; B chỉ đóng góp một mã vào tập thực nhận |
| AC-03 | EV-03 đến muộn và đã được xác minh | Cập nhật lịch sử lúc 10:31 | Chèn mốc xuất 05:15 vào đúng chặng; B vẫn ở H2; đóng đúng ngoại lệ dữ liệu của B, không đóng ngoại lệ D |
| AC-04 | B đã nhận và không bị giữ; chính sách cho xuất từng phần | Xác nhận bàn giao EV-05 | Mở chặng H2 → S cho B bằng bảng kê mới; danh sách thiếu D vẫn được theo dõi riêng |
| AC-05 | Chỉ có EV-06 tại S | Xem kết quả lúc 15:03 | Chờ trả người gửi, chưa hoàn tất hành trình; chỉ sau EV-07 đạt điều kiện mới ghi đã trả |

### 6.6. Phân tích lựa chọn thiết kế và nhánh ngoại lệ

1. **Theo dõi ở cấp kiện và hồ sơ hoàn:** B được đóng hành trình mà không làm thay đổi kết quả giao A. Cách này giữ đúng kết quả giao một phần và tránh dùng bảng kê tiền của A làm bằng chứng cho B.
2. **Tách giờ thao tác khỏi giờ nhận dữ liệu:** EV-03 có thể đến muộn nhưng vẫn mô tả xuất H1 lúc 05:15 sau xác minh. Nhờ đó thời gian chặng không bị âm và trạng thái hiện tại không bị lùi chỉ vì thứ tự đồng bộ.
3. **Đối chiếu tập mã, quản lý ngoại lệ theo mã:** BK-72 còn thiếu D dù B được quét lại. Cho B đi tiếp theo chính sách đã duyệt giúp không giữ phần hàng đủ điều kiện chỉ để chờ một chênh lệch khác, nhưng không che mất trách nhiệm tìm D.
4. **Tách hàng, trách nhiệm và tiền:** Xác nhận tại S chưa phải người gửi nhận lại; trả xong hàng cũng chưa chứng minh đã khớp tiền. Người xem nhận được đúng việc tiếp theo cần xử lý ở mỗi luồng.

**Nhánh ngoại lệ:** Nếu EV-03 đến nhưng mang giờ xuất 11:00 hoặc sai chặng, không áp dụng AC-03 như trường hợp hợp lệ. Giữ nguyên bằng chứng B đã có mặt tại H2, giữ ngoại lệ liên kết chặng, giao đầu mối xác minh giờ thiết bị và hồ sơ bàn giao; chưa chấp nhận dữ liệu đó để tính thời gian chặng. Chỉ được điều chỉnh qua hồ sơ có thẩm quyền, giữ sự kiện gốc. Nếu ngoại lệ phát sinh lệnh giữ có hiệu lực thì chặn xuất B cho tới khi được giải phóng; điều kiện đó khác với việc D chưa nhận trong ca gốc.

## 7. Thiết kế màn hình điều hành và cảnh báo

### 7.1. Một dòng theo dõi cần giúp người vận hành hành động

Với mỗi kiện hoàn, màn hình điều hành nên cho thấy:

- Mã kiện, vận đơn liên quan và hồ sơ hoàn đang theo dõi.
- Điểm trả cuối được duyệt; chặng dự kiến tiếp theo.
- Lần hiện diện cuối có bằng chứng và giờ thao tác.
- Giai đoạn hiện tại, chặng đang mở và bên chịu trách nhiệm.
- Ngoại lệ chưa giải quyết, người phụ trách, hạn xử lý.
- Mức độ đầy đủ dữ liệu: thiếu xác nhận, chờ đồng bộ, chưa khớp bảng kê.

Dòng thời gian cần phân biệt sự kiện đã được chấp nhận với sự kiện chờ xác minh, bị coi là trùng hoặc đã được điều chỉnh. Có thể mở từ một dòng bàn giao sang bảng kê đúng phiên bản để kiểm tra, thay vì đưa ra một biểu tượng “đã qua kho” không có chứng cứ.

### 7.2. Cảnh báo phải có điểm bắt đầu và điểm kết thúc

| Cảnh báo | Điều kiện phát hiện tham chiếu | Việc cần làm | Điều kiện đóng |
|---|---|---|---|
| Chậm nhận chặng hoàn | Chặng đã mở nhưng quá hạn nhận theo tuyến, lịch vận hành và ngưỡng được duyệt | Xác minh chuyến, điểm nhận, hàng thực tế và dữ liệu chưa đồng bộ | Có kết quả xác minh và bằng chứng nhận, hoặc chuyển thành hồ sơ sự cố phù hợp |
| Lưu kho quá lâu | Kiện đã nhận nhưng chưa xuất hoặc chưa có quyết định giữ hợp lệ sau ngưỡng | Kiểm tra tuyến, năng lực chuyến, hàng bị giữ | Đã xuất hợp lệ hoặc có phương án xử lý được duyệt, vẫn theo dõi ngoại lệ nếu chưa xong |
| Hành trình đứt đoạn | Có nhận tại điểm sau nhưng thiếu liên kết bàn giao chặng trước | Kiểm tra đồng bộ và hồ sơ hai đầu | Bổ sung bằng chứng hợp lệ hoặc kết luận sai sót có điều chỉnh |
| Thiếu/thừa kiểm đếm | Tập mã nhận không khớp bảng kê sau mốc kiểm đếm quy định | Giao người xử lý từng mã chênh lệch | Từng mã có kết quả được xác nhận, không chỉ tổng số cân bằng |
| Sai tuyến | Điểm thực tế khác tuyến hiệu lực mà chưa có phê duyệt đổi | Giữ xử lý hoặc điều phối lại theo quyền hạn | Có quyết định và hành trình tiếp tục phù hợp |

Ngưỡng cảnh báo phải được thống nhất theo tuyến, lịch chuyến, ngày vận hành và cam kết dịch vụ. Không áp dụng một con số tùy ý cho toàn mạng lưới. Phân biệt thời gian xe di chuyển, thời gian chờ chuyến và thời gian bị giữ có lý do để tránh xử lý sai ưu tiên.

Trong ví dụ, nếu chọn ngưỡng giả định “sự kiện đến muộn trên 30 phút” thì EV-03 vi phạm chỉ tiêu độ trễ dữ liệu. Điều đó không tự chứng minh xe hoặc kiện bị chậm vận chuyển. Hai loại chậm dẫn đến hai đầu mối xử lý khác nhau.

### 7.3. Chỉ số nên có định nghĩa đo lường

Các chỉ số hữu ích gồm tỷ lệ chặng có đủ bằng chứng giao/nhận, số kiện chưa được xác nhận nhận quá hạn, tuổi ngoại lệ đang mở, thời gian lưu tại từng điểm và tỷ lệ sự kiện đồng bộ trễ. Với từng chỉ số cần ghi rõ:

1. Đơn vị đếm là kiện, chặng hay bảng kê.
2. Khoảng thời gian và tập hồ sơ được đưa vào mẫu số.
3. Dùng thời điểm thao tác hay thời điểm máy chủ nhận.
4. Cách tính khi dữ liệu thiếu, chặng bị hủy hoặc có điều chỉnh.
5. Cách cập nhật báo cáo khi sự kiện đến muộn.

Ví dụ, “tỷ lệ nhận đủ theo bảng kê” không đồng nhất với “tỷ lệ kiện đã xác nhận nhận”. Một bảng kê 100 kiện thiếu một kiện khác về tác động khai thác so với một bảng kê hai kiện thiếu một kiện. Nên cho phép xem cả hai cấp, không dùng một tỷ lệ để che mất ngoại lệ từng mã.

## 8. Tách hành trình kiện khỏi tiền thu hộ và phí hoàn

Kiện đi qua H1 hoặc H2 không tạo ra việc thu COD. Nếu nghiệp vụ có thu tiền khi giao trước đó, cần liên kết lần giao, bằng chứng giao, số tiền phải thu, số tiền thực thu và bảng kê nộp tiền. Nhân viên trung chuyển không được ghi “đã thu đủ” chỉ vì quét nhận kiện.

Đối với giao một phần:

- Xác định tiền phải thu cho phần đã giao theo quy tắc được phê duyệt; không mặc định chia đều tổng COD cho số kiện.
- Lưu phần hàng hoặc kiện đã giao và phần chuyển hoàn riêng.
- Đối chiếu tiền đã thu với bằng chứng của đúng lần giao và bảng kê thu hộ tương ứng.
- Phí vận chuyển hoàn, khoản hoàn tiền cho khách và COD là các nghĩa vụ khác nhau; không tự bù trừ nếu chưa có quy tắc và thẩm quyền.

Trong ca DH-410, bài chỉ biết B chưa thu COD. Không đủ dữ liệu để tính số tiền phải thu của A hoặc kết luận cả đơn không còn nghĩa vụ tài chính. Nếu bảng kê tiền của A bị lệch, mở ngoại lệ tài chính gắn với A và lần giao tương ứng; vẫn có thể ghi đúng thực tế B đang đi hoàn hoặc đã trả người gửi.

Thiết kế nên có hai kết quả riêng: **đã hoàn tất bàn giao hàng** và **đã hoàn tất đối soát liên quan**. Một kiện đã trả về không được hiển thị thành còn đang đi đường chỉ vì còn lệch tiền. Ngược lại, đối soát đã khớp cũng không phải bằng chứng người gửi đã nhận kiện.

## 9. Tiêu chí nghiệm thu cho luồng theo dõi kiện hoàn

Các tiêu chí dưới đây dùng để xác minh hành vi nghiệp vụ, không chỉ kiểm tra có hiển thị trạng thái hay không.

| Ca kiểm tra | Đầu vào hoặc điều kiện | Kết quả cần quan sát |
|---|---|---|
| Giao một phần đơn | A đã giao, B có quyết định hoàn hợp lệ | Theo dõi riêng B; không đổi kết quả của A; tổng hợp đơn thể hiện kết quả hỗn hợp |
| Hoàn qua nhiều điểm | B lần lượt có các bàn giao P → H1 → H2 → S | Mỗi chặng có bằng chứng, giờ và bên chịu trách nhiệm; không làm mất chặng cũ khi mở chặng mới |
| Chỉ có kế hoạch | Đã xếp tuyến và tạo bảng kê, chưa xác nhận bàn giao | Chưa coi là đã xuất; thấy được khâu còn thiếu xác nhận |
| Gửi lại sự kiện | EV-04 được đồng bộ hai lần với cùng mã | Có một lần nhận nghiệp vụ, một kiện được tính; phản hồi cho thiết bị nhất quán |
| Quét lại khác mã | Hai mã sự kiện mô tả cùng thao tác nhận B trong cùng chặng | Áp dụng quy tắc phát hiện trùng hoặc đưa vào xác minh; không cộng hai kiện; vẫn giữ dấu vết |
| Quét hợp lệ ở lần quay lại | Cùng kiện trở lại H1 ở chặng khác đã được duyệt | Không bị chặn chỉ vì H1 đã từng nhận kiện; lịch sử phân biệt hai lần |
| Xuất đến muộn hơn nhận | EV-03 tới sau EV-04 và được xác minh hợp lệ | Bổ sung lịch sử đúng chặng; không lùi trạng thái hiện tại; xử lý ngoại lệ thiếu dữ liệu liên quan |
| Thời gian mâu thuẫn | Giờ xuất được gửi sau giờ nhận của cùng chặng | Tạo việc xác minh, không sửa giờ hoặc tự ép thành luồng hợp lệ |
| Mất kết nối | Thiết bị ghi thao tác nhưng chưa đồng bộ | Thể hiện chưa xác nhận trên máy chủ; đồng bộ lại giữ nguyên mã và giờ gốc |
| Nhận thiếu | BK-72 có B, C, D; thực nhận B, C | Có ngoại lệ D; không đóng khớp đủ; số nhận là hai dù B được gửi lại |
| Số lượng bằng nhưng sai mã | Kỳ vọng K1, K2, K3; thực nhận K1, K2, K4 | Báo thiếu K3, thừa K4, không báo khớp |
| Nhận sai tuyến | Có bằng chứng nhận H3 khi tuyến hiệu lực không có H3 | Ghi nhận vị trí thực tế H3 và ngoại lệ; không thay H3 bằng điểm dự kiến |
| Nhận theo bao | Chỉ quét bao nguyên niêm phong, chưa quét từng kiện | Phân biệt xác nhận cấp bao với cấp kiện theo chính sách; không bịa sự kiện quét kiện |
| Đến điểm trả | EV-06 hợp lệ nhưng chưa có EV-07 | Chờ trả người gửi; chưa ghi kết quả người gửi đã nhận |
| Đã trả nhưng còn lệch COD | Đủ bằng chứng trả hàng; bảng kê tiền liên quan chưa khớp | Kết quả hàng đã trả; ngoại lệ tài chính vẫn mở và có đầu mối |
| Sửa quét nhầm | Người có thẩm quyền phê duyệt điều chỉnh sự kiện sai | Giữ sự kiện gốc, liên kết điều chỉnh, tính lại trạng thái và lưu người thực hiện |

Khi nghiệm thu, nên kiểm tra đồng thời nhật ký kiện, bảng kê, hàng đợi ngoại lệ, màn hình thiết bị và báo cáo. Nếu chỉ xem dòng trạng thái cuối, lỗi cộng trùng, sai bên chịu trách nhiệm hoặc tính nhầm thời gian có thể không lộ ra.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Đã lập bảng kê H1 → H2 liền báo kiện ở H2 | Nhầm kế hoạch với hiện diện thực tế; điều phối tìm hàng và giao trách nhiệm sai nơi | Sai: lấy điểm đến dự kiến làm vị trí. Đúng: giữ vị trí quét cuối, chỉ mở chặng khi đủ bàn giao; chỉ xác nhận H2 khi có bằng chứng nhận |
| Quét B hai lần làm tổng nhận tăng từ hai lên ba | Cộng số bản ghi thay cho tập mã; che mất D đang thiếu trong BK-72 | Chống gửi lại bằng mã sự kiện; kiểm tra trùng nghiệp vụ theo kiện và chặng; đếm tập mã nhận hợp lệ, giữ danh sách thiếu D |
| Có ba kiện ở cả hai phía liền đóng khớp đủ | Chỉ so số lượng nên bỏ sót một mã thiếu và một mã ngoài bảng kê | Tính riêng M = E \ A và U = A \ E; chỉ đóng khớp đủ khi hai tập rỗng và các điều kiện bàn giao khác đạt |
| EV-03 đến sau làm B lùi từ H2 về đang xuất H1 | Dùng sự kiện nhận cuối cùng để ghi đè trạng thái; báo sai chặng hiện tại, sai thời gian lưu kho | Xác minh quan hệ chặng và hai mốc giờ; bổ sung lịch sử theo nghiệp vụ, không ghi đè trạng thái hiện tại bằng dữ liệu lịch sử |
| Quét bao rồi gắn nhãn từng kiện là đã quét nhận | Đánh đồng bằng chứng cấp bao với cấp kiện; khi mở bao thiếu hàng sẽ không truy được mức xác nhận ban đầu | Lưu nhận bao, danh sách thành viên hiệu lực và căn cứ trách nhiệm riêng; chỉ đánh dấu đã quét kiện khi thực sự kiểm đếm mã kiện |
| Dùng nhận tại điểm trả hoặc khớp COD để báo người gửi đã nhận | Gộp mốc kho, bàn giao người gửi và tiền vào một trạng thái; đóng sớm hành trình hoặc che lệch tiền | Yêu cầu bằng chứng bàn giao đúng người, đúng kiện để đóng luồng hàng; duy trì trạng thái đối soát và ngoại lệ COD riêng |

## Bài thực hành

Các bài 1–4 là các ca độc lập, không cộng dữ liệu với DH-410 hay với nhau. Bài 5 tổng hợp ca sản phẩm mẫu. Mọi hàng hóa đều là hàng thông thường; chỉ thực hiện bàn giao, đổi tuyến và điều chỉnh theo quyền hạn đã được duyệt.

### Bài 1. Đối chiếu mã kiện, không đối chiếu số lần quét

**Đầu vào:** Bảng kê hoàn BK-81 phiên bản 2 có E = {R1, R2, R3, R4}. Tại điểm H8, năm bản ghi nhận lần lượt là R1, R2, R2, R4, R5; hai bản ghi R2 đã được xác minh là cùng một thao tác nhận trong cùng chặng. Các bản ghi khác hợp lệ. Quy tắc ca này chỉ cho đóng bảng kê “khớp đủ” nếu không còn thiếu/thừa và các xác nhận bàn giao đã đủ.

**Yêu cầu đầu ra:** Lập A, M, U; nêu số mã nhận duy nhất, tỷ lệ số mã kỳ vọng đã xác nhận nhận và quyết định có được đóng khớp đủ hay không. Đề xuất việc cần làm cho từng mã chênh lệch.

### Bài 2. Nhận trước dữ liệu xuất và nhận lại bản gửi

**Đầu vào:** Cùng ngày, cùng múi giờ UTC+7, kiện T21 đang theo chặng X → Y đã được duyệt. Sự kiện nhận NY-21 tại Y thao tác 10:00, máy chủ nhận 10:02, có bằng chứng hiện diện hợp lệ. Thiết bị gửi lại đúng NY-21 lúc 10:05. Sự kiện xuất EX-21 thao tác 07:00 tới máy chủ lúc 10:40; lúc 10:41 được xác minh là đúng kiện, đúng chặng, giờ thao tác tin cậy và đủ bằng chứng bàn giao. Chưa có xuất chặng sau.

**Yêu cầu đầu ra:** Viết dòng theo dõi lúc 10:06 và 10:41; nêu số lần nhận nghiệp vụ, cách xử lý ngoại lệ, thời gian di chuyển và độ trễ của EX-21. Không tạo thêm sự kiện xuất để lấp chỗ trống.

### Bài 3. Nhận bao nguyên niêm phong rồi mở kiểm đếm

**Đầu vào:** Bao BA-31 có danh sách chốt {T31, T32, T33, T34}. Lúc 11:00, H9 nhận bao nguyên niêm phong, hai bên xác nhận bàn giao. Chính sách của ca quy định trách nhiệm giữ bao chuyển sang H9 ở mốc xác nhận này, nhưng không coi đó là đã quét nhận từng kiện. Lúc 11:20, mở bao và quét được {T31, T32, T33, T35}, không có mã trùng. Chưa xác minh được T34 và T35.

**Yêu cầu đầu ra:** Mô tả mức xác nhận và trách nhiệm lúc 11:00; đối chiếu lúc 11:20; liệt kê bằng chứng phải giữ và hai việc xử lý chênh lệch. Không kết luận mất T34 hoặc tự ghép T35 vào hồ sơ T34.

### Bài 4. Sai tuyến và phê duyệt đổi tuyến có thời điểm hiệu lực

**Đầu vào:** Tuyến hoàn phiên bản 1 của kiện T41 là N → H7 → S. H8 xác nhận thực nhận T41 lúc 14:00, không có dữ liệu giả mạo; tại thời điểm đó chưa có phê duyệt đổi tuyến. Quy tắc ca yêu cầu giữ kiện sai tuyến, chỉ điều phối viên được duyệt phương án mới và giải phóng lệnh giữ. Lúc 14:20, điều phối viên duyệt phiên bản 2: H8 → S, có hiệu lực từ 14:20, đồng thời giải phóng lệnh giữ. Đến 14:25 mới có kế hoạch xếp chuyến, chưa ký bàn giao đi.

**Yêu cầu đầu ra:** Ghi vị trí, ngoại lệ và quyền xuất lúc 14:05; xác định dữ liệu tuyến/lệnh giữ cần lưu lúc 14:20; viết trạng thái lúc 14:25. Nêu điều kiện để đóng ngoại lệ sai tuyến và mở chặng H8 → S mà không sửa lịch sử nhận lúc 14:00 thành đúng tuyến.

### Bài 5. Tổng hợp hồ sơ DH-410

**Đầu vào:** Dùng đúng ca DH-410 ở mục 6; không thêm kết quả xử lý D hoặc tiền COD của A. Chính sách đã cho phép B đi tiếp độc lập khi đủ điều kiện.

**Yêu cầu đầu ra:** Lập một phiếu trả lời năm nội dung:

- a. Tại 09:30, mô tả vị trí được xác nhận của B, phần dữ liệu hành trình còn thiếu và số kiện đã nhận theo BK-72.
- b. Khi EV-03 tới lúc 10:30, xác định những gì được thay đổi sau xác minh và những gì không được thay đổi.
- c. Tại 15:03, xác định đã được báo người gửi nhận lại B chưa và cần thêm bằng chứng gì.
- d. Tính thời gian lưu H2 của B; giải thích vì sao không dùng giờ máy chủ nhận EV-03 để tính thời gian chặng H1 → H2.
- e. Nếu người điều hành muốn đóng BK-72 bằng cách quét nhận D dù chưa thấy D, đề xuất cách xử lý đúng mà vẫn cho B đi tiếp.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–5 sau khi tự giải</summary>

1. **Bài 1:** A = {R1, R2, R4, R5}, M = {R3}, U = {R5}; có bốn mã nhận duy nhất. Tỷ lệ mã kỳ vọng đã nhận là 3/4 = 75%, không phải 4/4, vì R5 không thuộc E. Chưa được đóng khớp đủ dù số mã hai phía đều bằng bốn. Giao người kiểm tra R3 với bên giao, bao chứa và dữ liệu đồng bộ; xác minh hồ sơ, tuyến và vị trí giữ R5 trước khi quyết định đi tiếp. Bản quét R2 lặp không bổ sung kiện.
2. **Bài 2:** Lúc 10:06: “T21 đã có bằng chứng tại Y, thiếu liên kết xuất X cần xác minh; chưa có chặng tiếp theo”. NY-21 gửi lại trả kết quả cũ, chỉ một lần nhận nghiệp vụ. Lúc 10:41: bổ sung EX-21 vào lịch sử, xác lập liên kết bàn giao và đóng ngoại lệ thiếu dữ liệu xuất sau xác minh; T21 vẫn tại Y, không lùi về X hoặc chặng X → Y. Di chuyển là 10:00 − 07:00 = 3 giờ; trễ dữ liệu xuất là 10:40 − 07:00 = 3 giờ 40 phút. Hai số đo khác nhau vì phản ánh hàng đi và dữ liệu đến.
3. **Bài 3:** Lúc 11:00: H9 chịu trách nhiệm giữ bao theo chính sách đã xác định, nhận bao nguyên niêm phong; bốn mã mới ở mức kỳ vọng trong bao, chưa có quét nhận từng kiện. Lúc 11:20: A = {T31, T32, T33, T35}, thiếu T34, ngoài bảng kê T35; tổng bằng bốn không làm kiểm đếm khớp. Giữ danh sách thành viên chốt, mã bao, tình trạng niêm phong, xác nhận bàn giao, sự kiện mở bao và quét kiện cùng tham chiếu bằng chứng. Việc một: xác minh T34 tại khâu đóng bao/bàn giao/nhận, chưa kết luận mất. Việc hai: giữ và xác minh nguồn, hồ sơ, tuyến của T35 theo thẩm quyền; không thay tên mã để làm cân bảng kê.
4. **Bài 4:** Lúc 14:05: vị trí đã xác nhận H8; ngoại lệ sai tuyến phiên bản 1 đang mở và lệnh giữ chặn xuất. Lúc 14:20: lưu nguyên phiên bản 1 và bằng chứng nhận 14:00; thêm phiên bản 2 có người duyệt, lý do, thời điểm hiệu lực và liên kết quyết định giải phóng giữ. Lúc 14:25: “tại H8, chờ bàn giao H8 → S theo phiên bản 2”, chưa được ghi đang vận chuyển. Đóng ngoại lệ điều phối khi phương án và việc giải phóng giữ đã được xác nhận theo quy tắc ca, vẫn giữ lịch sử sai tuyến và không coi sự cố đã được xử lý hết nếu còn việc khác chưa xong. Chỉ mở chặng mới khi kiện thuộc bảng kê đi đã chốt và có xác nhận bàn giao hợp lệ; kế hoạch xếp chuyến không đủ.
5. **Bài 5:**
   - a. B đã được ghi nhận tại H2, thiếu liên kết xuất H1 cần xác minh; hai mã kiện duy nhất B và C đã nhận. Bản gửi lại EV-04 không tăng số lượng.
   - b. Sau xác minh, bổ sung xuất H1 lúc 05:15, nối đúng chặng và đóng ngoại lệ thiếu dữ liệu xuất của B. Không lùi B về H1, không coi D đã nhận hoặc đổi số kiện nhận thành ba; sự kiện lịch sử không thay bằng chứng hiện tại.
   - c. Chưa được báo người gửi nhận B. S mới xác nhận điểm trả nhận; cần bàn giao đúng người gửi, đúng kiện và bằng chứng đạt yêu cầu như EV-07.
   - d. Lưu H2: 12:00 − 09:10 = 2 giờ 50 phút. 10:30 chỉ là giờ nhận dữ liệu xuất bị trễ; thời gian chặng sau xác minh phải dùng 09:10 − 05:15 = 3 giờ 55 phút.
   - e. Từ chối tạo nhận giả D; giữ ngoại lệ, phân công kiểm tra bên giao, bao chứa, khu nhận và đồng bộ. Lập bàn giao mới cho B khi đủ điều kiện theo chính sách đã cho; không đóng BK-72 khớp đủ vì D vẫn chưa có bằng chứng nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bên chịu trách nhiệm hiện tại có thể khác điểm có lần quét cuối?
2. “Đã nhận bao”, “kiện kỳ vọng trong bao” và “đã quét nhận kiện” khác nhau ở bằng chứng nào?
3. Vì sao không nên chống quét trùng bằng quy tắc mỗi kiện chỉ được nhận một lần tại mỗi kho?
4. Nếu dữ liệu xuất đến sau dữ liệu nhận, điều gì phải được kiểm tra trước khi tính lại thời gian chặng?
5. Điều gì xảy ra nếu dùng một trạng thái chung cho “đã trả người gửi” và “đã khớp COD”?
6. Vì sao cảnh báo trễ đồng bộ không tự chứng minh kiện chậm vận chuyển; một cảnh báo hành động được cần thêm thông tin gì?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6 sau khi tự trả lời</summary>

1. Lần quét cuối chứng minh vị trí ở một thời điểm; trách nhiệm chuyển giao phụ thuộc điều kiện và xác nhận bàn giao. Khi kiện đã được bàn giao cho đội vận tải, điểm quét cuối vẫn có thể là kho xuất, nhưng đội vận tải đang chịu trách nhiệm theo biên bản.
2. Nhận bao dựa vào mã bao, niêm phong và xác nhận bàn giao; kiện kỳ vọng dựa vào danh sách thành viên có hiệu lực; quét nhận kiện dựa vào thao tác xác nhận mã kiện thực tế. Tách ba mức giúp không tuyên bố đã kiểm đếm từng kiện khi mới nhận đơn vị gom.
3. Kiện có thể quay lại cùng kho ở chặng khác hoặc được kiểm đếm lại hợp lệ. Quy tắc quá rộng sẽ chặn sự kiện thật; cần xét hồ sơ hoàn, chặng, lần bàn giao và loại thao tác, đồng thời giữ dấu vết bản trùng.
4. Kiểm tra đúng kiện, hồ sơ hoàn, chặng, bảng kê, bằng chứng hai đầu và độ tin cậy của giờ thao tác. Thứ tự máy chủ nhận không phải thứ tự hàng đi; giờ thiết bị cũng có thể sai, nên không dùng máy móc để tạo thời gian âm hoặc sửa giờ cho khớp.
5. Có thể báo hàng chưa trả dù người gửi đã nhận chỉ vì tiền còn lệch, hoặc báo đã trả khi mới khớp tiền. Hai kết quả cần điều kiện đóng riêng: bằng chứng hàng cho bàn giao, hồ sơ tài chính và bảng kê liên quan cho COD; ngoại lệ vẫn gắn đúng đối tượng.
6. Dữ liệu có thể tới muộn do mất mạng dù hàng đi đúng lịch. Cần tách đồng hồ vận chuyển và đồng hồ đồng bộ; cảnh báo phải có mã kiện/chặng, điều kiện và ngưỡng áp dụng, người phụ trách, hạn xử lý, bằng chứng cần kiểm tra và điều kiện đóng để không chỉ là một nhãn đỏ.

</details>

## Checklist nghiệm thu

- [ ] Kiểm tra kết quả ở cấp kiện và hồ sơ hoàn; ca một đơn có kiện giao thành công và kiện hoàn không bị gộp sai.
- [ ] Mỗi lần mở/đóng chặng có đúng điểm đi–đến, bảng kê phiên bản và xác nhận bàn giao; kế hoạch không tự tạo hiện diện.
- [ ] Dòng theo dõi tách vị trí được xác nhận cuối, chặng đang mở và bên chịu trách nhiệm theo điều kiện bàn giao.
- [ ] Nhận bao và nhận kiện có mức bằng chứng riêng; danh sách thành viên bao tại từng bàn giao vẫn truy xuất được.
- [ ] Gửi lại cùng sự kiện không tăng số kiện hoặc đóng chặng lần nữa; quét hợp lệ khi quay lại kho ở chặng khác không bị chặn.
- [ ] Sự kiện đến muộn có hai mốc giờ, được xác minh trước khi nối lịch sử; dữ liệu cũ không làm lùi trạng thái hiện tại.
- [ ] Đối chiếu tập mã phát hiện cả thiếu và ngoài bảng kê khi tổng hai phía bằng nhau; phần thiếu vẫn có người và hạn xử lý.
- [ ] Sai tuyến hoặc giờ mâu thuẫn không bị sửa mất dấu; phiên bản tuyến, lệnh giữ và điều chỉnh có người duyệt, thời điểm hiệu lực.
- [ ] Chỉ đóng đã trả người gửi khi có đúng kiện, đúng bên nhận và bằng chứng bàn giao; nhận tại điểm trả chưa đủ.
- [ ] Ngoại lệ COD/tiền phí không ghi đè thực tế hàng; tham chiếu chứng từ và dữ liệu người thao tác chỉ hiển thị theo quyền cần thiết.

## Tổng kết

Một mô hình theo dõi chuyển hoàn tốt không cố làm cho lịch sử luôn trông hoàn hảo. Nó giữ đúng bằng chứng đã có, chỉ rõ khoảng trống cần xác minh và giúp người vận hành biết ai phải làm gì tiếp theo với từng kiện. Hãy luôn tách kế hoạch với thực tế, sự kiện với trạng thái suy ra, bàn giao hàng với đối soát tiền.

## Tài liệu tham khảo

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện chia sẻ thông tin hiện diện và di chuyển hàng hóa, các chiều đối tượng, thời gian, địa điểm và bối cảnh nghiệp vụ; dùng đối chiếu bộ dữ liệu sự kiện trung chuyển.
2. [GS1 — Core Business Vocabulary (CBV), trong danh mục tiêu chuẩn GS1](https://www.gs1.org/standards): Tra cứu bộ từ vựng bước nghiệp vụ và trạng thái liên quan EPCIS để thống nhất ý nghĩa nhận, xuất và hoàn; không coi tên trạng thái ví dụ trong bài là mã chuẩn bắt buộc.
3. [GS1 — Global Traceability Standard, trong danh mục tiêu chuẩn GS1](https://www.gs1.org/standards): Tra cứu nguyên tắc truy xuất, sự kiện theo dõi trọng yếu và dữ liệu cần lưu qua bàn giao để thiết kế liên kết kiện, đơn vị gom và bên tham gia. Dùng tên tài liệu để chọn đúng bản chính thức trong danh mục.

Các nguồn là khung tham chiếu về truy xuất và ngữ nghĩa sự kiện, không thay thế hợp đồng vận hành, điều kiện chuyển trách nhiệm, quy trình COD hay quy định được doanh nghiệp áp dụng. Chỉ sử dụng các mã, ngưỡng và điều kiện giả định của bài trong phạm vi thực hành.
