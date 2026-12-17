# Thiết lập ghi đè import theo nền tảng trong Unity

Một ảnh giao diện kích thước 2048 × 2048 có thể sắc nét trên PC nhưng quá tốn bộ nhớ khi đưa nguyên cấu hình sang điện thoại. Tương tự, nhạc nền dài nên được nén và tải khác với tiếng nhấn nút rất ngắn. **Platform import overrides** giúp một **asset nguồn** có các **thiết lập nhập tài nguyên khác nhau** cho Windows/macOS/Linux, Android, iOS hoặc những nền tảng được Unity hỗ trợ, thay vì phải sao chép thủ công cùng một ảnh hoặc âm thanh thành nhiều bản.

Bài thuộc chương **Import tài nguyên** của module **GAME_UNITY**: phát triển và phát hành trò chơi Unity bằng Scene, GameObject, prefab, C#/MonoBehaviour, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **ghi đè tại bước import**, cách chọn cấu hình có căn cứ, kiểm tra kết quả và tự động hóa có kiểm soát. Tên menu/API và tập định dạng khả dụng có thể khác giữa các phiên bản Unity, build target và thiết bị GPU, nên luôn kiểm chứng trên phiên bản dự án.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tệp nguồn**, **Importer**, **Default import settings**, **platform overrides** và dữ liệu cuối trong **player build**.
2. Thiết lập **Max Size, Format, Compression** cho texture theo Android/iOS/Standalone; tránh nhầm kích thước pixel với dung lượng nén.
3. Thiết lập **Load Type, Compression Format, Quality, Sample Rate** cho AudioClip theo đặc tính âm thanh và nền tảng.
4. Biết những thuộc tính **không có override nền tảng trực tiếp** và khi nào cần asset variant, Sprite Atlas hoặc chiến lược build khác.
5. Viết Editor C# áp dụng override cho một tập texture được chọn; tránh script tự reimport vô hạn.
6. Dự đoán bộ nhớ theo công thức đơn giản, sau đó xác minh bằng Inspector, Profiler và **build chạy trên thiết bị thật**.
7. Gỡ một override và kiểm tra Unity thực sự trở về cấu hình Default.

## 2. Override nằm ở đâu trong pipeline tài nguyên?

~~~text
Assets/Art/HeroPortrait.png  (tệp nguồn)
               |
               v
          TextureImporter
               |
     +---------+-----------+
     |         |           |
  Default    Android      iPhone
  Max 2048   Max 1024     Max 1024
  Format...  ASTC*        ASTC*
     |         |           |
     +---------+-----------+
               |
               v
     Imported artifact theo build target
               |
               v
    Asset được tham chiếu bởi Scene/Prefab/
    SpriteAtlas/Addressables và đưa vào build

* ASTC chỉ chọn khi thiết bị mục tiêu hỗ trợ.
~~~

**Điều quan trọng:**

- Tệp PNG/WAV/FBX gốc thường **không đổi nội dung** khi bạn đổi thông số import. Unity ghi cấu hình importer và tạo lại dữ liệu đã import.
- **Default** là cấu hình dùng khi không có override đang bật cho nền tảng tương ứng. Override có thể thay **một nhóm thuộc tính được Importer cho phép**, không nhất thiết mọi thông số trong Inspector.
- Khi đổi **Active Build Target**, Unity có thể cần **reimport** tài nguyên; thời gian chuyển đổi target phụ thuộc quy mô dự án và cache.
- Một override Android được cấu hình trong Editor **không có nghĩa build PC sẽ dùng texture Android**. Dữ liệu nhập và đóng gói phải được xem trong đúng build target.
- Override **không tự quyết định asset nào được tải ở runtime**. Scene, Resources, Addressables hoặc asset bundle vẫn có trách nhiệm tham chiếu/tải nội dung.

Ví dụ một prefab nhân vật tham chiếu `HeroPortrait.png`: prefab vẫn trỏ đến cùng asset logic, nhưng ảnh đã import cho build Android có thể có kích thước/định dạng khác bản Standalone. Đây chính là lợi ích của override: **tránh nhân đôi đường dẫn và tham chiếu prefab** chỉ để hạ chi phí trên mobile.

## 3. Phân biệt nhóm cài đặt toàn cục và nhóm ghi đè

Trong Texture Import Settings, có các thuộc tính chung như **Texture Type**, thiết lập Sprite, **sRGB**, **Alpha Source** và **Read/Write**. Các thuộc tính này không mặc nhiên có ô override riêng theo từng platform. Trong vùng **Platform Settings**, Unity cho phép cấu hình những thuộc tính được hỗ trợ, thường liên quan tới kích thước tối đa, định dạng nén và chất lượng nén.

