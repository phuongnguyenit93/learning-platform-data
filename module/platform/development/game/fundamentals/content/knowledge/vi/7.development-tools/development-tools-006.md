# Quản lý package, plugin và phiên bản engine

> **Trọng tâm bài học:** quản lý package, plugin và engine như một tập đầu vào có nguồn, phiên bản và quan hệ tương thích có thể kiểm chứng. **Nguyên tắc cốt lõi:** chốt cùng bản nguồn, tập phụ thuộc và chuỗi dựng, rồi kiểm tra khôi phục, hành vi và đường quay lại riêng biệt; một nhãn “mới nhất” hay một lock khớp chưa thay được các bằng chứng ấy.

## Mục tiêu học tập

- Phân biệt package, plugin mở rộng editor, thành phần runtime và bản cài engine.
- Đọc quan hệ phụ thuộc trực tiếp, bắc cầu và các ràng buộc tương thích trong một thay đổi.
- Xác định dữ liệu nào mô tả yêu cầu, dữ liệu nào ghi kết quả phân giải và dữ liệu nào chỉ là cache.
- Lập một gói nâng cấp có đường cơ sở, kiểm tra bản xuất và phương án quay lại.
- Dùng một công cụ kiểm chứng nhỏ để phát hiện lock lệch, nguồn thay đổi, thiếu phụ thuộc và xung đột phiên bản.

## 1. Một tính năng có thể đi qua nhiều lớp phụ thuộc

Nguyên mẫu game có thể nhận thêm một công cụ vẽ tuyến trong editor, một thư viện đọc dữ liệu và một gói hiển thị nhãn trong lúc chơi. Người làm thấy một tính năng “đánh dấu đường đi”, nhưng ba phần đó không có cùng vai trò hay vòng đời.

| Khái niệm | Câu hỏi cần trả lời | Điều không được suy ra từ tên gọi |
| --- | --- | --- |
| Package | Nhóm mã hoặc dữ liệu nào được phân phối và nhận diện cùng nhau? | Có package không có nghĩa nó chạy trong bản game. |
| Plugin editor | Phần nào mở rộng công cụ tạo nội dung? | Bật plugin không chứng minh bản xuất đã chứa đúng dữ liệu mà nó tạo. |
| Thành phần runtime | Mã hoặc dữ liệu nào cần có khi người chơi chạy game? | Chạy được trong editor không chứng minh có binary cho nền tảng đích. |
| Engine | Bộ công cụ, runtime và định dạng dự án nào đang xử lý nội dung? | Cùng tên engine không có nghĩa cùng bản dựng hoặc cùng module xuất. |
| SDK, compiler, export templates | Chuỗi công cụ nào tạo ra bản chạy cho thiết bị đích? | Chỉ khóa engine chưa khóa toàn bộ chuỗi dựng. |
| Cache | Dữ liệu cục bộ nào giúp tránh tải hoặc nhập lại? | Cache có mặt không phải bằng chứng nguồn chuẩn đã được lưu đầy đủ. |

Từ “plugin” được dùng khác nhau giữa các cộng đồng. Một thư viện script được tác giả gọi là plugin có thể không cài thêm giao diện editor; ngược lại, một plugin editor có thể tạo scene hoặc tài nguyên mà runtime phải đọc. Khi đánh giá, hãy kiểm tra tệp, API và chức năng thực tế thay vì chỉ lấy danh mục trên cửa hàng.

Một bản nhị phân native còn có ràng buộc với nền tảng, kiến trúc CPU và giao diện mà nó được biên dịch cùng. Đổi phiên bản engine hoặc công cụ biên dịch có thể đòi hỏi biên dịch lại hoặc dùng artifact tương ứng. “Cùng phiên bản plugin” nhưng lấy hai gói binary khác nhau vẫn là hai đầu vào khác nhau.

### Tách cài đặt, kích hoạt và dữ liệu đã tạo

Ba việc sau không đồng nghĩa:

1. **Có tệp:** nguồn hoặc artifact của package đã được đưa vào dự án hay kho dùng chung.
2. **Được kích hoạt:** editor hoặc runtime được cấu hình để tải chức năng đó.
3. **Có ảnh hưởng đã lưu:** công cụ đã sửa scene, tạo tài nguyên, đổi importer hoặc chuyển đổi dữ liệu.

Tắt một plugin có thể ngừng tải chức năng của nó. Nó không tự xóa những thay đổi mà plugin đã lưu. Nếu một công cụ đã chuyển dữ liệu sang định dạng mới, chỉ bỏ chọn ô bật plugin không phải là hoàn tác dữ liệu. Cần giữ cả bản nguồn và cấu hình trước thay đổi.

