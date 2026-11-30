# Tuần tự hóa, phiên bản định dạng và khôi phục cấu trúc từ dữ liệu lưu

Một cấu trúc dữ liệu trong bộ nhớ chỉ tồn tại khi tiến trình còn chạy. Muốn dùng lại sau khi tắt chương trình, chuyển máy hoặc khôi phục sau sự cố, ta phải **tuần tự hóa** (*serialization*) trạng thái thành một định dạng có thể lưu trữ, rồi **giải tuần tự hóa** (*deserialization*) để dựng lại cấu trúc trong bộ nhớ.

Một file lưu không nên phụ thuộc vào địa chỉ con trỏ, bố cục object riêng của một tiến trình hay thứ tự cấp phát bộ nhớ. Nó cần một hợp đồng rõ ràng: dữ liệu nào được lưu, cách biểu diễn khóa và tham chiếu, phiên bản schema, cách kiểm tra lỗi và cách phục hồi khi file bị ghi dở. Khi định dạng thay đổi theo thời gian, chương trình còn cần chiến lược tương thích và migration.

Bài này dùng cây tìm kiếm nhị phân (BST) làm ví dụ. Ta sẽ chuyển cây thành các bản ghi node có ID, lưu root ID và các ID con, bọc payload trong envelope có magic, version và checksum, sau đó xác thực rồi dựng lại node theo hai lượt. Cùng nguyên tắc đó áp dụng cho đồ thị, cây B-tree, heap, hash table và các cấu trúc ngoài bộ nhớ khác.

Đây là chủ đề thuộc chương **Dữ liệu ngoài bộ nhớ** của học phần cấu trúc dữ liệu. Mục tiêu không chỉ là ghi được một file, mà là bảo đảm file có thể được nhận diện, kiểm tra, nâng cấp và khôi phục thành một cấu trúc thỏa các bất biến của nó.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt trạng thái logic của cấu trúc dữ liệu với bố cục vật lý trong RAM.
- Giải thích serialization, deserialization, snapshot và schema.
- Thiết kế envelope có magic, version, payload và checksum.
- Biểu diễn liên kết giữa node bằng ID ổn định thay cho con trỏ.
- Xây dựng quy trình khôi phục theo hai lượt: tạo node rồi nối tham chiếu.
- Kiểm tra kiểu dữ liệu, ID trùng, tham chiếu thiếu, chu trình và bất biến BST.
- Thiết kế migration có phiên bản nguồn và đích rõ ràng.
- Phân biệt checksum phát hiện hỏng dữ liệu với chữ ký/xác thực nguồn.
- Ghi snapshot theo cách giảm nguy cơ để lại file dở khi tiến trình gặp sự cố.
- Kết hợp snapshot với write-ahead log khi dữ liệu lớn hoặc cập nhật liên tục.
- Phân tích thời gian, bộ nhớ và các lỗi thường gặp khi lưu/khôi phục.

## 1. Vì sao phải tuần tự hóa cấu trúc dữ liệu?

Giả sử một chương trình quản lý hàng triệu khóa trong cây tìm kiếm nhị phân. Khi tiến trình kết thúc, toàn bộ node và con trỏ trong heap của tiến trình không còn ý nghĩa. Nếu muốn khởi động lại nhanh, ta cần lưu trạng thái cây xuống đĩa.

Một snapshot có thể dùng cho nhiều mục đích:

- Khởi động lại ứng dụng mà không phải dựng dữ liệu từ đầu.
- Sao lưu trước khi nâng cấp phần mềm.
- Chuyển dữ liệu sang máy hoặc tiến trình khác.
- Tạo điểm khôi phục trước một thao tác nguy hiểm.
- Chia sẻ dữ liệu giữa các chương trình viết bằng ngôn ngữ khác nhau.
- Phục vụ kiểm toán hoặc truy vấn lịch sử.

### Serialization và deserialization

- **Serialization:** chuyển cấu trúc trong bộ nhớ thành chuỗi byte theo một định dạng đã quy định.
- **Deserialization:** đọc chuỗi byte, kiểm tra định dạng và tạo lại cấu trúc trong bộ nhớ.
- **Snapshot:** bản ghi trạng thái tại một thời điểm logic.
- **Schema:** mô tả trường dữ liệu, kiểu, ý nghĩa và quy tắc hợp lệ của payload.
- **Migration:** chuyển payload từ schema phiên bản cũ sang schema mới.

Serialization đúng phải giữ được ý nghĩa dữ liệu và các bất biến cần thiết. Ví dụ, một BST sau khi khôi phục vẫn phải có mọi khóa ở cây con trái nhỏ hơn khóa node, và mọi khóa ở cây con phải lớn hơn khóa node.

## 2. Lưu trạng thái logic, không lưu địa chỉ bộ nhớ

Một node trong RAM có thể chứa:

- Giá trị khóa.
- Con trỏ đến node trái.
- Con trỏ đến node phải.
- Bộ đếm, màu, metadata hoặc con trỏ cha.

Địa chỉ con trỏ chỉ có ý nghĩa trong không gian địa chỉ của tiến trình hiện tại. Ghi trực tiếp địa chỉ đó ra file rồi đọc lại ở tiến trình khác sẽ tạo ra tham chiếu không hợp lệ.

Thay vào đó, gán mỗi node một **ID** trong phạm vi snapshot:

~~~text
Trong RAM                         Trong file

node A @ 0x7ff...                 id=10, key=8, left=11, right=12
   /       \                      id=11, key=3, left=null, right=null