| Nhóm quyết định | Ví dụ | Có phải platform override thông thường? |
| --- | --- | --- |
| Vai trò của texture | Default, Sprite (2D and UI), Normal Map | Thường là thuộc tính import chung. |
| Màu/đọc pixel CPU | sRGB, Alpha Source, Read/Write | Không nên giả định có override riêng theo platform. |
| Kích thước texture đã import | Max Size = 2048 cho PC, 1024 cho mobile | **Có thể ghi đè** trong Texture Importer Platform Settings. |
| Định dạng texture | ASTC/ETC2 hoặc định dạng desktop thích hợp | **Có thể ghi đè**, tùy build target. |
| Chất lượng nén | Compression Quality hoặc các lựa chọn compression được Inspector hỗ trợ | **Có thể ghi đè** tùy loại/định dạng. |
| Nguồn sprite dùng trong Atlas | Sprite Atlas packing/platform settings | Có thể cần **override trên Sprite Atlas**, không chỉ từng ảnh nguồn. |
| Cấu hình model/mesh/animation | Scale Factor, rig, clip, LOD | Không có một hệ override giống texture cho **mọi** thuộc tính ModelImporter. |

**Lỗi tư duy thường gặp:** “Đã cấu hình ảnh nguồn cho Android nên Sprite Atlas trong build chắc chắn dùng đúng cùng định dạng đó.” Khi ảnh được đóng vào **Sprite Atlas**, atlas tạo ra texture đầu ra riêng với cài đặt đóng gói và platform settings của atlas. Cần kiểm tra chính **atlas đã đóng gói**; đừng suy luận bộ nhớ từ Inspector của từng sprite mà bỏ qua atlas.

## 4. Thiết lập Texture Importer theo nền tảng trong Editor

Giả sử dự án có một ảnh UI `Assets/Art/UI/HeroPortrait.png` kích thước nguồn 2048 × 2048 pixel, có alpha. Ta muốn giữ độ chi tiết cao trên desktop, còn mobile ưu tiên bộ nhớ và mức GPU hỗ trợ.

### 4.1. Quy trình thủ công

1. Trong **Project**, chọn file ảnh nguồn; xem **Inspector > Texture Import Settings**.
2. Xác nhận **Texture Type** phù hợp, chẳng hạn **Sprite (2D and UI)** cho portrait giao diện. Với ảnh UI thông thường, cân nhắc **không tạo mipmaps** nếu việc hiển thị không yêu cầu các mức thu nhỏ theo khoảng cách; với texture 3D có minification, mipmaps lại thường hữu ích.
3. Ở vùng **Platform Settings**, chọn tab **Default** và kiểm tra Max Size, định dạng mặc định cùng compression.
4. Chọn tab **Android**, đánh dấu **Override for Android** (tên checkbox có thể khác theo phiên bản) rồi cấu hình Max Size và Format theo thiết bị mục tiêu.
5. Tương tự, chọn **iPhone/iOS** và cấu hình cho thiết bị iOS.
6. Nhấn **Apply** nếu Inspector yêu cầu; đợi quá trình reimport hoàn tất, xem kích thước/định dạng preview và trạng thái override.
7. Chuyển **Active Build Target** theo mục tiêu thử nghiệm, sau đó build và xem texture trong **Memory Profiler/Profiler**, thay vì chỉ đánh giá qua preview Editor.

### 4.2. Ma trận minh họa, không phải cấu hình áp dụng cho mọi máy

| Target | Max Size | Hướng chọn format | Lý do |
| --- | ---: | --- | --- |
| Standalone (desktop) | 2048 | Định dạng hỗ trợ tốt trên GPU desktop, có alpha nếu cần | Ưu tiên chi tiết, nhưng vẫn đo VRAM. |
| Android hỗ trợ ASTC | 1024 | ASTC 6×6 hoặc lựa chọn phù hợp profile GPU | Giảm dung lượng texture, kiểm tra độ nét. |
| Android cấu hình tương thích rộng | 1024 | Định dạng được **toàn bộ dải thiết bị mục tiêu** hỗ trợ, ví dụ ETC2 ở profile tương ứng | Tránh giả định mọi GPU Android có ASTC. |
| iOS thuộc nhóm thiết bị hỗ trợ ASTC | 1024 | ASTC 6×6 hoặc mức chất lượng khác sau khi đo | Cân bằng bộ nhớ/chất lượng theo target. |

