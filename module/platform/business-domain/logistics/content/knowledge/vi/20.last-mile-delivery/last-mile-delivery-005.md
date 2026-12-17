# Xác nhận đủ kiện, đúng hàng và tình trạng kiện khi trao

> **Trọng tâm bài học:** Xác nhận giao phải gắn với đúng tập mã kiện, phạm vi kiểm tra và bằng chứng của một lần giao cụ thể. **Nguyên tắc cốt lõi:** Quét mã chỉ chứng minh quan sát, không thay thế việc trao thực tế; không được gộp tình trạng kiện, trách nhiệm giữ hàng và nghĩa vụ COD thành một kết luận chung.

## Mục tiêu học tập

- Phân biệt đối tượng được xác nhận ở cấp đơn hàng, vận đơn, kiện hàng và lần giao.
- Đối chiếu tập mã kiện dự kiến, quan sát, đã trao và chưa trao để phát hiện thiếu, dư hoặc quét trùng.
- Thiết kế điều kiện xác thực giao đủ, giao một phần và không giao dựa trên chính sách, POD và phương án COD.
- Xử lý sự kiện đến muộn, gửi lại hoặc ngoại tuyến mà không làm mất sự thật chuyển giao và trách nhiệm giữ kiện.
- Viết tiêu chí nghiệm thu kiểm tra được phạm vi bằng chứng, ngoại lệ tình trạng và chênh lệch tiền thu hộ.

Một lần quét mã tại điểm giao không tự chứng minh hàng đã được trao. Một chữ ký cũng không tự chứng minh người nhận đã nhận đủ mọi kiện trên vận đơn. Muốn xác nhận giao hàng đáng tin cậy, cần nối được bốn điều: **kiện phải giao theo phiên bản kế hoạch đang có hiệu lực, kiện thực tế được kiểm tra, kiện thực tế được người nhận chấp thuận và bằng chứng của lần trao đó**.

Bài học tập trung vào điểm chuyển giao cuối cùng giữa nhân viên giao hàng và người nhận. Mục tiêu là mô tả chính xác điều kiện được xác nhận giao, xử lý chênh lệch và xây dựng tiêu chí nghiệm thu có thể kiểm tra từ nhật ký quét mã, bằng chứng giao hàng và bảng kê thu hộ. Các quy tắc vận hành và số tiền trong ví dụ là giả định học tập, không phải chính sách chung cho mọi doanh nghiệp.

## 1. Xác nhận điều gì, ở cấp nào?

### 1.1. Không dùng thay thế đơn hàng, vận đơn, kiện hàng và lần giao

| Đối tượng | Câu hỏi nghiệp vụ | Ví dụ minh họa |
|---|---|---|
| Đơn hàng | Người mua đặt những mặt hàng nào, với số lượng nào? | `DH-241` gồm 5 sản phẩm |
| Kiện hàng | Đơn vị vật lý nào được đóng gói, gắn mã và bàn giao? | `K-241-01`, `K-241-02`, `K-241-03` |
| Vận đơn | Hồ sơ vận chuyển nào quản lý hành trình, các kiện và nghĩa vụ dịch vụ? | `VD-241` liên kết 3 kiện |
| Lần giao | Một nỗ lực giao cụ thể có kết quả gì? | `LG-241-02` là lần giao thứ hai |
| Bằng chứng giao hàng, gọi tắt là POD | Ai xác nhận đã nhận những kiện nào, trong điều kiện nào, vào lần giao nào? | `POD-241-02` chỉ liệt kê các kiện đã trao |

Quan hệ giữa đơn hàng và vận đơn phải lấy từ dữ liệu của doanh nghiệp. Không mặc định một đơn luôn có một vận đơn, hoặc một vận đơn chỉ có một kiện. Một kiện có thể chứa nhiều đơn vị hàng; một mặt hàng cũng có thể được chia qua nhiều kiện.

Vì vậy, “đủ 3 kiện” không đồng nghĩa với “đủ 3 sản phẩm”. Tương tự, trạng thái vận đơn không được tự động gán cho mọi kiện nếu kết quả giao của chúng khác nhau.

### 1.2. Ba xác nhận độc lập

**Đủ kiện** là khớp tập mã kiện phải trao với tập mã kiện thực sự được trao, không chỉ khớp một con số. Nếu phải giao `K1`, `K2`, `K3` nhưng thực tế có `K1`, `K1`, `K3`, ba lượt quét vẫn chỉ chứng minh hai mã kiện khác nhau đã được quan sát.

**Đúng hàng** có hai cấp bằng chứng:

- **Cấp kiện:** mã kiện khớp vận đơn, điểm giao và danh sách hàng được phép giao trong lần này; không có dấu hiệu tráo nhãn hoặc nhầm kiện.
- **Cấp hàng bên trong:** mặt hàng, biến thể và số lượng được đối chiếu qua quy trình đồng kiểm đã được cho phép. Nếu không được mở kiện, không được ghi “đã kiểm đúng toàn bộ hàng bên trong” chỉ vì nhãn ngoài khớp.

**Tình trạng kiện khi trao** là quan sát tại thời điểm bàn giao, chẳng hạn nguyên niêm phong, móp góc, rách vỏ hoặc có dấu hiệu ướt. Tình trạng vỏ kiện không đủ kết luận hàng bên trong còn tốt hay đã hỏng. Phải tách quan sát, ý kiến người nhận và kết luận kiểm tra có thẩm quyền.

Ví dụ cách ghi rõ phạm vi: “Đã trao 2 kiện đúng mã, người nhận xác nhận số kiện; không mở kiểm bên trong; kiện `K3` có vết móp vỏ được ghi nhận.” Không thay bằng “giao đủ, hàng tốt” nếu chưa có căn cứ tương ứng.

### 1.3. Tình trạng hàng không phải trạng thái giữ hàng

Một kiện có thể **bị rách vỏ nhưng đã được nhận**, hoặc **nguyên vẹn nhưng bị từ chối nhận**. Cần quản lý ít nhất ba chiều riêng:

- Kết quả giao: đã trao, từ chối, chưa gặp người nhận hoặc chưa thể giao.
- Tình trạng quan sát: bình thường, móp, rách, ướt, nghi vấn niêm phong hoặc chưa đánh giá được.
- Bên đang giữ kiện: nhân viên giao hàng, người nhận, điểm nhận hoặc bộ phận đã nhận bàn giao tiếp theo.

Nếu gộp ba chiều này thành một trạng thái “lỗi”, hệ thống không trả lời được ai còn giữ kiện và bước xử lý tiếp theo thuộc trách nhiệm của ai.

## 2. Chốt danh sách đối chiếu trước khi trao

### 2.1. Nguồn đối chiếu phải có phiên bản

Tại điểm giao, nhân viên cần xem danh sách được phép thực hiện cho **đúng vận đơn và đúng lần giao**, gồm:

- Tập mã kiện dự kiến, số kiện và quan hệ với vận đơn.
- Chỉ dẫn giao nguyên bộ hay cho phép giao một phần; điều kiện áp dụng theo kiện hoặc nhóm kiện không được tách.
- Phạm vi được kiểm: chỉ bên ngoài, kiểm niêm phong hay đồng kiểm hàng bên trong.
- Yêu cầu xác minh người nhận và loại POD bắt buộc.
- Quy tắc xử lý kiện bất thường và thẩm quyền chấp thuận ngoại lệ.
- Với COD: số tiền được phép thu theo kết quả giao được chấp thuận, không chỉ số tiền ban đầu của toàn đơn.
- Mã phiên bản kế hoạch, thời điểm hiệu lực và trạng thái có thể tiếp tục giao hay phải hỏi điều phối.