node B   node C                   id=12, key=14, left=null, right=null

Con trỏ là địa chỉ                 Liên kết là ID ổn định
~~~

ID có thể là số nguyên liên tiếp, UUID hoặc page ID tùy định dạng. Với snapshot BST nhỏ, số nguyên liên tiếp đủ đơn giản.

Điểm quan trọng: ID là tên của node trong file, không phải địa chỉ RAM. Khi khôi phục, chương trình tạo object mới và lập bảng ánh xạ ID sang node; sau đó mới nối các trường left và right.

### Logical format và physical format

Có hai mức thiết kế:

- **Định dạng logic:** lưu khóa, giá trị, quan hệ cha/con, thứ tự, cấu hình và metadata cần để tái tạo cấu trúc.
- **Định dạng vật lý:** quyết định byte layout, page size, offset, alignment, endian, checksum theo page và cách index được lưu trên đĩa.

JSON phù hợp để học schema, migration và kiểm tra dữ liệu. Cấu trúc ngoài bộ nhớ lớn thường dùng binary page format để đọc/ghi từng block mà không cần nạp toàn bộ file.

Không nên nhầm một dump object nội bộ với một định dạng lưu trữ bền vững. Dump phụ thuộc implementation; format bền vững cần được thiết kế như một giao thức có hợp đồng.

## 3. Thiết kế schema và envelope của snapshot

Một file snapshot nên có lớp bao ngoài (*envelope*) để người đọc biết file thuộc định dạng nào và payload được diễn giải ra sao.

Một envelope tối thiểu có thể gồm:

| Trường | Vai trò |
|---|---|
| magic | Nhận diện loại file |
| version | Phiên bản schema |
| payload | Dữ liệu cấu trúc |
| checksum | Phát hiện payload/envelope bị thay đổi ngoài dự kiến |

Ví dụ payload cho BST:

~~~json
{
  "root": 10,
  "nodes": [
    {"id": 10, "key": 8, "left": 11, "right": 12},
    {"id": 11, "key": 3, "left": null, "right": null},
    {"id": 12, "key": 14, "left": null, "right": null}
  ]
}
~~~

Trong ví dụ:

- root là ID của node gốc.
- Mỗi record có ID duy nhất.
- left và right là ID node con hoặc null.
- key là khóa số nguyên.
- Mọi ID tham chiếu phải tồn tại trong danh sách nodes.

Envelope phiên bản 2 có thể trông như sau:

~~~json
{
  "magic": "CDS-SNAPSHOT",
  "version": 2,
  "payload": {
    "root": 10,
    "count": 3,
    "nodes": [
      {"id": 10, "key": 8, "left": 11, "right": 12},
      {"id": 11, "key": 3, "left": null, "right": null},
      {"id": 12, "key": 14, "left": null, "right": null}
    ]
  },
  "sha256": "..."
}
~~~

Trường count là metadata có thể kiểm tra lại bằng số record. Nó hữu ích để phát hiện file bị cắt cụt hoặc schema bị tạo sai. Nếu metadata được lặp lại trong file, phải quy định trường nào là nguồn chuẩn và cách xác thực chúng khớp nhau.

### Quy tắc schema cần viết rõ

- Tên và kiểu của từng trường.
- Trường bắt buộc và trường tùy chọn.
- Ý nghĩa của null.
- Miền giá trị hợp lệ, ví dụ khóa phải là số nguyên.
- Quy tắc ID duy nhất và tham chiếu hợp lệ.
- Có cho phép trường mở rộng không biết trước hay không.
- Cách xử lý trường thiếu khi đọc phiên bản cũ.
- Giới hạn kích thước file, số node, độ dài chuỗi và độ sâu.

Schema không chỉ là danh sách tên trường. Nó còn là tập các điều kiện khiến một payload được coi là hợp lệ.

## 4. Thứ tự record và liên kết tham chiếu

Một cấu trúc có liên kết không nhất thiết phải lưu node theo thứ tự duyệt cụ thể. Nếu mỗi liên kết dùng ID, record có thể xuất hiện trước hoặc sau record được tham chiếu. Bộ giải mã chỉ cần đọc toàn bộ record, tạo bảng ID, rồi nối liên kết.

### Khôi phục hai lượt

**Lượt 1 — tạo node:**

- Đọc từng record.
- Kiểm tra ID không trùng.
- Tạo node chứa dữ liệu cơ bản.
- Lưu vào bảng ánh xạ ID sang node.

**Lượt 2 — nối liên kết:**

- Với mỗi record, tra ID con trong bảng ánh xạ.
- Gán node trái/phải tương ứng.
- Nếu ID tham chiếu không tồn tại, từ chối snapshot.

~~~text
File records
     |
     v
Lượt 1: tạo node và bảng ID
     |
     +--> 10 -> Node(key=8)
     +--> 11 -> Node(key=3)
     +--> 12 -> Node(key=14)
     |
     v
Lượt 2: nối tham chiếu
     |
     +--> node 10.left  = node 11
     +--> node 10.right = node 12
     |
     v
Root = node 10
~~~

Cách này xử lý được cả trường hợp node con được ghi trước node cha. Nó cũng là nền tảng để lưu đồ thị có chu trình: các cạnh được nối sau khi mọi đỉnh đã tồn tại. Tuy nhiên, khi cấu trúc đích là cây, ta vẫn phải xác minh không có chu trình hoặc node có nhiều cha.