**ASTC 6×6** nghĩa là texture được nén theo các block 6 × 6 texel trong trường hợp định dạng ASTC cụ thể; kích thước block nén và hỗ trợ phần cứng là yếu tố quan trọng. **Không chọn ASTC một cách mù quáng trên mọi thiết bị Android**: nếu GPU không hỗ trợ định dạng mong muốn, engine/driver có thể phải xử lý fallback hoặc chất lượng/hiệu năng không như dự kiến. Mỗi dự án cần ghi rõ **minimum supported device**, Graphics API và chiến lược nén tương ứng.

Với texture **Normal Map**, phải kiểm tra format tương thích với kiểu dữ liệu và chất lượng pháp tuyến; không sao chép nguyên quy tắc cho Sprite UI. Với texture **pixel-art**, lọc Bilinear, resize hoặc nén mất mát có thể phá nét; cân nhắc Filter Mode Point và format giữ chi tiết phù hợp. Với texture có alpha mảnh (lá cây, icon, tóc), hãy kiểm tra quầng viền và sự suy giảm alpha ở bản mobile.

## 5. Tính trước chi phí bộ nhớ texture

Với một ảnh RGBA32 **không nén** và không mipmaps, mỗi pixel dùng bốn byte:

\[
M_{\mathrm{RGBA32}} = W \times H \times 4\ \text{byte}
\]

| Kích thước | Số pixel | RGBA32 không mipmaps |
| --- | ---: | ---: |
| 2048 × 2048 | 4.194.304 | 16 MiB |
| 1024 × 1024 | 1.048.576 | 4 MiB |
| 512 × 512 | 262.144 | 1 MiB |

Giảm mỗi chiều từ 2048 xuống 1024 tức giảm **4 lần số pixel** và bộ nhớ thô (16 MiB → 4 MiB), **không phải chỉ giảm một nửa**.

Với ASTC 6×6, mỗi block 6 × 6 texel thường mang **16 byte dữ liệu nén**, nên có thể ước lượng mức cơ sở bằng:

\[
M_{\mathrm{ASTC6\times6}} =
\left\lceil \frac{W}{6} \right\rceil
\times
\left\lceil \frac{H}{6} \right\rceil
\times 16\ \text{byte}
\]

Viết rõ bằng lời: **số block theo chiều rộng × số block theo chiều cao × 16 byte**. Với 1024 × 1024, ta có `ceil(1024/6) = 171` block mỗi chiều, nên:

\[
171 \times 171 \times 16 = 467\,856\ \text{byte}
\approx 457\ \text{KiB}
\]

Đây là **ước lượng phần dữ liệu pixel mức mip gốc**, không phải toàn bộ bộ nhớ tài nguyên Unity. Mipmaps đầy đủ thường thêm khoảng **một phần ba** so với mức cơ sở cho texture 2D thông thường; còn có padding, định dạng runtime, upload, nguồn texture, Sprite Atlas, chi phí quản lý và cách GPU/driver xử lý. **Dung lượng file PNG trên đĩa không phải VRAM**. Số quan trọng cho phát hành phải lấy từ build thật.

### 5.1. Quy tắc nhìn nhận trade-off

| Thay đổi | Lợi ích chính | Rủi ro phải đo |
| --- | --- | --- |
| Hạ Max Size | Giảm pixel, memory và bandwidth | Ảnh mờ khi phóng lớn hoặc trên màn hình độ phân giải cao. |
| Chọn nén GPU phù hợp | Thường giảm memory/bandwidth | Block artifacts, mất chi tiết alpha, không tương thích GPU. |
| Tăng chất lượng nén | Có thể ít artifact hơn | Thời gian import/build lâu hơn; hiệu quả tùy codec/format. |
| Tắt mipmaps đúng chỗ | Giảm bộ nhớ texture | Texture trong thế giới 3D xa camera có thể nhấp nháy/aliasing. |
| Bật Read/Write vì tiện debug | Cho phép CPU đọc/sửa texture khi cần | Có thể tăng đáng kể bộ nhớ CPU; không nên bật nếu gameplay không dùng. |

## 6. Audio Importer: ghi đè để cân bằng RAM, CPU và dung lượng

Với âm thanh, mục tiêu không chỉ là “nén càng nhiều càng tốt”. Một tiếng click UI dài 0,1 giây được phát liên tục cần phản ứng nhanh; nhạc nền dài 3 phút lại không nên giải nén toàn bộ vào RAM chỉ để phát tuần tự.

### 6.1. Các thông số cốt lõi