Danh sách xếp xe chỉ là đầu vào. Kiện có mặt trên xe không mặc nhiên được phép trao cho bất kỳ người nhận nào. Ngược lại, kiện có tên trên danh sách nhưng không tìm thấy ở điểm giao phải được ghi nhận thiếu thực tế, không được đánh dấu đã trao để làm khớp danh sách.

Nếu điều phối sửa danh sách giữa hành trình, cần lưu ai sửa, lý do, phiên bản trước và sau, cùng hiệu lực của thay đổi. Nhân viên không được tự loại kiện thiếu khỏi danh sách chuẩn rồi dùng danh sách đã rút gọn để xác nhận “đủ”.

### 2.2. Đối chiếu bằng tập mã, không bằng số lượt quét

Gọi:

- `E`: tập mã kiện phải xử lý trong lần giao theo phiên bản đã chốt.
- `O`: tập mã kiện đọc được và xác định được định danh đã quan sát tại điểm giao, kể cả mã ngoài kế hoạch; mã không đọc được được ghi vào ngoại lệ riêng.
- `H`: tập mã kiện thực tế được trao và được người nhận xác nhận.
- `U`: tập mã kiện chưa trao, có lý do và bên đang giữ.

Các kiểm tra cơ bản:

```text
Thiếu tại điểm giao = E \ O
Mã ngoài kế hoạch = O \ E
Tập đã trao H phải là tập con của E
H và U không được có phần tử chung
Khi kết thúc lần giao: H hợp U phải bằng E
```

Mã có trong `O` chưa đồng nghĩa thuộc `E` hoặc được phép trao. `O` là bằng chứng đã quan sát, không phải bằng chứng đã trao. Một kiện quét tại cửa rồi bị người nhận từ chối vẫn nằm trong `O`, nhưng không nằm trong `H`.

Đếm kiện phải thực hiện trên mã kiện duy nhất. Nếu hai vật thể cùng mang một mã, việc loại trùng trên dữ liệu không giải quyết được vấn đề vật lý: cần dừng xác nhận kiện bị nghi nhãn trùng, kiểm tra nguồn gốc và lập ngoại lệ.

## 3. Quy trình kiểm tra và trao có điểm chặn rõ ràng

### 3.1. Trước khi trao

1. **Mở đúng lần giao.** Kiểm tra vận đơn, điểm giao, phiên bản danh sách và người đang được giao trách nhiệm thực hiện. Không sửa kết quả của lần giao cũ để ghi nhận lần giao mới.
2. **Đưa đúng các kiện ra đối chiếu.** Quét mã từng kiện, đếm vật lý, so với tập dự kiến. Với kiện ghép, đai bó hoặc lồng chứa, xác định mã đang quét là mã đơn vị chứa hay mã kiện giao cho người nhận. Một lần quét lồng không tự chứng minh các kiện bên trong đủ nếu quy trình không có danh sách con được kiểm soát.
3. **Kiểm tra nhãn và dấu hiệu bên ngoài.** Đối chiếu mã, thông tin điểm giao cần thiết, niêm phong và dấu hiệu bất thường. Không công khai thông tin của các đơn khác khi nhờ người nhận kiểm tra.
4. **Xác minh người nhận theo chính sách.** Đúng kiện nhưng chưa xác định được người được quyền nhận vẫn chưa đủ điều kiện trao. Trường hợp nhận thay phải có căn cứ theo quy trình áp dụng, không tự suy ra từ việc người đó có mặt tại địa chỉ.
5. **Giải quyết chênh lệch trước khi xác nhận.** Chỉ tiếp tục khi có phương án được phép: giao đủ, giao một phần đã duyệt, nhận có ghi nhận bất thường hoặc không trao.

Các bước trên có thể được tối ưu trên ứng dụng nhưng không được biến nút “đã quét đủ” thành nút “đã giao”.

### 3.2. Khi đối chiếu cùng người nhận

Nhân viên nêu rõ số kiện và mời người nhận kiểm tra trong phạm vi cho phép. Nếu chỉ kiểm vỏ, màn hình và chứng từ phải thể hiện đúng điều đó. Nếu có đồng kiểm, cần biết đơn vị kiểm là kiện, dòng hàng hay số sê-ri; ghi kết quả từng đối tượng cần kiểm chứ không chỉ một ô “đã kiểm”.

Khi phát hiện sai hàng bên trong qua đồng kiểm hợp lệ, ghi cụ thể mặt hàng dự kiến, hàng quan sát, số lượng và kiện liên quan. Không tự sửa nội dung đơn hàng để hợp thức hóa sai lệch. Kiện còn nguyên nhãn nhưng bên trong sai vẫn là sai hàng, không được xử lý như giao đúng chỉ vì mã vận đơn khớp.

Nếu người nhận không đồng ý với mô tả tình trạng, lưu riêng hai ý kiến và chuyển ngoại lệ theo quy định. Không yêu cầu họ ký một biên nhận “nguyên vẹn” rồi hứa sẽ ghi chú sau.

### 3.3. Khi thực sự chuyển giao

- Chốt đúng tập kiện được nhận và tập kiện không được nhận.
- Thực hiện việc trao thực tế và lấy xác nhận gắn với tập kiện đó. Không ký nhận trước để tiện trao sau.
- Với nhận có bất thường, POD phải nêu kiện nào có dấu hiệu gì và người nhận chấp thuận nhận trong phạm vi nào. Việc nhận không tự xóa ngoại lệ chất lượng.
- Với giao một phần, không dùng chữ ký trên toàn bộ danh sách nếu người nhận chỉ nhận một phần.
- Nếu có COD, dùng phương án thu đã được phê duyệt cho tập kiện chấp nhận; lưu số phải thu và số thực thu riêng. Không chia tiền theo số kiện nếu chưa có quy tắc phân bổ hợp lệ.
- Kiểm tra ứng dụng đã lưu bằng chứng; nếu chưa được máy chủ chấp nhận, phải thể hiện rõ tình trạng chờ xác thực hoặc chờ đồng bộ.

Sau khi kết thúc, nhân viên phải biết kiện chưa giao đang ở đâu, ai giữ và sẽ bàn giao theo luồng nào. “Không giao” không đồng nghĩa “đã hoàn về kho”. Hoàn về kho chỉ được xác lập khi có sự kiện bàn giao nhận lại tương ứng.

## 4. Ma trận quyết định cho các chênh lệch thường gặp

Ma trận dưới đây mô tả các điểm cần quy định. Những ngoại lệ như nhận kiện rách hoặc giao một phần chỉ được thực hiện nếu chính sách và phê duyệt cụ thể cho phép.