### ID không nên phụ thuộc thứ tự cấp phát RAM

Không ghi id(node) của Python, địa chỉ pointer C/C++ hoặc hash code object làm ID bền vững. Các giá trị này có thể thay đổi sau lần chạy khác. ID snapshot cần được tạo và quản lý rõ ràng trong quá trình serialization.

## 5. Kiểm tra tính toàn vẹn bằng checksum

File có thể bị hỏng do ghi dở, lỗi ổ đĩa, truyền dữ liệu hoặc thao tác ngoài ý muốn. Checksum giúp phát hiện phần byte không còn khớp với nội dung đã ghi.

Một quy trình đơn giản:

1. Chuyển phần envelope cần bảo vệ thành byte theo quy tắc canonical.
2. Tính SHA-256 trên các byte đó.
3. Ghi digest vào trường sha256.
4. Khi đọc, tái tạo đúng byte canonical và tính lại digest.
5. So sánh digest trước khi tin payload.

**Canonical encoding** nghĩa là cùng một dữ liệu logic phải tạo ra cùng chuỗi byte. Với JSON, có thể cố định UTF-8, thứ tự key, dấu phân cách và cách biểu diễn số. Ví dụ code bên dưới băm bản JSON canonical sau khi parse; thay đổi khoảng trắng hoặc thứ tự field nhưng giữ nguyên dữ liệu logic sẽ không làm digest đổi. Nếu muốn phát hiện mọi thay đổi byte thô, hãy băm chính byte file theo một quy tắc framing cố định thay vì parse rồi canonicalize.

Checksum không sửa được file hỏng. Nó chỉ cho biết dữ liệu không vượt qua kiểm tra. Cách phục hồi thường là tải bản sao lưu khác hoặc replay log từ một snapshot hợp lệ.

### Checksum không phải xác thực nguồn

SHA-256 không cần khóa để phát hiện lỗi ngẫu nhiên hoặc thay đổi nội dung canonical, nhưng người có thể sửa file cũng có thể tính lại SHA-256. Nếu cần xác thực nguồn dữ liệu hoặc chống sửa có chủ ý, dùng HMAC với khóa bí mật hoặc chữ ký số. Không dùng checksum đơn thuần như cơ chế chống giả mạo.

## 6. Phiên bản định dạng và tương thích

Schema thay đổi theo thời gian. Ví dụ:

- Version 1 lưu root và nodes.
- Version 2 thêm count để kiểm tra số node.
- Version 3 có thể thêm metadata so sánh khóa hoặc checksum theo từng page.

Không nên giả định file cũ tự tương thích với code mới. Reader cần biết chính xác version và chọn bộ giải mã tương ứng.

### Ba chính sách tương thích

- **Backward compatibility:** chương trình mới đọc được file cũ.
- **Forward compatibility:** chương trình cũ bỏ qua được phần mở rộng của file mới, nếu schema được thiết kế cho phép.
- **Breaking change:** thay đổi làm reader cũ không thể diễn giải an toàn; cần version mới và có thể cần migration.

Với cấu trúc dữ liệu, việc bỏ qua trường lạ chỉ an toàn khi trường đó thực sự là metadata tùy chọn. Nếu trường mới thay đổi ý nghĩa của liên kết, thứ tự hoặc cách so sánh khóa, reader cũ không được phép bỏ qua.

### Migration rõ ràng

Một migration có dạng:

\[
migrate_{1\rightarrow2}(payload_1)=payload_2.
\]

Ví dụ version 1 chưa có count; migration có thể tính count = số record trong nodes và tạo payload version 2. Không nên đoán version từ việc trường count có xuất hiện hay không, vì file lỗi hoặc file của một schema khác cũng có thể có hình dạng tương tự.

Reader nên:

1. Kiểm tra magic.
2. Đọc version.
3. Xác thực checksum theo đúng quy tắc của version đó.
4. Giải mã schema tương ứng.
5. Chạy chuỗi migration đã khai báo để đưa về schema nội bộ hiện tại.
6. Xác thực bất biến của cấu trúc sau migration.

Không ghi ngược file cũ thành version mới chỉ vì đã đọc được. Nâng cấp file trên đĩa là một thao tác riêng; nên tạo file mới an toàn và chỉ thay thế sau khi bản mới đã được xác minh.

## 7. Khôi phục phải xác thực cấu trúc, không chỉ parse được JSON

Một payload parse thành công chưa chắc biểu diễn một BST hợp lệ. Ví dụ:

- Hai record có cùng ID.
- Root trỏ đến ID không tồn tại.
- Node cha trỏ đến một node con không có trong file.
- Hai node cha cùng trỏ đến một node con.
- Có chu trình.
- Có node không thể đi tới từ root.
- Khóa ở cây con trái lớn hơn hoặc bằng khóa cha.
- Khóa ở cây con phải nhỏ hơn hoặc bằng khóa cha.
- Trường key là chuỗi "8" thay vì số nguyên 8.

Với BST không chứa khóa trùng, mọi khóa trong cây con trái phải nhỏ hơn khóa node; mọi khóa trong cây con phải phải lớn hơn khóa node. Kiểm tra chỉ với node cha trực tiếp là chưa đủ: cần truyền giới hạn min/max xuống toàn bộ cây.

### Các lớp xác thực