| Thông số | Vai trò | Cần chú ý |
| --- | --- | --- |
| **Load Type: Decompress On Load** | Giải nén âm thanh khi load để phát dễ hơn về sau. | Đổi dung lượng đĩa/asset thành chi phí RAM giải nén; phù hợp clip ngắn cần phát nhanh. |
| **Load Type: Compressed In Memory** | Giữ dữ liệu clip ở dạng nén trong bộ nhớ. | Giảm RAM lưu clip nhưng tốn CPU giải mã khi phát. |
| **Load Type: Streaming** | Đọc/giải mã luồng âm thanh trong khi phát. | Hợp với nhạc dài; có chi phí buffer, I/O và đồng bộ. |
| **Compression Format** | PCM/ADPCM/Vorbis hoặc định dạng được target cho phép. | Codec ảnh hưởng dung lượng, CPU, chất lượng và hỗ trợ platform. |
| **Quality** | Thông số chất lượng khi dùng codec thích hợp. | Không có cùng ý nghĩa với mọi format. |
| **Sample Rate Setting** | Cách Unity giữ hoặc tối ưu tần số lấy mẫu. | Giảm quá mức có thể làm mất dải tần; không đổi sample rate tùy tiện. |

### 6.2. Ví dụ ba loại âm thanh

| Asset | Độ dài minh họa | Thiết lập ban đầu để thử | Lưu ý |
| --- | ---: | --- | --- |
| `ui_click.wav` | 0,1 s | Decompress On Load, định dạng decode nhẹ | Nhiều lần phát, nhạy độ trễ. |
| `enemy_hit.wav` | 0,7 s | Decompress On Load hoặc Compressed In Memory sau khi đo | Có thể phát đồng thời nhiều nguồn. |
| `level_music.wav` | 180 s | Streaming và codec âm thanh phù hợp target | Tránh giải nén toàn clip; đo chi phí streaming. |

Trong Inspector của AudioClip nguồn, xem phần **Platform-specific settings**, kích hoạt override tương ứng nếu Importer hỗ trợ. Cấu hình từng nhóm, Apply/reimport và thử phát trên thiết bị.

**Tính trực giác:** PCM stereo 44.100 mẫu/giây, 16-bit có tốc độ thô `44.100 × 2 kênh × 2 byte = 176.400 byte/giây` (khoảng 172,3 KiB/giây). Nếu clip 180 giây được giữ toàn bộ ở PCM dạng 16-bit tương đương, dữ liệu thô khoảng **31,75 MB** (không tính overhead); decoder/runtime có thể dùng cách biểu diễn khác. Đây là lý do cần cân nhắc Streaming cho nhạc dài — **không** phải khẳng định mọi clip được Unity giải mã chính xác thành 16-bit PCM trong RAM.

### 6.3. Những quyết định không thuộc Audio Importer

Volume mixer, mixer snapshots, số lượng `AudioSource` đồng thời, voice stealing, độ trễ thiết bị, spatial audio và chính sách tải clip bằng Addressables cũng ảnh hưởng hiệu năng. **Platform import override không tự xử lý các hệ đó**. Nếu âm thanh không phát đúng chất lượng, kiểm tra codec/import settings cùng AudioMixer, AudioSource, DSP/buffer và thiết bị đích.

## 7. Tự động áp override texture bằng Editor C#

Với nhiều texture, cấu hình thủ công dễ lệch giữa các asset. Một **Editor tool chạy theo lệnh người làm nội dung** giúp áp quy tắc lặp lại được. Ví dụ sau dành cho một nhóm ảnh **đã xác nhận phù hợp ASTC trên các thiết bị Android/iOS mục tiêu**.

Đoạn code để tham khảo khi xây công cụ dự án, đặt trong `Assets/Editor/MobileTextureOverrideTool.cs`. **Không** đưa `UnityEditor` vào assembly build runtime.

~~~csharp
using UnityEditor;
using UnityEngine;

public static class MobileTextureOverrideTool
{
    [MenuItem("Tools/Import/Apply ASTC Overrides To Selected Textures")]
    private static void ApplySelected()
    {
        int updated = 0;

        foreach (string guid in Selection.assetGUIDs)
        {
            string path = AssetDatabase.GUIDToAssetPath(guid);
            TextureImporter importer =
                AssetImporter.GetAtPath(path) as TextureImporter;

            // Folder/không phải texture sẽ bị bỏ qua.
            if (importer == null)
            {
                continue;
            }

            ApplyOnePlatform(importer, "Android");
            ApplyOnePlatform(importer, "iPhone");

            // Editor-only; có thể tốn thời gian với texture lớn.
            importer.SaveAndReimport();
            updated++;
        }

        Debug.Log(
            "Đã áp override cho " + updated + " texture.");
    }