| Tình huống | Điều chưa được kết luận | Xử lý trước khi đóng kết quả |
|---|---|---|
| Đủ mã kiện, đếm vật lý khớp, vỏ bình thường | Chưa chứng minh đúng hàng bên trong nếu không đồng kiểm | Trao theo phạm vi kiểm được phép; lấy POD cho đúng tập kiện |
| Thiếu một kiện thuộc danh sách dự kiến | Không được ghi giao đủ, dù người nhận đã nhận các kiện còn lại | Xác định giao một phần có được phép không; nếu có, ghi kiện đã trao và kiện thiếu riêng |
| Có kiện ngoài danh sách hoặc khác điểm giao | Không được dùng kiện dư để bù số lượng kiện thiếu | Cách ly khỏi tập sẽ trao, xác minh nguồn gốc; giữ nguyên thông tin kỳ vọng |
| Quét một mã nhiều lần | Không làm tăng số kiện đã đối chiếu hoặc đã giao | Thông báo trùng; kiểm tra liệu cùng một kiện bị quét lại hay có hai nhãn trùng |
| Nhãn mờ, không đọc được mã | Không được đoán mã từ hình thức gói hàng | Tra cứu theo quy trình có kiểm soát; nếu không xác định chắc chắn, chưa trao kiện đó |
| Vỏ rách, ướt hoặc niêm phong bất thường | Chưa kết luận tự động rằng hàng bên trong hỏng hoặc còn tốt | Ghi dấu hiệu, bằng chứng cần thiết và quyết định được phép của người nhận; dừng trao nếu vượt thẩm quyền |
| Đồng kiểm phát hiện thiếu hoặc sai mặt hàng | Mã kiện đúng không đủ để xác nhận đúng hàng | Lập ngoại lệ gắn với kiện và dòng hàng; quyết định nhận hoặc từ chối theo chính sách |
| Người nhận từ chối một kiện, nhận các kiện khác | Không được coi toàn vận đơn đã giao đủ hoặc toàn bộ thất bại | Kiểm tra quyền tách giao và COD; lưu kết quả từng kiện nếu được phép giao một phần |
| Đã trao thực tế nhưng bằng chứng tải lên lỗi | Không được coi là chưa từng trao; cũng chưa đủ cơ sở xác nhận điện tử cuối cùng | Lưu sự thật chuyển giao, giữ bằng chứng cục bộ được bảo vệ, đánh dấu chờ xác thực và xử lý theo quy trình |
| Tiền thực thu khác số được phép thu | POD không tự chứng minh COD khớp | Tạo ngoại lệ tiền; không sửa số phải thu để làm bằng số đã thu |

Không dùng một lựa chọn chung “người nhận đồng ý” để bỏ qua mọi kiểm soát. Sự đồng ý nhận kiện móp không có nghĩa người nhận đồng ý một khoản thu khác hoặc đồng ý nhận thay mọi kiện chưa được đưa ra.

## 5. Bằng chứng và dữ liệu phải đủ để kiểm tra lại

### 5.1. Phân biệt ba nguồn chứng cứ

| Nguồn | Chứng minh được điều gì? | Không tự chứng minh được điều gì? |
|---|---|---|
| Nhật ký quét mã | Một mã được thiết bị ghi nhận trong bối cảnh, thời điểm và hành động xác định | Kiện đã rời tay nhân viên, người nhận đã đồng ý hoặc hàng trong kiện đúng |
| POD | Người nhận xác nhận một kết quả trao có phạm vi cụ thể; có thể kèm ảnh hoặc chữ ký theo chính sách | Mọi kiện trong đơn đã nhận nếu POD không liệt kê; tiền COD đã được nộp về |
| Bảng kê thu hộ | Nghĩa vụ thu, số thực thu, kết quả đối soát và bàn giao tiền | Hàng đã giao đủ hoặc tình trạng kiện lúc trao |

Ba nguồn phải liên kết được bằng mã vận đơn, mã lần giao, tập mã kiện và mã giao dịch liên quan. Không dùng ảnh chụp màn hình “đã giao” làm bằng chứng duy nhất thay cho dữ liệu nguồn.

### 5.2. Những trường dữ liệu cần thiết

Một bản ghi kết quả trao nên lưu được:

- Định danh: vận đơn, lần giao, kiện, nhân viên và phiên bản danh sách áp dụng.
- Kết quả từng kiện: có quan sát, đã trao hay chưa; lý do chưa trao; bên đang giữ.
- Kiểm tra: phạm vi kiểm, tình trạng quan sát, thời điểm quan sát, kết quả đồng kiểm nếu có.
- Người nhận: vai trò người nhận hoặc nhận thay và thông tin xác nhận tối thiểu theo chính sách.
- POD: mã bằng chứng, tập kiện được xác nhận, thời điểm xác nhận, liên kết các tệp bắt buộc.
- Ngoại lệ: mã lý do, mô tả có cấu trúc, quyết định xử lý, người có thẩm quyền duyệt nếu cần.
- COD: phiên bản phương án thu, số được phép thu, số thực thu, phương thức, mã giao dịch và trạng thái đối soát.
- Dấu vết sự kiện: mã sự kiện, loại sự kiện, thời gian thiết bị ghi nhận, thời gian máy chủ nhận và tình trạng đồng bộ.

Ví dụ dữ liệu tối giản sau chỉ minh họa phạm vi xác nhận; đây không phải một hợp đồng API đầy đủ:

```json
{
  "event_id": "EV-LG24102-HANDOVER-01",
  "event_type": "handover_confirmation",
  "waybill_id": "VD-241",
  "attempt_id": "LG-241-02",
  "manifest_version": 7,
  "handed_over_parcels": ["K-241-01", "K-241-03"],
  "not_handed_over": [
    {
      "parcel_id": "K-241-02",
      "reason": "recipient_refused_damaged_outer_packaging",
      "custodian": "assigned_courier"
    }
  ],
  "inspection_scope": "external_packaging_only",
  "pod_id": "POD-241-02",
  "approved_cod_vnd": 600000,
  "collected_cod_vnd": 600000,
  "cod_plan_id": "COD-241-V2"
}
```

Trong dữ liệu thực tế, tình trạng phải gắn tới từng kiện có liên quan; các giá trị tổng quát ở cấp lần giao không được che mất kiện bất thường.

### 5.3. Bằng chứng đủ dùng nhưng không thu thập quá mức

Dùng mã học tập hoặc mã đã che bớt khi trao đổi tình huống. Ảnh nghiệp vụ nên tập trung vào kiện, mã liên quan và vị trí hư hại; tránh chụp mặt người, giấy tờ tùy thân, nội thất nhà hoặc nhãn của đơn khác nếu không cần cho mục đích đã xác định. Không coi việc chụp giấy tờ là bước mặc định.

Quyền xem ảnh, thời hạn lưu và cách xóa phải được quy định theo chính sách áp dụng. Nếu ứng dụng yêu cầu ảnh bắt buộc nhưng ảnh không đọc được, thiếu kiện hoặc không tải lên được, phải có trạng thái thiếu bằng chứng và đường xử lý; không chỉ đánh dấu “đã có ảnh” dựa vào tên tệp.

## 6. Quy tắc chuyển trạng thái và xử lý sự kiện bất thường

### 6.1. Tách tiến trình thao tác khỏi kết quả giao

Một luồng tham khảo cho lần giao:

```mermaid
flowchart TD
    A["Đang giao; mở đúng lần giao và danh sách"] --> B["Đối chiếu mã, tình trạng và quyền nhận"]
    B --> C{"Phương án xử lý đã hợp lệ?"}
    C -->|Chưa| D["Chờ quyết định; chưa trao kiện chưa được phép"]
    D --> C
    C -->|Có| E["Ghi kết quả thực tế: trao hoặc không trao"]
    E --> F["Lưu phạm vi POD, bên giữ kiện và dữ liệu COD"]
    F --> G["Chờ xác thực hoặc đồng bộ"]
    G --> H{"Bằng chứng và điều kiện nghiệp vụ đạt?"}
    H -->|Chưa| I["Giữ dữ liệu hiện trường; xử lý thiếu hoặc xung đột"]
    I --> G
    H -->|Đạt| J["Kết quả đã được xác thực"]
    J --> K["Giao đủ"]
    J --> L["Giao một phần được phép"]
    J --> M["Không giao"]
```