| Lớp | Ví dụ kiểm tra |
|---|---|
| Cú pháp | JSON hợp lệ, UTF-8 hợp lệ |
| Envelope | magic đúng, version được hỗ trợ, checksum đúng |
| Schema | trường bắt buộc có mặt, đúng kiểu |
| Tham chiếu | ID duy nhất, mọi ID con tồn tại |
| Topology | không chu trình, không node có nhiều cha, mọi node reachable |
| Invariant | BST ordering, số node, metadata nhất quán |
| Tài nguyên | số node, file size, độ sâu nằm trong giới hạn |

Giới hạn tài nguyên rất quan trọng khi đọc file không đáng tin cậy. Một file JSON hợp lệ vẫn có thể chứa hàng tỷ record hoặc cấu trúc lồng quá sâu khiến tiến trình hết bộ nhớ hay tràn stack.

## 8. Tách parse, validate và construct

Một bộ khôi phục đáng tin cậy nên tách thành các giai đoạn:

1. **Read bytes:** đọc file trong giới hạn kích thước cho phép.
2. **Parse envelope:** phân tích cú pháp mà chưa tạo cấu trúc ứng dụng.
3. **Verify integrity:** kiểm tra checksum trên đúng byte canonical.
4. **Decode schema:** kiểm tra field và version.
5. **Migrate:** chuyển payload về schema hiện tại nếu cần.
6. **Validate references/invariants:** xác minh cấu trúc logic.
7. **Construct:** tạo object và nối tham chiếu.
8. **Publish root:** chỉ công bố root sau khi mọi bước thành công.

Nếu tạo object và công bố dần trong lúc đọc, lỗi giữa chừng có thể để lại cấu trúc nửa hoàn chỉnh mà code khác vô tình sử dụng. Hãy dựng vào vùng tạm, kiểm tra xong mới đưa root vào trạng thái hoạt động.

### Vì sao cần kiểm tra trước khi nối?

Giả sử một record tham chiếu đến ID 999 nhưng file không có node 999. Nếu nối tham chiếu ngay trong lúc parse và bỏ qua lỗi, cây sẽ chứa nhánh bị mất. Nếu xác thực toàn bộ ID trước, loader có thể từ chối snapshot trước khi công bố bất kỳ cấu trúc nào.

## 9. Ghi snapshot an toàn khi tiến trình gặp sự cố

Nếu ghi đè trực tiếp file snapshot hiện tại, tiến trình có thể bị dừng giữa chừng. Khi đó file cũ đã mất một phần, file mới chưa hoàn chỉnh và không có bản hợp lệ để khởi động.

Một mẫu phổ biến là **write temp + atomic replace**:

1. Tạo file tạm trong cùng thư mục với file đích.
2. Ghi toàn bộ byte snapshot vào file tạm.
3. Flush buffer của ứng dụng.
4. Gọi fsync trên file để yêu cầu hệ điều hành đẩy dữ liệu xuống thiết bị lưu trữ.
5. Đóng file.
6. Đổi tên/thay thế file đích bằng file tạm bằng thao tác atomic rename/replace được filesystem hỗ trợ.
7. Trên hệ POSIX, nếu cần bảo đảm độ bền của thao tác đổi tên sau mất điện, còn phải fsync thư mục chứa file.

Đặt file tạm cùng filesystem với file đích để thao tác rename có cơ hội giữ tính atomic. Chi tiết độ bền phụ thuộc filesystem, hệ điều hành và thiết bị; atomic visibility không đồng nghĩa mọi byte chắc chắn đã bền vững sau mất điện.

### Hai file snapshot

Có thể giữ snapshot.current và snapshot.previous. Chỉ xóa bản cũ sau khi bản mới đã được ghi, xác minh và thay thế thành công. Với hệ thống quan trọng, cần có manifest hoặc quy tắc chọn generation mới nhất đã commit, thay vì chỉ dựa vào tên file.

## 10. Snapshot kết hợp write-ahead log

Với cấu trúc thay đổi liên tục, ghi lại toàn bộ snapshot sau mỗi thao tác là quá tốn kém. Một giải pháp là:

- Snapshot lưu trạng thái tại sequence number s.
- Write-ahead log (WAL) lưu các thao tác sau s.
- Mỗi record log có sequence number, loại thao tác, payload và checksum.
- Khi khởi động, load snapshot rồi replay log có sequence number lớn hơn s.

Quy tắc WAL: log mô tả một cập nhật phải được ghi bền vững trước khi cập nhật đó được coi là đã commit. Nếu dữ liệu cấu trúc được ghi trước mà log chưa bền, sau sự cố có thể không biết thao tác nào đã được xác nhận.

### Quy trình phục hồi

~~~text
Snapshot tại sequence 100
          |
          v
Khôi phục cấu trúc từ snapshot
          |
          v
Đọc WAL theo sequence
          |
          +--> 101: insert(key=25)
          +--> 102: delete(key=8)
          +--> 103: update(key=14, value=...)
          |
          v
Replay các record hợp lệ sau 100
          |
          v
Trạng thái phục hồi tại sequence 103
~~~

Nếu WAL bị cắt ở giữa record cuối, chỉ replay các record đầy đủ, checksum hợp lệ và đúng thứ tự. Cần xác định rõ một record có được coi là commit khi nào; một số hệ thống dùng commit marker hoặc transaction record.

### Checkpoint

Sau khi replay log đủ dài, tạo snapshot mới tại sequence hiện tại. Khi snapshot mới đã được ghi và commit an toàn, có thể truncate hoặc xoay vòng các WAL cũ không còn cần thiết.