    private static void ApplyOnePlatform(
        TextureImporter importer, string platformName)
    {
        TextureImporterPlatformSettings settings =
            importer.GetPlatformTextureSettings(platformName);

        settings.name = platformName;
        settings.overridden = true;
        settings.maxTextureSize = 1024;

        // Chỉ dùng với profile GPU có hỗ trợ ASTC.
        settings.format = TextureImporterFormat.ASTC_6x6;

        importer.SetPlatformTextureSettings(settings);
    }
}
~~~

**Điểm cần hiểu:**

- `"Android"` và `"iPhone"` là tên platform dùng với Texture Importer API trong ví dụ; **UI có thể hiển thị “iOS”**. Không tự thay chuỗi API bằng tiêu đề tab nếu tài liệu/API của phiên bản đang dùng không xác nhận.
- `GetPlatformTextureSettings` lấy dữ liệu hiện có; `overridden = true` bật ghi đè; `SetPlatformTextureSettings` ghi cấu hình; `SaveAndReimport()` tạo lại asset đã import.
- Tool **chỉ tác động các texture đang được chọn**, không quét hay sửa toàn bộ project. Nó không nên dùng nguyên xi cho normal map, texture HDR, pixel-art hoặc mọi ảnh UI khi chưa phân nhóm.
- Nếu muốn **bỏ override**, lấy settings của platform và đặt `overridden = false` rồi gọi `SetPlatformTextureSettings` và `SaveAndReimport`; xác nhận trong Inspector. Đừng chỉ gán Max Size bằng giá trị Default rồi cho rằng override đã bị xóa.
- Với dự án lớn, tối ưu batching import theo API/phiên bản Unity phù hợp, có danh sách thay đổi trước khi áp, log asset bị ảnh hưởng và **tránh gọi SaveAndReimport lặp vô hạn từ callback OnPreprocessTexture**.

### 7.1. Cách thiết kế công cụ production

Tool ở trên minh họa API, chưa phải bộ quản lý cấu hình phát hành hoàn chỉnh. Trong hệ build thật nên có:

1. **Quy tắc phân loại**: UI, character texture, environment, normal map, lightmap, pixel-art, HDR; một profile không áp cho tất cả.
2. **Bảng mục tiêu**: minimum GPU/Graphics API, Max Size, format và mức chất lượng theo Android tier/iOS/Standalone.
3. **Dry run**: danh sách path và settings sẽ thay, cho người dùng kiểm tra trước khi sửa.
4. **Idempotence**: chỉ reimport khi settings thực sự khác, tránh làm lại toàn bộ khi chạy build tự động.
5. **Kiểm tra sau import**: kiểm tra giá trị Platform Settings và asset kết quả theo build target.
6. **Quản lý version control**: commit các thay đổi importer/`.meta`; không phụ thuộc cấu hình chỉ tồn tại trong máy người phát triển.

Nếu một nhóm thiết bị Android không hỗ trợ ASTC, **không chạy tool ASTC đại trà**. Cần xây profile nén khác tương thích thiết bị hoặc chính sách chia build/asset variants; platform override cơ bản không chọn format theo từng GPU **đang chạy runtime**.

## 8. Khi nào override không đủ?

| Bài toán | Vì sao override đơn giản chưa đủ? | Hướng giải pháp |
| --- | --- | --- |
| Android cao cấp cần ảnh chi tiết, Android cấu hình thấp cần ảnh rất nhỏ | Cùng một build target có thể chứa nhiều loại GPU/bộ nhớ. | Quality tiers, asset variants/Addressables hoặc build variant theo phân khúc. |
| Muốn bỏ hoàn toàn hiệu ứng nặng trên mobile | Override texture không thay đồ họa/shader của cả hiệu ứng. | Cấu hình quality, shader variants, prefab/VFX khác theo platform. |
| Mesh quá nhiều tam giác trên điện thoại | Texture override không giảm số tam giác. | LOD, model variant, mesh optimization và culling. |
| Muốn giảm animation bones hoặc skinning cost | Không được giải quyết bởi thay compression texture. | Rig/animation/LOD theo thiết kế nội dung. |
| Sprite trong Atlas vẫn chiếm nhiều VRAM | Atlas có texture output và platform settings riêng. | Kiểm tra Sprite Atlas import/packing/platform settings. |
| Một AudioClip quá nhiều voice chạy đồng thời | Import nén không giới hạn AudioSource mixer. | Audio pooling/voice limits, mixer policy và profiling. |
| Ảnh nguồn quá mờ khi được upscale | Override không tạo lại chi tiết đã mất. | Tạo asset nguồn tốt hơn hoặc chọn kích thước/format khác. |