Ba kết quả cuối là các lựa chọn loại trừ nhau của lần giao, không phải ba bước nối tiếp. Khi không trao kiện nào, bằng chứng cần lưu là lý do, tập kiện chưa trao và bên giữ; không tạo POD nhận hàng giả để đi qua luồng.

“Chờ đồng bộ” hoặc “chờ xác minh bằng chứng” là trạng thái xử lý thông tin, không nên làm mất kết quả vật lý đã xảy ra. Hệ thống phải lưu riêng kết quả báo cáo từ hiện trường và kết quả đã được xác thực.

Điều kiện tham khảo để xác thực **giao đủ**:

1. `H = E` theo đúng phiên bản danh sách có hiệu lực cho lần giao.
2. Mỗi kiện thuộc đúng vận đơn, chưa bị ghi nhận trao hợp lệ trong một kết quả khác và không có mâu thuẫn giữ hàng chưa giải quyết.
3. Kiểm tra và xác minh người nhận đáp ứng chính sách; ngoại lệ tình trạng đã có quyết định cho phép nếu cần.
4. POD hợp lệ, liên kết chính xác tới `H` và đáp ứng phạm vi kiểm đã ghi nhận.
5. Với COD, điều kiện thu tiền của dịch vụ đã được đáp ứng hoặc có ngoại lệ được duyệt rõ ràng. Trạng thái đối soát tiền vẫn được theo dõi riêng.

Để xác thực **giao một phần**, cần thêm quy tắc cho phép tách, tập `H` khác rỗng nhưng không bằng `E`, lý do và bên giữ từng kiện còn lại, cùng phương án COD tương ứng nếu có. Với nhóm kiện bắt buộc nhận nguyên bộ, không cho tách riêng dù người nhận muốn lấy một kiện.

Kết quả của một lần giao không phải lúc nào cũng là kết quả lũy kế của vận đơn. Vận đơn đã được giao một phần ở lần trước phải tính phần còn nghĩa vụ giao; không yêu cầu trao lại các kiện đã giao hợp lệ, cũng không làm như chúng chưa từng được trao.

### 6.2. Quét trùng và gửi lại

Có hai lớp trùng khác nhau:

- **Gửi lại cùng một sự kiện:** ứng dụng mất mạng nên gửi lại `event_id` đã được máy chủ ghi nhận. Hệ thống trả kết quả đã có, không tạo thêm lần giao, POD hoặc bút toán COD.
- **Nhiều sự kiện quét cho cùng một kiện:** các `event_id` khác nhau nhưng cùng mã kiện và cùng lần giao. Có thể lưu các lượt quan sát để truy vết, nhưng chỉ tính một kiện duy nhất. Hai sự kiện xác nhận trao cũng không được làm phát sinh hai kết quả trao cho cùng một nghĩa vụ giao.

Không chỉ chống trùng bằng thời gian. Hai lần quét sát nhau có thể là thao tác hợp lệ; một lần gửi lại sau nhiều giờ vẫn có thể là cùng sự kiện.

### 6.3. Cập nhật sai thứ tự và xung đột

Giả sử bản xác nhận trao đã được máy chủ chấp nhận, sau đó một lượt quét “đã đến điểm giao” cũ mới đến. Hệ thống lưu sự kiện cũ vào lịch sử nếu hợp lệ nhưng không hạ trạng thái kiện về “đang giao”. Thời gian máy chủ nhận và thời gian thiết bị ghi nhận đều phải còn để truy vết.

Không dùng “bản gửi sau cùng thắng” cho mọi trường hợp. Nếu lần giao đã ghi không trao nhưng một POD báo đã trao cùng kiện được gửi đến sau, cần xác minh thứ tự nghiệp vụ, nguồn chứng cứ và phiên bản kết quả. Không tự chọn theo đồng hồ thiết bị, vì đồng hồ có thể sai.

Khi sửa nhầm kết quả, dùng yêu cầu điều chỉnh có lý do, người phê duyệt và liên kết đến bản ghi cũ. Không xóa POD hoặc viết đè lịch sử để làm báo cáo hết mâu thuẫn. Nếu một kiện đã được người nhận nhận rồi trả lại, đó là sự kiện thu hồi hoặc hoàn tiếp theo, không phải sửa lần trao thành “chưa từng giao”.

### 6.4. Mất kết nối

Chính sách phải trả lời trước: có được tiếp tục trao khi mất mạng không, với loại dịch vụ nào, trong thời hạn nào và cần bằng chứng cục bộ gì? Không mặc định luôn cho phép hoặc luôn cấm.

Nếu được phép tiếp tục, ứng dụng cần lưu danh sách và phương án thu còn đủ điều kiện sử dụng, ghi thời điểm thao tác, giữ bền dữ liệu và bằng chứng, hiển thị rõ “đã ghi tại thiết bị, chờ xác thực”. Nhân viên không được thấy thành công giả khi dữ liệu mới chỉ nằm trong bộ nhớ tạm.

Khi có mạng lại:

- Gửi lại an toàn bằng mã sự kiện ổn định.
- Kiểm tra danh sách, quyền thực hiện, trùng giao và các thay đổi phát sinh trong thời gian mất mạng.
- Đưa xung đột vào hàng xử lý thay vì im lặng bỏ bản ghi.
- Nếu việc trao đã xảy ra nhưng bản gửi không đủ điều kiện xác thực, lưu sự thật báo cáo và yêu cầu bổ sung chứng cứ; không tự coi kiện vẫn còn trên xe.
- Không thu tiền hoặc trao lại kiện lần nữa chỉ vì màn hình đang chờ đồng bộ.

## 7. Sản phẩm mẫu: nhận hai kiện, từ chối một kiện bị rách

### 7.1. Dữ kiện và chính sách của tình huống

`DH-241` có 5 sản phẩm, đóng thành 3 kiện dưới `VD-241`. Lần giao `LG-241-02` sử dụng danh sách phiên bản 7. Đây là toàn bộ tập phải xử lý trong lần này; chưa có kiện nào được giao trước đó.

| Kiện | Số sản phẩm theo dữ liệu đóng gói | COD được duyệt gắn với kiện | Quan sát tại điểm giao |
|---|---:|---:|---|
| `K-241-01` | 2 | 320.000 đồng | Vỏ bình thường, đúng mã |
| `K-241-02` | 1 | 180.000 đồng | Rách vỏ, người nhận từ chối |
| `K-241-03` | 2 | 280.000 đồng | Vỏ bình thường, đúng mã |
| Tổng | 5 | 780.000 đồng | Có đủ 3 kiện để đối chiếu |

Trong tình huống này, doanh nghiệp cho phép nhận một phần theo kiện. Các khoản COD trong bảng là phân bổ đã được duyệt, không có phí chung hoặc điều kiện giảm giá cần tính lại. Nhân viên chỉ được kiểm bên ngoài. Người nhận muốn nhận `K-241-01` và `K-241-03`; điều phối đã duyệt phương án `COD-241-V2` thu 600.000 đồng cho đúng hai kiện đó.

### 7.2. Nhật ký cần được hiểu theo nghiệp vụ