Checkpoint giúp giới hạn thời gian phục hồi. Nếu không, mỗi lần khởi động có thể phải replay log từ rất lâu.

## 11. Cài đặt minh họa: snapshot BST có version và checksum

Ví dụ dưới đây dùng JSON để dễ đọc. Định dạng:

- Version 1: payload gồm root và nodes.
- Version 2: payload gồm root, nodes và count.
- Writer luôn ghi version 2.
- Reader chấp nhận version 1 và 2; version 1 được migrate bằng cách bổ sung count.
- Checksum SHA-256 được tính trên canonical JSON của magic, version và payload.

~~~python
from __future__ import annotations

import hashlib
import hmac
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path


MAGIC = "CDS-SNAPSHOT"
CURRENT_VERSION = 2
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_NODES = 1_000_000


@dataclass
class Node:
    key: int
    left: "Node | None" = None
    right: "Node | None" = None


def canonical_bytes(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def tree_to_payload(root):
    if root is None:
        return {"root": None, "count": 0, "nodes": []}

    ids_by_object = {id(root): 0}
    records = []
    queue = [root]
    index = 0

    def get_id(node):
        if node is None:
            return None
        identity = id(node)
        if identity not in ids_by_object:
            ids_by_object[identity] = len(ids_by_object)
            queue.append(node)
            if len(queue) > MAX_NODES:
                raise ValueError("node limit exceeded")
        return ids_by_object[identity]

    while index < len(queue):
        node = queue[index]
        node_id = ids_by_object[id(node)]
        left_id = get_id(node.left)
        right_id = get_id(node.right)

        if not isinstance(node.key, int) or isinstance(node.key, bool):
            raise TypeError("BST keys must be integers")

        records.append({
            "id": node_id,
            "key": node.key,
            "left": left_id,
            "right": right_id,
        })
        index += 1

    return {"root": 0, "count": len(records), "nodes": records}


def make_envelope(payload, version=CURRENT_VERSION):
    body = {
        "magic": MAGIC,
        "version": version,
        "payload": payload,
    }
    digest = hashlib.sha256(canonical_bytes(body)).hexdigest()
    return {**body, "sha256": digest}


def serialize_tree(root):
    payload = tree_to_payload(root)
    return canonical_bytes(make_envelope(payload)) + b"\n"


def migrate_v1_to_v2(payload):
    if set(payload) != {"root", "nodes"}:
        raise ValueError("invalid version 1 payload")
    if not isinstance(payload["nodes"], list):
        raise ValueError("version 1 nodes must be a list")
    return {
        "root": payload["root"],
        "nodes": payload["nodes"],
        "count": len(payload["nodes"]),
    }


def decode_envelope(data):
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("snapshot exceeds size limit")

    envelope = json.loads(
        data.decode("utf-8"),
        object_pairs_hook=reject_duplicate_keys,
    )

    if not isinstance(envelope, dict):
        raise ValueError("envelope must be an object")
    if set(envelope) != {"magic", "version", "payload", "sha256"}:
        raise ValueError("invalid envelope fields")
    if envelope["magic"] != MAGIC:
        raise ValueError("unknown snapshot format")

    version = envelope["version"]
    if not isinstance(version, int) or isinstance(version, bool):
        raise ValueError("invalid format version")
    if version not in (1, 2):
        raise ValueError(f"unsupported format version: {version}")

    body = {
        "magic": envelope["magic"],
        "version": version,
        "payload": envelope["payload"],
    }
    expected = hashlib.sha256(canonical_bytes(body)).hexdigest()
    if not isinstance(envelope["sha256"], str):
        raise ValueError("invalid checksum field")
    if (
        len(envelope["sha256"]) != 64
        or any(ch not in "0123456789abcdef" for ch in envelope["sha256"])
    ):
        raise ValueError("checksum must be 64 lowercase hexadecimal characters")
    if not hmac.compare_digest(expected, envelope["sha256"]):
        raise ValueError("snapshot checksum mismatch")

    payload = envelope["payload"]
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")

    if version == 1:
        payload = migrate_v1_to_v2(payload)

    return payload


def restore_tree(payload):
    if set(payload) != {"root", "count", "nodes"}:
        raise ValueError("invalid version 2 payload")

    records = payload["nodes"]
    count = payload["count"]
    root_id = payload["root"]

    if not isinstance(records, list) or len(records) > MAX_NODES:
        raise ValueError("invalid node list or node limit exceeded")
    if not isinstance(count, int) or isinstance(count, bool):
        raise ValueError("invalid node count")
    if count != len(records):
        raise ValueError("node count mismatch")

    if not records:
        if root_id is not None or count != 0:
            raise ValueError("invalid empty tree")
        return None

    if not isinstance(root_id, int) or isinstance(root_id, bool):
        raise ValueError("invalid root ID")

    nodes = {}
    links = {}

    # Pass 1: validate records and create detached nodes.
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("node record must be an object")
        if set(record) != {"id", "key", "left", "right"}:
            raise ValueError("invalid node record fields")

        node_id = record["id"]
        key = record["key"]
        left_id = record["left"]
        right_id = record["right"]

        if not isinstance(node_id, int) or isinstance(node_id, bool):
            raise ValueError("invalid node ID")
        if node_id in nodes:
            raise ValueError("duplicate node ID")
        if not isinstance(key, int) or isinstance(key, bool):
            raise ValueError("BST key must be an integer")

        for child_id in (left_id, right_id):
            if child_id is not None and (
                not isinstance(child_id, int) or isinstance(child_id, bool)
            ):
                raise ValueError("child reference must be an integer or null")

        nodes[node_id] = Node(key)
        links[node_id] = (left_id, right_id)

    if root_id not in nodes:
        raise ValueError("root ID does not exist")

    # Validate all references and count parents before linking.
    parent_count = {node_id: 0 for node_id in nodes}
    for left_id, right_id in links.values():
        for child_id in (left_id, right_id):
            if child_id is not None:
                if child_id not in nodes:
                    raise ValueError("dangling child reference")
                parent_count[child_id] += 1
                if parent_count[child_id] > 1:
                    raise ValueError("node has more than one parent")

    if parent_count[root_id] != 0:
        raise ValueError("root must not have a parent")
    if any(
        parents != 1
        for node_id, parents in parent_count.items()
        if node_id != root_id
    ):
        raise ValueError("every non-root node must have one parent")

    # Validate topology and BST ordering before linking.
    visited = set()
    stack = [(root_id, None, None)]
    while stack:
        node_id, lower_bound, upper_bound = stack.pop()
        if node_id in visited:
            raise ValueError("cycle or shared child detected")
        visited.add(node_id)

        key = nodes[node_id].key
        if lower_bound is not None and key <= lower_bound:
            raise ValueError("BST lower-bound invariant violated")
        if upper_bound is not None and key >= upper_bound:
            raise ValueError("BST upper-bound invariant violated")

        left_id, right_id = links[node_id]
        if left_id is not None:
            stack.append((left_id, lower_bound, key))
        if right_id is not None:
            stack.append((right_id, key, upper_bound))

    if len(visited) != len(nodes):
        raise ValueError("snapshot contains unreachable nodes")

    # Pass 2: connect nodes after all references are valid.
    for node_id, (left_id, right_id) in links.items():
        nodes[node_id].left = nodes[left_id] if left_id is not None else None
        nodes[node_id].right = nodes[right_id] if right_id is not None else None

    return nodes[root_id]


def save_snapshot(path, root):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    data = serialize_tree(root)
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("snapshot exceeds size limit")

    fd, temporary_name = tempfile.mkstemp(
        prefix=target.name + ".",
        suffix=".tmp",
        dir=target.parent,
    )
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, target)
    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def load_snapshot(path):
    target = Path(path)
    if target.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("snapshot exceeds size limit")
    data = target.read_bytes()
    payload = decode_envelope(data)
    return restore_tree(payload)