Platform import là **một tầng tối ưu hóa** trong pipeline, không phải lời giải duy nhất cho chất lượng đồ họa, kích thước build hoặc memory budget.

## 9. Quy trình kiểm tra đúng trước khi phát hành

### 9.1. Kiểm tra trong Editor

1. Chọn từng asset đại diện (UI, texture nhân vật, environment, SFX và music), xác nhận Default và override đang bật/tắt đúng.
2. Dùng **Build Settings/Build Profiles** tương ứng phiên bản Unity để chọn target, đợi asset reimport nếu có.
3. Kiểm tra format, kích thước và cảnh báo unsupported platform; nhớ rằng preview trong Editor **không thay thế** build thật.
4. Kiểm tra texture đang được đóng thành Sprite Atlas hay dùng qua Addressables/AssetBundles; xem chính import artifact sẽ vào build.
5. Xem thay đổi `.meta` trong version control trước commit để tránh một thay đổi Inspector vô tình ảnh hưởng hàng trăm asset.

### 9.2. Đo trong player build

| Chỉ số | Công cụ/điều cần xem | Diễn giải |
| --- | --- | --- |
| Texture memory | Memory Profiler / Profiler và thông tin texture | Xác nhận max size/format được áp dụng, tổng memory phù hợp ngân sách. |
| Frame time/GPU load | Profiler, GPU profiler hoặc công cụ nền tảng | Texture bandwidth/compression có thể ảnh hưởng hiệu năng dù FPS trong Editor vẫn tốt. |
| Audio memory và CPU | Audio Profiler, CPU Profiler, Memory Profiler | Kiểm tra Decompress/Compressed/Streaming đúng với loại clip. |
| Startup và Scene load | Profiler/đo thời gian tải Scene/Addressables | Import format không tự giải quyết asset load spike. |
| Build size | Báo cáo kích thước build | Dung lượng trên đĩa không bằng memory runtime; đo cả hai. |
| Chất lượng hình/âm | Kiểm tra trên thiết bị màn hình và tai nghe thực tế | Artifact alpha, mờ chữ, rung hình, trễ phát âm hoặc âm thanh biến dạng. |

Đặc biệt, không so sánh “Editor đang chọn Android” với “Player Windows” rồi suy ra override Android tốt/xấu. Hai quá trình import/runtime có thể dùng artifact khác nhau.

## 10. Kiểm thử quy tắc bộ nhớ bằng mã C# thuần

Để kiểm tra phép tính sơ bộ trước khi thay hàng loạt asset, có thể tạo một utility thuần C# dùng cho thiết kế ngân sách:

~~~csharp
using System;

public static class TextureBudgetMath
{
    // Dữ liệu pixel RGBA32 chưa nén, không gồm mipmaps.
    public static long Rgba32BaseBytes(int width, int height)
    {
        RequireDimensions(width, height);
        return checked((long)width * height * 4L);
    }

    // Ước lượng ASTC 6x6: mỗi block 6x6 chiếm 16 byte.
    public static long Astc6x6BaseBytes(int width, int height)
    {
        RequireDimensions(width, height);
        long blocksX = (width + 5L) / 6L;
        long blocksY = (height + 5L) / 6L;
        return checked(blocksX * blocksY * 16L);
    }

    private static void RequireDimensions(int width, int height)
    {
        if (width <= 0 || height <= 0)
        {
            throw new ArgumentOutOfRangeException(
                nameof(width), "Kích thước phải dương.");
        }
    }
}
~~~

Trong test assembly EditMode của Unity Test Framework (NUnit):

~~~csharp
using System;
using NUnit.Framework;

public sealed class TextureBudgetMathTests
{
    [Test]
    public void HalvingBothDimensions_UsesQuarterOfRgba32Memory()
    {
        long desktop = TextureBudgetMath.Rgba32BaseBytes(
            2048, 2048);
        long mobile = TextureBudgetMath.Rgba32BaseBytes(
            1024, 1024);

        Assert.AreEqual(16_777_216L, desktop);
        Assert.AreEqual(4_194_304L, mobile);
        Assert.AreEqual(desktop / 4, mobile);
    }