| Trình tự nghiệp vụ | Sự kiện hoặc bằng chứng | Cách diễn giải đúng |
|---|---|---|
| 1 | Quét `K-241-01`; yêu cầu cùng mã sự kiện được gửi lại | Một kiện được quan sát, không phải hai |
| 2 | Quét `K-241-02`, ghi rách vỏ, người nhận từ chối | Đã quan sát nhưng chưa trao; nhân viên vẫn giữ kiện |
| 3 | Quét `K-241-03` | Tập quan sát có đủ 3 mã kiện dự kiến |
| 4 | Duyệt phương án nhận hai kiện và COD 600.000 đồng | Có căn cứ cho giao một phần, không tự chia 780.000 đồng theo tỷ lệ hai phần ba |
| 5 | Trao `K-241-01`, `K-241-03`; POD xác nhận đúng hai mã | Tập đã trao chỉ có 2 kiện |
| 6 | Ghi thực thu 600.000 đồng, liên kết phương án đã duyệt | Không lệch so với số được phép thu của lần nhận này |
| 7 | Máy chủ nhận một lượt quét đến muộn của bước 1 | Bổ sung lịch sử, không đổi kết quả trao đã được xác thực |

Đối chiếu tập:

```text
E = {K-241-01, K-241-02, K-241-03}
O = {K-241-01, K-241-02, K-241-03}
H = {K-241-01, K-241-03}
U = {K-241-02}

Số kiện phải xử lý = 3
Số kiện đã trao = 2
Số kiện chưa trao = 1
COD được phép thu cho H = 320.000 + 280.000 = 600.000 đồng
COD thực thu = 600.000 đồng
Chênh lệch thu của lần nhận này = 0 đồng
```

Kết quả đúng là **giao một phần được phép**, không phải giao đủ và không phải giao thất bại toàn bộ. Kiện `K-241-02` còn do nhân viên giữ để xử lý tiếp; chưa có căn cứ ghi đã nhập hoàn kho.

Dữ liệu đóng gói cho thấy hai kiện đã trao được khai báo chứa 4 sản phẩm. Tuy nhiên POD trong tình huống này chỉ xác nhận số kiện và tình trạng bên ngoài, không chứng minh người nhận đã đồng kiểm đủ 4 sản phẩm bên trong. Báo cáo phải giữ được giới hạn chứng cứ đó.

780.000 đồng là số COD trước khi tách giao; 600.000 đồng là số được duyệt để thu lần này. Không ghi lệch thu 180.000 đồng chỉ vì so số thực thu với phương án cũ. Nghĩa vụ còn lại và xử lý kiện từ chối phải đi theo quyết định tiếp theo, không tự coi số tiền của kiện chưa giao là tiền nhân viên đã thu thiếu.

### 7.3. Nếu thực thu chỉ có 590.000 đồng

Đây là một nhánh thay thế độc lập, không cộng vào diễn biến trên. Chênh lệch so với phương án 600.000 đồng là **thiếu 10.000 đồng**. Cần giữ nguyên bằng chứng rằng hai kiện đã được trao nếu việc trao đã thực sự xảy ra, đồng thời mở ngoại lệ tiền và xác minh nguyên nhân. Không sửa POD thành “chưa giao”, không sửa phương án thu còn 590.000 đồng nếu chưa có phê duyệt, và không tự kết luận nhân viên làm mất tiền chỉ từ chênh lệch này.

### 7.4. Hồ sơ kết quả hoàn chỉnh để nghiệm thu

Đầu ra dưới đây áp dụng cho nhánh chính thực thu 600.000 đồng, sau khi máy chủ đã kiểm tra đủ bằng chứng. Bản ghi JSON ở mục 5.2 là phần dữ liệu kết quả trao của cùng tình huống; bảng này bổ sung điều kiện chốt và trách nhiệm xử lý tiếp.

| Thành phần đầu ra | Giá trị phải lưu hoặc kết luận |
|---|---|
| Phạm vi kiểm soát | `VD-241`, `LG-241-02`, danh sách phiên bản 7; không có giao trước đó |
| Kết quả lần giao | Đã xác thực giao một phần được phép; không gán giao đủ cho vận đơn |
| Kết quả từng kiện | `K-241-01` và `K-241-03` đã trao, người nhận giữ; `K-241-02` chưa trao, nhân viên giữ, lý do từ chối do rách vỏ |
| Phạm vi POD | `POD-241-02` chỉ xác nhận hai kiện đã trao; kiểm bên ngoài, chưa đồng kiểm hàng bên trong |
| Thu hộ | `COD-241-V2`: phải thu 600.000 đồng, thực thu 600.000 đồng, lệch 0 đồng; chưa suy ra đã nộp tiền về doanh nghiệp |
| Ngoại lệ còn mở | Kiện rách cần xử lý tiếp theo quyết định vận hành; chỉ đóng nghĩa vụ giữ hàng của nhân viên khi có bàn giao hợp lệ |
| Dấu vết xác thực | Liên kết mã sự kiện trao, POD, phê duyệt tách giao và phương án COD; gửi lại không tạo bản trao hoặc khoản thu mới |

Ba điểm phân tích thiết kế quyết định độ tin cậy của hồ sơ:

1. **Chốt tập kiện theo phiên bản thay vì sửa kỳ vọng sau khi gặp lỗi.** Giữ `E` gồm ba kiện để thể hiện đúng kiện bị từ chối; nếu xóa `K-241-02` khỏi kỳ vọng sẽ biến giao một phần thành giao đủ giả.
2. **Tách bằng chứng trao, chất lượng và giữ hàng.** POD giới hạn đúng hai kiện được nhận; ngoại lệ rách và trách nhiệm với kiện chưa trao vẫn còn. Thiết kế này cho phép tiếp tục xử lý kiện mà không phủ nhận phần giao đã hoàn thành.
3. **Đối chiếu COD theo phương án được duyệt của tập đã trao.** So 600.000 đồng với `COD-241-V2` tránh báo thiếu giả 180.000 đồng; việc đã thu đúng không thay thế bằng chứng bàn giao tiền về sau.

Tiêu chí chốt ca mẫu: **Cho trước** danh sách phiên bản 7 và phê duyệt nhận hai kiện, **khi** POD chỉ rõ hai mã đã trao và thu đúng 600.000 đồng, **thì** xác thực giao một phần, giữ lý do/bên giữ của kiện còn lại và không tăng số giao khi nhận sự kiện trùng. Với nhánh 590.000 đồng ở mục 7.3, giữ nguyên sự thật đã trao nhưng mở chênh lệch thiếu 10.000 đồng; chỉ xác thực theo điều kiện COD hoặc ngoại lệ được duyệt của dịch vụ, không tự sửa nghĩa vụ tiền.

## 8. Tiêu chí nghiệm thu từ dữ liệu vận hành

### 8.1. Tiêu chí có thể kiểm tra từ dữ liệu vận hành