# BST mẫu:
#        8
#       / \
#      3   14
root = Node(8, Node(3), Node(14))
encoded = serialize_tree(root)
restored = restore_tree(decode_envelope(encoded))

assert restored.key == 8
assert restored.left.key == 3
assert restored.right.key == 14

# Mô phỏng file version 1 và migration sang schema version 2.
payload_v2 = tree_to_payload(root)
payload_v1 = {
    "root": payload_v2["root"],
    "nodes": payload_v2["nodes"],
}
legacy = canonical_bytes(make_envelope(payload_v1, version=1))
migrated = decode_envelope(legacy)
assert migrated["count"] == 3
assert restore_tree(migrated).left.key == 3
~~~

### Đọc code theo bất biến

- tree_to_payload gán ID mới theo thứ tự duyệt; id(node) chỉ dùng tạm trong tiến trình để nhận diện object, không được ghi vào file.
- Ví dụ giả định đầu vào là BST hợp lệ với khóa duy nhất. Loader kiểm tra topology và thứ tự BST; snapshot có chu trình, node dùng chung hoặc khóa sai thứ tự sẽ bị từ chối.
- decode_envelope kiểm tra magic, version và checksum trước khi dựng cây.
- migrate_v1_to_v2 là migration tường minh, không suy version từ hình dạng payload.
- restore_tree tạo node rời trước, kiểm tra tham chiếu và BST invariant, rồi mới nối node.
- save_snapshot ghi file tạm trong cùng thư mục và thay thế file đích sau khi flush/fsync.
- Ví dụ giới hạn số byte và số node. Hệ thống thực tế còn cần giới hạn độ dài chuỗi, chi phí parse và thời gian xử lý.

Đây là ví dụ học tập cho BST khóa số nguyên duy nhất. Cấu trúc khác cần validator riêng: hash table cần lưu hash seed/chính sách hash hoặc tái tính hash; heap cần xác thực heap order; đồ thị cần quy tắc cho cạnh trùng và chu trình; B-tree cần kiểm tra số khóa mỗi page và thứ tự separator.

## 12. Định dạng cho dữ liệu ngoài bộ nhớ lớn

JSON dễ đọc nhưng thường phải parse toàn bộ document vào RAM. Với hàng triệu node hoặc file nhiều gigabyte, cách này có thể tạo peak memory lớn và làm thời gian khởi động kéo dài.

Một định dạng page-oriented thường chia file thành các block có kích thước cố định hoặc gần cố định:

~~~text
+--------------------+
| File header        |
| magic, version     |
| page size, root ID |
+--------------------+
| Page 0             |
| page ID, type      |
| count, checksum    |
| records...         |
+--------------------+
| Page 1             |
| page ID, type      |
| count, checksum    |
| records...         |
+--------------------+
| Page directory    |
| root/page offsets  |
+--------------------+
~~~