    [Test]
    public void Astc6x6_UsesWholeBlocks()
    {
        long bytes = TextureBudgetMath.Astc6x6BaseBytes(
            1024, 1024);

        Assert.AreEqual(467_856L, bytes);
    }

    [Test]
    public void InvalidDimensions_AreRejected()
    {
        Assert.Throws<ArgumentOutOfRangeException>(
            () => TextureBudgetMath.Rgba32BaseBytes(0, 512));
    }
}
~~~

Các phép thử chỉ xác nhận **toán học về dữ liệu pixel**, không xác nhận Unity đã thực sự import ASTC, có hỗ trợ trên GPU, còn mipmaps hay được Sprite Atlas đóng gói. Bước kiểm thử quan trọng nhất vẫn là **đo asset trong build đúng nền tảng**.

## 11. Bài thực hành: một asset nguồn, hai profile phát hành

### Dữ liệu

Bạn có một Scene với ảnh portrait trong UI, tiếng click và nhạc nền:

| Asset nguồn | Thuộc tính | Mục tiêu thử |
| --- | --- | --- |
| `HeroPortrait.png` | 2048 × 2048, RGBA/alpha | Desktop giữ tối đa 2048; mobile giảm tối đa 1024. |
| `ui_click.wav` | 0,1 giây | Phản hồi nhanh, thử Decompress On Load. |
| `level_music.wav` | 180 giây, stereo | Thử Streaming trên mobile, theo dõi audio RAM/CPU. |

Giả định thử nghiệm mobile là một **thiết bị có hỗ trợ ASTC**; nếu thiết bị thật không hỗ trợ, chọn một format được hỗ trợ và ghi rõ thay đổi. Bài tập không yêu cầu sao chép asset nguồn hay chỉnh prefab chỉ để đổi độ phân giải.

### Các bước thực hiện

1. Chọn `HeroPortrait.png`, ghi lại import settings Default và trạng thái mipmaps; đảm bảo Texture Type phù hợp UI.
2. Bật override cho **Android** với Max Size = **1024** và format phù hợp thiết bị thử (ví dụ ASTC 6×6 khi hỗ trợ). Bật override cho **iOS** nếu có thiết bị/target tương ứng; giữ cấu hình desktop theo yêu cầu chất lượng.
3. Apply/reimport, kiểm tra ảnh trong Scene, kể cả những chỗ hiển thị lớn và alpha ở cạnh nhân vật.
4. Chọn `ui_click.wav`: thử Decompress On Load và format phù hợp cho phản hồi nhanh; phát nhiều lần liên tiếp, theo dõi CPU/GC và độ trễ.
5. Chọn `level_music.wav`: thử Streaming với compression phù hợp, vào Play Mode và xem Audio Profiler; so sánh dung lượng và CPU với một cấu hình Compressed In Memory trên cùng thiết bị.
6. Nếu `HeroPortrait.png` nằm trong Sprite Atlas, kiểm tra **platform settings của atlas** và texture packed cuối; ghi nhận khác biệt so với thiết lập ở sprite nguồn.
7. Build đúng target Android, dùng Unity Profiler/Memory Profiler và ghi kết quả texture memory, audio CPU/RAM, chất lượng ảnh/âm và build size.
8. Tắt checkbox **Override for Android** trên texture, Apply, rồi kiểm tra trong Inspector rằng Android thực sự lấy **Default**. Bật lại override để thấy sự khác nhau.
9. Chạy `TextureBudgetMathTests`; kiểm tra thay đổi importer/`.meta` trong version control trước khi hoàn tất.

### Câu hỏi và đáp án tự đối chiếu

| Câu hỏi | Đáp án |
| --- | --- |
| RGBA32 2048² không mipmaps dùng bao nhiêu bộ nhớ thô? | **16 MiB**. |
| RGBA32 1024² không mipmaps dùng bao nhiêu? | **4 MiB**, bằng một phần tư. |
| ASTC 6×6 ở 1024² cần bao nhiêu byte mức mip cơ sở theo phép tính block? | **467.856 byte**, khoảng 457 KiB, chưa tính mipmaps/overhead. |
| Có cần sửa reference prefab khi bật override Android trên cùng PNG không? | **Không**; reference logic của asset nguồn vẫn giữ. |
| Có phải mọi Android đều hỗ trợ ASTC? | **Không**; phải kiểm tra dải GPU/thiết bị và fallback. |
| Vì sao nhạc dài thường cần cân nhắc Streaming? | Tránh giữ toàn bộ clip ở dạng giải nén trong bộ nhớ, cân đối I/O và CPU. |
| Chọn định dạng của sprite nguồn đủ để quyết định format của Sprite Atlas chưa? | **Chưa chắc**; cần kiểm tra platform settings/texture output của atlas. |
| Khi tắt Override for Android, Android dùng cấu hình nào? | **Default** hoặc hành vi kế thừa mặc định của importer. |
| Chỉ thấy chất lượng tốt trong Editor là đủ để phát hành mobile chưa? | **Chưa**; cần build và đo trên thiết bị thật. |