| Mã | Điều kiện và thao tác thử | Kết quả cần quan sát |
|---|---|---|
| AC01 | Danh sách có 3 mã kiện; quét một mã 2 lần và hai mã còn lại mỗi mã 1 lần | Hiển thị 3 kiện duy nhất, không hiển thị 4 kiện; có thể truy vết lượt quét trùng |
| AC02 | Danh sách có `K1`, `K2`; quét `K1`, `KX` của vận đơn khác | Cảnh báo sai kiện; `KX` không bù cho `K2`; chưa đủ điều kiện xác nhận giao đủ |
| AC03 | Có 3 kiện dự kiến, chỉ quan sát được 2 kiện | Hiển thị đúng kiện thiếu; không tự rút danh sách còn 2 |
| AC04 | Người nhận chấp thuận 2 trong 3 kiện, dịch vụ không cho phép tách giao | Chặn thao tác xác nhận giao một phần thông thường; chuyển ngoại lệ để có quyết định hợp lệ |
| AC05 | Cho phép tách giao, đã duyệt phương án và chỉ trao 2 kiện | POD chỉ xác nhận 2 kiện; kiện còn lại có lý do và bên giữ; kết quả lần giao không phải giao đủ |
| AC06 | Chỉ kiểm bên ngoài nhưng nhãn các kiện đều khớp | Không tự gán kết luận đã kiểm đúng từng mặt hàng bên trong |
| AC07 | Một kiện rách vỏ được nhận theo ngoại lệ đã duyệt | Kiện có kết quả đã trao và vẫn giữ dấu hiệu rách vỏ cùng bằng chứng; không đổi thành nguyên vẹn |
| AC08 | Gửi lại cùng sự kiện xác nhận trao sau khi máy chủ đã chấp nhận | Trả kết quả cũ; không thêm POD, lần trao hoặc khoản COD thứ hai |
| AC09 | Lượt quét cũ đến sau bản xác nhận trao đã hợp lệ | Lưu dấu vết đến muộn; không hạ trạng thái giao chỉ do thứ tự nhận tin |
| AC10 | Bằng chứng bắt buộc bị lỗi tải lên sau khi đã trao thực tế | Hiển thị chờ xác thực và việc cần xử lý; không báo xác nhận cuối cùng thành công, không xóa việc đã trao khỏi lịch sử |
| AC11 | Thao tác ngoại tuyến được phép; sau đồng bộ phát hiện phiên bản danh sách có xung đột | Giữ dữ liệu hiện trường và đưa xung đột ra xử lý; không xác nhận im lặng hoặc bỏ dữ liệu |
| AC12 | COD được duyệt 600.000 đồng, thực thu 590.000 đồng | Ghi thiếu 10.000 đồng ở đối soát tiền; không tự sửa số phải thu hoặc đảo ngược bằng chứng trao |
| AC13 | Hai vật thể mang cùng một mã kiện được phát hiện tại cửa | Không chỉ loại trùng rồi cho qua; mở nghi vấn nhãn trùng và chặn xác nhận liên quan đến khi có kết quả xử lý |
| AC14 | Người nhận ký biên nhận 2 kiện nhưng yêu cầu đóng vận đơn có 3 kiện là giao đủ | Từ chối kết luận giao đủ; chỉ cho xác thực kết quả phù hợp tập kiện và chính sách |

Với mỗi tiêu chí, dữ liệu kiểm thử cần chỉ rõ phiên bản danh sách, lần giao, các mã kiện, phạm vi kiểm, POD và phương án COD nếu có. Chỉ xem trạng thái cuối màn hình là chưa đủ: phải đối chiếu lịch sử sự kiện và các bản ghi chứng cứ liên quan.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy ba lượt quét làm bằng chứng có đủ ba kiện | Một mã bị quét lặp vẫn có thể che một mã đang thiếu; giao nhầm hoặc báo đủ giả | Sai: `K1, K1, K3 = 3 kiện` → Đúng: hai mã duy nhất; so tập dự kiến để chỉ ra `K2` thiếu, đồng thời kiểm tra nguy cơ hai vật thể trùng nhãn |
| Ghi “đúng toàn bộ hàng” sau khi chỉ xem nhãn và vỏ | Nhầm kiểm cấp kiện với đồng kiểm hàng; POD hứa nhiều hơn bằng chứng thực có | Ghi `external_packaging_only` cùng kết quả bên ngoài; chỉ ghi mặt hàng/số lượng đã kiểm khi có quy trình đồng kiểm hợp lệ |
| Cho chữ ký nhận hai kiện đóng cả vận đơn ba kiện là giao đủ | Kế thừa kết quả cấp vận đơn xuống mọi kiện; làm mất nghĩa vụ với kiện chưa trao | Gắn POD với đúng tập `H`, xác minh quyền tách giao, lưu `U` cùng lý do và bên giữ; chỉ giao đủ khi `H = E` |
| Ghi kiện rách là “chưa giao” dù người nhận đã nhận hợp lệ | Gộp tình trạng vỏ với kết quả trao; hệ thống tưởng kiện còn trên xe | Lưu riêng `đã trao`, `rách vỏ` và `người nhận giữ`; giữ bằng chứng/ngoại lệ, không đổi vỏ thành nguyên vẹn |
| Dùng bản đến máy chủ sau cùng để ghi đè mọi trạng thái | Tin cũ đến muộn có thể hạ kết quả đã xác thực; lịch sử và trách nhiệm giữ kiện bị sai | Phân loại sự kiện, xem phiên bản và quan hệ nghiệp vụ; lưu lượt quét cũ nhưng không đảo kết quả trao chỉ vì nó đến sau |
| Hiện “xác thực thành công” ngay khi thiết bị lưu ngoại tuyến | Nhầm lưu tại máy với máy chủ đã kiểm tra; nhân viên tưởng POD đủ trong khi còn lỗi tải lên | Hiện “đã ghi tại thiết bị, chờ xác thực”, lưu bền bằng chứng và gửi lại cùng mã sự kiện; đưa xung đột vào xử lý, không yêu cầu trao lần nữa |
| Sửa số phải thu thành số thực thu để hết báo lệch | Xóa nghĩa vụ tiền gốc và che thiếu/thừa thu; không thể đối soát trách nhiệm | Giữ phiên bản phương án được duyệt, số thực thu và chênh lệch riêng: phải thu 600.000, thu 590.000 → thiếu 10.000 đồng; điều chỉnh chỉ qua phê duyệt có dấu vết |

## Bài thực hành

Các bài độc lập, không cộng dồn dữ kiện. Mọi mã và chính sách dưới đây là giả định học tập; không cần dữ liệu cá nhân thật.

### Bài 1. Đối chiếu mã trước khi trao

Vận đơn `VD-550` có hai kiện dự kiến `K-550-A`, `K-550-B`. Không cho phép giao một phần và không có COD. Tại cửa, nhân viên quét `K-550-A` hai lần và quét `K-551-B`, là kiện thuộc vận đơn khác. Người nhận đồng ý ký nhận “hai kiện”. Chưa có kiện nào được trao thực tế.

**Yêu cầu đầu ra:** Lập `E`, `O`, tập thiếu và tập ngoài kế hoạch; kết luận có được trao không. Ghi cách xử lý đề nghị “cứ giao trước rồi sửa mã sau” và kết quả lần giao/bên giữ hàng nếu chưa tìm được kiện đúng khi kết thúc.

### Bài 2. Sự kiện trùng và đến muộn sau khi đã giao đủ

Lần giao `LG-601-01` của `VD-601` có `E = {K-601-A, K-601-B}`, không COD. Người nhận được xác minh, hai kiện đúng mã, vỏ bình thường và được trao; `POD-601` xác nhận đúng hai kiện, chỉ kiểm bên ngoài. Máy chủ đã xác thực giao đủ từ sự kiện `EV-601-H`. Sau đó, nó nhận lại chính `EV-601-H` và nhận lần đầu `EV-601-ARR` báo đến điểm giao, vốn xảy ra trước khi đối chiếu. Không có thay đổi danh sách hay xung đột giữ hàng.

**Yêu cầu đầu ra:** Lập bảng xử lý hai bản tin đến sau, ghi kết quả cuối, số kiện đã trao, số POD nhận hàng duy nhất và lý do không suy ra hàng bên trong đã được kiểm. Nêu dữ liệu nào giữ lại để kiểm tra sự kiện đến muộn.