Header cho biết cách đọc file; page header mô tả nội dung block; directory hoặc index cho biết nơi tìm page. Khi khôi phục, hệ thống có thể đọc root page trước rồi chỉ nạp các page cần thiết, thay vì đọc toàn bộ cấu trúc.

### Các trường vật lý cần quy định

- Byte order (endianness): little-endian hay big-endian.
- Độ rộng trường: 16/32/64 bit, signed hay unsigned.
- Page size và alignment.
- Cách biểu diễn null pointer hoặc page ID không tồn tại.
- Giới hạn số record trong page.
- Checksum theo page hoặc theo file.
- Phiên bản header và phiên bản record.
- Quy tắc cấp phát lại page ID và xử lý page đã giải phóng.

Định dạng nhị phân nhanh và gọn hơn nhưng khó debug, khó mở rộng và dễ bị lỗi khi tính offset. Mọi phép tính offset + length cần kiểm tra tràn và bảo đảm nằm trong file trước khi đọc.

## 13. Phục hồi từ snapshot và log sau sự cố

Khi dùng snapshot + WAL, loader không chỉ cần dựng cấu trúc mà còn cần xác định điểm commit hợp lệ.

Một record WAL nên có ít nhất:

- Sequence number hoặc transaction ID.
- Loại thao tác.
- Độ dài record.
- Payload.
- Checksum.
- Dấu hiệu commit nếu giao thức yêu cầu.

Khi replay:

1. Bắt đầu từ sequence được ghi trong snapshot.
2. Đọc WAL theo thứ tự.
3. Bỏ qua record đã nằm trong snapshot.
4. Xác minh độ dài, checksum và sequence.
5. Áp dụng thao tác theo quy tắc idempotent hoặc transaction.
6. Dừng ở record cuối cùng hợp lệ; không replay phần byte dở.
7. Ghi nhận sequence cuối cùng đã phục hồi.

### Idempotency và replay nhiều lần

Nếu loader có thể replay cùng một record nhiều lần, cần tránh áp dụng thao tác hai lần. Có thể:

- Dùng sequence number và lưu last_applied_sequence.
- Ghi transaction ID để nhận diện thao tác đã áp dụng.
- Thiết kế thao tác idempotent, ví dụ set(key,value) thay vì increment(key) nếu có thể.
- Chỉ công bố snapshot/checkpoint sau khi xác định rõ ranh giới commit.

Đối với transaction nhiều thao tác, cần có begin/commit marker hoặc một cơ chế log tương đương để không phục hồi nửa transaction.

## 14. Độ phức tạp và lựa chọn định dạng

Gọi n là số node của cấu trúc, B là số byte của snapshot, P là số page cần đọc và W là số record WAL phải replay.

| Công việc | JSON snapshot trong ví dụ | Page-oriented storage |
|---|---:|---:|
| Serialize toàn bộ cấu trúc | O(n) | O(số page được ghi) |
| Parse/đọc file | O(B) | O(P) page cho truy vấn theo page |
| Tạo node và nối tham chiếu | O(n) | O(số record trong các page đã nạp) |
| Kiểm tra ID và invariant BST | O(n) | O(số node được xác thực) |
| Bộ nhớ tạm khi load toàn bộ | O(B+n) | Có thể giới hạn theo cache/page buffer |
| Replay log | Không có trong snapshot thuần | O(W) record sau snapshot |

Với JSON, bộ giải mã thường tạo object cho toàn bộ payload, sau đó tạo node ứng dụng và bảng ID. Vì vậy peak memory có thể lớn hơn nhiều kích thước file. Cài đặt streaming có thể giảm phần giữ payload trung gian, nhưng cần xử lý thứ tự record và tham chiếu cẩn thận; một lựa chọn là lưu node theo ID trong page store và nạp theo nhu cầu.

### Chọn cách lưu theo workload

- Dữ liệu nhỏ, cần dễ đọc/debug và ít thay đổi: JSON có schema/version là đủ.
- Dữ liệu lớn, cần truy cập ngẫu nhiên theo block: page-oriented binary format.
- Dữ liệu cập nhật liên tục, cần phục hồi nhanh: snapshot + WAL + checkpoint.
- Cần tương thích giữa nhiều ngôn ngữ/nền tảng: dùng định dạng được đặc tả rõ về byte order, kiểu số, encoding và version.
- Cần chống giả mạo: bổ sung HMAC hoặc chữ ký số; checksum đơn thuần không đủ.

Không có một định dạng tối ưu cho mọi trường hợp. Hãy chọn dựa trên kích thước dữ liệu, kiểu truy cập, tần suất cập nhật, khả năng tương thích và thời gian phục hồi chấp nhận được.

## 15. Các lỗi thường gặp