## 12. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| Android vẫn dùng ảnh lớn | Chưa bật override, quên Apply, đang kiểm tra build target khác hoặc atlas có cấu hình riêng. | Xem trạng thái checkbox, importer, atlas và build thực. |
| Texture hiển thị đen/hỏng trên máy cũ | GPU không hỗ trợ định dạng nén đã chọn hoặc fallback không phù hợp. | Chọn format phù hợp dải thiết bị và kiểm tra build trên máy tối thiểu. |
| Alpha icon bị viền/xấu | Format/quality không hợp với chi tiết alpha, hoặc atlas/filter/mipmaps. | So sánh ảnh nguồn, mipmaps, atlas và format trên target. |
| Pixel-art bị mờ | Resize/nén mất mát hoặc Filter Mode không phù hợp. | Dùng Point, kích thước và format giữ nét theo thiết kế. |
| Texture memory cao dù PNG nhỏ | File PNG được giải mã/nhập thành texture runtime lớn; có thêm mipmaps/CPU copy. | Đo texture memory thực và kiểm tra Read/Write, format, mips. |
| Nhạc dài chiếm nhiều RAM | Dùng Decompress On Load thay vì kiểu load phù hợp. | Thử Streaming/Compressed In Memory và profile CPU/I/O. |
| SFX phát trễ hoặc giật | Load Type, codec, preload và thiết bị/audio buffer chưa phù hợp. | Đo độ trễ/CPU, cân nhắc giải nén clip ngắn. |
| Thay import settings gây reimport hàng loạt | Script áp dụng vô điều kiện hoặc đổi build target liên tục. | Giới hạn asset, kiểm tra khác biệt trước ghi và tránh vòng reimport trong AssetPostprocessor. |
| Máy đồng đội cho build khác nhau | `.meta`/import settings không được commit hoặc môi trường build lệch. | Version control metadata, thống nhất Unity/package/platform support. |
| Đã hạ texture nhưng FPS vẫn thấp | Nút thắt nằm ở shader, overdraw, CPU, draw calls hoặc physics. | Dùng Profiler tìm bottleneck; không coi import override là thuốc chữa mọi vấn đề. |

## 13. Quy tắc đưa vào pipeline GAME_UNITY

- **Tập trung vào từng loại asset:** texture màu, normal map, UI, Sprite Atlas, SFX và music có yêu cầu khác nhau; tạo profile dựa trên đặc điểm nội dung.
- **Tách Default và Override:** Default là điểm khởi đầu; override chỉ bật khi có lý do về chất lượng/compatibility/budget.
- **Không nhầm import với runtime:** platform override tác động dữ liệu nhập/build; cấu hình Quality Settings, LOD, Addressables và AudioMixer vẫn là trách nhiệm khác.
- **Kiểm tra GPU hỗ trợ:** xác nhận format nén theo minimum device và Graphics API, đặc biệt với Android phân mảnh.
- **Đo đủ ba mặt:** **chất lượng trực quan/âm thanh**, **memory/CPU/GPU** và **kích thước build** trên thiết bị đích.
- **Giữ kết quả lặp lại được:** quản lý `.meta`, quy tắc import, thay đổi qua công cụ Editor và kiểm thử sau khi đổi target.
- **Chỉ tự động hóa có phạm vi:** tránh áp một format cho mọi loại ảnh, thao tác bulk không có kiểm tra và công việc reimport lặp gây chậm CI.

## Ghi nhớ

**Platform import override giúp cùng một asset nguồn được import theo cấu hình phù hợp từng build target.** Với texture, ưu tiên kiểm tra **Max Size, format nén và chất lượng**, nhưng phải xét hỗ trợ GPU, mipmaps và Sprite Atlas. Với audio, chọn **Load Type, codec, quality và sample rate** theo độ dài/tần suất phát thay vì một preset cho mọi clip. Importer settings được lưu cùng metadata dự án; khi cần tự động hóa, dùng Editor API có phạm vi và kiểm tra kết quả trong đúng target. Ước tính bộ nhớ giúp định hướng, còn quyết định phát hành phải dựa trên **Profiler và trải nghiệm trên thiết bị thật**.