### Bài 3. Giao một phần ngoại tuyến và thiếu COD

`VD-702`, `LG-702-01` dùng danh sách phiên bản 5 với ba kiện `K-702-A`, `K-702-B`, `K-702-C`. Phân bổ COD đã được duyệt lần lượt là 240.000, 160.000 và 200.000 đồng; không có phí chung. Cho phép tách theo kiện. Trước khi mất mạng, điều phối đã duyệt `COD-702-V2` thu 400.000 đồng cho A và B; C rách vỏ bị từ chối. Chính sách cho phép thao tác ngoại tuyến với dữ liệu đã chốt còn hiệu lực nhưng chỉ xác thực kết quả giao một phần khi tiền khớp hoặc ngoại lệ tiền đã được duyệt.

Nhân viên thực tế trao A và B, lưu bền `POD-702` cho đúng hai mã, ghi sự kiện `EV-702-H` và thực thu 390.000 đồng; C vẫn do nhân viên giữ. Khi có mạng, cùng sự kiện được gửi hai lần. Máy chủ xác nhận danh sách và POD còn hợp lệ; chưa có phê duyệt cho lệch tiền.

**Yêu cầu đầu ra:** Xác định `H`, `U`, phải thu, thực thu và chênh lệch có dấu; ghi riêng sự thật giao, trạng thái xác thực và trạng thái tiền. Nêu cách xử lý gửi lại, kiện C và hành động không được làm để “khớp số”.

### Bài 4. Thiết kế kiểm soát nhóm kiện và nhãn trùng vật lý

`VD-803`, `LG-803-01` có danh sách `E = {K-803-A, K-803-B, K-803-C}`. A và B là nhóm bắt buộc nhận nguyên bộ; C độc lập. Cho phép giao một phần theo nhóm hợp lệ, không COD, chỉ kiểm bên ngoài. Tại cửa có A, C và **hai vật thể khác nhau cùng dán mã B**; chưa thể xác định vật thể nào là B đúng. Không được tự đổi nhãn hoặc tự sửa liên kết vận đơn. Người nhận đã được xác minh và đồng ý chỉ nhận C nếu nhóm A/B chưa đủ điều kiện. Chưa trao kiện nào, nhân viên đang giữ tất cả vật thể.

**Yêu cầu đầu ra:** Viết ít nhất năm tiêu chí Given–When–Then để kiểm thử chặn nhãn trùng, giữ quy tắc nhóm, giao C hợp lệ, giới hạn POD và giữ trách nhiệm với phần chưa trao. Đề xuất hồ sơ kết quả sau khi trao C, bao gồm cách theo dõi hai vật thể trùng nhãn mà không tăng số kiện dự kiến hoặc coi việc loại trùng dữ liệu đã giải quyết sai lệch vật lý.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** `E = {K-550-A, K-550-B}`; tập mã quan sát `O = {K-550-A, K-551-B}`, trong đó mã ngoài kế hoạch phải bị loại khỏi tập hợp lệ được phép trao. Thiếu `K-550-B`, ngoài kế hoạch có `K-551-B`; quét A hai lần không làm tăng số mã duy nhất. Chưa được trao vì thiếu kiện đúng và không cho phép tách. Lưu sai lệch, đề nghị nhận sai nếu cần cho xử lý ngoại lệ và quyết định không giao sai kiện; không đổi nhãn hoặc sửa liên kết tùy ý. Nếu kết thúc chưa giải quyết, ghi không giao, `H` rỗng và `U = E`; ghi bên thực tế đang giữ từng kiện. Không được tự kết luận kiện B đang ở đâu khi chưa xác minh. Kiện `K-551-B` do nhân viên giữ được quản lý ở ngoại lệ của vận đơn liên quan, không gộp vào nghĩa vụ giao của `VD-550`. Chữ ký không thay thế đúng mã và quyền giao.

2. **Bài 2:** Xử lý hai bản tin đến sau như sau:

   | Bản tin | Xử lý | Tác động lên kết quả đã xác thực |
   |---|---|---|
   | Gửi lại `EV-601-H` | Trả kết quả đã có | Không tạo xác nhận, POD hoặc lần trao mới |
   | `EV-601-ARR` đến muộn | Lưu sự kiện vào lịch sử | Không hạ trạng thái, vì đến điểm giao không phủ định việc trao đã được xác thực |

   Cuối cùng vẫn giao đủ hai kiện, một POD nhận hàng duy nhất; không có khoản COD. Giữ mã/loại sự kiện, lần giao, phiên bản danh sách, thời gian thiết bị và thời gian máy chủ nhận để truy vết; không dựa riêng đồng hồ thiết bị để ghi đè. POD chỉ cho phép kết luận đúng tập kiện đã nhận và phạm vi bên ngoài, không chứng minh đã đồng kiểm hàng bên trong.

3. **Bài 3:** `H = {K-702-A, K-702-B}`, `U = {K-702-C}`. Phải thu theo V2 là 400.000 đồng, thực thu 390.000 đồng; nếu quy ước `chênh lệch = thực thu - phải thu` thì bằng −10.000 đồng, tức thiếu 10.000 đồng. Lưu sự thật hiện trường là đã giao hai kiện, kết quả báo cáo giao một phần; trạng thái xác thực còn chờ xử lý ngoại lệ tiền theo chính sách đề bài, không giả vờ các kiện vẫn trên xe. Bản gửi lại dùng cùng mã chỉ có một tác động; không tạo thêm thu hộ hoặc POD. C chưa trao, rách vỏ, nhân viên còn giữ, chưa nhập hoàn kho nếu chưa có bàn giao nhận lại. Giữ nguyên phương án phải thu và mở chênh lệch; không sửa số phải thu còn 390.000, không đảo POD thành chưa giao và không thu/giao lại chỉ để làm màn hình hết chờ.

4. **Bài 4:** Một bộ tiêu chí phù hợp gồm:
   - **Cho trước** hai vật thể mang mã B chưa xác định nguồn gốc, **khi** quét cả hai, **thì** báo nghi nhãn trùng, không tính thành hai kiện B hợp lệ và chặn xác nhận trao B.
   - **Cho trước** A/B phải nguyên bộ và B chưa hợp lệ, **khi** yêu cầu chỉ giao A, **thì** chặn tách nhóm; sự đồng ý của người nhận không tự thay quy tắc nhóm.
   - **Cho trước** C độc lập, đúng mã và được phép giao riêng, **khi** C được trao thực tế và có xác nhận hợp lệ, **thì** ghi giao một phần với `H = {K-803-C}`.
   - **Cho trước** chỉ C đã trao và chỉ kiểm bên ngoài, **khi** tạo POD, **thì** chỉ nêu C cùng phạm vi bên ngoài, không ký nhận thay A/B hoặc xác nhận nội dung hàng chưa kiểm.
   - **Cho trước** A và các vật thể mang nhãn B vẫn do nhân viên giữ, **khi** chốt kết quả, **thì** `U = {K-803-A, K-803-B}` có lý do/bên giữ, đồng thời hồ sơ ngoại lệ theo dõi riêng cả hai vật thể B.
   - **Cho trước** chưa có kiểm tra định danh có thẩm quyền, **khi** phát hiện vật thể dư, **thì** không tự thêm mã kiện dự kiến hoặc tự đổi nhãn để đóng ngoại lệ.

   Hồ sơ đầu ra: lần giao giao một phần sau xác thực POD của C; C do người nhận giữ, A do nhân viên giữ, B chưa đủ điều kiện trao. Hai vật thể cùng nhãn B được phân biệt bằng tham chiếu hồ sơ ngoại lệ/đánh dấu tạm theo quy trình, không phải mã kiện giao hợp lệ mới; giữ dấu vết ai đang giữ từng vật thể và quyết định kiểm tra tiếp. Chỉ chụp phần nhãn và dấu hiệu cần thiết, tránh người hoặc nhãn của đơn khác. Cách này bảo toàn ba nghĩa vụ theo danh sách và không giấu vật thể dư khi khử trùng dữ liệu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao kiện có trong tập quan sát chưa chắc thuộc tập đã trao?