1. **Lưu địa chỉ pointer vào file:** địa chỉ không còn hợp lệ ở lần chạy khác.
2. **Không có magic hoặc version:** reader không biết phải diễn giải byte theo schema nào.
3. **Dựa vào thứ tự record để nối node:** record có thể được ghi theo thứ tự khác; dùng ID rõ ràng.
4. **Chỉ parse JSON rồi tin payload:** cú pháp hợp lệ không bảo đảm topology hoặc invariant đúng.
5. **Không phát hiện ID trùng:** bảng ID có thể ghi đè node trước đó.
6. **Bỏ qua tham chiếu thiếu:** cấu trúc được khôi phục với nhánh bị mất.
7. **Không kiểm tra chu trình/shared child:** một cây có thể vô tình trở thành đồ thị.
8. **Kiểm tra BST chỉ với cha trực tiếp:** cần truyền giới hạn min/max cho toàn cây.
9. **Dùng checksum như chữ ký:** digest không chứng minh ai đã tạo file.
10. **Đổi schema mà không tăng version:** reader có thể diễn giải sai ý nghĩa trường.
11. **Migration không có thứ tự rõ ràng:** chuyển đổi có thể mất dữ liệu hoặc không lặp lại được.
12. **Ghi đè snapshot hiện tại trực tiếp:** crash có thể phá hủy bản tốt cuối cùng.
13. **Coi atomic rename là bảo đảm durability tuyệt đối:** còn phụ thuộc fsync, filesystem và thiết bị.
14. **Không giới hạn file size hoặc node count:** dữ liệu đầu vào có thể làm cạn bộ nhớ.
15. **Replay WAL không kiểm tra sequence/checksum:** thao tác hỏng hoặc lặp có thể làm trạng thái sai.
16. **Dùng JSON cho dữ liệu quá lớn mà không cân nhắc peak memory:** nên dùng streaming hoặc page format.
17. **Không kiểm tra sau migration:** schema mới có thể được tạo ra nhưng không thỏa invariant cấu trúc.
18. **Nâng cấp file gốc trước khi xác minh bản mới:** lỗi giữa migration có thể làm mất bản cũ.

## 16. Bài tập tự kiểm tra

**Câu 1.** Vì sao không nên lưu trực tiếp địa chỉ con trỏ của node vào snapshot?

**Câu 2.** Hai lượt khôi phục node gồm những việc gì?

**Câu 3.** Một record có left=99, nhưng không có node ID 99. Loader nên xử lý thế nào?

**Câu 4.** Vì sao kiểm tra JSON parse thành công chưa đủ để chấp nhận một BST?

**Câu 5.** Phân biệt magic, version, payload và checksum trong envelope.

**Câu 6.** Version 1 không có trường count, version 2 có trường này. Migration có thể tính count bằng cách nào?

**Câu 7.** Vì sao checksum SHA-256 không chống được người cố ý sửa file?

**Câu 8.** Tại sao nên ghi file tạm cùng thư mục với file đích rồi atomic replace?

**Câu 9.** Trong snapshot + WAL, vì sao phải ghi log bền vững trước khi xác nhận cập nhật đã commit?

**Câu 10.** Nếu WAL bị cắt giữa record cuối, quy tắc replay an toàn là gì?

**Câu 11.** Vì sao page-oriented format phù hợp với dữ liệu ngoài bộ nhớ lớn hơn một JSON document duy nhất?

**Câu 12.** Khi khôi phục BST, cần kiểm tra bất biến thứ tự bằng cách nào để không bỏ sót lỗi ở sâu trong cây?

### Gợi ý đáp án

1. Pointer là địa chỉ trong không gian bộ nhớ của tiến trình; lần chạy khác có thể cấp phát node ở địa chỉ khác.
2. Lượt 1 tạo node và bảng ID sang node; lượt 2 xác thực rồi nối các ID tham chiếu thành con trỏ.
3. Từ chối snapshot vì có dangling reference; không âm thầm bỏ nhánh.
4. JSON chỉ bảo đảm cú pháp. Cần kiểm tra ID, topology, khả năng truy cập từ root và BST ordering.
5. Magic nhận diện định dạng; version chọn schema; payload chứa dữ liệu; checksum phát hiện byte bị thay đổi.
6. Tính bằng số record trong nodes, rồi tạo payload version 2.
7. Người sửa file có thể tính lại SHA-256; cần HMAC hoặc chữ ký số để xác thực nguồn.
8. Cùng filesystem giúp rename/replace có thể atomic; file đích chỉ đổi sau khi file tạm đã ghi xong.
9. Nếu dữ liệu được xác nhận trước khi log bền vững, crash có thể làm mất một cập nhật đã được báo thành công.
10. Chỉ replay các record đầy đủ, checksum hợp lệ và có sequence/commit hợp lệ; dừng tại phần đuôi bị cắt.
11. Có thể đọc từng page, chỉ nạp phần cần thiết và kiểm tra checksum/offset theo block thay vì parse toàn file vào RAM.
12. Duyệt DFS/BFS với giới hạn dưới/trên truyền từ tổ tiên; mỗi node phải thỏa lower < key < upper.

## Ghi nhớ

Serialization chuyển trạng thái logic thành byte theo schema; deserialization kiểm tra và dựng lại cấu trúc. Không lưu địa chỉ pointer: hãy gán ID cho node, ghi các tham chiếu bằng ID, tạo toàn bộ node trước rồi nối tham chiếu ở lượt sau.

Snapshot bền vững cần envelope có magic, version, payload và checksum. Reader phải kiểm tra cú pháp, schema, ID, tham chiếu, topology, invariant và giới hạn tài nguyên. Khi schema đổi, dùng migration tường minh theo version; không đoán định dạng từ hình dạng dữ liệu. Checksum phát hiện hỏng byte nhưng không xác thực nguồn.

Để giảm nguy cơ mất snapshot khi crash, ghi file tạm, flush/fsync rồi atomic replace theo khả năng của filesystem. Với dữ liệu cập nhật liên tục, kết hợp snapshot có sequence number với WAL, replay các record đầy đủ đã commit và checkpoint định kỳ. JSON thích hợp cho ví dụ nhỏ; dữ liệu ngoài bộ nhớ lớn thường cần page-oriented binary format và đọc/ghi theo block.