Với Godot 4.6, tài liệu phân biệt editor plugin qua `plugin.cfg` trong cấu trúc `addons/`, còn script chỉ phục vụ game đang chạy không nhất thiết phải bật trong danh sách plugin. Đây là cách đọc một cơ chế cụ thể, không phải chuẩn khóa phiên bản dùng chung cho mọi hệ sinh thái. [Godot 4.6 — Installing plugins](https://docs.godotengine.org/en/4.6/tutorials/plugins/editor/installing_plugins.html).

## 2. Yêu cầu và kết quả phân giải là hai dữ kiện khác nhau

Giả sử game phụ thuộc trực tiếp vào `route-overlay` và `route-editor`. Cả hai cùng cần `route-core`. Dù người làm không bấm cài `route-core`, nó vẫn nằm trong tập đầu vào cần kiểm soát.

```mermaid
flowchart TD
    A["Dự án game"] --> B["route-overlay: dùng khi chơi"]
    A --> C["route-editor: tạo nội dung"]
    B --> D["route-core: hợp đồng dữ liệu chung"]
    C --> D
    E["Engine và chuỗi xuất"] --> F["Kiểm tra tương thích"]
    B --> F
    C --> F
    D --> F
    F --> G["Khôi phục trên môi trường sạch"]
    G --> H["Chạy và kiểm tra bản xuất"]
```

- **Phụ thuộc trực tiếp:** dự án yêu cầu rõ ràng.
- **Phụ thuộc bắc cầu:** xuất hiện vì một phụ thuộc khác yêu cầu nó.
- **Phân giải:** chọn một tập phiên bản thỏa các quy tắc của trình quản lý cụ thể.
- **Khôi phục:** lấy lại tập đã được chốt, rồi kiểm chứng nó đáp ứng dự án.

Không nên tự áp thuật toán của npm vào Unity, hay cho rằng chỉ cần sửa một chuỗi phiên bản trong descriptor là trình quản lý sẽ giải quyết mọi quan hệ. Một công cụ có thể hỗ trợ khoảng phiên bản, công cụ khác chọn theo chiến lược riêng, và một dự án có thể đóng gói plugin thủ công mà không có bộ giải phụ thuộc tương đương.

Trong Unity 6.0, yêu cầu trực tiếp nằm trong `Packages/manifest.json`; package có thể khai báo phụ thuộc riêng trong `package.json`. Trình quản lý xem cả đồ thị, nên phiên bản yêu cầu và phiên bản được chọn không phải lúc nào cũng đồng nhất. [Unity 6.0 — Package dependency and resolution](https://docs.unity.com/en-us/engine/6000.0/manual/packages-list/dependencies-lp/upm-dependencies).

### Manifest, lock và bản kiểm kê

| Dữ kiện | Mục đích | Cách dùng trong nhóm |
| --- | --- | --- |
| Manifest hoặc tệp khai báo dự án | Nêu ý định phụ thuộc, nguồn và thiết lập liên quan | Rà xem thay đổi phục vụ yêu cầu nào. |
| Lock do trình quản lý tạo | Ghi tập kết quả đã phân giải theo schema của công cụ | Lưu cùng thay đổi liên quan; rà cả phụ thuộc bắc cầu. |
| Bản kiểm kê bổ sung | Ghi phiên bản engine, plugin thủ công, SDK, nơi lấy và bằng chứng | Bù phần công cụ không tự quản lý, không giả làm lock native. |
| Nội dung package hoặc artifact đã xác định | Đầu vào thực sự cho dựng/chạy | Giữ nguồn truy xuất và định danh bất biến phù hợp. |
| Cache tải và import | Tăng tốc cục bộ | Có quy trình tái tạo; không dùng cache duy nhất làm bản sao nguồn. |

Unity 6.0 lưu kết quả phân giải trong `Packages/packages-lock.json`. Một thay đổi manifest có thể làm hệ thống tính lại đồ thị. Do đó, khi sửa yêu cầu, cần rà phần lock được công cụ cập nhật thay vì giữ một lock không còn tương ứng hoặc sửa tay để che xung đột. [Unity 6.0 — Lock files](https://docs.unity.com/en-us/engine/6000.0/manual/packages-list/dependencies-lp/upm-conflicts-auto).

Lock không tự khóa nội dung mọi thứ ngoài nó. Một đường dẫn trỏ tới thư mục local có thể đọc nội dung đang thay đổi; một nhánh Git có thể tiến tới commit mới; một kho cache có thể bị sửa. Nếu cần tái lập, phải nhận diện đúng revision hoặc artifact mà nhóm đã kiểm tra và ghi rõ phần còn biến động. Không xem nhãn `main`, `latest` hay một đường dẫn tuyệt đối riêng máy là một định danh bất biến.

### Xung đột không phải lúc nào cũng là “thiếu một dòng cài đặt”

Trong một mô hình chỉ cho một phiên bản của mỗi ID, nếu `overlay@1.1` yêu cầu chính xác `core@1.1`, còn `editor@1.0` yêu cầu chính xác `core@1.0`, cả hai yêu cầu không thể cùng được thỏa. Cách xử lý phải xuất phát từ hợp đồng:

- Tìm bản của hai gói cùng hỗ trợ một phiên bản core.
- Giữ cả hai ở tập cũ khi chưa có lý do nâng cấp.
- Thay hoặc bỏ một công cụ nếu nó không còn đáp ứng phạm vi dự án.
- Chỉ dùng cơ chế cùng tồn tại nhiều phiên bản khi công cụ thực sự hỗ trợ và hành vi đã được kiểm chứng.

Đè một dependency bắc cầu thành phiên bản khác có thể làm bộ giải im lặng nhưng gây lỗi runtime. Nó là một quyết định thay hợp đồng, không phải bằng chứng tương thích.

## 3. Khóa một cấu hình có thể kiểm tra, không chỉ một con số engine

Một hồ sơ đủ dùng cho nguyên mẫu nên trả lời được các câu hỏi sau:

| Nhóm thông tin | Ví dụ loại dữ kiện phải ghi | Lý do |
| --- | --- | --- |
| Engine | Phiên bản đầy đủ, edition hoặc commit nếu là bản tự dựng | Người khác phải mở bằng đúng executable. |
| Dự án | Revision nguồn, định dạng scene/tài nguyên và thiết lập cần thiết | Dữ liệu cũng có vòng đời phiên bản. |
| Package/plugin | ID, phiên bản/revision, nguồn, trực tiếp hay bắc cầu, vai trò | Có thể truy ngược sự thay đổi. |
| Nền tảng | Đích xuất, kiến trúc, backend liên quan | Plugin native hoặc tài nguyên có thể chỉ hỗ trợ một phần đích. |
| Chuỗi công cụ | SDK, compiler, module xuất hoặc template đúng loại | Editor mở được chưa bảo đảm xuất được. |
| Bằng chứng | Lệnh dựng, log, bản chạy và ca thử | Gắn kết luận tương thích với một lần kiểm tra thực. |

Tên tệp cấu hình và mức công cụ ghi tự động khác nhau giữa các engine. Không cần tạo nhiều bản sao của cùng một số phiên bản để rồi chúng lệch nhau. Chọn nguồn chuẩn, sau đó để báo cáo tổng hợp trỏ về nguồn chuẩn đó.

Trong Unreal Engine, plugin được nhận diện qua `.uplugin`, có thể chứa mã hoặc nội dung, và có thể nằm ở mức engine hoặc dự án. Có module phục vụ editor và module phục vụ runtime; việc bật plugin có thể yêu cầu khởi động lại editor. Vì vậy, phải kiểm tra cả vị trí cài và phạm vi sử dụng, không chỉ ô bật. [Epic Games — Plugins in Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/plugins-in-unreal-engine).

### Đọc đúng lời hứa tương thích

Các nhãn “hỗ trợ engine 4.x”, “dùng Semantic Versioning” hoặc “ổn định” không thay thế cho việc kiểm tra cấu hình đã chọn. Có ít nhất bốn lớp:

1. **Khai báo:** nhà cung cấp nói hỗ trợ cấu hình nào.
2. **Nạp được:** công cụ nhận và tải được package/plugin.
3. **Dựng được:** biên dịch, import và xuất bản chạy thành công.
4. **Hành vi đúng:** tính năng và dữ liệu cũ vẫn đạt ca nghiệm thu.

Đừng suy ngược từ lớp 2 sang lớp 4. Một plugin có thể nạp thành công nhưng đăng ký callback hai lần sau khi đổi scene; một importer có thể chạy nhưng tạo mesh khác tỷ lệ; bản xuất có thể thiếu tệp mà editor đã tìm thấy qua đường dẫn local.

Chính sách phát hành Godot 4.6 mô tả riêng major, minor và patch; tài liệu vẫn nhấn mạnh kiểm tra khi đổi minor do các hệ thống engine có độ phức tạp khác nhau. Khi chuyển dự án thực, đọc trang migration cho đúng cặp phiên bản, không chỉ changelog của plugin. [Godot 4.6 — Release policy](https://docs.godotengine.org/en/4.6/about/release_policy.html), [Migrating to a new version](https://docs.godotengine.org/en/4.6/tutorials/migrating/index.html).

### Nguồn, tính toàn vẹn và trách nhiệm sử dụng

Ghi rõ package lấy từ registry nào, repository nào hoặc artifact do ai cung cấp. Lấy cùng tên và cùng số phiên bản từ một nguồn khác không tự chứng minh đó là cùng nội dung.

Một hash giúp đối chiếu byte với bản đã chốt; nếu cả gói và hash cùng được lấy từ một nguồn không đáng tin, phép so khớp không chứng minh tác giả hoặc độ an toàn. Hash cũng không chứng minh tính năng đúng, giấy phép phù hợp hay không có mã gây hại. Đây là các loại bằng chứng riêng.

Trước khi đưa một phụ thuộc vào công việc chung, rà mục đích, nguồn, quyền sử dụng, điều kiện phân phối và thành phần native đi kèm. Chỉ ghi kết luận đã xác nhận; vấn đề chưa rõ phải được ghi là chưa rõ thay vì xem việc tải được từ cửa hàng là sự cho phép cho mọi cách sử dụng. Không đưa token truy cập hoặc thông tin đăng nhập vào manifest được chia sẻ.

## 4. Nâng cấp và gỡ bỏ là các thay đổi của sản phẩm

### Một vòng nâng cấp có thể hoàn tác

**Bước 1: chốt đường cơ sở.** Xác nhận tập hiện tại mở, dựng và chạy được; lưu revision, lock, thiết lập engine và kết quả ca thử. Giữ một bản nguồn trước khi để công cụ mới chuyển đổi dữ liệu. Không lấy một bản vốn đang lỗi làm chuẩn để kết luận gói mới gây ra mọi lỗi.

**Bước 2: nêu lý do và phạm vi.** Ví dụ “sửa sai tỷ lệ import ở bản xuất Windows” rõ hơn “cập nhật cho sạch”. Liệt kê engine, các gói và công cụ sẽ đổi. Tách những thay đổi độc lập; nếu hai gói dùng chung hợp đồng phải đổi cùng, ghi thành một đơn vị thay đổi có lý do.

**Bước 3: thử trên bản làm việc tách biệt.** Giữ bản cũ có thể mở bằng executable cũ. Cài đúng cấu hình thử, để trình quản lý phân giải bằng cơ chế native, rồi đọc diff. Những scene hoặc resource được tự sửa cũng thuộc phạm vi rà soát.

**Bước 4: khôi phục và dựng lại.** Kiểm tra trên môi trường sạch phù hợp hoặc một người/máy khác không dựa vào cache của người nâng cấp. “Sạch” nghĩa là tách đúng dữ liệu có thể tái tạo, không phải xóa bừa tài nguyên và metadata của dự án.

**Bước 5: thử một lát hành vi đầu-cuối.** Nhập đầu vào → tương tác → thay đổi trạng thái → hình/âm/giao diện → kết thúc → chơi lại. Với phụ thuộc liên quan dữ liệu, thêm mở scene cũ, đọc save mẫu theo chính sách và bản xuất mục tiêu. Ghi những đích chưa thử.

**Bước 6: nhận hoặc quay lại.** Nhận thay đổi khi đạt điều kiện đã đặt. Nếu không, giữ bằng chứng lỗi, quay lại cả nguồn, cấu hình và tập phụ thuộc của đường cơ sở. Không lấy lock cũ ghép với scene đã chuyển đổi rồi gọi đó là bản đã phục hồi.

### Ma trận kiểm tra nên bám vào phần bị ảnh hưởng

| Thay đổi | Ca cần ưu tiên | Ca không thay thế được nó |
| --- | --- | --- |
| Plugin tạo scene | Mở scene cũ, tạo scene mới, lưu/mở lại, xuất runtime | Chỉ thấy dock mới xuất hiện. |
| Gói input | Nhấn/giữ/thả, đổi focus, gắn/tháo thiết bị theo phạm vi | Chỉ compile không lỗi. |
| Importer hình/âm | Nhập mới và nhập lại, đường dẫn, tỷ lệ, bản xuất | Chỉ xem preview của tài nguyên đã cache. |
| Thư viện mạng | Tương thích giao thức đã chốt, timeout, nối lại và kết quả muộn | Chỉ vào được một phòng với hai máy cùng bản mới. |
| Engine hoặc backend | Chuỗi dựng, shader, vật lý, save và các nền tảng được cam kết | Chỉ mở được màn đầu trong editor. |

Không cần kiểm tra mọi tổ hợp tưởng tượng. Chọn ma trận từ các nền tảng mà dự án thật sự cam kết và mối quan hệ của phụ thuộc; đánh dấu phần chưa có bằng chứng.

### Gỡ một package cần truy vết người sử dụng

Trước khi xóa, tìm mã, scene, resource và thiết lập còn trỏ tới loại hoặc API của nó. Chuyển dữ liệu cần giữ sang định dạng được hỗ trợ, rồi mới bỏ kích hoạt và phụ thuộc theo quy trình của engine. Sau đó dựng lại, mở lại dự án và kiểm tra bản xuất.

Nếu một gói vẫn tồn tại vì dependency khác cần nó, đây có thể là quan hệ bắc cầu hợp lệ chứ không phải công cụ xóa thất bại. Ngược lại, xóa tệp trực tiếp trong cache thường chỉ làm nó được tải lại hoặc làm môi trường cục bộ khác tập khai báo. Rà đồ thị trước khi tìm nút xóa mạnh hơn.

## 5. Ví dụ hoàn chỉnh: chốt và đổi tập phụ thuộc cho “Đường đèn”

### Bối cảnh và sản phẩm cần bàn giao

Nhóm có một nguyên mẫu giao đèn. `route-overlay` hiển thị thông báo khi giao thành công, `route-editor` hỗ trợ tạo dữ liệu tuyến và cả hai dùng `route-core` để thống nhất giao thức. Mục tiêu của bài là kiểm chứng **hồ sơ phụ thuộc**, không phải viết một package manager có thể thay Unity, Godot hay Unreal.

Engine `lab-engine`, SDK `lab-sdk`, ba package `route-*` và nguồn `fixture:reviewed` trong ví dụ đều là dữ liệu giả định. Chúng không phải phiên bản hay sản phẩm ngoài đời. Chương trình không tải mạng, không cài package, không bật plugin và không thực thi mã lấy từ artifact. Các artifact ở đây chỉ là chuỗi JSON nằm trong bộ nhớ.

Hai cấu hình giả định:

| Hồ sơ | Engine | Chuỗi công cụ | Gói trực tiếp | Gói bắc cầu | Hợp đồng |
| --- | --- | --- | --- | --- | --- |
| A đang dùng | `lab-engine@1.0.0` | `lab-sdk@1.0.0` | overlay 1.0.0, editor 1.0.0 | core 1.0.0 | protocol 1 |
| B thử nâng cấp | `lab-engine@1.1.0` | `lab-sdk@1.1.0` | overlay 1.1.0, editor 1.1.0 | core 1.1.0 | protocol 2 |

Trong mô hình này, mỗi ID chỉ có một phiên bản, mọi yêu cầu là phiên bản chính xác và phải ở nguồn `fixture:reviewed`. Đây là chính sách do bài đặt để nhìn rõ xung đột, không phải thuật toán phân giải của một engine thực.

Sản phẩm đầu ra gồm một lock JSON xác định tập A, báo cáo khôi phục/kiểm tra tính năng, chứng cứ từ chối các ca sai và một lock B được tạo riêng sau khi đổi cả tập tương thích. Lock A không bị ghi đè khi đang thử B.

### Chương trình tự chứa

Lưu nguyên khối sau thành `dependency-lab.cjs` trên máy thực hành và chạy `node dependency-lab.cjs`. Ví dụ dùng module có sẵn trong Node.js, không cần `npm install`. Muốn tái lập cả môi trường chạy, ghi lại đầy đủ kết quả `node --version` trong hồ sơ thực hành; bài không chọn một nhánh Node hiện tại thay cho dự án thật.

```javascript
"use strict";
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");

const clone = value => JSON.parse(JSON.stringify(value));
const digest = text => createHash("sha256").update(text, "utf8").digest("hex");
const byKey = ([a], [b]) => a < b ? -1 : a > b ? 1 : 0;
const pairs = value => Object.entries(value).sort(byKey);
const sortedObject = value => Object.fromEntries(pairs(value));

function insist(condition, message) {
  if (!condition) throw new Error(message);
}

function canonical(value) {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object") {
    return `{${pairs(value).map(([k, v]) =>
      `${JSON.stringify(k)}:${canonical(v)}`).join(",")}}`;
  }
  return JSON.stringify(value);
}

function fixture(id, version, role, engines, dependencies, payload) {
  return {
    id, version, role,
    engines: [...engines], targets: ["web"],
    source: "fixture:reviewed",
    dependencies: sortedObject(dependencies),
    bytes: JSON.stringify(payload) + "\n"
  };
}

const oldEngine = "lab-engine@1.0.0";
const newEngine = "lab-engine@1.1.0";
const entries = [
  fixture("route-core", "1.0.0", "runtime", [oldEngine, newEngine], {},
    { protocol: 1 }),
  fixture("route-overlay", "1.0.0", "runtime", [oldEngine, newEngine],
    { "route-core": "1.0.0" }, { protocol: 1, caption: "Đã nhận đèn" }),
  fixture("route-editor", "1.0.0", "editor", [oldEngine, newEngine],
    { "route-core": "1.0.0" }, { panel: "Tuyến đèn", protocol: 1 }),
  fixture("route-core", "1.1.0", "runtime", [newEngine], {},
    { protocol: 2 }),
  fixture("route-overlay", "1.1.0", "runtime", [newEngine],
    { "route-core": "1.1.0" }, { protocol: 2, caption: "Đã nhận đèn mới" }),
  fixture("route-editor", "1.1.0", "editor", [newEngine],
    { "route-core": "1.1.0" }, { panel: "Tuyến đèn", protocol: 2 })
];
const catalog = Object.fromEntries(entries.map(p => [`${p.id}@${p.version}`, p]));

const environmentA = {
  engine: oldEngine, target: "web", toolchain: "lab-sdk@1.0.0"
};
const manifestA = { roots: {
  "route-overlay": "1.0.0", "route-editor": "1.0.0"
} };

// Chính sách của phòng thử: ID đơn giản, phiên bản chính xác, không có range.
function validateRequest(id, version) {
  insist(/^[a-z][a-z0-9-]*$/.test(id), "INVALID_ID");
  insist(typeof version === "string" && /^\d+\.\d+\.\d+$/.test(version),
    "EXACT_VERSION_REQUIRED");
}

function inspectGraph(manifest, environment, store) {
  insist(manifest && manifest.roots &&
    !Array.isArray(manifest.roots) && typeof manifest.roots === "object",
    "INVALID_MANIFEST");
  for (const key of ["engine", "target", "toolchain"]) {
    insist(typeof environment[key] === "string" && environment[key].length > 0,
      "INVALID_ENVIRONMENT");
  }
  const selected = new Map();
  const records = new Map();
  const visiting = new Set();

  function visit(id, version) {
    validateRequest(id, version);
    if (selected.has(id)) {
      insist(selected.get(id) === version, `CONFLICT:${id}`);
      insist(!visiting.has(id), `CYCLE:${id}`);
      return;
    }
    const p = store[`${id}@${version}`];
    insist(p, `MISSING:${id}@${version}`);
    insist(p.id === id && p.version === version, `IDENTITY:${id}`);
    insist(p.source === "fixture:reviewed", `SOURCE:${id}`);
    insist(["runtime", "editor"].includes(p.role), `ROLE:${id}`);
    insist(p.engines.includes(environment.engine), `ENGINE:${id}`);
    insist(p.targets.includes(environment.target), `TARGET:${id}`);
    insist(typeof p.bytes === "string", `ARTIFACT:${id}`);
    selected.set(id, version);
    visiting.add(id);
    for (const [child, needed] of pairs(p.dependencies)) {
      visit(child, needed);
      const dep = store[`${child}@${needed}`];
      insist(!(p.role === "runtime" && dep.role === "editor"),
        `EDITOR_DEPENDENCY:${id}`);
    }
    visiting.delete(id);
    records.set(id, {
      version, role: p.role, source: p.source,
      dependencies: sortedObject(p.dependencies), sha256: digest(p.bytes)
    });
  }

  for (const [id, version] of pairs(manifest.roots)) visit(id, version);
  return {
    schema: 1,
    environment: { engine: environment.engine, target: environment.target,
      toolchain: environment.toolchain },
    roots: sortedObject(manifest.roots),
    packages: Object.fromEntries([...records].sort(byKey))
  };
}

// Chỉ gọi khi chủ động đề xuất một tập mới để rà, không gọi để sửa lock bị lệch.
function proposeLock(manifest, environment, store) {
  return inspectGraph(manifest, environment, store);
}

function restore(manifest, lock, environment, store) {
  insist(lock && lock.schema === 1, "LOCK_SCHEMA");
  const actual = inspectGraph(manifest, environment, store);
  // Khác nguồn, nội dung, tập gói, root hoặc môi trường đều bị từ chối.
  insist(canonical(actual) === canonical(lock), "LOCK_MISMATCH");
  const runtime = new Map();
  for (const [id, record] of pairs(lock.packages)) {
    if (record.role === "runtime") {
      runtime.set(id, store[`${id}@${record.version}`]);
    }
  }
  return runtime;
}

function gameplaySmoke(runtime) {
  const core = JSON.parse(runtime.get("route-core").bytes);
  const overlay = JSON.parse(runtime.get("route-overlay").bytes);
  insist(core.protocol === overlay.protocol, "PROTOCOL");
  insist(typeof overlay.caption === "string", "CAPTION");
  return `${overlay.caption} #L1`;
}

let checks = 0;
function same(actual, expected) {
  assert.deepEqual(actual, expected);
  checks++;
}
function rejects(action, pattern) {
  assert.throws(action, pattern);
  checks++;
}

const lockA = proposeLock(manifestA, environmentA, catalog);
const snapshotA = canonical(lockA);
const runtimeA = restore(manifestA, lockA, environmentA, catalog);
same([...runtimeA.keys()].sort(), ["route-core", "route-overlay"]);
same(gameplaySmoke(runtimeA), "Đã nhận đèn #L1");
same(Object.keys(lockA.packages).length, 3);

const changedBytes = clone(catalog);
changedBytes["route-core@1.0.0"].bytes += " ";
rejects(() => restore(manifestA, lockA, environmentA, changedBytes), /LOCK_MISMATCH/);

const missing = clone(catalog);
delete missing["route-core@1.0.0"];
rejects(() => restore(manifestA, lockA, environmentA, missing), /MISSING:route-core/);

const wrongSource = clone(catalog);
wrongSource["route-overlay@1.0.0"].source = "fixture:unknown";
rejects(() => restore(manifestA, lockA, environmentA, wrongSource), /SOURCE:/);

const environmentB = {
  engine: newEngine, target: "web", toolchain: "lab-sdk@1.1.0"
};
rejects(() => restore(manifestA, lockA, environmentB, catalog), /LOCK_MISMATCH/);

const halfUpgrade = clone(manifestA);
halfUpgrade.roots["route-overlay"] = "1.1.0";
rejects(() => proposeLock(halfUpgrade, environmentB, catalog), /CONFLICT:route-core/);

const manifestB = { roots: {
  "route-overlay": "1.1.0", "route-editor": "1.1.0"
} };
rejects(() => proposeLock(manifestB, environmentA, catalog), /ENGINE:/);
const lockB = proposeLock(manifestB, environmentB, catalog);
const runtimeB = restore(manifestB, lockB, environmentB, catalog);
same(gameplaySmoke(runtimeB), "Đã nhận đèn mới #L1");
same(canonical(lockA), snapshotA);
same(gameplaySmoke(restore(manifestA, lockA, environmentA, catalog)), "Đã nhận đèn #L1");

console.log("LOCK_A");
console.log(JSON.stringify(lockA, null, 2));
console.log("BASELINE:", gameplaySmoke(runtimeA));
console.log("CANDIDATE:", gameplaySmoke(runtimeB));
console.log("ROLLBACK:", gameplaySmoke(restore(manifestA, lockA, environmentA, catalog)));
console.log(`PASS checks=${checks}`);
```

### Đọc kết quả và giới hạn của phòng thử

Kết quả cuối phải có `BASELINE: Đã nhận đèn #L1`, `CANDIDATE: Đã nhận đèn mới #L1`, `ROLLBACK: Đã nhận đèn #L1` và `PASS checks=12`. Phần `LOCK_A` chứa ba package; chỉ hai package runtime được trả về để chạy smoke test. `route-editor` vẫn được kiểm tra trong đồ thị làm việc nhưng không bị coi là thành phần cần có trong game.

Các hash trong lock được tính từ chính chuỗi byte của fixture, không phải chuỗi được chép sẵn từ một gói trên Internet. Thêm một dấu cách vẫn làm hash đổi. Đó là điều mong muốn khi kiểm chứng **cùng artifact**; sự khác nhau đó chưa nói thay đổi có ảnh hưởng ngữ nghĩa hay không. API tính hash dùng ở đây là `createHash`, `update` và `digest` của Node.js. [Node.js — Crypto](https://nodejs.org/api/crypto.html).

Năm lựa chọn đáng chú ý:

1. **Tách đề xuất với khôi phục.** `proposeLock` được gọi khi tạo tập cần rà; `restore` không âm thầm sửa lock để cho qua một mismatch. Nếu tự tạo lock mới mỗi lần lỗi, phép kiểm tra không còn bảo vệ đường cơ sở.
2. **Khóa cả tập liên quan.** Root và dependency bắc cầu cùng xuất hiện. Nâng nửa tập bị chặn trước khi có smoke test, thay vì đợi thông báo giao đèn hiển thị sai.
3. **Tách editor/runtime.** Đây là quy tắc của phòng thử; nó giúp nhìn rõ một dependency runtime không được dựa vào công cụ chỉ tồn tại trong editor. Trong engine thật, phải cấu hình module/assembly/đích build đúng cơ chế của engine.
4. **So khớp môi trường.** Đổi toolchain hoặc engine cần một hồ sơ mới, dù đồ thị package có vẻ giữ nguyên. Chương trình ghi nhãn môi trường nhưng không xác thực executable nào đang chạy; một pipeline thật còn phải kiểm tra công cụ thực tế.
5. **Giữ đường quay lại.** `lockA`, manifest A và môi trường A cùng được giữ. Quay về chỉ một trong ba sẽ không tái tạo đầy đủ tập ban đầu.

Ví dụ còn chủ động hạn chế: không có tải từ xa, giải nén, chữ ký, quản lý token, khoảng SemVer, nhiều phiên bản cùng ID, native binary hay migration scene. Nó không chứng minh plugin ngoài đời an toàn hoặc một engine dựng được game. Nó chỉ kiểm chứng được hợp đồng đồ thị/byte trong bộ dữ liệu mô phỏng và một phép đọc dữ liệu runtime.

### Gói nâng cấp ứng dụng vào engine thực

Từ phòng thử, tạo một phiếu tương tự sau trong quy trình dự án thật:

| Mục | Nội dung cần điền bằng bằng chứng thực |
| --- | --- |
| Lý do | Lỗi hoặc yêu cầu nào làm cần đổi tập phụ thuộc? |
| Đường cơ sở | Revision nguồn, engine đầy đủ, gói và toolchain đã kiểm tra |
| Tập đề xuất | Gói trực tiếp nào đổi, bắc cầu nào đổi theo, có đổi engine không |
| Nguồn | Nơi lấy, revision/artifact, cách nhận diện, điều chưa xác minh |
| Rủi ro dữ liệu | Scene, importer, save hoặc cấu hình nào có thể được chuyển đổi |
| Gate | Mở/import, test, export, hành vi đầu-cuối và khôi phục |
| Bằng chứng | Log và bản chạy của đúng cấu hình, không dùng ảnh từ bản khác |
| Quyết định | Nhận, giữ tập cũ hoặc cần thử tiếp, với người chịu trách nhiệm |

Không điền “PASS bản xuất” nếu mới chạy trong editor. Không điền “rollback PASS” nếu chỉ mở lại lock cũ mà chưa phục hồi dữ liệu bị chuyển đổi. Một kết luận hẹp nhưng đúng tốt hơn báo cáo xanh toàn bộ không có phép thử.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Vì sao có vấn đề | Cách xử lý đúng trọng tâm |
| --- | --- | --- |
| “Mình cài bản mới nhất, bạn cũng cài bản mới nhất là được.” | Hai lần tra ở hai thời điểm có thể chọn khác phiên bản hoặc nguồn. | Ghi cấu hình đã kiểm chứng và định danh artifact/revision; nâng cấp thành thay đổi riêng. |
| Chỉ xem gói trực tiếp trong diff | Dependency bắc cầu có thể đổi và tác động tới API hoặc dữ liệu. | Rà đồ thị và lock native, đặc biệt phần được kéo theo. |
| Xóa lock để lỗi biến mất rồi không đọc diff | Tập phân giải mới có thể che nguyên nhân và tạo thay đổi ngoài ý định. | Giữ bằng chứng, hiểu xung đột và chỉ chấp nhận lock mới qua quy trình kiểm tra. |
| Giữ sửa local bên trong package cache | Sửa cục bộ không có nguồn chuẩn, dễ mất khi khôi phục hoặc khác máy. | Dùng cơ chế phát triển/nhúng/fork được công cụ hỗ trợ và ghi revision rõ ràng. |
| Tắt plugin rồi cho rằng dữ liệu đã được hoàn tác | Scene, tài nguyên hoặc thiết lập đã sửa vẫn có thể còn. | Phục hồi đúng gói dữ liệu/cấu hình, rồi mở lại và nghiệm thu. |
| Khóa mỗi engine nhưng bỏ qua module xuất và SDK | Editor có thể mở được nhưng chuỗi export của máy khác không tương ứng. | Ghi và kiểm chứng cả chuỗi dựng của nền tảng cam kết. |
| Thấy hash khớp rồi bỏ qua nguồn và hành vi | Hash chỉ đối chiếu nội dung với giá trị được tin cậy, không đánh giá ý nghĩa. | Tách kiểm tra nguồn, tính toàn vẹn, quyền dùng và ca chức năng. |

## Bài thực hành

### Bài 1. Truy vết tập phụ thuộc

Dùng dữ kiện giả định sau, mỗi ID chỉ được chọn một phiên bản chính xác:

- Game trực tiếp yêu cầu `map-editor@2.0.0` và `map-runtime@2.0.0`.
- Hai gói đó đều yêu cầu `map-schema@3.1.0`.
- `map-editor` chỉ phục vụ editor; hai gói còn lại dùng cho runtime.
- Engine đã chốt là `lab-engine@2.0.0`; nền tảng là Web.

Hãy vẽ đồ thị, đếm số gói duy nhất và phân biệt tập cần kiểm tra trong môi trường làm việc với tập runtime. Đề xuất ít nhất bốn dữ kiện ngoài tên/số phiên bản cần có để người khác tái tạo cấu hình. Không tự thêm gói không có trong dữ kiện.

### Bài 2. Xử lý nâng một nửa tập

Trong cùng chính sách một phiên bản mỗi ID, `map-editor@2.1.0` yêu cầu chính xác `map-schema@3.2.0`, trong khi `map-runtime@2.0.0` vẫn yêu cầu chính xác `map-schema@3.1.0`. Cả hai bản schema đều có trong kho được phép.

Một thành viên đề xuất sửa lock để cả hai cùng trỏ tới `map-schema@3.2.0` mà không đổi manifest hay chạy lại game. Hãy giải thích điều kiện bị vi phạm, nêu hai phương án hợp lệ để thử tiếp và viết ba ca nghiệm thu cần có trước khi nhận một tập thay thế. Không giả định schema mới tương thích ngược.

### Bài 3. Lập gate nâng cấp và rollback

Nhóm đang ở engine E1 với plugin tạo scene P1. Đề xuất E2/P2 có công cụ chuyển scene sang định dạng mới. Dự án có 4 scene cũ, một save mẫu và hai đích xuất là máy tính/Web. Thành viên mới chỉ mở được một scene trong editor E2; chưa kiểm tra save, chưa xuất và chưa thử E1 với dữ liệu đã đổi.

Lập phiếu quyết định gồm: những bằng chứng đã có, những điều chưa được kết luận, bản nào cần giữ trước chuyển đổi, các ca cần chạy và điều kiện rollback. Nêu rõ vì sao “giữ lại E1 trên máy” chưa đủ để bảo đảm quay lại.

### Bài 4. Đối soát khôi phục trên máy khác

Một phòng thử độc lập dùng chính sách một phiên bản chính xác cho mỗi ID, chỉ nhận nguồn `fixture:reviewed`. Đường cơ sở S0 có engine `E1`, toolchain `S1`, đích `web` và hai root `label-ui@1.0.0`, `label-editor@1.0.0`. Cả hai yêu cầu `label-core@1.0.0`; core và ui thuộc runtime, editor chỉ phục vụ editor. Cả ba descriptor khai báo hỗ trợ E1/E2 nhưng chỉ hỗ trợ Web. UI và core đều có `protocol: 1`. Lock L0 đã được chốt từ đúng nguồn/byte của ba gói và đúng môi trường E1/S1/Web. Runtime smoke kiểm tra protocol của UI bằng protocol của core trước khi báo đã giao kiện.

Các lần thử sau **độc lập**, luôn bắt đầu từ một bản sao S0. Ký hiệu hash chỉ nhãn byte khác nhau, không phải digest thật. Quy trình dừng tại bước đầu tiên bị lỗi: (1) kiểm tra đồ thị, nguồn và đích khai báo; (2) so lock với tập byte/môi trường thực tế; (3) smoke protocol. Chưa có phép thử dựng hoặc xuất engine thật.

| Lần thử | Thay đổi duy nhất so với S0 |
| --- | --- |
| T0 | Không thay đổi gì; mọi artifact đều có mặt. |
| T1 | Core trong cache có thêm dấu cách cuối JSON nên hash khác; nội dung JSON sau parse vẫn là protocol 1. Giữ L0. |
| T2 | Core cùng ID/version/nguồn nay chứa protocol 2; UI vẫn protocol 1. Một thành viên tạo L2 khớp byte mới và cùng môi trường rồi dùng L2 thay L0. |
| T3 | Chọn đích `desktop`; không đổi ba descriptor chỉ hỗ trợ Web. |
| T4 | Thiếu artifact editor; core và UI vẫn đủ và không đổi. |
| T5 | Chạy dưới nhãn engine E2 nhưng vẫn dùng S1/Web, L0 và đúng ba artifact cũ. |

Nộp bảng cho T0–T5: bước đầu tiên PASS/FAIL hoặc bước được phép chạy tiếp, số package thuộc đồ thị/tập runtime khi xác định được, kết luận được và **chưa** kết luận được. Sau đó viết một quyết định nhận/giữ/chặn cho T2 và một hồ sơ quay lại gồm ít nhất bốn thành phần. Không sửa L0 để biến một lần thử thất bại thành đường cơ sở mới.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Có ba gói duy nhất. Hai root là editor và runtime; schema là một dependency bắc cầu được dùng chung, không đếm hai bản chỉ vì có hai đường đi tới nó. Môi trường làm việc kiểm tra cả ba; tập runtime gồm runtime và schema. Đồ thị là game → editor, game → runtime, editor → schema và runtime → schema. Bổ sung nơi lấy/revision hoặc hash của artifact, executable engine đầy đủ, module xuất/SDK, revision nguồn game và bằng chứng import/export. Dữ kiện Web là đích đã chọn, không chứng minh các gói đã hỗ trợ hay đã được thử trên Web.

**Bài 2.** Có hai yêu cầu chính xác khác nhau cho cùng `map-schema`, nên không có nghiệm trong chính sách đã cho. Sửa kết quả để nó trông thống nhất không thỏa yêu cầu `3.1.0` và cũng không chứng minh hành vi đúng. Có thể giữ bộ editor/runtime cũ trong khi tìm hiểu, hoặc tìm/thử một bản runtime có khai báo và bằng chứng phù hợp với schema 3.2.0. Một phương án khác là dùng bản editor tương thích schema 3.1.0 nếu nó đáp ứng mục tiêu. Ba ca tối thiểu theo bài: mở dữ liệu map cũ, tạo/lưu/mở lại map mới và chạy bản xuất đọc các map đó. Với dự án thật, còn chọn đích và trường hợp biên theo tác động đã xác định.

**Bài 3.** Bằng chứng hiện có chỉ là một scene mở được trong editor E2. Chưa đủ nói toàn bộ dự án tương thích, save dùng được hay hai bản xuất đạt. Trước chuyển đổi cần giữ bản nguồn trước sửa, cấu hình/lock P1, engine E1, chuỗi xuất tương ứng và cách tái tạo baseline. Phép thử nên mở cả bốn scene, kiểm tra tham chiếu và hành vi cốt lõi, tạo/lưu/mở lại dữ liệu cần thiết, xử lý save mẫu theo chính sách và dựng/chạy cả hai đích. Rollback là phục hồi đồng bộ nguồn trước chuyển đổi, tập P1, E1 và toolchain, sau đó tái kiểm baseline. Cài E1 không làm scene định dạng mới tự trở lại dữ liệu cũ.

**Bài 4.** Ba package duy nhất thuộc đồ thị S0: editor, UI và core. Tập runtime của cấu hình hợp lệ có hai package: UI và core. Có hai root không có nghĩa chỉ kiểm tra hai artifact, và có hai đường tới core không làm nó thành hai package.

| Lần thử | Kết quả theo thứ tự kiểm tra | Kết luận và giới hạn |
| --- | --- | --- |
| T0 | Đồ thị PASS → đối chiếu L0 PASS → smoke PASS. | Khôi phục đúng ba gói; hai gói runtime có protocol phù hợp trong phòng thử. Chưa có bằng chứng engine import/dựng/xuất trên máy thật. |
| T1 | Đồ thị/nguồn/đích PASS → so byte với L0 FAIL; không chạy smoke. | Không phải cùng artifact đã chốt, dù JSON vẫn đọc ra protocol 1. Lưu khác biệt để điều tra; không tự ghi lại lock chỉ vì thay đổi trông vô hại. |
| T2 | Đồ thị/nguồn/đích PASS → so với L2 PASS → smoke FAIL vì 2 khác 1. | Cùng byte với một lock mới không bảo đảm hợp đồng runtime đúng. Đồ thị vẫn có ba gói và phép chia vai trò vẫn cho hai gói runtime, nhưng không được nhận cấu hình này. |
| T3 | Kiểm tra đích khai báo FAIL; không so lock hoặc chạy smoke. | Descriptor không hỗ trợ desktop trong dữ kiện, nên không thể lấy thành công Web làm bằng chứng cho desktop. |
| T4 | Kiểm tra đồ thị FAIL do không có artifact editor; không chạy tiếp. | Biết đồ thị dự kiến có ba gói và runtime dự kiến có hai, nhưng không khôi phục được toàn bộ môi trường làm việc. Không được tự xóa root editor để đổi tiêu chí của lần thử. |
| T5 | Đồ thị/nguồn/đích PASS vì descriptor nhận E2 → so môi trường với L0 FAIL; không chạy smoke. | Khai báo hỗ trợ E2 khác việc hồ sơ E1 đã chứng minh E2. Cần đề xuất cấu hình E2 riêng, xác minh executable và chạy gate tương ứng. |

Quyết định T2: **chặn nhận tập mới, giữ S0/L0 đã kiểm chứng**, lưu L2 và báo cáo protocol chỉ làm bằng chứng điều tra. Muốn nâng thật phải có tập UI/core cùng hợp đồng được khai báo và thử lại; không gán protocol 2 cho UI bằng một phép sửa lock. Hồ sơ quay lại giữ revision nguồn game, manifest/lock L0, artifact và nguồn chuẩn của cả ba gói, engine E1 đầy đủ, toolchain S1 cùng thiết lập Web, và log/ca chạy đường cơ sở. Nếu đã có chuyển đổi scene/save ngoài phòng thử, phải giữ và phục hồi dữ liệu trước chuyển đổi nữa. Khôi phục các nhãn không thay cho việc chạy lại gate.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bản plugin chỉ mở rộng editor vẫn có thể ảnh hưởng bản game đã xuất?
2. Manifest và lock đang trả lời hai câu hỏi khác nhau như thế nào?
3. Một gói cùng số phiên bản nhưng lấy từ nguồn khác có đủ để coi là cùng đầu vào không?
4. Vì sao kiểm tra khôi phục sạch và kiểm tra hành vi cần tồn tại riêng?
5. Sau khi gỡ một root, vì sao một gói bắc cầu có thể vẫn còn hợp lệ, và vì sao xóa cache không giải thích được điều đó?
6. Nếu chỉ đổi SDK mà giữ manifest và artifact, trước khi chấp nhận nhóm cần xác nhận những lớp bằng chứng nào?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Công cụ editor có thể tạo hoặc sửa dữ liệu mà runtime đọc. Tắt công cụ không xóa ảnh hưởng đã lưu, nên cần kiểm tra tài nguyên và bản xuất.
2. Manifest nêu ý định/yêu cầu; lock ghi kết quả theo cơ chế của trình quản lý. Hai tệp phải thuộc cùng một thay đổi nhất quán, không ghép tùy ý từ hai cấu hình.
3. Chưa. Cần nhận diện nội dung và nguồn chuẩn được phép; nhãn phiên bản không đủ nói hai artifact là một hoặc nguồn đã đáng tin.
4. Khôi phục trả lời có lấy lại được đầu vào đã chốt không. Hành vi trả lời game có làm đúng điều cần làm không. Một tập có thể được khôi phục chính xác mà vẫn có bug; một máy có thể chạy đúng nhờ cache nhưng người khác không dựng lại được.
5. Một root khác có thể vẫn yêu cầu gói đó, nên cần đọc các cạnh còn lại của đồ thị và kết quả phân giải. Cache chỉ là nơi giữ dữ liệu cục bộ; xóa nó không xóa yêu cầu phụ thuộc và có thể chỉ khiến gói được tải lại.
6. SDK là một phần chuỗi dựng nên phải ghi thành cấu hình ứng viên khác và xác minh công cụ thực dùng. Sau đó khôi phục đầu vào đã chốt, dựng/xuất cho các đích cam kết và chạy lát hành vi liên quan; lock package không tự chứng minh output của SDK mới đúng.

</details>

## Checklist nghiệm thu tập phụ thuộc

- [ ] Ghi riêng vai trò editor/runtime và các tài nguyên được plugin tạo hoặc chuyển đổi.
- [ ] Chốt engine đầy đủ, nền tảng, kiến trúc và toolchain thực sự được dùng cho lần thử.
- [ ] Manifest và lock cùng thuộc một tập thay đổi; đọc cả dependency trực tiếp lẫn bắc cầu.
- [ ] Nhận diện nguồn/revision/artifact và không dùng cache riêng máy làm nguồn chuẩn duy nhất.
- [ ] Đối chiếu byte với giá trị đã chốt, không xem hash như chứng minh nguồn an toàn hoặc hành vi đúng.
- [ ] Kiểm tra ràng buộc engine/đích và không sửa kết quả phân giải để che xung đột yêu cầu.
- [ ] Tách cấu hình đề xuất khỏi đường cơ sở; ghi rõ các dữ liệu scene/save có nguy cơ chuyển đổi.
- [ ] Khôi phục đầu vào trên môi trường thích hợp không phụ thuộc cache của người nâng cấp.
- [ ] Dựng, xuất và chạy lát hành vi đầu-cuối trên từng đích đã cam kết; đánh dấu đích chưa thử.
- [ ] Thử đường quay lại cả nguồn, cấu hình, artifact và dữ liệu cần giữ, rồi tái kiểm đường cơ sở.
- [ ] Phiếu quyết định ghi bằng chứng, giới hạn kiểm chứng và người chịu trách nhiệm nhận hoặc giữ tập cũ.

## Ghi nhớ

Quy tắc làm việc ngắn gọn: **biết yêu cầu nào làm cần thay đổi, biết tập đầu vào nào đã dùng, biết phép thử nào hỗ trợ quyết định và giữ được đường quay lại cùng một bản nguồn**. Không có một ô “đã cài” nào thay được cả bốn phần này.

## Tài liệu tham khảo

- [Unity 6.0 — Package dependency and resolution](https://docs.unity.com/en-us/engine/6000.0/manual/packages-list/dependencies-lp/upm-dependencies): đối chiếu manifest, phụ thuộc trực tiếp/bắc cầu và việc lựa chọn phiên bản trong đồ thị.
- [Unity 6.0 — Lock files](https://docs.unity.com/en-us/engine/6000.0/manual/packages-list/dependencies-lp/upm-conflicts-auto): đọc vai trò `packages-lock.json` và mối liên hệ với phân giải lại; không dùng schema lock mô phỏng của bài thay tệp native.
- [Godot 4.6 — Installing plugins](https://docs.godotengine.org/en/4.6/tutorials/plugins/editor/installing_plugins.html): phân biệt editor plugin với script runtime và tìm vị trí kích hoạt đúng loại plugin.
- [Godot 4.6 — Release policy](https://docs.godotengine.org/en/4.6/about/release_policy.html): đọc quy ước phiên bản và lưu ý tương thích của nhánh tài liệu đã chọn, không suy thành lời hứa cho mọi plugin.
- [Godot 4.6 — Migrating to a new version](https://docs.godotengine.org/en/4.6/tutorials/migrating/index.html): tìm hướng dẫn đúng cặp phiên bản khi dữ liệu hoặc API cần chuyển đổi.
- [Epic Games — Plugins in Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/plugins-in-unreal-engine): tra descriptor, vị trí plugin và phân biệt phần editor/runtime trong hệ sinh thái Unreal. Trang có bộ chọn phiên bản; đối chiếu bản dùng ở dự án.
- [Node.js — Crypto](https://nodejs.org/api/crypto.html): tra cách tính hash byte của fixture; chương trình chỉ dùng thư viện chuẩn để đối chiếu đầu vào, không xác thực nhà phát hành.