2. Nhãn đúng và vỏ nguyên vẹn cho phép kết luận gì về hàng bên trong nếu không được mở kiện?
3. Một kiện rách vỏ nhưng người nhận nhận hợp lệ cần được biểu diễn thế nào để không mất trách nhiệm giữ hàng?
4. Vì sao kết quả một lần giao không thể luôn dùng làm kết quả lũy kế của vận đơn?
5. Tại sao không được dùng riêng thứ tự máy chủ nhận tin hoặc thời gian thiết bị để chọn bản ghi thắng khi có xung đột?
6. POD hợp lệ có chứng minh tiền COD đã thu đủ và đã nộp về doanh nghiệp không? Cần đối chiếu gì thêm?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Quét chỉ ghi nhận quan sát; kiện có thể bị từ chối, chưa được phép trao hoặc chưa thực sự rời bên giao. Chỉ đưa vào tập đã trao khi có việc chuyển giao thực tế và xác nhận đúng phạm vi.
2. Có thể xác nhận đúng định danh cấp kiện và tình trạng bên ngoài trong phạm vi quan sát. Không thể khẳng định đúng biến thể, số lượng hoặc chất lượng bên trong vì chưa có bằng chứng đồng kiểm.
3. Lưu ba chiều riêng: đã trao, rách vỏ và người nhận giữ; kèm phạm vi chấp thuận/bằng chứng cần thiết. Nếu dùng trạng thái “hỏng nên chưa giao”, hệ thống sẽ gán sai bên giữ và có thể tạo yêu cầu giao lại.
4. Một vận đơn có thể đã giao các kiện khác ở lần trước. Cần tổng hợp kết quả hợp lệ theo từng kiện và nghĩa vụ còn lại, tránh giao lại kiện đã nhận hoặc coi mọi lần giao một phần là vận đơn chưa giao được kiện nào.
5. Máy chủ có thể nhận bản cũ sau do mất mạng, còn đồng hồ thiết bị có thể sai. Phải xét loại sự kiện, phiên bản, quan hệ trước/sau nghiệp vụ và bằng chứng; khi chưa giải được xung đột thì đưa ra xác minh thay vì tự ghi đè.
6. Không. POD chứng minh phạm vi trao được xác nhận, không thay chứng từ thu/nộp tiền. Đối chiếu phương án COD được duyệt cho tập đã trao với số thực thu, sau đó đối chiếu giao dịch và bảng kê bàn giao/đối soát tiền; hai nghĩa vụ thu đủ và nộp đủ cần bằng chứng riêng.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng vận đơn, lần giao và phiên bản danh sách có hiệu lực; không sửa kỳ vọng để xóa kiện thiếu.
- [ ] So tập mã duy nhất để chỉ ra thiếu/dư; có kiểm thử quét lặp và hai vật thể trùng nhãn, không dùng số lượt quét thay số kiện.
- [ ] Ghi rõ kiểm bên ngoài hay đồng kiểm; chỉ xác nhận hàng bên trong theo phạm vi thực sự được phép và đã thực hiện.
- [ ] Khi kết thúc lần giao, `H` và `U` không giao nhau, hợp lại bằng `E`; mã ngoài kế hoạch có hồ sơ xử lý riêng.
- [ ] Xác minh quyền nhận và quyền giao một phần, bao gồm nhóm kiện bắt buộc nguyên bộ, trước khi cho xác thực kết quả.
- [ ] POD liên kết đúng lần giao và tập đã trao; không ký nhận thay kiện chưa giao, không dùng ảnh tệp lỗi làm bằng chứng đã đủ.
- [ ] Mỗi kiện chưa trao có lý do và bên giữ đã xác minh hoặc cờ cần xác minh; chỉ ghi nhập hoàn khi có bằng chứng bàn giao nhận lại.
- [ ] Kiện bất thường được ghi riêng tình trạng, kết quả trao và bên giữ; nhận kiện móp/rách không xóa ngoại lệ chất lượng.
- [ ] Gửi lại cùng sự kiện không tăng lần trao, POD hoặc khoản COD; sự kiện cũ đến muộn không tự hạ trạng thái đã xác thực.
- [ ] Ngoại tuyến hiển thị đúng “chờ xác thực”, lưu bền dữ liệu; khi đồng bộ kiểm tra xung đột và không bắt trao lại hàng đã trao thực tế.
- [ ] COD đối chiếu đúng phiên bản cho tập được nhận; lưu phải thu, thực thu, chênh lệch và trạng thái nộp/đối soát riêng, không tự sửa cho khớp.
- [ ] Bằng chứng chỉ chứa thông tin cần thiết, có quyền xem và thời hạn lưu theo chính sách; không mặc định chụp mặt, giấy tờ hay đơn khác.

## Ghi nhớ

Xác nhận đúng phải trả lời được: **đúng tập kiện nào, được kiểm đến mức nào, tình trạng ra sao, ai thực sự nhận, bằng chứng thuộc lần giao nào và các kiện còn lại do ai giữ**. Nhật ký quét hỗ trợ đối chiếu; POD xác nhận việc trao; bảng kê COD kiểm tra nghĩa vụ tiền. Chỉ khi phạm vi của ba nguồn khớp nhau mới có thể kết luận giao đủ hoặc giao một phần mà không che mất sai hàng, thiếu kiện hay lệch tiền.

## Tài liệu tham khảo

Các nguồn chuẩn dưới đây hỗ trợ định danh và diễn giải sự kiện; không tự đặt ra chính sách giao một phần, thu COD hay yêu cầu ảnh cho doanh nghiệp. Liên kết tới cổng tiêu chuẩn chính thức để tra đúng tên tài liệu và phiên bản áp dụng.

1. [GS1 General Specifications – cổng tiêu chuẩn GS1](https://www.gs1.org/standards): Tra quy tắc khóa định danh, SSCC và mã vạch cho đơn vị logistics; giúp phân biệt mã đơn vị logistics với mã hàng và không suy ra nội dung đã kiểm chỉ từ một mã quét.
2. [GS1 EPCIS Standard, phiên bản 2.0 – cổng tham chiếu GS1](https://ref.gs1.org/standards/): Tra mô hình sự kiện quan sát, đối tượng liên quan, thời gian sự kiện và thời gian ghi nhận; dùng khi thiết kế dấu vết bàn giao và phân tích bản tin đến muộn.
3. [GS1 Core Business Vocabulary (CBV), phiên bản 2.0 – cổng tham chiếu GS1](https://ref.gs1.org/standards/): Tra ngữ nghĩa bước nghiệp vụ và tình trạng trong sự kiện chuỗi cung ứng; hỗ trợ quy ước nhất quán giữa quan sát, giao/nhận và tình trạng, không đồng nhất mọi mã quét với bằng chứng đã trao.
